# http404 lets us show django's "not found" page when a kit does not exist
from django.http import Http404
# render fills in a template with our data and sends back the html page
from django.shortcuts import render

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
        "price": 40,
        "description": "A simple cinema setup for living rooms and function rooms.",
        "items": [
            {"quantity": 1, "name": "Full HD projector", "note": "HDMI cable included"},
            {"quantity": 1, "name": "100-inch projector screen", "note": "Portable floor stand"},
            {"quantity": 1, "name": "Powered speaker", "note": "Compact room coverage"},
            {"quantity": 2, "name": "Extension cables", "note": "10 metres each"},
        ],
        "addons": [
            {"name": "Ambient light set", "note": "2 LED lights", "price": 10},
            {"name": "Wireless microphone", "note": "", "price": 8},
        ],
    },
    {
        "id": 2,
        "title": "Birthday Party Kit",
        "shop": "Party Pals",
        "address": "5 Bishan Street 14, #01-02, Singapore 579783",
        "area": "Bishan",
        "category": "Birthday",
        "price": 85,
        "description": "Sound, lights and tables for a small birthday party.",
        "items": [
            {"quantity": 2, "name": "Party speakers", "note": "Bluetooth"},
            {"quantity": 1, "name": "Disco light set", "note": "Remote control"},
            {"quantity": 3, "name": "Folding tables", "note": "6-foot"},
        ],
        "addons": [
            {"name": "Bubble machine", "note": "", "price": 12},
        ],
    },
    {
        "id": 3,
        "title": "Karaoke Night Kit",
        "shop": "Bright Events",
        "address": "18 Commonwealth Avenue, #02-14, Singapore 149734",
        "area": "Queenstown",
        "category": "Karaoke",
        "price": 95,
        "description": "Everything for a karaoke night at home.",
        "items": [
            {"quantity": 2, "name": "Wireless microphones", "note": "Rechargeable"},
            {"quantity": 1, "name": "Karaoke speaker", "note": "Built-in screen"},
        ],
        "addons": [
            {"name": "Disco light set", "note": "", "price": 10},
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
