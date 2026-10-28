import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import random

from catalogue_definitions import AFFINITIES, EQUIPMENT, KITS, money


WORKSPACE = Path(__file__).resolve().parents[1]
SGT = timezone(timedelta(hours=8))
AS_OF = datetime(2026, 10, 28, tzinfo=SGT)
FIRST_DAY = date(2026, 1, 1)
FIELDS = {
    "businesses": ["business_id", "name", "collection_area", "approval_status"],
    "customers": ["customer_id", "joined_at"],
    "equipment_types": ["equipment_type_id", "business_id", "equipment_code", "name", "stock_quantity"],
    "packages": ["package_id", "business_id", "title", "category", "daily_price", "is_published"],
    "package_components": ["package_id", "equipment_type_id", "quantity"],
    "addons": ["addon_id", "business_id", "equipment_type_id", "name", "quantity", "daily_price", "is_active"],
    "package_addons": ["package_id", "addon_id"],
    "bookings": ["booking_id", "customer_id", "business_id", "package_id", "placed_at", "start_date", "end_date",
                 "status", "completed_at", "cancelled_at", "package_daily_price", "daily_charge", "total"],
    "booking_addon_offers": ["booking_id", "addon_id", "offered_at", "equipment_type_id", "quantity", "daily_price"],
    "booking_addon_choices": ["booking_id", "addon_id", "quantity", "daily_price"],
}


def make_catalogue(rng, tables):
    # give each fictional shop four kit categories and ten optional extras
    areas = ["Queenstown", "Bishan", "Tampines", "Jurong East", "Woodlands", "Bedok"]
    categories = list(KITS)
    for index in range(30):
        business_id = f"B{index + 1:03d}"
        tables["businesses"].append({
            "business_id": business_id, "name": f"Fictional Kit Rental {index + 1:02d}",
            "collection_area": areas[index % len(areas)], "approval_status": "Approved",
        })
        equipment_ids = {}
        for code, (name, price) in EQUIPMENT.items():
            equipment_id = f"{business_id}-{code}"
            equipment_ids[code] = equipment_id
            tables["equipment_types"].append({
                "equipment_type_id": equipment_id, "business_id": business_id,
                "equipment_code": code, "name": name,
                "stock_quantity": rng.randint(24, 42) if code == "chair" else rng.randint(6, 16),
            })
        shop_addons = []
        for number, code in enumerate(rng.sample(list(EQUIPMENT), 10), start=1):
            name, price = EQUIPMENT[code]
            quantity = 2 if code in {"light", "chair"} else 1
            addon = {
                "addon_id": f"{business_id}-A{number:02d}", "business_id": business_id,
                "equipment_type_id": equipment_ids[code], "name": f"{name} extra",
                "quantity": quantity, "daily_price": money(Decimal(price) * quantity * Decimal(rng.choice(["0.9", "1", "1.1"]))),
                "is_active": 1,
            }
            tables["addons"].append(addon)
            shop_addons.append(addon)
        for number, category in enumerate(rng.sample(categories, 4), start=1):
            package_id = f"{business_id}-P{number:02d}"
            components = KITS[category]
            price = sum(Decimal(EQUIPMENT[code][1]) * count for code, count in components.items())
            tables["packages"].append({
                "package_id": package_id, "business_id": business_id,
                "title": f"{category} Kit {index + 1:02d}", "category": category,
                "daily_price": money(price * Decimal(rng.choice(["0.85", "0.95", "1.05"]))), "is_published": 1,
            })
            for code, quantity in components.items():
                tables["package_components"].append({
                    "package_id": package_id, "equipment_type_id": equipment_ids[code], "quantity": quantity,
                })
            for addon in shop_addons:
                # included equipment is not offered again as a recommended extra
                code = addon["equipment_type_id"].split("-", 1)[1]
                if code not in components and rng.random() < 0.9:
                    tables["package_addons"].append({"package_id": package_id, "addon_id": addon["addon_id"]})


def make_customers(rng, tables):
    # keep names, contact details and private preference scores out of the raw tables
    preferences = {}
    for index in range(480):
        customer_id = f"C{index + 1:04d}"
        first = FIRST_DAY if index < 360 else date(2026, 9, 15)
        last = date(2026, 2, 28) if index < 360 else date(2026, 10, 26)
        joined = first + timedelta(days=rng.randint(0, (last - first).days))
        tables["customers"].append({"customer_id": customer_id, "joined_at": datetime.combine(joined, time(8), SGT).isoformat()})
        preferences[customer_id] = {
            "category": rng.choice(list(KITS)), "liked_types": set(rng.sample(list(EQUIPMENT), 3)),
            "willingness": rng.uniform(-0.8, 0.8), "frequency": rng.uniform(0.3, 2.5),
        }
    return preferences


def stock_for_period(stock, reservations, start, end, placed_at):
    # only earlier reservations still known to be active at this decision can block stock
    available = dict(stock)
    for equipment_id, capacity in stock.items():
        for offset in range((end - start).days + 1):
            day = start + timedelta(days=offset)
            used = 0
            for reservation in reservations.get(equipment_id, []):
                cancelled = reservation["cancelled_at"]
                if cancelled is not None and cancelled <= placed_at:
                    continue
                if reservation["start"] <= day <= reservation["end"]:
                    used += reservation["quantity"]
            available[equipment_id] = min(available[equipment_id], capacity - used)
    return available


def make_bookings(rng, tables, preferences, count):
    # generate bookings in placement order so a later decision cannot affect an earlier offer
    components = defaultdict(dict)
    for row in tables["package_components"]:
        components[row["package_id"]][row["equipment_type_id"]] = row["quantity"]
    allowed = defaultdict(list)
    addons = {row["addon_id"]: row for row in tables["addons"]}
    for row in tables["package_addons"]:
        allowed[row["package_id"]].append(addons[row["addon_id"]])
    stock = defaultdict(dict)
    for row in tables["equipment_types"]:
        stock[row["business_id"]][row["equipment_type_id"]] = row["stock_quantity"]
    reservations = defaultdict(list)
    timestamps = []
    for _ in range(count):
        day = FIRST_DAY + timedelta(days=rng.randint(0, (AS_OF.date() - FIRST_DAY).days - 1))
        timestamps.append(datetime.combine(day, time(rng.randint(9, 21), rng.randint(0, 59)), SGT))
    for index, placed_at in enumerate(sorted(timestamps), start=1):
        customers = [row for row in tables["customers"] if row["joined_at"] <= placed_at.isoformat()]
        customer = rng.choices(customers, weights=[preferences[row["customer_id"]]["frequency"] for row in customers])[0]
        preference = preferences[customer["customer_id"]]
        weights = [3 if package["category"] == preference["category"] else 1 for package in tables["packages"]]
        start = placed_at.date() + timedelta(days=rng.randint(1, 10))
        end = start + timedelta(days=rng.choices([0, 1, 2, 3, 4], weights=[4, 4, 3, 2, 1])[0])
        for attempt in range(100):
            package = rng.choices(tables["packages"], weights=weights)[0]
            available = stock_for_period(stock[package["business_id"]], reservations, start, end, placed_at)
            base = components[package["package_id"]]
            if all(available[key] >= quantity for key, quantity in base.items()):
                break
        else:
            raise ValueError("No stock for this fictional booking; reduce the requested booking count.")
        booking_id = f"R{index:05d}"
        requirements = Counter(base)
        offers = [addon for addon in allowed[package["package_id"]]
                  if available[addon["equipment_type_id"]] >= addon["quantity"]]
        selected = []
        # vary choices using fictional repeat preferences, category, duration, price and random noise
        for addon in rng.sample(offers, len(offers)):
            equipment_id = addon["equipment_type_id"]
            code = equipment_id.split("-", 1)[1]
            tables["booking_addon_offers"].append({
                "booking_id": booking_id, "addon_id": addon["addon_id"], "offered_at": placed_at.isoformat(),
                "equipment_type_id": equipment_id, "quantity": addon["quantity"], "daily_price": addon["daily_price"],
            })
            score = -1.6 + preference["willingness"] + rng.gauss(0, 0.6)
            score += 1.5 * (code in preference["liked_types"]) + 0.55 * (code in AFFINITIES[package["category"]])
            score += 0.07 * (end - start).days - 0.025 * float(addon["daily_price"])
            if (len(selected) < 3 and rng.random() < 1 / (1 + math.exp(-score))
                    and requirements[equipment_id] + addon["quantity"] <= available[equipment_id]):
                selected.append(addon)
                requirements[equipment_id] += addon["quantity"]
                tables["booking_addon_choices"].append({
                    "booking_id": booking_id, "addon_id": addon["addon_id"],
                    "quantity": 1, "daily_price": addon["daily_price"],
                })
        completed_at = datetime.combine(end, time(18, 30), SGT)
        cancelled_at = None
        if rng.random() < 0.09:
            cancelled_at = placed_at + timedelta(hours=rng.randint(1, 8))
            if cancelled_at > AS_OF:
                cancelled_at = None
        if cancelled_at is not None:
            status = "Cancelled"
        elif completed_at <= AS_OF:
            status = "Completed"
        elif datetime.combine(start, time(9), SGT) <= AS_OF:
            status = "Collected"
        else:
            status = "Confirmed"
        daily_charge = Decimal(package["daily_price"]) + sum((Decimal(addon["daily_price"]) for addon in selected), Decimal("0"))
        tables["bookings"].append({
            "booking_id": booking_id, "customer_id": customer["customer_id"],
            "business_id": package["business_id"], "package_id": package["package_id"],
            "placed_at": placed_at.isoformat(), "start_date": start.isoformat(), "end_date": end.isoformat(),
            "status": status, "completed_at": completed_at.isoformat() if status == "Completed" else "",
            "cancelled_at": cancelled_at.isoformat() if cancelled_at else "",
            "package_daily_price": package["daily_price"], "daily_charge": money(daily_charge),
            "total": money(daily_charge * ((end - start).days + 1)),
        })
        for equipment_id, quantity in requirements.items():
            reservations[equipment_id].append({"start": start, "end": end, "quantity": quantity, "cancelled_at": cancelled_at})


def write_tables(tables, output, seed):
    # write a new dataset directory so reruns cannot overwrite edited raw records
    output.mkdir(parents=True, exist_ok=False)
    manifest = {
        "dataset_version": "ml01-raw-v1", "fictional": True, "seed": seed,
        "as_of": AS_OF.isoformat(), "currency": "SGD", "timezone": "Asia/Singapore",
        "purpose": "Raw synthetic scenario data; not evidence of real customer demand.",
        "generator": "ml/generate_raw_data.py", "tables": {},
    }
    for name, fields in FIELDS.items():
        path = output / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(tables[name])
        manifest["tables"][name] = {"rows": len(tables[name]), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({name: len(rows) for name, rows in tables.items()}, indent=2))


def main():
    # the fixed seed and snapshot date make the fictional history reproducible
    parser = argparse.ArgumentParser(description="Generate local fictional KitLab history; never connects to Django.")
    parser.add_argument("--output", type=Path, default=WORKSPACE / "data/raw/ml01-v1")
    parser.add_argument("--seed", type=int, default=2108)
    parser.add_argument("--bookings", type=int, default=3600)
    args = parser.parse_args()
    if args.bookings < 1:
        parser.error("--bookings must be positive")
    rng = random.Random(args.seed)
    tables = {name: [] for name in FIELDS}
    make_catalogue(rng, tables)
    preferences = make_customers(rng, tables)
    make_bookings(rng, tables, preferences, args.bookings)
    write_tables(tables, args.output, args.seed)


if __name__ == "__main__":
    main()
