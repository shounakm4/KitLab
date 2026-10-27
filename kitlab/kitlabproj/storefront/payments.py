from django.db import connection

from .models import Payment


def record_initial_payment(booking):
    # the payment must roll back with the booking if any later save fails
    if not connection.in_atomic_block:
        raise RuntimeError("Payment recording needs a booking transaction.")
    # use the saved accepted amount, never an amount supplied by the browser
    return Payment.objects.create(booking=booking, amount=booking.total,
        request_key=booking.confirmation_key, kind="Initial")
