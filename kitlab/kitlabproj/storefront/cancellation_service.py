# share customer and reasoned employee cancellation with one full simulated refund
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError, connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.access import require_employee
from .booking_service import BookingError, require_customer
from .models import Booking, BookingEvent, Refund
from .payments import record_full_refund


def cancellation_options(booking, now=None, *, employee=False):
    # the page and the write service use the same policy, but the service checks again
    now = timezone.now() if now is None else now
    payments = list(booking.payments.select_related("refund").all())
    payment = payments[0] if len(payments) == 1 else None
    options = {"allowed": False, "reason": "", "cutoff": booking.cancellation_cutoff,
        "amount": booking.total, "payment_id": payment.pk if payment else None}
    if booking.status == "Cancelled":
        options["reason"] = "This booking has already been cancelled."
    elif booking.status != "Confirmed":
        options["reason"] = "Only a confirmed booking can be cancelled before collection."
    elif not employee and now >= options["cutoff"]:
        options["reason"] = "Cancellation is closed from 09:00 on the rental start day, Singapore time."
    elif not booking.confirmation_key or not payment or payment.kind != "Initial" or payment.amount != booking.total:
        options["reason"] = "This booking's payment record needs checking before it can be cancelled."
    elif getattr(payment, "refund", None) is not None:
        options["reason"] = "This payment already has a refund. The booking needs checking."
    else:
        options["allowed"] = True
    return options


# recheck ownership, state and cutoff before saving the cancellation, refund and event
def cancel_booking(user, reference, confirm_cancellation=False, *, employee_reason=None):
    if confirm_cancellation is not True:
        raise BookingError("Confirm that you want to cancel this booking.")
    try:
        # take the write lock before reading status, so two clicks cannot refund twice
        with transaction.atomic():
            if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
                raise RuntimeError("Cancellation requires SQLite immediate transactions.")
            # only the separate employee action can use the reasoned cancellation policy
            employee = employee_reason is not None
            bookings = Booking.objects.select_related("package", "shop").filter(confirmation_key__isnull=False)
            if employee:
                require_employee(user)
                if not isinstance(employee_reason, str) or not employee_reason.strip() or len(employee_reason.strip()) > 200:
                    raise BookingError("Enter a cancellation reason of up to 200 characters.")
                employee_reason = employee_reason.strip()
            else:
                bookings = bookings.filter(customer=require_customer(user))
            booking = get_object_or_404(bookings, reference=reference)
            if booking.status == "Cancelled":
                refund = Refund.objects.filter(payment__booking=booking, payment__kind="Initial").first()
                if refund and refund.amount == booking.total:
                    # an already completed cancellation stays safe even after the cutoff
                    return booking
                raise BookingError("The cancelled booking's refund record needs checking.")

            now = timezone.now()
            options = cancellation_options(booking, now=now, employee=employee)
            if not options["allowed"]:
                raise BookingError(options["reason"])
            payment = booking.payments.get(pk=options["payment_id"])
            booking.status = "Cancelled"
            booking.cancelled_at = now
            booking.save(update_fields=["status", "cancelled_at"])
            # allocations stay as history, availability ignores the cancelled status
            payment.booking = booking
            if employee:
                refund = record_full_refund(payment, user, reason=employee_reason)
            else:
                refund = record_full_refund(payment, user)
            note = f"Full simulated refund {refund.reference} recorded for ${refund.amount}. Equipment reservations released."
            if employee:
                note = "Employee cancellation; reason recorded on refund. " + note
            BookingEvent.objects.create(booking=booking, performed_by=user, action="Cancelled", note=note)
            return booking
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("The booking service is busy. Please retry cancellation; a refund will not be issued twice.") from error
        raise
    except (ValidationError, IntegrityError) as error:
        raise BookingError("Cancellation could not be completed. No cancellation changes were saved. Please try again.") from error
