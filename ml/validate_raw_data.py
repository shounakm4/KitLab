import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from generate_raw_data import FIELDS, WORKSPACE


def check(condition, message):
    # stop at the first broken relationship instead of silently training on bad data
    if not condition:
        raise ValueError(message)


def index_rows(rows, key):
    # a repeated id would make later joins ambiguous
    indexed = {row[key]: row for row in rows}
    check(len(indexed) == len(rows), f"Duplicate {key}")
    return indexed


def read_tables(folder):
    # compare the actual files with the saved schema, row counts and hashes
    manifest = json.loads((folder / "manifest.json").read_text())
    check(manifest["fictional"] is True, "Dataset must be labelled fictional")
    tables = {}
    for name, fields in FIELDS.items():
        path = folder / f"{name}.csv"
        check(hashlib.sha256(path.read_bytes()).hexdigest() == manifest["tables"][name]["sha256"], f"Changed file: {name}")
        with path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            check(reader.fieldnames == fields, f"Unexpected columns: {name}")
            tables[name] = list(reader)
        check(len(tables[name]) == manifest["tables"][name]["rows"], f"Wrong row count: {name}")
    return tables, manifest


def validate(folder):
    # validate the raw relationships before calculating any training features
    tables, manifest = read_tables(folder)
    businesses = index_rows(tables["businesses"], "business_id")
    customers = index_rows(tables["customers"], "customer_id")
    equipment = index_rows(tables["equipment_types"], "equipment_type_id")
    packages = index_rows(tables["packages"], "package_id")
    addons = index_rows(tables["addons"], "addon_id")
    bookings = index_rows(tables["bookings"], "booking_id")
    check(len(businesses) == 30, "Expected 30 fictional businesses")
    components = defaultdict(dict)
    for row in tables["package_components"]:
        package = packages[row["package_id"]]
        item = equipment[row["equipment_type_id"]]
        check(package["business_id"] == item["business_id"], "Cross-shop component")
        check(row["equipment_type_id"] not in components[row["package_id"]], "Duplicate component")
        check(int(row["quantity"]) > 0, "Invalid component quantity")
        components[row["package_id"]][row["equipment_type_id"]] = int(row["quantity"])
    for item in equipment.values():
        check(item["business_id"] in businesses and int(item["stock_quantity"]) > 0, "Invalid stock")
    for addon in addons.values():
        check(addon["business_id"] == equipment[addon["equipment_type_id"]]["business_id"], "Cross-shop add-on")
        check(int(addon["quantity"]) > 0 and Decimal(addon["daily_price"]) > 0, "Invalid add-on amount")
    for package in packages.values():
        check(package["business_id"] in businesses and components[package["package_id"]], "Invalid package")
        check(Decimal(package["daily_price"]) > 0 and package["is_published"] == "1", "Invalid package price/publication")
    allowed = set()
    for row in tables["package_addons"]:
        pair = (row["package_id"], row["addon_id"])
        check(pair not in allowed, "Duplicate package/add-on link")
        check(packages[pair[0]]["business_id"] == addons[pair[1]]["business_id"], "Cross-shop allowed add-on")
        allowed.add(pair)
    offers = defaultdict(dict)
    for row in tables["booking_addon_offers"]:
        booking = bookings[row["booking_id"]]
        addon = addons[row["addon_id"]]
        check((booking["package_id"], row["addon_id"]) in allowed, "Offer not allowed by package")
        check(row["addon_id"] not in offers[row["booking_id"]], "Duplicate offer")
        check(row["offered_at"] == booking["placed_at"], "Offer time differs from decision time")
        check(row["equipment_type_id"] not in components[booking["package_id"]], "Offered equipment already included")
        check(addon["is_active"] == "1", "Inactive add-on offered")
        for field in ["equipment_type_id", "quantity", "daily_price"]:
            check(row[field] == addon[field], f"Offer snapshot mismatch: {field}")
        offers[row["booking_id"]][row["addon_id"]] = row
    choices = defaultdict(dict)
    for row in tables["booking_addon_choices"]:
        offer = offers[row["booking_id"]].get(row["addon_id"])
        check(offer is not None, "Selected add-on was not offered")
        check(row["addon_id"] not in choices[row["booking_id"]], "Duplicate selection")
        check(row["quantity"] == "1" and row["daily_price"] == offer["daily_price"], "Selected price/quantity mismatch")
        choices[row["booking_id"]][row["addon_id"]] = row

    # rebuild aggregate reservations independently from the generator's stock helper
    reservations = defaultdict(list)
    completed_history = defaultdict(list)
    completed = []
    category_labels = defaultdict(Counter)
    history_groups = Counter()
    offered_rows = 0
    positives = 0
    zero_offer_bookings = 0
    as_of = datetime.fromisoformat(manifest["as_of"])
    for booking in sorted(bookings.values(), key=lambda row: (row["placed_at"], row["booking_id"])):
        booking_id = booking["booking_id"]
        package = packages[booking["package_id"]]
        customer_id = booking["customer_id"]
        placed = datetime.fromisoformat(booking["placed_at"])
        start = date.fromisoformat(booking["start_date"])
        end = date.fromisoformat(booking["end_date"])
        check(placed.utcoffset().total_seconds() == 28800, "Expected Singapore timestamps")
        check(datetime.fromisoformat(customers[customer_id]["joined_at"]) <= placed < as_of, "Invalid customer/booking timing")
        check(placed.date() < start <= end, "Invalid inclusive rental dates")
        check(booking["business_id"] == package["business_id"], "Cross-shop booking")
        check(booking["package_daily_price"] == package["daily_price"], "Accepted base price mismatch")
        check(booking["status"] in {"Completed", "Cancelled", "Collected", "Confirmed"}, "Invalid status")
        check(len(choices[booking_id]) <= 3, "Too many fictional selections")
        cancelled = None
        if booking["status"] == "Cancelled":
            cancelled = datetime.fromisoformat(booking["cancelled_at"])
            cutoff = datetime.fromisoformat(booking["start_date"] + "T09:00:00+08:00")
            check(placed < cancelled < cutoff and cancelled <= as_of, "Invalid cancellation timing")
        else:
            check(not booking["cancelled_at"], "Cancellation timestamp on another status")
        if booking["status"] == "Completed":
            completion = datetime.fromisoformat(booking["completed_at"])
            check(completion.date() == end and placed < completion <= as_of, "Invalid completion timing")
            completed.append(booking)
        else:
            check(not booking["completed_at"], "Non-completed rental used as completed history")
            if booking["status"] in {"Confirmed", "Collected"}:
                pickup = datetime.fromisoformat(booking["start_date"] + "T09:00:00+08:00")
                due = datetime.fromisoformat(booking["end_date"] + "T18:00:00+08:00")
                check((as_of < pickup) if booking["status"] == "Confirmed" else (pickup <= as_of <= due), "Status does not match snapshot time")

        requirements = Counter(components[booking["package_id"]])
        extra_charge = Decimal("0")
        for addon_id, choice in choices[booking_id].items():
            offer = offers[booking_id][addon_id]
            requirements[offer["equipment_type_id"]] += int(offer["quantity"])
            extra_charge += Decimal(choice["daily_price"])
        daily = Decimal(booking["package_daily_price"]) + extra_charge
        check(daily == Decimal(booking["daily_charge"]), "Daily charge mismatch")
        check(daily * ((end - start).days + 1) == Decimal(booking["total"]), "Inclusive total mismatch")
        requested = dict(requirements)
        for offer in offers[booking_id].values():
            key = offer["equipment_type_id"]
            requested[key] = max(requested.get(key, 0), int(offer["quantity"]))
        for equipment_id, quantity in requested.items():
            capacity = int(equipment[equipment_id]["stock_quantity"])
            for day_number in range(start.toordinal(), end.toordinal() + 1):
                used = sum(old["quantity"] for old in reservations[equipment_id]
                           if old["start"] <= day_number <= old["end"]
                           and (old["cancelled"] is None or old["cancelled"] > placed))
                check(used + quantity <= capacity, f"Insufficient fictional stock at {booking_id}")
        for equipment_id, quantity in requirements.items():
            reservations[equipment_id].append({"start": start.toordinal(), "end": end.toordinal(), "quantity": quantity, "cancelled": cancelled})

        # these counts are audit diagnostics only; no model input table is produced here
        prior_count = sum(done < placed for done in completed_history[customer_id])
        if booking["status"] == "Completed":
            count = len(offers[booking_id])
            selected_count = len(choices[booking_id])
            group = "cold_start" if prior_count == 0 else "sparse_history" if prior_count <= 2 else "returning"
            history_groups[group] += count
            category_labels[package["category"]]["selected"] += selected_count
            category_labels[package["category"]]["not_selected"] += count - selected_count
            positives += selected_count
            offered_rows += count
            completed_history[customer_id].append(datetime.fromisoformat(booking["completed_at"]))
        zero_offer_bookings += not offers[booking_id]

    check(0 < positives < offered_rows, "Need both selected and not-selected examples")
    for category, counts in category_labels.items():
        check(counts["selected"] > 0 and counts["not_selected"] > 0, f"Missing class in {category}")
    # a later training script must apply one time boundary to all offers of a booking
    boundary = completed[int(len(completed) * 0.8)]["placed_at"]
    train = [row for row in completed if row["placed_at"] < boundary]
    holdout = [row for row in completed if row["placed_at"] >= boundary]
    check(train and holdout and max(row["placed_at"] for row in train) < min(row["placed_at"] for row in holdout), "Chronological boundary failed")
    return {
        "result": "PASS", "dataset_version": manifest["dataset_version"], "seed": manifest["seed"],
        "as_of": manifest["as_of"], "fictional": True, "counts": {name: len(rows) for name, rows in tables.items()},
        "statuses": dict(Counter(row["status"] for row in bookings.values())),
        "kits_per_business": dict(Counter(row["business_id"] for row in packages.values())),
        "addons_per_business": dict(Counter(row["business_id"] for row in addons.values())),
        "completed_candidate_rows": offered_rows, "selected": positives, "not_selected": offered_rows - positives,
        "positive_rate": round(positives / offered_rows, 4), "history_candidate_rows": dict(history_groups),
        "category_labels": dict(category_labels), "zero_offer_bookings": zero_offer_bookings,
        "example_chronological_boundary": boundary, "example_train_bookings": len(train), "example_holdout_bookings": len(holdout),
        "checks": ["file hashes/schema", "unique ids/links", "same-shop ownership", "allowed offers and selections",
                   "included-type exclusion", "aggregate stock at decision time", "accepted SGD amounts", "dated statuses",
                   "prior completed history only", "both classes by category", "booking-grouped chronological boundary"],
        "limitations": ["Fictional choice rules are scenario assumptions, not real preferences.",
                        "Static catalogue and aggregate stock; no exact physical-unit allocation proof.",
                        "No extensions, late returns, catalogue edits or maintenance episodes are simulated.",
                        "No features, trained model, evaluation score or app import is produced."],
    }


def main():
    # save an audit report only when an output path is explicitly supplied
    parser = argparse.ArgumentParser(description="Check the raw ML01 scenario files without changing them.")
    parser.add_argument("folder", nargs="?", type=Path, default=WORKSPACE / "data/raw/ml01-v1")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = validate(args.folder)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
