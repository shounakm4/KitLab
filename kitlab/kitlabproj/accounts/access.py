# check account roles and share the right navigation links with each page
from django.core.exceptions import PermissionDenied

from inventory.models import Shop


PARTNER_APPLICANTS = "Partner applicants"
PLATFORM_EMPLOYEES = "Platform employees"


# read the active users saved roles and owned shop
def account_access(user):
    if not user.is_authenticated or not user.is_active:
        return {"employee": False, "partner_applicant": False, "shop": None}
    groups = set(user.groups.values_list("name", flat=True))
    return {
        "employee": PLATFORM_EMPLOYEES in groups,
        "partner_applicant": PARTNER_APPLICANTS in groups,
        # existing ownership remains the authority for inventory access.
        "shop": Shop.objects.filter(owner=user).first(),
    }


# block access unless this account is a trusted platform employee
def require_employee(user):
    # employee access needs an active login and the saved employee group
    if not user.is_authenticated or not user.is_active or not user.groups.filter(name=PLATFORM_EMPLOYEES).exists():
        raise PermissionDenied("Platform employee access is required.")


# give templates the account permissions used to show navigation links
def navigation(request):
    return {"account_access": account_access(request.user)}
