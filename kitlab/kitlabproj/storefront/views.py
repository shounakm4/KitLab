# decimal keeps prices exact to the cent, the team agreed all money uses it
from decimal import Decimal
# http404 lets us show django's "not found" page when a kit does not exist
from django.http import Http404
# render fills in a template with our data and sends back the html page
from django.shortcuts import render

# get_quote works out the days and the price, see quote.py
from .quote import get_quote
from .forms import QuoteForm
from .calendar import rental_calendar

# made up shops, kits and add-ons so we can design the screens before the database models exist
# the field names match the models the team agreed on, so later we only change where the data comes from
# a kit has a shop, and in the real database that will be a link to the shop record

BRIGHT_EVENTS = {
    "name": "Bright Events",
    "collection_area": "Queenstown",
    "collection_address": "18 Commonwealth Avenue, #02-14, Singapore 149734",
}
PARTY_PALS = {
    "name": "Party Pals",
    "collection_area": "Bishan",
    "collection_address": "5 Bishan Street 14, #01-02, Singapore 579783",
}

SAMPLE_PACKAGES = [
    {
        "id": 1,
        "shop": BRIGHT_EVENTS,
        "title": "Movie Night Kit",
        "category": "Movie night",
        "description": "A simple cinema setup for living rooms and function rooms.",
        "price": Decimal("40.00"),
        "is_published": True,
        # components say which equipment types the kit needs and how many of each
        "components": [
            {"quantity": 1, "equipment_type": {"id": 1, "name": "Full HD projector", "description": "HDMI cable included"}},
            {"quantity": 1, "equipment_type": {"id": 2, "name": "100-inch projector screen", "description": "Portable floor stand"}},
            {"quantity": 1, "equipment_type": {"id": 3, "name": "Powered speaker", "description": "Compact room coverage"}},
            {"quantity": 2, "equipment_type": {"id": 4, "name": "Extension cables", "description": "10 metres each"}},
        ],
        "addons": [
            {"id": 1, "name": "Ambient light set", "description": "2 LED lights", "quantity": 1, "price": Decimal("10.00"), "is_active": True},
            {"id": 2, "name": "Wireless microphone", "description": "", "quantity": 1, "price": Decimal("8.00"), "is_active": True},
        ],
    },
    {
        "id": 2,
        "shop": PARTY_PALS,
        "title": "Birthday Party Kit",
        "category": "Birthday",
        "description": "Sound, lights and tables for a small birthday party.",
        "price": Decimal("85.00"),
        "is_published": True,
        "components": [
            {"quantity": 2, "equipment_type": {"id": 5, "name": "Party speakers", "description": "Bluetooth"}},
            {"quantity": 1, "equipment_type": {"id": 6, "name": "Disco light set", "description": "Remote control"}},
            {"quantity": 3, "equipment_type": {"id": 7, "name": "Folding tables", "description": "6-foot"}},
        ],
        "addons": [
            {"id": 3, "name": "Bubble machine", "description": "", "quantity": 1, "price": Decimal("12.00"), "is_active": True},
        ],
    },
    {
        "id": 3,
        "shop": BRIGHT_EVENTS,
        "title": "Karaoke Night Kit",
        "category": "Karaoke",
        "description": "Everything for a karaoke night at home.",
        "price": Decimal("95.00"),
        "is_published": True,
        "components": [
            {"quantity": 2, "equipment_type": {"id": 8, "name": "Wireless microphones", "description": "Rechargeable"}},
            {"quantity": 1, "equipment_type": {"id": 9, "name": "Karaoke speaker", "description": "Built-in screen"}},
        ],
        "addons": [
            {"id": 4, "name": "Disco light set", "description": "", "quantity": 1, "price": Decimal("10.00"), "is_active": True},
        ],
    },
    {
        # a draft kit, customers must never see it because it is not published
        "id": 4,
        "shop": PARTY_PALS,
        "title": "Draft Garden Kit",
        "category": "Birthday",
        "description": "Still being written by the shop.",
        "price": Decimal("60.00"),
        "is_published": False,
        "components": [],
        "addons": [],
    },
]


def find_package(package_id):
    # gives back the published kit with this id, or none if there is no such kit
    # draft kits count as missing, so customers cannot open them by typing the address
    for package in SAMPLE_PACKAGES:
        if package["id"] == package_id and package["is_published"]:
            return package
    return None


def published_packages():
    # every kit a customer is allowed to see
    return [package for package in SAMPLE_PACKAGES if package["is_published"]]


def read_max_price(text):
    # turns the max price typed in the box into a decimal, or gives back none if it is not usable
    # isascii and isdigit stop odd characters like a superscript 2, which int cannot read
    # the length limit stops someone pasting thousands of digits
    text = text.strip()
    if text.isascii() and text.isdigit() and len(text) <= 6:
        return Decimal(text)
    return None


def home(request):
    # the browse kits page, it shows the kits that match the filters
    # the web address holds what the customer chose, for example ?category=karaoke
    category = request.GET.get("category", "")
    shop = request.GET.get("shop", "")
    max_price = read_max_price(request.GET.get("max_price", ""))

    # start with every published kit, then drop the ones that do not match each filter that was used
    packages = published_packages()
    if category:
        packages = [kit for kit in packages if kit["category"] == category]
    if shop:
        packages = [kit for kit in packages if kit["shop"]["name"] == shop]
    if max_price is not None:
        packages = [kit for kit in packages if kit["price"] <= max_price]

    # the dropdowns list every category and shop, taken from all the kits and not just the filtered ones
    # set removes repeats and sorted puts them in alphabetical order
    categories = sorted({kit["category"] for kit in published_packages()})
    shops = sorted({kit["shop"]["name"] for kit in published_packages()})

    # the start and end dates do not filter yet because checking availability needs the inventory
    # we still send them back so the boxes keep what the customer typed
    context = {
        "packages": packages,
        "categories": categories,
        "shops": shops,
        "selected_category": category,
        "selected_shop": shop,
        "max_price": request.GET.get("max_price", "") if max_price is not None else "",
        "start": request.GET.get("start", ""),
        "end": request.GET.get("end", ""),
    }
    return render(request, "storefront/home.html", context)


def package_detail(request, package_id):
    # package_id comes from the web address, for example /kits/2/
    package = find_package(package_id)
    # no published kit had that id, so show the not found page
    if package is None:
        raise Http404("Kit not found")
    context = quote_context(request, package)
    return render(request, "storefront/package_detail.html", context)


def quote_context(request, package):
    # an empty form should not show errors before the customer has tried it
    # moving between months keeps the choices without asking for a quote yet
    browsing_calendar = request.GET.get("browse_calendar") == "1"
    initial = {
        "start": request.GET.get("start", ""),
        "end": request.GET.get("end", ""),
        "addon": request.GET.getlist("addon"),
    }
    data = request.GET if request.GET and not browsing_calendar else None
    form = QuoteForm(data, initial=initial, package=package)
    context = {
        "package": package,
        "form": form,
        "quote": None,
        "calendar": rental_calendar(
            package, form.earliest_start,
            request.GET.get("calendar_month", ""), request.GET.get("start", ""),
        ),
    }
    if form.is_bound and form.is_valid():
        # take prices from our kit data, never from numbers sent by the browser
        addons = [
            addon for addon in package["addons"]
            if str(addon["id"]) in form.cleaned_data["addon"]
        ]
        start_date = form.cleaned_data["start"]
        end_date = form.cleaned_data["end"]
        context.update({
            "quote": get_quote(package, start_date, end_date, addons),
            "start_date": start_date,
            "end_date": end_date,
            # keep both dates and every selected checkbox in the next page's link
            "quote_query": request.GET.urlencode(),
        })
    return context


def checkout(request, package_id):
    # find the kit the same way the detail page does
    package = find_package(package_id)
    if package is None:
        raise Http404("Kit not found")

    # check everything again because the customer can edit the checkout url too
    context = quote_context(request, package)
    if context["quote"] is None or not context["quote"]["available"]:
        return render(request, "storefront/package_detail.html", context)
    return render(request, "storefront/checkout.html", context)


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
