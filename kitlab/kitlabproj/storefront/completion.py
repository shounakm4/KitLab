from decimal import Decimal, ROUND_HALF_UP

from django.db import OperationalError, connection, transaction

from inventory.handover import owned_booking
from .booking_service import BookingError
from .models import BookingEvent, Earning
from .oversight import booking_money


def complete_rental(user, reference, confirmed=False):
    # save completion, one earning and its event together after every allocated unit is inspected
    if confirmed is not True:
        raise BookingError("Confirm completion after checking the whole-kit return.")
    try:
        with transaction.atomic():
            if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
                raise RuntimeError("Completion requires SQLite immediate transactions.")
            booking = owned_booking(user, reference)
            existing = Earning.objects.filter(booking=booking).first()
            if booking.status == "Completed" and existing:
                return existing
            record = getattr(booking, "return_record", None)
            if booking.status != "Collected" or record is None:
                raise BookingError("Only a collected rental with a whole-kit return can complete.")
            allocated = set(booking.allocations.values_list("pk", flat=True))
            inspected = set(record.inspections.values_list("allocation_id", flat=True))
            if not allocated or allocated != inspected:
                raise BookingError("Every allocated unit must have a recorded inspection.")
            if booking_money(booking)["issues"]:
                raise BookingError("Reconcile the rental's accepted payments before completion.")
            # use accepted charges including extensions; later catalogue prices do not apply
            gross = booking.total
            # round commission once to cents and give the remaining amount to the partner
            commission = (gross * booking.commission_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            booking.status = "Completed"
            booking.save(update_fields=["status"])
            earning = Earning.objects.create(
                booking=booking,
                gross=gross,
                commission_rate=booking.commission_rate,
                commission=commission,
                partner_amount=gross - commission,
            )
            BookingEvent.objects.create(booking=booking, performed_by=user, action="Completed",
                                         note="Whole kit inspected; one simulated earning recorded. No bank payout made.")
            return earning
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("Completion is busy. Retry; earnings will not be duplicated.") from error
        raise
