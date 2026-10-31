# check account roles and share the right navigation links with each page
from django.core.exceptions import PermissionDenied

from inventory.models import Shop


PARTNER_APPLICANTS = "Partner applicants"
PLATFORM_EMPLOYEES = "Platform employees"


# find this active accounts roles and owned shop from the database
def account_access(user):
    # use the saved groups and shop owner, not a role sent by the browser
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
    # a signed-in account still needs the employee group to use these pages
    if not account_access(user)["employee"]:
        raise PermissionDenied("Platform employee access is required.")


# give templates the account permissions used to show navigation links
def navigation(request):
    # the header uses the same role checks as the protected pages
    return {"account_access": account_access(request.user)}
