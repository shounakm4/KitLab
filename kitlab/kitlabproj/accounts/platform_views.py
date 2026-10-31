# show employee listing, booking and simulated money records
from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from inventory.models import Package
from inventory.moderation import moderate_listing
from storefront.models import Booking, Earning
from storefront.booking_service import BookingError
from storefront.cancellation_service import cancellation_options, cancel_booking
from storefront.oversight import booking_attention, booking_money, financial_summary, oversight_rows
from .access import require_employee
from .platform_forms import BookingFilterForm, ListingFilterForm, ModerationForm, EmployeeCancellationForm


def booking_selection(request):
    # empty filters should show all bookings, not an invalid form
    # the booking and finance pages share the same validated filters
    form = BookingFilterForm(request.GET)
    bookings = Booking.objects.select_related("customer", "shop", "package").prefetch_related(
        "payments__refund", "allocations__unit", "lines", "extensions"
    ).order_by("-created_at", "-pk")
    attention = ""
    if not form.is_valid():
        return form, bookings.none(), attention
    filters = form.cleaned_data
    if filters.get("shop"):
        bookings = bookings.filter(shop=filters["shop"])
    if filters.get("status"):
        bookings = bookings.filter(status=filters["status"])
    # return rentals that overlap the selected period, including both end days.
    if filters.get("start"):
        bookings = bookings.filter(end_date__gte=filters["start"])
    if filters.get("end"):
        bookings = bookings.filter(start_date__lte=filters["end"])
    attention = filters.get("attention", "")
    return form, bookings, attention


# show only listings matching the employees validated filters
@login_required
@require_GET
def listing_list(request):
    # apply valid listing filters before splitting the results into pages
    require_employee(request.user)
    form = ListingFilterForm(request.GET)
    packages = Package.objects.select_related("shop").order_by("title", "pk")
    if not form.is_valid():
        packages = packages.none()
    else:
        filters = form.cleaned_data
        if filters.get("shop"):
            packages = packages.filter(shop=filters["shop"])
        if filters.get("search"):
            packages = packages.filter(title__icontains=filters["search"])
        if filters.get("visibility"):
            packages = packages.filter(is_hidden=filters["visibility"] == "hidden")
    paginator = Paginator(packages, 20)
    page = paginator.get_page(request.GET.get("page"))
    context = {"form": form, "page": page}
    return render(request, "accounts/listing_list.html", context)


# validate an employee visibility decision and preserve its reason and request key
@login_required
@require_http_methods(["GET", "POST"])
def listing_detail(request, package_id):
    # the service saves the visibility change and its reason together
    require_employee(request.user)
    package = get_object_or_404(Package.objects.select_related("shop"), pk=package_id)
    action = "Hide"
    if package.is_hidden:
        action = "Restore"
    initial = {"request_key": uuid4(), "action": action}

    if request.method == "POST":
        form = ModerationForm(request.POST, initial=initial)
    else:
        form = ModerationForm(initial=initial)

    if request.method == "POST" and form.is_valid():
        try:
            moderate_listing(
                user=request.user,
                package_id=package.pk,
                action=form.cleaned_data["action"],
                reason=form.cleaned_data["reason"],
                request_key=form.cleaned_data["request_key"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("employee_listing_detail", package_id=package.pk)
    context = {
        "package": package,
        "form": form,
        "history": package.moderation_history.select_related("employee").all(),
    }
    return render(request, "accounts/listing_detail.html", context)


# show filtered bookings with calculated money and attention checks
@login_required
@require_GET
def booking_list(request):
    # add the money checks and attention reasons before paging the bookings
    require_employee(request.user)
    form, bookings, attention = booking_selection(request)
    rows = oversight_rows(bookings, attention)
    paginator = Paginator(rows, 20)
    page = paginator.get_page(request.GET.get("page"))
    context = {"form": form, "page": page}
    return render(request, "accounts/booking_oversight_list.html", context)


# show one purchase with its accepted contents, money and attention reasons
@login_required
@require_GET
def booking_detail(request, reference):
    # show saved booking details and calculated flags without changing its state
    require_employee(request.user)
    bookings = Booking.objects.select_related("customer", "shop", "package").prefetch_related(
        "payments__refund", "lines__requirements", "allocations__unit__equipment_type", "events__performed_by", "extensions"
    )
    booking = get_object_or_404(bookings, reference=reference)
    money = booking_money(booking)
    flags = booking_attention(booking, money)
    context = {"booking": booking, "money": money, "flags": flags,
               "employee_cancellation": cancellation_options(booking, employee=True)}
    return render(request, "accounts/booking_oversight_detail.html", context)


# sum the simulated payments and refunds for the matching customer purchases
@login_required
@require_GET
def finance(request):
    # total the saved payments and refunds, never amounts sent by the browser
    require_employee(request.user)
    form, bookings, attention = booking_selection(request)
    # legacy stock-only reservations are not customer payments or receipts.
    rows = oversight_rows(bookings.filter(confirmation_key__isnull=False), attention)
    payments = []
    refunds = []
    for row in rows:
        payments.extend(row["money"]["payments"])
        refunds.extend(row["money"]["refunds"])
    summary = financial_summary(rows)
    earnings = Earning.objects.filter(booking__in=[row["booking"] for row in rows]).select_related("booking")
    context = {
        "form": form,
        "summary": summary,
        "earnings": earnings,
        "payments": payments,
        "refunds": refunds,
        "rows": rows,
    }
    return render(request, "accounts/finance.html", context)



@login_required
@require_http_methods(["GET", "POST"])
def booking_cancel(request, reference):
    # review the saved full refund and delegate the confirmed write to the shared service
    require_employee(request.user)
    booking = get_object_or_404(Booking, reference=reference, confirmation_key__isnull=False)
    form = EmployeeCancellationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            cancel_booking(request.user, reference,
                confirm_cancellation=form.cleaned_data["confirm_cancellation"], employee_reason=form.cleaned_data["reason"])
        except BookingError as error:
            form.add_error(None, str(error))
            booking.refresh_from_db()
        else:
            return redirect("employee_booking_detail", reference=reference)
    return render(request, "accounts/booking_cancel.html", {"booking": booking, "form": form,
        "cancellation": cancellation_options(booking, employee=True)})
