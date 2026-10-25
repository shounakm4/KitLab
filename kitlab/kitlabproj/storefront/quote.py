# this file holds the quote, which answers "can i rent this kit on these dates and what does it cost"
# a quote only reads and calculates, it never reserves any equipment
# the availability check comes from check_availability, for now a stand-in from availability.py

# decimal keeps cents exact, normal floats can be off by a tiny amount
from decimal import Decimal

# later this line changes to import the real check_availability from the inventory app
from .availability import check_availability


def count_rental_days(start_date, end_date):
    # the start day and the end day both count, so 5 nov to 7 nov is 3 days
    return (end_date - start_date).days + 1


def get_quote(package, start_date, end_date, addons):
    # package is one kit, start_date and end_date are date objects, addons is a list of add-ons
    # the answer is always a dictionary with the same keys, so the pages can rely on it

    # a quote with an end date before the start date makes no sense
    if end_date < start_date:
        return {
            "available": False,
            "reason": "The end date cannot be before the start date.",
            "shortages": [],
            "rental_days": 0,
            "lines": [],
            "daily_charge": Decimal("0.00"),
            "total": Decimal("0.00"),
        }

    rental_days = count_rental_days(start_date, end_date)

    # ask whether the equipment is free for these dates
    # if it is not, we pass the reason and the shortages on and show no price
    availability = check_availability(package, start_date, end_date, addons)
    if not availability["available"]:
        return {
            "available": False,
            "reason": availability["reason"],
            "shortages": availability["shortages"],
            "rental_days": rental_days,
            "lines": [],
            "daily_charge": Decimal("0.00"),
            "total": Decimal("0.00"),
        }

    # one line per thing the customer pays for, the kit first and then each add-on
    lines = [{"name": package["title"], "daily_price": package["price"]}]
    for addon in addons:
        lines.append({"name": addon["name"], "daily_price": addon["price"]})

    # the price for one day is every line added up, the total is that times the days
    daily_charge = sum(line["daily_price"] for line in lines)
    total = daily_charge * rental_days

    return {
        "available": True,
        "reason": "",
        "shortages": [],
        "rental_days": rental_days,
        "lines": lines,
        "daily_charge": daily_charge,
        "total": total,
    }
