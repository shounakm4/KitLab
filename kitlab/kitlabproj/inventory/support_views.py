# let shop owners find and resolve only their own booking support cases
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from storefront.booking_service import BookingError
from storefront.models import Booking, SupportCase
from storefront.cancellation_service import cancellation_options, cancel_booking
from .forms import PartnerCancellationForm
from storefront.support_service import require_support_partner, resolve_case


# allow only the supported support-case status filters
class SupportFilterForm(forms.Form):
    status = forms.ChoiceField(required=False, choices=[("", "All cases"), ("Open", "Open"), ("Resolved", "Resolved")])


# require a short final response that the customer can read
class SupportResponseForm(forms.Form):
    response = forms.CharField(max_length=4000, widget=forms.Textarea(attrs={"rows": 6}),
        label="Response and resolution", help_text="Explain the outcome. This reply will be visible to the customer.")


# show partners a filtered and paginated support queue
@login_required
@require_GET
def support_list(request):
    require_support_partner(request.user)
    form = SupportFilterForm(request.GET if request.GET else {"status": "Open"})
    cases = SupportCase.objects.filter(booking__shop__owner=request.user).select_related("booking", "booking__customer")
    if not form.is_valid():
        cases = cases.none()
    elif form.cleaned_data["status"]:
        cases = cases.filter(status=form.cleaned_data["status"])
    page = Paginator(cases, 20).get_page(request.GET.get("page"))
    return render(request, "inventory/support_list.html", {"form": form, "page": page})


# show one case and accept a checked final partner reply
@login_required
@require_http_methods(["GET", "POST"])
def support_detail(request, case_id):
    require_support_partner(request.user)
    case = get_object_or_404(SupportCase.objects.filter(booking__shop__owner=request.user).select_related("booking", "booking__customer"), pk=case_id)
    form = SupportResponseForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            resolve_case(request.user, case.pk, form.cleaned_data["response"])
            return redirect("inventory:partner_support_detail", case_id=case.pk)
        except BookingError as error:
            form.add_error(None, str(error))
            case.refresh_from_db()
    return render(request, "inventory/support_detail.html", {"booking": case.booking, "case": case, "form": form})


@login_required
@require_http_methods(["GET", "POST"])
def booking_cancel(request, reference):
    require_support_partner(request.user)
    booking = get_object_or_404(Booking, reference=reference, shop__owner=request.user,
        confirmation_key__isnull=False)
    form = PartnerCancellationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            cancel_booking(request.user, reference,
                confirm_cancellation=form.cleaned_data["confirm_cancellation"],
                partner_reason=form.cleaned_data["reason"])
        except BookingError as error:
            form.add_error(None, str(error))
            booking.refresh_from_db()
        else:
            return redirect("inventory:partner_packing", reference=reference)
    return render(request, "inventory/booking_cancel.html", {"booking": booking, "form": form,
        "cancellation": cancellation_options(booking, partner=True)})
