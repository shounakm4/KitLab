# show only the signed-in customers booking support forms and cases
from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .booking_service import BookingError
from .extension_service import owned_rental
from .forms import SupportForm
from .support_service import open_case


# check the owned purchase, accept a valid issue and list its existing support cases
@login_required
@require_http_methods(["GET", "POST"])
def booking_support(request, reference):
    booking = owned_rental(request.user, reference)
    form = SupportForm(request.POST if request.method == "POST" else None,
        initial={"request_key": uuid4()})
    if request.method == "POST" and form.is_valid():
        try:
            case = open_case(request.user, reference, form.cleaned_data)
            return redirect("support_detail", reference=reference, case_id=case.pk)
        except BookingError as error:
            form.add_error(None, str(error))
    page = Paginator(booking.support_cases.all(), 10).get_page(request.GET.get("page"))
    return render(request, "storefront/booking_support.html", {"booking": booking, "form": form, "page": page})


# show one support case only when it belongs to this customers owned booking
@login_required
@require_GET
def support_detail(request, reference, case_id):
    booking = owned_rental(request.user, reference)
    # scope the case to the owned booking too, not just the guessed case number
    case = get_object_or_404(booking.support_cases.all(), pk=case_id)
    return render(request, "storefront/support_detail.html", {"booking": booking, "case": case})
