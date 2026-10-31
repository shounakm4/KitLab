from collections import Counter

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from inventory.models import AddOn
from django.contrib.auth import get_user_model
from .booking_service import require_customer
from .models import BookingEvent
from .recommendation_model import score_candidates


# match the trained vocabulary explicitly instead of guessing from partial names
EQUIPMENT_CODES = {
    "full hd projector": "projector", "projector screen": "screen",
    "powered speaker": "speaker", "party speaker": "speaker", "pa speaker": "speaker",
    "extension cable": "cable", "ambient light": "light",
    "wireless microphone": "microphone", "stage microphone": "microphone",
    "folding table": "table", "folding chair": "chair", "portable canopy": "canopy",
    "portable fan": "fan", "disco light": "disco", "bubble machine": "bubble",
}
CATEGORIES = {name.casefold(): name for name in ["Movie night", "Presentation", "Karaoke", "Birthday", "Outdoor", "Workshop"]}


def equipment_code(name):
    # use accepted equipment names for history, not a renamed live catalogue record
    return EQUIPMENT_CODES.get(name.strip().casefold())


def completed_history(user, now):
    # only an actual completed event can establish when earlier choices became observable
    customer_id = None
    if user.is_authenticated:
        try:
            customer_id = require_customer(user).pk
        except PermissionDenied:
            pass
    events = BookingEvent.objects.filter(
        action="Completed", booking__status="Completed", booking__confirmation_key__isnull=False,
    ).select_related("booking").prefetch_related("booking__lines__requirements").order_by("-timestamp", "-pk")
    seen = set()
    history = {"rentals": 0, "added": Counter(), "category_popularity": Counter(), "popularity": Counter()}
    for event in events:
        booking = event.booking
        if booking.pk in seen:
            continue
        seen.add(booking.pk)
        # do not guess completion from the planned return date or an old repeated event
        if event.timestamp >= now or event.timestamp < booking.created_at:
            continue
        chosen_types = set()
        for line in booking.lines.all():
            if line.kind == "AddOn":
                for requirement in line.requirements.all():
                    code = equipment_code(requirement.equipment_name)
                    if code:
                        chosen_types.add(code)
        category = CATEGORIES.get(booking.package_category.strip().casefold(), "")
        for code in chosen_types:
            history["popularity"][code] += 1
            history["category_popularity"][(category, code)] += 1
        if booking.customer_id == customer_id:
            history["rentals"] += 1
            # count each chosen type once per completed rental, matching training
            history["added"].update(chosen_types)
    return history


def candidate_inputs(package, candidates, start, end, history):
    # build the same seven fields used offline, with no customer ids or current final choices
    category = CATEGORIES.get(package.category.strip().casefold())
    inputs = []
    for addon in candidates:
        code = equipment_code(addon.equipment_type.name)
        if not code or not category:
            raise ValueError("Equipment or category is outside the trained vocabulary")
        added_count = history["added"][code]
        inputs.append({
            "package_category": category, "equipment_type": code,
            "rental_days": (end - start).days + 1, "addon_daily_price": float(addon.price),
            "prior_completed_rentals": float(history["rentals"]), "prior_type_added_count": float(added_count),
            "prior_type_added_rate": added_count / history["rentals"],
        })
    return inputs


def rank_addons(*, package, start_date, end_date, selected_addon_ids, candidate_ids, customer_id):
    # use the shared storefront adapter while keeping trained inputs and history on the server
    if not customer_id:
        return []
    user = get_user_model().objects.get(pk=customer_id)
    history = completed_history(user, timezone.now())
    if not history["rentals"]:
        return []
    candidates = list(AddOn.objects.filter(pk__in=candidate_ids, shop=package.shop).select_related("equipment_type").order_by("pk"))
    inputs = candidate_inputs(package, candidates, start_date, end_date, history)
    scores = score_candidates(inputs)
    # higher predicted add-on likelihood comes first; equal scores use a stable item id
    scored_addons = list(zip(candidates, scores, strict=True))
    scored_addons.sort(key=lambda pair: (-pair[1], pair[0].pk))
    return [addon.pk for addon, score in scored_addons]
