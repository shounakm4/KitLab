from decimal import Decimal
from django.http import Http404

from urllib.parse import urlencode

from django.shortcuts import get_object_or_404, render

from inventory.models import Package
from inventory.services import check_availability
from .calendar import rental_calendar
from .forms import CatalogueFilterForm, QuoteForm
from .quote import count_rental_days, get_quote


def published_packages():
    # approval, publication and contents must all pass before a kit can be browsed
    return Package.objects.filter(
        is_published=True, shop__approval_status="Approved", price__gt=0,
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
    # month navigation keeps unfinished choices without submitting a quote
    browsing = request.GET.get("browse_calendar") == "1"
    initial = {
        "start": request.GET.get("start", ""), "end": request.GET.get("end", ""),
        "addon": request.GET.getlist("addon"),
    }
    data = request.GET if request.GET and not browsing else None
    form = QuoteForm(data, initial=initial, package=package)
    context = {
        "package": package, "form": form, "quote": None,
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
    return context


def checkout(request, package_id):
    package = find_package(package_id)
    # a direct checkout url must pass the same date, permission and stock checks
    context = quote_context(request, package)
    template = "storefront/checkout.html"
    if context["quote"] is None or not context["quote"]["available"]:
        template = "storefront/package_detail.html"
    return render(request, template, context)


# one made up booking so we can design the booking detail screen
# later this comes from the database and belongs to the logged in customer
SAMPLE_BOOKING = {
    "reference": "KL-240118",
    "status": "Confirmed",
    "kit": "Movie Night Kit",
    "shop": "Bright Events",
    "address": "18 Commonwealth Avenue, #02-14, Singapore 149734",
    "area": "Queenstown",
    "booked_on": "18 Oct 2026",
    "start_date": "5 Nov 2026",
    "end_date": "7 Nov 2026",
    "rental_days": 3,
    "daily_charge": Decimal("50.00"),
    "total": Decimal("150.00"),
    "contents": "Projector, screen, speaker, 2 extension cables",
    "addon": "1 x Ambient light set",
    # newest event first, each one is shown as a step in the history
    "history": [
        {"title": "Booking confirmed", "note": "Simulated payment PAY-8831 recorded.", "when": "18 Oct 2026, 14:32"},
        {"title": "Quote reviewed", "note": "$50 daily charge accepted for 3 days.", "when": "18 Oct 2026, 14:30"},
    ],
}


def booking_detail(request, reference):
    # the reference comes from the web address, which is the booking reference after /bookings/
    # for now only the sample booking exists, anything else shows not found
    if reference != SAMPLE_BOOKING["reference"]:
        raise Http404("Booking not found")
    return render(request, "storefront/booking_detail.html", {"booking": SAMPLE_BOOKING})
