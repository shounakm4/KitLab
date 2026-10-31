# handle account registration and send each role to its own workspace
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .access import PARTNER_APPLICANTS, account_access, require_employee
from .forms import RegistrationForm
from inventory.models import Shop


# create an account and any applicant role together, then sign the user in
@require_http_methods(["GET", "POST"])
def register(request):
    # only a valid submitted form can create an account and sign it in
    if request.user.is_authenticated:
        return redirect("accounts:workspace")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
    else:
        form = RegistrationForm()

    if request.method == "POST" and form.is_valid():
        try:
            # saves the account and applicant membership together, or rolls both back
            with transaction.atomic():
                # recheck email while the sqlite write lock keeps competing signups waiting
                if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
                    raise RuntimeError("Registration requires SQLite IMMEDIATE transactions.")
                if form.Meta.model.objects.filter(email__iexact=form.cleaned_data["email"]).exists():
                    raise ValidationError({"email": "An account already uses this email address."})
                user = form.save()
                if form.cleaned_data["account_type"] == "partner":
                    applicant_group, created = Group.objects.get_or_create(
                        name=PARTNER_APPLICANTS,
                    )
                    user.groups.add(applicant_group)
        except ValidationError as error:
            form.add_error(None, error)
        except IntegrityError:
            # another request may have saved this username after form validation.
            username = form.cleaned_data["username"]
            User = form.Meta.model
            username_taken = User.objects.filter(username=username).exists()

            if not username_taken:
                raise

            form.add_error("username", "This username is already taken.")
        else:
            login(request, user)
            return redirect("accounts:workspace")

    context = {"form": form}
    return render(request, "accounts/register.html", context)


# send employees and shop owners to their work area, or show the customer account page
@login_required
@require_http_methods(["GET"])
def workspace(request):
    # send employees and shop owners to their own workspace after signing in
    access = account_access(request.user)
    if access["employee"]:
        return redirect("employee_workspace")
    if access["shop"] is not None:
        return redirect("inventory:dashboard")
    return render(request, "accounts/workspace.html", {"access": access})


# check employee permission before showing the platform workspace
@login_required
@require_http_methods(["GET"])
def employee(request):
    # check the employee role before showing applications waiting for review
    require_employee(request.user)  # enforce permission even when a url is entered directly.
    return render(request, "accounts/employee.html", {
        "pending_applications": Shop.objects.filter(approval_status="Pending").count(),
    })
