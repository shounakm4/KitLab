# calculate display labels from physical condition, reservations and outstanding rentals
"""Current rental labels are calculated, never saved as equipment condition."""
from django.db.models import Prefetch
from django.utils import timezone

from .models import UnitAllocation
from .services import allocation_is_overdue


# read reservations in one batch and calculate each unit label
def units_with_rental_status(shop, now=None):
    now = timezone.now() if now is None else now
    today = timezone.localtime(now, timezone.get_default_timezone()).date()
    reservations = UnitAllocation.objects.select_related("booking__return_record").filter(
        booking__status__in=["Confirmed", "Collected", "Completed"])
    units = list(shop.units.select_related("equipment_type").prefetch_related(
        Prefetch("allocations", queryset=reservations, to_attr="rental_allocations")))
    for unit in units:
        outstanding = [a for a in unit.rental_allocations if a.booking.status == "Collected"
            and getattr(a.booking, "return_record", None) is None]
        remaining = [a for a in unit.rental_allocations if a.end_date >= today]
        unit.rental_overdue = any(allocation_is_overdue(a, now) for a in outstanding)
        unit.next_reserved_date = min((a.start_date for a in remaining), default=None)
        # physical possession takes priority; condition is displayed separately
        if outstanding:
            unit.rental_status = "Rented"
        elif unit.state != "Active":
            unit.rental_status = "Unavailable"
        elif remaining:
            unit.rental_status = "Reserved"
        else:
            unit.rental_status = "Available"
    return units
