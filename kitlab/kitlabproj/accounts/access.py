from django.core.exceptions import PermissionDenied

from inventory.models import Shop


PARTNER_APPLICANTS = "Partner applicants"
PLATFORM_EMPLOYEES = "Platform employees"


def account_access(user):
    if not user.is_authenticated or not user.is_active:
        return {"employee": False, "partner_applicant": False, "shop": None}
    groups = set(user.groups.values_list("name", flat=True))
    return {
        "employee": PLATFORM_EMPLOYEES in groups,
        "partner_applicant": PARTNER_APPLICANTS in groups,
        # Existing ownership remains the authority for inventory access.
        "shop": Shop.objects.filter(owner=user).first(),
    }


def require_employee(user):
    if not account_access(user)["employee"]:
        raise PermissionDenied("Platform employee access is required.")


def navigation(request):
    return {"account_access": account_access(request.user)}
