from django.shortcuts import render

# Sample data for the screen sketch. It is replaced by database models later.
SAMPLE_PACKAGES = [
    {
        "title": "Movie Night Kit",
        "shop": "Bright Events",
        "area": "Tampines",
        "category": "Movie night",
        "price": 120,
    },
    {
        "title": "Birthday Party Kit",
        "shop": "Party Pals",
        "area": "Bishan",
        "category": "Birthday",
        "price": 85,
    },
    {
        "title": "Karaoke Night Kit",
        "shop": "Bright Events",
        "area": "Tampines",
        "category": "Karaoke",
        "price": 95,
    },
]


def home(request):
    context = {"packages": SAMPLE_PACKAGES}
    return render(request, "storefront/home.html", context)
