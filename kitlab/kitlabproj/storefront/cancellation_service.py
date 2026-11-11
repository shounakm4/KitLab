# share customer and reasoned partner cancellation with one full refund
from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError, connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .support_service import require_support_partner
from .booking_service import BookingError, require_customer
from .models import Booking, BookingEvent, Refund
from .payments import record_full_refund


def request_refund(user, reference):
    """Queue the customer's cancellation request for their shop partner."""
    from uuid import NAMESPACE_URL, uuid5
    from .support_service import open_case
    with transaction.atomic():
        booking = get_object_or_404(Booking, reference=reference, customer=require_customer(user),
            confirmation_key__isnull=False)
        options = cancellation_options(booking)
        if not options["allowed"]:
            raise BookingError(options["reason"])
        return open_case(user, reference, {
            "request_key": uuid5(NAMESPACE_URL, "kitlab.refund-request/" + reference),
            "subject": "Cancellation and full refund request",
            "description": "Please cancel this booking and approve the full refund of "
                f"SGD ${booking.total}. I understand the shop partner must approve this request.",
        })


def cancellation_options(booking, now=None, *, partner=False):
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
    elif not partner and now >= options["cutoff"]:
        options["reason"] = "Cancellation is closed from 09:00 on the rental start day, Singapore time."
    elif not booking.confirmation_key or not payment or payment.kind != "Initial" or payment.amount != booking.total:
        options["reason"] = "This booking's payment record needs checking before it can be cancelled."
    elif getattr(payment, "refund", None) is not None:
        options["reason"] = "This payment already has a refund. The booking needs checking."
    else:
        options["allowed"] = True
    return options


# recheck ownership, state and cutoff before saving the cancellation, refund and event
def cancel_booking(user, reference, confirm_cancellation=False, *, partner_reason=None):
    if confirm_cancellation is not True:
        raise BookingError("Confirm that you want to cancel this booking.")
    try:
        # take the write lock before reading status, so two clicks cannot refund twice
        with transaction.atomic():
            if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
                raise RuntimeError("Cancellation requires SQLite immediate transactions.")
            require_support_partner(user)
            bookings = Booking.objects.select_related("package", "shop").filter(
                confirmation_key__isnull=False, shop__owner=user)
            if not isinstance(partner_reason, str) or not partner_reason.strip() or len(partner_reason.strip()) > 200:
                raise BookingError("Enter a cancellation reason of up to 200 characters.")
            partner_reason = partner_reason.strip()
            booking = get_object_or_404(bookings, reference=reference)
            if booking.status == "Cancelled":
                refund = Refund.objects.filter(payment__booking=booking, payment__kind="Initial").first()
                if refund and refund.amount == booking.total:
                    # an already completed cancellation stays safe even after the cutoff
                    return booking
                raise BookingError("The cancelled booking's refund record needs checking.")

            now = timezone.now()
            options = cancellation_options(booking, now=now, partner=True)
            if not options["allowed"]:
                raise BookingError(options["reason"])
            payment = booking.payments.get(pk=options["payment_id"])
            booking.status = "Cancelled"
            booking.cancelled_at = now
            booking.save(update_fields=["status", "cancelled_at"])
            # allocations stay as history, availability ignores the cancelled status
            payment.booking = booking
            refund = record_full_refund(payment, user, reason=partner_reason)
            note = f"Partner approved cancellation; full refund {refund.reference} recorded for ${refund.amount}. Equipment reservations released."
            BookingEvent.objects.create(booking=booking, performed_by=user, action="Cancelled", note=note)
            return booking
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("The booking service is busy. Please retry cancellation; a refund will not be issued twice.") from error
        raise
    except (ValidationError, IntegrityError) as error:
        raise BookingError("Cancellation could not be completed. No cancellation changes were saved. Please try again.") from error
