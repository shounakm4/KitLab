# show partner applications and let trusted employees review them
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from inventory.forms import ApplicationRevisionForm, ApprovalDecisionForm, PartnerReviewFilterForm, ShopForm
from inventory.models import Shop
from inventory.partner_review import record_decision, require_applicant, submit_application
from .access import require_employee


# show this applicants own shop status and recorded review decisions
@login_required
@require_http_methods(["GET"])
def application_status(request):
    # load the signed-in owner's application, even if another shop id is supplied
    require_applicant(request.user)
    shop = Shop.objects.filter(owner=request.user).first()
    decisions = []
    if shop is not None:
        decisions = shop.approval_decisions.select_related("employee").all()
    context = {"shop": shop, "decisions": decisions}
    return render(request, "accounts/application_status.html", context)


# validate a new or rejected application and reject stale resubmissions
@login_required
@require_http_methods(["GET", "POST"])
def application_edit(request):
    # new applicants can apply, rejected applicants can correct and resubmit
    require_applicant(request.user)
    shop = Shop.objects.filter(owner=request.user).first()
    if shop and shop.approval_status != "Rejected":
        return redirect("accounts:application_status")
    if request.method == "POST":
        submitted_data = request.POST
    else:
        submitted_data = None

    form = ShopForm(submitted_data, instance=shop)
    current_revision = 1
    if shop is not None:
        current_revision = shop.review_revision

    revision_form = ApplicationRevisionForm(submitted_data, initial={"revision": current_revision})

    if request.method == "POST" and form.is_valid():
        # only resubmissions need an existing version. django validates its number.
        if shop is not None and not revision_form.is_valid():
            form.add_error(None, "Invalid application version. Reload before resubmitting.")
        else:
            revision = None
            if shop is not None:
                revision = revision_form.cleaned_data["revision"]
            try:
                submit_application(request.user, form.cleaned_data, revision)
            except ValidationError as error:
                form.add_error(None, error.messages)
            else:
                return redirect("accounts:application_status")
    context = {
        "form": form,
        "shop": shop,
        "revision_field": revision_form["revision"],
    }
    return render(request, "accounts/application_edit.html", context)


# show trusted employees the applications matching valid search filters
@login_required
@require_http_methods(["GET"])
def review_list(request):
    # start with pending applications unless the employee chooses other filters
    require_employee(request.user)
    filter_data = request.GET
    if not filter_data:
        filter_data = {"status": "Pending"}
    form = PartnerReviewFilterForm(filter_data)
    shops = Shop.objects.select_related("owner").order_by("name", "pk")
    if form.is_valid():
        if form.cleaned_data["status"]:
            shops = shops.filter(approval_status=form.cleaned_data["status"])
        if form.cleaned_data["shop"]:
            shops = shops.filter(name__icontains=form.cleaned_data["shop"])
    else:
        shops = shops.none()
    return render(request, "accounts/partner_review_list.html", {"form": form, "shops": shops})


# save a review only if the application version still matches the displayed form
@login_required
@require_http_methods(["GET", "POST"])
def review_detail(request, shop_id):
    # validate the decision form before passing it to the shared review service
    require_employee(request.user)
    shop = get_object_or_404(Shop.objects.select_related("owner"), pk=shop_id)
    initial = {"revision": shop.review_revision}
    if request.method == "POST":
        form = ApprovalDecisionForm(request.POST, initial=initial)
    else:
        form = ApprovalDecisionForm(initial=initial)

    if request.method == "POST" and form.is_valid():
        try:
            record_decision(
                user=request.user,
                shop_id=shop.pk,
                outcome=form.cleaned_data["outcome"],
                reason=form.cleaned_data["reason"],
                revision=form.cleaned_data["revision"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("partner_review_detail", shop_id=shop.pk)
    context = {
        "shop": shop,
        "form": form,
        "is_own_shop": shop.owner_id == request.user.pk,
        "decisions": shop.approval_decisions.select_related("employee").all(),
    }
    return render(request, "accounts/partner_review_detail.html", context)
