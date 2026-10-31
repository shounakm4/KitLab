# hide or restore a listing and keep the employee decision as history
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from uuid import UUID

from accounts.access import require_employee
from .models import ListingModeration, Package


# validate a trusted employee decision and save visibility with its audit record
def moderate_listing(user, package_id, action, reason, request_key):
    # save visibility and its history together so a failure leaves neither half-saved
    require_employee(user)
    if action not in ("Hide", "Restore"):
        raise ValidationError("Choose Hide or Restore.")
    reason = reason.strip()
    if not reason or len(reason) > 1000:
        raise ValidationError("Provide a reason of at most 1000 characters.")
    try:
        request_key = UUID(str(request_key))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Reload the listing before submitting this action.")

    with transaction.atomic():
        existing = ListingModeration.objects.filter(request_key=request_key).first()
        if existing is not None:
            # a retry refers to its original action, even after a later restore/hide.
            if (existing.package_id != package_id or existing.employee_id != user.pk
                    or existing.action != action or existing.reason != reason):
                raise PermissionDenied("This action key belongs to a different request.")
            return existing

        package = get_object_or_404(Package, pk=package_id)
        hide = action == "Hide"
        if package.is_hidden == hide:
            raise ValidationError("This listing already has that visibility. Reload it.")
        changed = Package.objects.filter(pk=package.pk, is_hidden=not hide).update(is_hidden=hide)
        if changed != 1:
            raise ValidationError("The listing changed. Reload before submitting again.")
        # visibility and its audit record either both save or both roll back.
        return ListingModeration.objects.create(
            package=package, employee=user, action=action, reason=reason, request_key=request_key,
        )
