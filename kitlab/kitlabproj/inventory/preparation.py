# check accepted booking requirements before packing or extending a rental
"""Read-only checks for packing and the future extension transaction."""
from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone

from .models import UnitAllocation
from .services import allocation_is_overdue


# find problems with the assigned units without replacing them
def reserved_unit_issues(booking, start_date, end_date):
    """Check the allocated identities, never choose replacement stock."""
    allocations = list(booking.allocations.select_related("unit__equipment_type").order_by("unit__code"))
    now = timezone.now()
    local_now = timezone.localtime(now, timezone.get_default_timezone())
    overdue = Q(booking__status="Collected", booking__return_record__isnull=True, end_date__lt=local_now.date())
    if local_now.time() > time(18):
        overdue |= Q(booking__status="Collected", booking__return_record__isnull=True, end_date=local_now.date())
    conflicts = UnitAllocation.objects.filter(unit_id__in=[a.unit_id for a in allocations]).exclude(
        booking=booking
    ).filter(booking__status__in=["Confirmed", "Collected", "Completed"]).filter(
        Q(start_date__lte=end_date, end_date__gte=start_date) | overdue
    ).select_related("booking__return_record")
    blocked = {}
    for allocation in conflicts:
        reason = "Still outstanding from an earlier overdue rental" if allocation_is_overdue(allocation, now) else "Reserved for another rental in this period"
        blocked.setdefault(allocation.unit_id, set()).add(reason)
    issues = []
    if not allocations:
        issues.append("No physical units have been allocated. Review this booking before packing.")
    for allocation in allocations:
        unit = allocation.unit
        if unit.shop_id != booking.shop_id or unit.equipment_type.shop_id != booking.shop_id:
            issues.append("An allocation has an invalid shop link. Review this booking.")
            continue
        if unit.state != "Active":
            issues.append(f"{unit.code}: {unit.state}.")
        for reason in sorted(blocked.get(unit.pk, [])):
            issues.append(f"{unit.code}: {reason}.")
    return issues


# compare the saved equipment requirements with the assigned units
def packing_details(booking):
    """Use accepted requirements, not mutable package components or add-ons."""
    lines = list(booking.lines.prefetch_related("requirements").all())
    allocations = list(booking.allocations.filter(unit__shop_id=booking.shop_id,
        unit__equipment_type__shop_id=booking.shop_id).select_related("unit__equipment_type").order_by("unit__code"))
    issues = []
    if booking.status in ["Confirmed", "Collected"] and getattr(booking, "return_record", None) is None:
        issues = reserved_unit_issues(booking, booking.start_date, booking.end_date)
        required = {}
        allocated = {}
        for line in lines:
            for requirement in line.requirements.all():
                key = requirement.equipment_type_id
                required[key] = required.get(key, 0) + requirement.quantity
        for allocation in allocations:
            key = allocation.unit.equipment_type_id
            allocated[key] = allocated.get(key, 0) + 1
        if not lines or required != allocated:
            issues.append("Allocated quantities do not match the accepted equipment requirements.")
        if any(a.start_date != booking.start_date or a.end_date != booking.end_date for a in allocations):
            issues.append("Allocation dates do not match the booking dates.")
    return {"lines": lines, "allocations": allocations, "issues": issues}


# check whether the same units can stay booked for longer
def check_extension_availability(booking, new_end_date):
    """Trusted service interface; caller must authorize and recheck inside its write transaction.

    No price, date, allocation, event or payment is changed here.
    """
    from datetime import date
    result = {"available": False, "reason": "", "unit_ids_by_type": {}, "shortages": []}
    if booking.status != "Collected":
        result["reason"] = "Only a collected rental can be extended."
        return result
    if getattr(booking, "return_record", None) is not None:
        result["reason"] = "A returned kit cannot be extended."
        return result
    if type(new_end_date) is not date or new_end_date <= booking.end_date:
        result["reason"] = "Choose an end date later than the current end date."
        return result
    # extension requests close at 17:00, while the equipment return deadline stays 18:00
    deadline = booking.extension_cutoff
    if timezone.now() >= deadline:
        result["reason"] = "Extensions close at 17:00 on the current return day, Singapore time."
        return result
    details = packing_details(booking)
    issues = details["issues"] + reserved_unit_issues(booking, booking.end_date + timedelta(days=1), new_end_date)
    if issues:
        result["reason"] = " ".join(dict.fromkeys(issues))
        return result
    choices = {}
    for allocation in details["allocations"]:
        choices.setdefault(allocation.unit.equipment_type_id, []).append(allocation.unit_id)
    result.update(available=True, unit_ids_by_type=choices)
    return result
