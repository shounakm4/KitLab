# record simulated payments or refunds inside their callers existing transaction
from django.db import connection

from .models import Payment, Refund


def record_initial_payment(booking):
    # the payment must roll back with the booking if any later save fails
    if not connection.in_atomic_block:
        raise RuntimeError("Payment recording needs a booking transaction.")
    # use the saved accepted amount, never an amount supplied by the browser
    return Payment.objects.create(booking=booking, amount=booking.total,
        request_key=booking.confirmation_key, kind="Initial")


def record_full_refund(payment, actor, reason=None):
    # the refund must roll back if changing the booking or saving its event fails
    if not connection.in_atomic_block:
        raise RuntimeError("Refund recording needs a cancellation transaction.")
    # the amount comes from the original payment, never a browser-supplied refund value
    fields = {"payment": payment, "amount": payment.amount, "performed_by": actor}
    if reason is not None:
        fields["reason"] = reason
    return Refund.objects.create(**fields)


def record_extension_payment(extension):
    # this extra charge shares the date/allocation transaction and never replaces the initial payment
    if not connection.in_atomic_block:
        raise RuntimeError("Extension payment recording needs a transaction.")
    return Payment.objects.create(booking=extension.booking, extension=extension,
        amount=extension.charge, request_key=extension.request_key, kind="Extension")
