# check shared stock for the whole rental period before assigning exact units
from datetime import date, datetime, time

from django.utils import timezone
from django.db import connection
from django.core.exceptions import ValidationError

from .models import EquipmentUnit, UnitAllocation


# find active equipment in this shop before checking dates
def active_units_for_shop(shop):
    """only active stock, check_availability adds the date and reservation checks"""
    return EquipmentUnit.objects.filter(
        shop=shop, equipment_type__shop=shop, state="Active"
    ).order_by("pk")


# check whether a collected item is past its return deadline
def allocation_is_overdue(allocation, now=None):
    """An outstanding Collected unit is overdue strictly after its 18:00 due time."""
    due = timezone.make_aware(datetime.combine(allocation.end_date, time(18)), timezone.get_default_timezone())
    return (allocation.booking.status == "Collected"
        and getattr(allocation.booking, "return_record", None) is None
        and (now or timezone.now()) > due)


class AvailabilityChecker:
    # loads stock and reservations once, then reuse them for each calendar day
    def __init__(self, package):
        self.package = package
        self.components = list(package.components.select_related("equipment_type").all())
        self.addons = {addon.pk: addon for addon in package.addons.select_related("equipment_type").all()}
        self.units = list(active_units_for_shop(package.shop))
        self.allocations = list(UnitAllocation.objects.filter(
            unit__shop_id=package.shop_id,
            booking__status__in=["Confirmed", "Collected", "Completed"],
        ).select_related("booking__return_record"))
        self.now = timezone.now()

    # combine kit and extra quantities, then find units free for every requested day
    def check(self, start_date, end_date, addons=None):
        # return a shortage result without assigning or changing any equipment
        def refused(reason, shortages=None):
            return {"available": False, "reason": reason, "unit_ids_by_type": {}, "shortages": shortages or []}

        if not isinstance(start_date, date) or not isinstance(end_date, date) or end_date < start_date:
            return refused("Choose a valid rental period. The end date cannot be before the start date.")
        if self.package.is_hidden or not self.package.is_published or self.package.shop.approval_status != "Approved":
            return refused("This kit is not available for new rentals.")
        if self.package.price <= 0 or not self.components:
            return refused("This kit does not have valid contents and pricing yet.")

        requirements = {}
        names = {}
        for component in self.components:
            if component.equipment_type.shop_id != self.package.shop_id or component.quantity < 1:
                return refused("The kit contains invalid equipment requirements.")
            type_id = component.equipment_type_id
            requirements[type_id] = requirements.get(type_id, 0) + component.quantity
            names[type_id] = component.equipment_type.name

        seen = set()
        for selected in addons or []:
            addon_id = getattr(selected, "pk", None)
            addon = self.addons.get(addon_id)
            if not addon or addon_id in seen or not addon.is_active:
                return refused("Choose each allowed add-on only once.")
            if addon.shop_id != self.package.shop_id or addon.equipment_type.shop_id != self.package.shop_id:
                return refused("Choose add-ons from this kit's shop.")
            if addon.quantity < 1 or addon.price <= 0:
                return refused("This add-on does not have valid contents and pricing yet.")
            seen.add(addon_id)
            type_id = addon.equipment_type_id
            # extras can use the same type as the kit, so add their quantities together
            requirements[type_id] = requirements.get(type_id, 0) + addon.quantity
            names[type_id] = addon.equipment_type.name

        blocked = set()
        booked_dates = {}
        overdue_units = set()
        for allocation in self.allocations:
            overdue = allocation_is_overdue(allocation, self.now)
            overlap = start_date <= allocation.end_date and end_date >= allocation.start_date
            if overdue or overlap:
                blocked.add(allocation.unit_id)
                if overdue:
                    overdue_units.add(allocation.unit_id)
                else:
                    booked_dates.setdefault(allocation.unit_id, []).append((allocation.start_date, allocation.end_date))

        choices = {}
        shortages = []
        for type_id, required in requirements.items():
            units = [unit for unit in self.units if unit.equipment_type_id == type_id]
            free = [unit.pk for unit in units if unit.pk not in blocked]
            if len(free) < required:
                reason = f"{names[type_id]}: need {required}, but only {len(free)} unit(s) are free for the whole rental."
                intervals = sorted({interval for unit in units for interval in booked_dates.get(unit.pk, [])})
                if intervals:
                    periods = [start.strftime("%d %b %Y") + " to " + end.strftime("%d %b %Y") for start, end in intervals]
                    reason += " Booked dates: " + ", ".join(periods) + "."
                if any(unit.pk in overdue_units for unit in units):
                    reason += " Some equipment is still awaiting return."
                shortages.append({"type_id": type_id, "required": required, "available": len(free), "reason": reason})
            else:
                # the same exact units must be free throughout the requested range
                choices[type_id] = free[:required]

        if shortages:
            return refused(" ".join(item["reason"] for item in shortages), shortages)
        return {"available": True, "reason": "", "unit_ids_by_type": choices, "shortages": []}


def check_availability(package, start_date, end_date, addons=None):
    # a quote only suggests free unit ids, it never writes an allocation
    return AvailabilityChecker(package).check(start_date, end_date, addons)


def allocate_units(booking, addons=None):
    # confirmation calls this inside the protected transaction, never on a quote request
    if not connection.in_atomic_block:
        raise RuntimeError("Unit allocation needs a booking transaction.")
    if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
        raise RuntimeError("This allocation service requires the configured SQLite immediate transaction.")
    if booking.allocations.exists():
        raise ValidationError("This booking already has reserved units.")
    result = check_availability(booking.package, booking.start_date, booking.end_date, addons)
    if not result["available"]:
        raise ValidationError(result["reason"])
    for unit_ids in result["unit_ids_by_type"].values():
        for unit_id in unit_ids:
            UnitAllocation.objects.create(booking=booking, unit_id=unit_id,
                start_date=booking.start_date, end_date=booking.end_date)
    return result["unit_ids_by_type"]
