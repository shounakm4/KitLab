# save partner applications and employee decisions without overwriting newer versions
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F

from accounts.access import PARTNER_APPLICANTS, require_employee
from .models import ApprovalDecision, Shop


SHOP_FIELDS = ("name", "contact", "description", "collection_address", "collection_area")


# allow active partner applicants or existing shop owners into the application flow
def require_applicant(user):
    # an active applicant or existing shop owner can use the application flow
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    is_applicant = user.groups.filter(name=PARTNER_APPLICANTS).exists()
    owns_shop = Shop.objects.filter(owner=user).exists()
    if not is_applicant and not owns_shop:
        raise PermissionDenied("A partner applicant account is required.")


# create a first application or safely resubmit the matching rejected version
def submit_application(user, data, revision=None):
    # copy only business fields, ownership and approval are controlled by the server
    require_applicant(user)
    shop_details = {field: data[field] for field in SHOP_FIELDS}
    shop = Shop.objects.filter(owner=user).first()
    if shop is None:
        shop = Shop(owner=user, **shop_details)
        shop.full_clean()
        try:
            with transaction.atomic():
                shop.save()
        except IntegrityError:
            if not Shop.objects.filter(owner=user).exists():
                raise
            raise ValidationError("An application already exists. Reload its status.")
        return shop
    if shop.approval_status != "Rejected":
        raise ValidationError("Only a rejected application can be resubmitted.")
    for field, value in shop_details.items():
        setattr(shop, field, value)
    shop.full_clean()
    # the conditional update prevents an old form overwriting a newer submission.
    rejected_application = Shop.objects.filter(
        pk=shop.pk, owner=user, approval_status="Rejected", review_revision=revision
    )
    updated_count = rejected_application.update(
        **shop_details, approval_status="Pending", review_revision=F("review_revision") + 1
    )
    if updated_count != 1:
        raise ValidationError("This application changed. Reload before resubmitting.")
    shop.refresh_from_db()
    return shop


# save one employee decision and update the matching pending application together
def record_decision(user, shop_id, outcome, reason, revision):
    # check the role and version again here so calling the service cannot bypass them
    require_employee(user)
    if outcome not in ("Approved", "Rejected"):
        raise ValidationError("Choose Approved or Rejected.")
    if not reason.strip() or len(reason) > 1000:
        raise ValidationError("Provide a reason of at most 1000 characters.")
    reason = reason.strip()
    with transaction.atomic():
        shop = Shop.objects.get(pk=shop_id)
        if shop.owner_id == user.pk:
            raise PermissionDenied("You cannot review your own shop.")
        # only the pending version shown to the employee can receive this decision
        pending_application = Shop.objects.filter(
            pk=shop.pk, approval_status="Pending", review_revision=revision
        )
        # f() increments the saved value in the database, not a stale python copy.
        updated_count = pending_application.update(
            approval_status=outcome, review_revision=F("review_revision") + 1
        )
        if updated_count != 1:
            raise ValidationError("This application changed or was already reviewed. Reload it.")
        decision = ApprovalDecision.objects.create(
            shop=shop, employee=user, outcome=outcome, reason=reason,
            reviewed_revision=revision, details={field: getattr(shop, field) for field in SHOP_FIELDS},
        )
    return decision


# edit only the owned shop version and make older review forms stale
def update_shop_details(user, shop_id, data, revision):
    # match the owner and version so an old form cannot overwrite newer details
    shop_details = {field: data[field] for field in SHOP_FIELDS}
    # preserves approval; invalidate review forms that showed the earlier details.
    owned_shop = Shop.objects.filter(pk=shop_id, owner=user, review_revision=revision)
    updated_count = owned_shop.update(**shop_details, review_revision=F("review_revision") + 1)
    if updated_count != 1:
        raise ValidationError("Your shop changed. Reload before saving again.")
