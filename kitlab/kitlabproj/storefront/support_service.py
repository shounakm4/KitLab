# save private booking issues and final partner replies without changing money or stock
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from inventory.models import Shop
from .booking_service import BookingError
from .extension_service import owned_rental
from .forms import SupportForm
from .models import SupportCase


def open_case(user, reference, data):
    # validate ownership and fields again inside the write transaction
    try:
        with transaction.atomic():
            booking = owned_rental(user, reference)
            form = SupportForm(data)
            if not form.is_valid():
                raise ValidationError([message for errors in form.errors.values() for message in errors])
            fields = form.cleaned_data
            existing = SupportCase.objects.filter(booking=booking, request_key=fields["request_key"]).first()
            if existing:
                if (existing.subject, existing.description) != (fields["subject"], fields["description"]):
                    raise BookingError("This request was already submitted. Open a new support form for another issue.")
                return existing
            return SupportCase.objects.create(booking=booking, **fields)
    except OperationalError as error:
        raise BookingError("Support is busy. Please retry your request.") from error


def require_support_partner(user):
    if not user.is_authenticated or not user.is_active or not Shop.objects.filter(owner=user).exists():
        raise PermissionDenied("Shop partner access is required to handle booking support.")


def resolve_case(user, case_id, response):
    # save one final response, partner and time together; retries cannot overwrite it
    try:
        with transaction.atomic():
            require_support_partner(user)
            case = get_object_or_404(SupportCase.objects.select_for_update(), pk=case_id,
                booking__shop__owner=user)
            if not isinstance(response, str) or not response.strip() or len(response.strip()) > 4000:
                raise ValidationError("Enter a response of up to 4000 characters.")
            response = response.strip()
            if case.status == "Resolved":
                if case.response != response:
                    raise BookingError("This case has already been resolved. Its recorded response cannot be replaced.")
                return case
            case.status = "Resolved"
            case.response = response
            case.resolved_by = user
            case.resolved_at = timezone.now()
            case.save()
            return case
    except OperationalError as error:
        raise BookingError("Support is busy. Please retry your response.") from error
