# record collection and whole-kit inspections together without duplicate actions
"""Partner handover and whole-kit returns; completion earnings belong to Day 8."""
from datetime import datetime, time

from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError, connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from storefront.booking_service import BookingError
from storefront.models import Booking, BookingEvent
from .models import KitReturn, UnitInspection
from .preparation import allocation_integrity_issues, packing_details


# find the real owner before reading a booking
def owned_booking(user, reference):
    # authorize inside the transaction as well as in the page view
    if not user.is_authenticated or not user.is_active:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied("An active shop owner is required.")
    return get_object_or_404(Booking.objects.select_related("shop", "return_record"),
        reference=reference, shop__owner=user, confirmation_key__isnull=False)


# check the handover time and every assigned physical item
def collection_options(booking, now=None):
    now = timezone.now() if now is None else now
    start = timezone.make_aware(datetime.combine(booking.start_date, time(9)), timezone.get_default_timezone())
    end = timezone.make_aware(datetime.combine(booking.end_date, time(18)), timezone.get_default_timezone())
    issues = []
    if booking.status != "Confirmed":
        issues.append("Only a confirmed booking can be collected.")
    if not start <= now <= end:
        issues.append("Collect from 09:00 on the start day through 18:00 on the return day, Singapore time.")
    details = packing_details(booking)
    issues.extend(details["issues"])
    # an item still physically out blocks collection even before it becomes overdue
    for allocation in details["allocations"]:
        if allocation.unit.allocations.filter(booking__status="Collected",
                booking__return_record__isnull=True).exclude(booking=booking).exists():
            issues.append(f"{allocation.unit.code}: still physically out on another rental.")
    return {"allowed": not issues, "reason": " ".join(dict.fromkeys(issues))}


# reuse the same write protection as customer confirmation
def _check_transaction():
    if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
        raise RuntimeError("Handover requires the project's SQLite immediate transactions.")


# save the collected state and its history together once
def collect_booking(user, reference, *, confirmed=False):
    if confirmed is not True:
        raise BookingError("Confirm that all assigned equipment is being handed over.")
    try:
        with transaction.atomic():
            _check_transaction()
            booking = owned_booking(user, reference)
            if booking.status in ["Collected", "Completed"] and booking.events.filter(action="Collected").exists():
                return booking
            options = collection_options(booking)
            if not options["allowed"]:
                raise BookingError(options["reason"])
            booking.status = "Collected"
            booking.save(update_fields=["status"])
            BookingEvent.objects.create(booking=booking, performed_by=user, action="Collected",
                note="All allocated kit and add-on units handed over to the customer.")
            return booking
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("Handover is busy. Retry; the action will not be recorded twice.") from error
        raise
    except (ValidationError, IntegrityError) as error:
        raise BookingError("Collection could not be saved. No handover changes were saved.") from error


# inspect all units together and keep the original reservations
def return_kit(user, reference, inspections, *, confirmed=False):
    """inspections maps exact allocation ids to condition/notes; no partial returns."""
    if confirmed is not True:
        raise BookingError("Confirm that the entire kit and all extras have been returned.")
    try:
        with transaction.atomic():
            _check_transaction()
            booking = owned_booking(user, reference)
            existing = getattr(booking, "return_record", None)
            if existing:
                saved = {row.allocation_id: {"condition": row.condition, "notes": row.notes}
                    for row in existing.inspections.all()}
                if saved != inspections:
                    raise BookingError("This kit was already inspected. Its saved inspection cannot be overwritten.")
                return existing
            if booking.status != "Collected":
                raise BookingError("Only a collected rental can be returned.")
            allocations = list(booking.allocations.select_related("unit__equipment_type"))
            if not allocations or set(inspections) != {a.pk for a in allocations}:
                raise BookingError("Inspect every allocated unit together, including all add-ons.")
            for allocation in allocations:
                if allocation.unit.shop_id != booking.shop_id or allocation.unit.equipment_type.shop_id != booking.shop_id:
                    raise BookingError("An allocated unit has an invalid shop link. Review this booking.")
            # missing or altered reservations must not look like a complete kit return
            lines = list(booking.lines.prefetch_related("requirements").all())
            issues = allocation_integrity_issues(booking, lines, allocations)
            if issues:
                raise BookingError(" ".join(issues))
            record = KitReturn.objects.create(booking=booking, performed_by=user)
            for allocation in allocations:
                data = inspections[allocation.pk]
                UnitInspection.objects.create(kit_return=record, allocation=allocation, **data)
                if data["condition"] == "Damaged" and allocation.unit.state != "Retired":
                    allocation.unit.state = "Maintenance"
                    allocation.unit.save(update_fields=["state"])
            BookingEvent.objects.create(booking=booking, performed_by=user, action="Returned",
                note="Whole kit returned and every allocated unit inspected. Awaiting completion and earnings.")
            # keep dates and allocations; day 8 must complete together with one earning
            return record
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("Returns are busy. Retry; the return will not be recorded twice.") from error
        raise
    except (ValidationError, IntegrityError) as error:
        raise BookingError("Return could not be saved. No inspections or condition changes were saved.") from error
