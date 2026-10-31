from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404

from .booking_service import require_customer
from .models import Booking, SupportCase


def owned_support_booking(user, reference):
    # support uses the same active customer and owned-purchase boundary as checkout
    customer = require_customer(user)
    return get_object_or_404(Booking, reference=reference, customer=customer, confirmation_key__isnull=False)


def open_case(user, reference, subject, description, request_key):
    # repeat submissions return their original case without touching stock or money
    with transaction.atomic():
        booking = owned_support_booking(user, reference)
        existing = SupportCase.objects.filter(request_key=request_key).first()
        if existing:
            if (existing.booking_id != booking.pk or existing.customer_id != user.pk
                    or existing.subject != subject or existing.description != description):
                raise PermissionDenied("This support request key belongs to another submission.")
            return existing
        return SupportCase.objects.create(booking=booking, customer=user, subject=subject,
                                           description=description, request_key=request_key)
