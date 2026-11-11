"""Present legacy system messages using the current booking terminology."""
from django import template

register = template.Library()


@register.filter
def current_booking_copy(value):
    # Preserve accepted terms and audit records in storage. Normalise only the
    # known wording written by older versions of the booking services.
    text = str(value or "")
    for old, new in (
        ("Simulated payment", "Payment"),
        ("simulated payment", "payment"),
        ("simulated refund", "refund"),
        ("simulated earning", "earning"),
        (" No bank payout made.", ""),
    ):
        text = text.replace(old, new)
    return text
