from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .access import PARTNER_APPLICANTS, account_access, require_employee
from .forms import RegistrationForm
from inventory.models import Shop


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:workspace")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            # Account and applicant membership must succeed together.
            with transaction.atomic():
                user = form.save()
                if form.cleaned_data["account_type"] == "partner":
                    group, _ = Group.objects.get_or_create(name=PARTNER_APPLICANTS)
                    user.groups.add(group)
        except IntegrityError:
            # The database also protects usernames against competing submissions.
            if not form.Meta.model.objects.filter(username=form.cleaned_data["username"]).exists():
                raise
            form.add_error("username", "This username is already taken.")
        else:
            login(request, user)
            return redirect("accounts:workspace")
    return render(request, "accounts/register.html", {"form": form})


@login_required
@require_http_methods(["GET"])
def workspace(request):
    access = account_access(request.user)
    if access["employee"]:
        return redirect("employee_workspace")
    if access["shop"] is not None:
        return redirect("inventory:dashboard")
    return render(request, "accounts/workspace.html", {"access": access})


@login_required
@require_http_methods(["GET"])
def employee(request):
    require_employee(request.user)  # Enforce permission even when a URL is entered directly.
    return render(request, "accounts/employee.html", {
        "pending_applications": Shop.objects.filter(approval_status="Pending").count(),
    })
