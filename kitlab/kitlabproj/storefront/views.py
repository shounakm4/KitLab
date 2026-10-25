# decimal keeps prices exact to the cent, the team agreed all money uses it
from decimal import Decimal
# date makes a proper date object, which we can do maths with
from datetime import date

# http404 lets us show django's "not found" page when a kit does not exist
from django.http import Http404
# render fills in a template with our data and sends back the html page
from django.shortcuts import render

# get_quote works out the days and the price, see quote.py
from .quote import get_quote

# made up kits so we can design the screens before the database models exist
# each kit is a dictionary, and the keys match what the templates ask for
# this whole list gets replaced by real database data later
SAMPLE_PACKAGES = [
    {
        "id": 1,
        "title": "Movie Night Kit",
        "shop": "Bright Events",
        "address": "18 Commonwealth Avenue, #02-14, Singapore 149734",
        "area": "Queenstown",
        "category": "Movie night",
        "price": Decimal("40.00"),
        "description": "A simple cinema setup for living rooms and function rooms.",
        "items": [
            {"quantity": 1, "name": "Full HD projector", "note": "HDMI cable included"},
            {"quantity": 1, "name": "100-inch projector screen", "note": "Portable floor stand"},
            {"quantity": 1, "name": "Powered speaker", "note": "Compact room coverage"},
            {"quantity": 2, "name": "Extension cables", "note": "10 metres each"},
        ],
        "addons": [
            {"name": "Ambient light set", "note": "2 LED lights", "price": Decimal("10.00")},
            {"name": "Wireless microphone", "note": "", "price": Decimal("8.00")},
        ],
    },
    {
        "id": 2,
        "title": "Birthday Party Kit",
        "shop": "Party Pals",
        "address": "5 Bishan Street 14, #01-02, Singapore 579783",
        "area": "Bishan",
        "category": "Birthday",
        "price": Decimal("85.00"),
        "description": "Sound, lights and tables for a small birthday party.",
        "items": [
            {"quantity": 2, "name": "Party speakers", "note": "Bluetooth"},
            {"quantity": 1, "name": "Disco light set", "note": "Remote control"},
            {"quantity": 3, "name": "Folding tables", "note": "6-foot"},
        ],
        "addons": [
            {"name": "Bubble machine", "note": "", "price": Decimal("12.00")},
        ],
    },
    {
        "id": 3,
        "title": "Karaoke Night Kit",
        "shop": "Bright Events",
        "address": "18 Commonwealth Avenue, #02-14, Singapore 149734",
        "area": "Queenstown",
        "category": "Karaoke",
        "price": Decimal("95.00"),
        "description": "Everything for a karaoke night at home.",
        "items": [
            {"quantity": 2, "name": "Wireless microphones", "note": "Rechargeable"},
            {"quantity": 1, "name": "Karaoke speaker", "note": "Built-in screen"},
        ],
        "addons": [
            {"name": "Disco light set", "note": "", "price": Decimal("10.00")},
        ],
    },
]


def home(request):
    # the browse kits page, it shows every kit as a card
    # context is the data the template is allowed to use
    context = {"packages": SAMPLE_PACKAGES}
    return render(request, "storefront/home.html", context)


def package_detail(request, package_id):
    # package_id comes from the web address, for example /kits/2/
    # we loop through the kits and stop at the one with the matching id
    for package in SAMPLE_PACKAGES:
        if package["id"] == package_id:
            return render(request, "storefront/package_detail.html", {"package": package})
    # no kit had that id, so show the not found page
    raise Http404("Kit not found")


def checkout(request, package_id):
    # find the kit the same way the detail page does
    package = None
    for kit in SAMPLE_PACKAGES:
        if kit["id"] == package_id:
            package = kit
    if package is None:
        raise Http404("Kit not found")

    # made up choices so we can see what the screen looks like
    # later these come from what the customer picked on the detail page
    start_date = date(2026, 11, 5)
    end_date = date(2026, 11, 7)
    addons = [package["addons"][0]]

    # the server works out the price so the customer cannot change it in the browser
    # all the maths lives in get_quote, the view only asks for the answer
    quote = get_quote(package, start_date, end_date, addons)

    context = {
        "package": package,
        "quote": quote,
        "start_date": start_date,
        "end_date": end_date,
    }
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
