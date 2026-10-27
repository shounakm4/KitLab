from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from inventory.forms import ApplicationRevisionForm, ApprovalDecisionForm, PartnerReviewFilterForm, ShopForm
from inventory.models import Shop
from inventory.partner_review import record_decision, require_applicant, submit_application
from .access import require_employee


@login_required
@require_http_methods(["GET"])
def application_status(request):
    require_applicant(request.user)
    shop = Shop.objects.filter(owner=request.user).first()
    decisions = []
    if shop is not None:
        decisions = shop.approval_decisions.select_related("employee").all()
    return render(request, "accounts/application_status.html", {
        "shop": shop, "decisions": decisions,
    })


@login_required
@require_http_methods(["GET", "POST"])
def application_edit(request):
    require_applicant(request.user)
    shop = Shop.objects.filter(owner=request.user).first()
    if shop and shop.approval_status != "Rejected":
        return redirect("accounts:application_status")
    submitted_data = request.POST if request.method == "POST" else None
    form = ShopForm(submitted_data, instance=shop)
    current_revision = shop.review_revision if shop is not None else 1
    revision_form = ApplicationRevisionForm(submitted_data, initial={"revision": current_revision})

    if request.method == "POST" and form.is_valid():
        # Only resubmissions need an existing version. Django validates its number.
        if shop is not None and not revision_form.is_valid():
            form.add_error(None, "Invalid application version. Reload before resubmitting.")
        else:
            revision = revision_form.cleaned_data["revision"] if shop is not None else None
            try:
                submit_application(request.user, form.cleaned_data, revision)
            except ValidationError as error:
                form.add_error(None, error.messages)
            else:
                return redirect("accounts:application_status")
    return render(request, "accounts/application_edit.html", {
        "form": form, "shop": shop, "revision_field": revision_form["revision"],
    })


@login_required
@require_http_methods(["GET"])
def review_list(request):
    require_employee(request.user)
    form = PartnerReviewFilterForm(request.GET if request.GET else {"status": "Pending"})
    shops = Shop.objects.select_related("owner").order_by("name", "pk")
    if form.is_valid():
        if form.cleaned_data["status"]:
            shops = shops.filter(approval_status=form.cleaned_data["status"])
        if form.cleaned_data["shop"]:
            shops = shops.filter(name__icontains=form.cleaned_data["shop"])
    else:
        shops = shops.none()
    return render(request, "accounts/partner_review_list.html", {"form": form, "shops": shops})


@login_required
@require_http_methods(["GET", "POST"])
def review_detail(request, shop_id):
    require_employee(request.user)
    shop = get_object_or_404(Shop.objects.select_related("owner"), pk=shop_id)
    form = ApprovalDecisionForm(request.POST if request.method == "POST" else None,
                                initial={"revision": shop.review_revision})
    if request.method == "POST" and form.is_valid():
        try:
            record_decision(request.user, shop.pk, form.cleaned_data["outcome"],
                            form.cleaned_data["reason"], form.cleaned_data["revision"])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("partner_review_detail", shop_id=shop.pk)
    return render(request, "accounts/partner_review_detail.html", {
        "shop": shop, "form": form, "is_own_shop": shop.owner_id == request.user.pk,
        "decisions": shop.approval_decisions.select_related("employee").all(),
    })
