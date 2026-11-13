# Retired employee support URLs deny access; cases belong to shop partners.
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.views.decorators.http import require_GET, require_http_methods


@login_required
@require_GET
def support_list(request):
    raise PermissionDenied("Booking support is handled by the booking shop partner.")


@login_required
@require_http_methods(["GET", "POST"])
def support_detail(request, case_id):
    raise PermissionDenied("Booking support is handled by the booking shop partner.")
