# build each calendar month from the same stock rules used by rental quotes
import calendar
from datetime import date, timedelta

from inventory.services import AvailabilityChecker


def rental_calendar(package, earliest_start, month_text="", selected_start=""):
    # open the chosen month, or the rental start month if one has already been picked
    month = earliest_start.replace(day=1)
    try:
        chosen = date.fromisoformat(month_text + "-01" if month_text else selected_start)
        if 1900 <= chosen.year <= 9998:
            month = chosen.replace(day=1)
    except ValueError:
        pass

    try:
        range_start = date.fromisoformat(selected_start)
    except ValueError:
        range_start = None

    weeks = []
    checker = AvailabilityChecker(package)
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month):
        days = []
        for day in week:
            # only colour this month's future days, using the same checker as the quote
            available = False
            reason = "Past date"
            range_reason = ""
            if day >= earliest_start and day.month == month.month:
                result = checker.check(day, day)
                available = result["available"]
                reason = "Available" if available else result["reason"]
                # a free end day can still have a blocked day between it and the start
                if available and range_start and earliest_start <= range_start <= day:
                    range_result = checker.check(range_start, day)
                    range_reason = range_result["reason"] if not range_result["available"] else ""
            days.append({
                "date": day.isoformat(),
                "number": day.day,
                "in_month": day.month == month.month,
                "past": day < earliest_start,
                "available": available,
                "label": day.strftime("%d %b %Y") + ": " + reason,
                "range_reason": range_reason,
            })
        weeks.append(days)

    previous = (month - timedelta(days=1)).replace(day=1)
    following = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    return {
        "month": month.strftime("%Y-%m"),
        "title": month.strftime("%B %Y"),
        "previous": previous.strftime("%Y-%m") if month > earliest_start.replace(day=1) else "",
        "next": following.strftime("%Y-%m"),
        "weeks": weeks,
        "range_start": selected_start,
    }
