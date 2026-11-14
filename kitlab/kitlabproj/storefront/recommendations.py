# suggestions only help choose extras, they never reserve stock or change a price
import logging
from itertools import islice

from django.conf import settings
from django.utils import timezone
from django.utils.module_loading import import_string

from inventory.services import AvailabilityChecker


logger = logging.getLogger(__name__)


def recommend_addons(package, start, end, selected, user=None, limit=3):
    # reuse one stock snapshot for every candidate, including the already chosen extras
    checker = AvailabilityChecker(package)
    if not checker.check(start, end, selected)["available"]:
        return {"items": [], "source": "fallback"}
    selected_ids = {addon.pk for addon in selected}
    # recommend new equipment types, even when spare stock of an included type exists
    excluded_types = {component.equipment_type_id for component in checker.components}
    excluded_types.update(addon.equipment_type_id for addon in selected)
    candidates = [addon for addon in checker.addons.values()
        if addon.pk not in selected_ids and addon.equipment_type_id not in excluded_types
        and checker.check(start, end, [*selected, addon])["available"]]
    if not candidates:
        return {"items": [], "source": "fallback"}

    # completion events and accepted names keep fallback history consistent with inference
    from .ml_ranker import completed_history, equipment_code, CATEGORIES
    from django.contrib.auth.models import AnonymousUser
    history = completed_history(user or AnonymousUser(), timezone.now())
    category = CATEGORIES.get(package.category.strip().casefold(), "")
    fallback = sorted(candidates, key=lambda addon: (
        -history["category_popularity"][(category, equipment_code(addon.equipment_type.name))],
        -history["popularity"][equipment_code(addon.equipment_type.name)], addon.price, addon.pk))

    # poorvek can supply a ranked list of ids without taking over stock or price checks
    ordered = fallback
    source = "fallback"
    customer_id = user.pk if user is not None and user.is_authenticated else None
    provider = getattr(settings, "KITLAB_ADDON_RANKER", "")
    if provider:
        try:
            ranked_ids = import_string(provider)(package=package, start_date=start, end_date=end,
                selected_addon_ids=sorted(selected_ids), candidate_ids=[addon.pk for addon in candidates],
                customer_id=customer_id)
            allowed = {addon.pk: addon for addon in candidates}
            ranked = []
            seen = set()
            # ignore foreign ids and duplicates, and bound a provider's output
            for addon_id in islice(ranked_ids, len(candidates) * 2):
                if type(addon_id) is int and addon_id in allowed and addon_id not in seen:
                    ranked.append(allowed[addon_id])
                    seen.add(addon_id)
            if ranked:
                ordered = ranked + [addon for addon in fallback if addon.pk not in seen]
                source = "ranker"
        except Exception as error:
            # a missing artifact or broken ranking must not stop the customer getting a quote
            logger.warning("Add-on ranking unavailable (%s: %s), using fallback", type(error).__name__, error)

    combined = []
    for addon in ordered:
        if checker.check(start, end, [*selected, *combined, addon])["available"]:
            combined.append(addon)
        if len(combined) == min(limit, 3):
            break
    days = (end - start).days + 1
    return {"items": [{"addon": addon, "extra_total": addon.price * days} for addon in combined],
        "source": source}
