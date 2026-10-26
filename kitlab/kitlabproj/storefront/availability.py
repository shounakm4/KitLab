# this file stands in for the real check_availability that the inventory app will provide
# it has the same name, inputs and outputs, so later only the import line in quote.py changes
# it uses made up bookings so we can see what a "not available" answer looks like

from datetime import date

# made up bookings that block a kit
# each one says which kit, which days, and which equipment type has run out
SAMPLE_BLOCKS = [
    {
        "package_id": 1,
        "start": date(2026, 11, 8),
        "end": date(2026, 11, 9),
        "type_id": 1,
        "type_name": "Full HD projector",
    },
]


def check_availability(package, start_date, end_date, addons=None):
    # gives back a dictionary with available, reason, unit_ids_by_type and shortages
    for block in SAMPLE_BLOCKS:
        if block["package_id"] != package.get("id"):
            continue
        # two date ranges overlap when each one starts before the other one ends
        # both end days count, so a booking ending on the 8th clashes with one starting on the 8th
        if start_date <= block["end"] and end_date >= block["start"]:
            reason = "All " + block["type_name"] + " units are booked for these dates."
            # name the known blocked dates so the customer can choose a different period
            reason += " Booked dates: " + block["start"].strftime("%d %b %Y")
            reason += " to " + block["end"].strftime("%d %b %Y") + "."
            return {
                "available": False,
                "reason": reason,
                "unit_ids_by_type": {},
                "shortages": [
                    {"type_id": block["type_id"], "required": 1, "available": 0, "reason": reason}
                ],
            }

    # nothing blocks the kit, so it is free
    return {"available": True, "reason": "", "unit_ids_by_type": {}, "shortages": []}
