from urllib.parse import urlencode

from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods, require_GET

from inventory.models import Package
from inventory.services import check_availability
from .calendar import rental_calendar
from .forms import CatalogueFilterForm, ConfirmationForm, QuoteForm, CancellationForm, ExtensionForm, ExtensionConfirmationForm
from .models import Booking
from .booking_service import BookingError, confirm_booking, prepare_review, read_review, require_customer
from .cancellation_service import cancel_booking, cancellation_options
from .extension_service import owned_rental, extension_options, prepare_extension_review, read_extension_review, confirm_extension
from .quote import count_rental_days, get_quote
from .recommendations import recommend_addons


def published_packages():
    # approval, publication and contents must all pass before a kit can be browsed
    # a published kit must also pass platform visibility before customers can browse it
    return Package.objects.filter(
        is_published=True, is_hidden=False, shop__approval_status="Approved", price__gt=0,
        components__isnull=False,
    ).select_related("shop").prefetch_related("components__equipment_type").distinct()


def find_package(package_id):
    # use the same public catalogue rules for guessed urls and checkout urls
    return get_object_or_404(published_packages(), pk=package_id)


def home(request):
    form = CatalogueFilterForm(request.GET if request.GET else None)
    catalogue = published_packages()
    categories = list(catalogue.order_by("category").values_list("category", flat=True).distinct())
    shops = list(catalogue.order_by("shop__name").values_list("shop__name", flat=True).distinct())
    packages = []
    rental_days = None
    date_query = ""
    errors = form.is_bound and not form.is_valid()
    if not errors:
        filters = form.cleaned_data if form.is_bound else {}
        if filters.get("category"):
            catalogue = catalogue.filter(category=filters["category"])
        if filters.get("shop"):
            catalogue = catalogue.filter(shop__name=filters["shop"])
        start, end = filters.get("start"), filters.get("end")
        if start and end:
            rental_days = count_rental_days(start, end)
            date_query = urlencode({"start": start.isoformat(), "end": end.isoformat()})
        for package in catalogue:
            # date searches must leave enough real units free for the entire rental
            if rental_days and not check_availability(package, start, end)["available"]:
                continue
            displayed_price = package.price * (rental_days or 1)
            if filters.get("max_price") is not None and displayed_price > filters["max_price"]:
                continue
            package.rental_total = displayed_price if rental_days else None
            packages.append(package)
    return render(request, "storefront/home.html", {
        "packages": packages, "categories": categories, "shops": shops,
        "selected_category": request.GET.get("category", ""),
        "selected_shop": request.GET.get("shop", ""),
        "filter_form": form, "filter_errors": errors,
        "rental_days": rental_days, "date_query": date_query,
    })


def package_detail(request, package_id):
    package = find_package(package_id)
    return render(request, "storefront/package_detail.html", quote_context(request, package))


def quote_context(request, package):
    # the suggestion button submits the same form, then adds just one validated extra
    choices_data = request.GET.copy()
    suggested = choices_data.get("suggested_addon")
    if suggested and suggested not in choices_data.getlist("addon"):
        choices_data.appendlist("addon", suggested)
    # month navigation keeps unfinished choices without submitting a quote
    browsing = request.GET.get("browse_calendar") == "1"
    initial = {
        "start": request.GET.get("start", ""), "end": request.GET.get("end", ""),
        "addon": choices_data.getlist("addon"),
    }
    data = choices_data if request.GET and not browsing else None
    form = QuoteForm(data, initial=initial, package=package)
    context = {
        "package": package, "form": form, "quote": None,
        "recommendations": None,
        "calendar": rental_calendar(package, form.earliest_start,
            request.GET.get("calendar_month", ""), request.GET.get("start", "")),
    }
    if form.is_bound and form.is_valid():
        start, end = form.cleaned_data["start"], form.cleaned_data["end"]
        addons = form.cleaned_data["addon"]
        # only validated choices go into the next link, never a browser-supplied price
        choices = [("start", start.isoformat()), ("end", end.isoformat())]
        choices.extend(("addon", addon.pk) for addon in addons)
        context.update({
            "quote": get_quote(package, start, end, addons),
            "start_date": start, "end_date": end, "quote_query": urlencode(choices),
        })
        if context["quote"]["available"]:
            context["recommendations"] = recommend_addons(package, start, end, addons, request.user)
    return context


def checkout_review(user, package_id, start, end, addon_ids, confirmation_key=None):
    # prepare the signed deal and a back link that keeps the chosen dates and extras
    context = prepare_review(user, package_id, start, end, addon_ids, confirmation_key=confirmation_key)
    choices = [("start", context["start_date"].isoformat()), ("end", context["end_date"].isoformat())]
    choices.extend(("addon", addon_id) for addon_id in addon_ids)
    context["quote_query"] = urlencode(choices)
    context["confirmation_form"] = ConfirmationForm(initial={"review_token": context["review_token"]})
    return context


@login_required
@require_http_methods(["GET", "POST"])
def checkout(request, package_id):
    require_customer(request.user)
    if request.method == "POST":
        # only a submitted confirmation can save a booking, opening checkout cannot
        form = ConfirmationForm(request.POST)
        valid = form.is_valid()
        token = form.cleaned_data.get("review_token", "")
        error = " ".join(message for errors in form.errors.values() for message in errors)
        if valid:
            try:
                booking = confirm_booking(request.user, package_id, token, accept_terms=form.cleaned_data["accept_terms"])
                # redirect to a read-only page so refreshing does not submit the form again
                return redirect("booking_detail", reference=booking.reference)
            except BookingError as problem:
                error = str(problem)
        try:
            # a failed attempt needs a fresh review, with no accepted terms preselected
            payload = read_review(token, request.user, package_id)
            terms = payload["terms"]
            context = checkout_review(request.user, package_id, terms["start"], terms["end"], terms["addon_ids"],
                confirmation_key=payload["key"])
        except BookingError as problem:
            return render(request, "storefront/checkout_problem.html", {"confirmation_error": str(problem)}, status=409)
        context["confirmation_error"] = error
        return render(request, "storefront/checkout.html", context)

    # a normal page visit shows a fresh review without saving a purchase
    package = find_package(package_id)
    context = quote_context(request, package)
    if context["quote"] is None or not context["quote"]["available"]:
        return render(request, "storefront/package_detail.html", context)
    choices = context["form"].cleaned_data
    try:
        context = checkout_review(request.user, package_id, choices["start"], choices["end"],
            [addon.pk for addon in choices["addon"]])
    except BookingError as problem:
        return render(request, "storefront/checkout_problem.html", {"confirmation_error": str(problem)}, status=409)
    return render(request, "storefront/checkout.html", context)


@login_required
@require_GET
def booking_list(request):
    require_customer(request.user)
    # stock-only seed reservations have no purchase key, so they are not customer orders
    bookings = Booking.objects.filter(customer=request.user, confirmation_key__isnull=False).order_by("-created_at", "-pk")
    return render(request, "storefront/booking_list.html", {"bookings": bookings})


@login_required
@require_GET
def booking_detail(request, reference):
    require_customer(request.user)
    # ownership is in the database lookup, a guessed reference cannot bypass it
    booking = get_object_or_404(Booking.objects.filter(customer=request.user, confirmation_key__isnull=False)
        .prefetch_related("lines__requirements", "events__performed_by", "payments__refund", "allocations__unit", "extensions"), reference=reference)
    return render(request, "storefront/booking_detail.html", {
        "booking": booking, "cancellation": cancellation_options(booking), "extension": extension_options(booking),
    })


@login_required
@require_http_methods(["GET", "POST"])
def booking_cancel(request, reference):
    require_customer(request.user)
    # ownership is checked for the review page and again inside the write transaction
    booking = get_object_or_404(Booking, reference=reference, customer=request.user, confirmation_key__isnull=False)
    form = CancellationForm(request.POST if request.method == "POST" else None)
    error = ""
    if request.method == "POST" and form.is_valid():
        try:
            cancelled = cancel_booking(request.user, reference, confirm_cancellation=form.cleaned_data["confirm_cancellation"])
            return redirect("booking_detail", reference=cancelled.reference)
        except BookingError as problem:
            error = str(problem)
            # status may have changed while the customer was reading the review page
            booking.refresh_from_db()
    return render(request, "storefront/booking_cancel.html", {
        "booking": booking, "form": form, "cancellation": cancellation_options(booking), "cancellation_error": error,
    })


@login_required
@require_http_methods(["GET", "POST"])
def booking_extend(request, reference):
    booking = owned_rental(request.user, reference)
    error = ""
    review = {}
    request_key = None
    data = request.GET if request.GET else None
    if request.method == "POST":
        confirmation = ExtensionConfirmationForm(request.POST)
        if confirmation.is_valid():
            try:
                extension = confirm_extension(request.user, reference, confirmation.cleaned_data["review_token"],
                    accept_charge=confirmation.cleaned_data["accept_charge"])
                return redirect("booking_detail", reference=extension.booking.reference)
            except BookingError as problem:
                error = str(problem)
        else:
            error = " ".join(message for errors in confirmation.errors.values() for message in errors)
        try:
            # preserve the same request key when showing an updated failed review
            payload = read_extension_review(confirmation.cleaned_data.get("review_token", ""), request.user, reference)
            data = {"new_end": payload["terms"]["new_end"]}
            request_key = payload["key"]
        except BookingError as problem:
            data = None
            error = str(problem)
        booking.refresh_from_db()

    form = ExtensionForm(data, booking=booking)
    if form.is_bound and form.is_valid():
        try:
            review = prepare_extension_review(request.user, reference, form.cleaned_data["new_end"], request_key=request_key)
        except BookingError as problem:
            error = str(problem)
    context = {"booking": booking, "form": form, "extension": extension_options(booking), "extension_error": error}
    context.update(review)
    if review:
        # the customer must accept the displayed extra charge, never carry the checkbox forward
        context["confirmation_form"] = ExtensionConfirmationForm(initial={"review_token": review["review_token"]})
    return render(request, "storefront/booking_extend.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def booking_support(request, reference):
    # show only this customer's cases and create no financial adjustment
    from uuid import uuid4
    from .forms import SupportForm
    from .support import owned_support_booking, open_case
    booking = owned_support_booking(request.user, reference)
    form = SupportForm(request.POST if request.method == "POST" else None, initial={"request_key": uuid4()})
    if request.method == "POST" and form.is_valid():
        open_case(request.user, reference, form.cleaned_data["subject"], form.cleaned_data["description"], form.cleaned_data["request_key"])
        return redirect("booking_support", reference=reference)
    return render(request, "storefront/booking_support.html", {"booking": booking, "form": form,
                   "cases": booking.support_cases.filter(customer=request.user)})
