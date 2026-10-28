import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path

from generate_raw_data import WORKSPACE
from validate_raw_data import check, read_tables, validate


CATEGORICAL_FEATURES = ["package_category", "equipment_type"]
NUMERIC_FEATURES = ["rental_days", "addon_daily_price", "prior_completed_rentals",
                    "prior_type_added_count", "prior_type_added_rate"]
FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES
ROW_FIELDS = ["booking_id", "addon_id", "customer_id", "placed_at", "completed_at", "split",
              "history_latest_completed_at", "baseline_latest_completed_at", "baseline_score"] + FEATURES + ["added"]


def model_input(row):
    # pass only these seven inputs to the model, even when the row contains ids and labels
    result = {name: row[name] for name in CATEGORICAL_FEATURES}
    for name in NUMERIC_FEATURES:
        result[name] = float(row[name])
    return result


def feature_rows(tables):
    # apply completed rentals in completion order before building each booking's inputs
    packages = {row["package_id"]: row for row in tables["packages"]}
    equipment = {row["equipment_type_id"]: row for row in tables["equipment_types"]}
    offers = defaultdict(list)
    for offer in tables["booking_addon_offers"]:
        offers[offer["booking_id"]].append(offer)
    choices = {(row["booking_id"], row["addon_id"]) for row in tables["booking_addon_choices"]}
    bookings = [row for row in tables["bookings"] if row["status"] == "Completed"]
    decisions = sorted(bookings, key=lambda row: (row["placed_at"], row["booking_id"]))
    completions = sorted(bookings, key=lambda row: (row["completed_at"], row["booking_id"]))
    histories = defaultdict(lambda: {"count": 0, "added": Counter(), "latest": ""})
    popularity = defaultdict(Counter)
    overall = Counter()
    next_completion = 0
    latest_completion = ""
    rows = []
    for booking in decisions:
        placed_at = datetime.fromisoformat(booking["placed_at"])
        # a rental placed earlier still contributes nothing until it has actually completed
        while next_completion < len(completions):
            earlier = completions[next_completion]
            if datetime.fromisoformat(earlier["completed_at"]) >= placed_at:
                break
            history = histories[earlier["customer_id"]]
            history["count"] += 1
            history["latest"] = earlier["completed_at"]
            category = packages[earlier["package_id"]]["category"]
            for offer in offers[earlier["booking_id"]]:
                code = equipment[offer["equipment_type_id"]]["equipment_code"]
                added = int((earlier["booking_id"], offer["addon_id"]) in choices)
                popularity[(category, code)]["offered"] += 1
                popularity[(category, code)]["added"] += added
                overall["offered"] += 1
                overall["added"] += added
                history["added"][code] += added
            latest_completion = earlier["completed_at"]
            next_completion += 1

        history = histories[booking["customer_id"]]
        category = packages[booking["package_id"]]["category"]
        rental_days = (date.fromisoformat(booking["end_date"]) - date.fromisoformat(booking["start_date"])).days + 1
        for offer in sorted(offers[booking["booking_id"]], key=lambda row: row["addon_id"]):
            code = equipment[offer["equipment_type_id"]]["equipment_code"]
            counts = popularity[(category, code)]
            if not counts["offered"]:
                counts = overall
            # smoothing avoids extreme scores when only one earlier offer exists
            baseline_score = (counts["added"] + 1) / (counts["offered"] + 4)
            prior_added = history["added"][code]
            prior_rate = prior_added / history["count"] if history["count"] else 0
            rows.append({
                "booking_id": booking["booking_id"], "addon_id": offer["addon_id"],
                "customer_id": booking["customer_id"], "placed_at": booking["placed_at"],
                "completed_at": booking["completed_at"], "split": "",
                "history_latest_completed_at": history["latest"], "baseline_latest_completed_at": latest_completion,
                "baseline_score": baseline_score, "package_category": category, "equipment_type": code,
                "rental_days": rental_days, "addon_daily_price": offer["daily_price"],
                "prior_completed_rentals": history["count"], "prior_type_added_count": prior_added,
                "prior_type_added_rate": prior_rate,
                "added": int((booking["booking_id"], offer["addon_id"]) in choices),
            })
    return rows


def assign_splits(rows, boundary):
    # every offer stays with its booking, and training labels must be known before testing starts
    cutoff = datetime.fromisoformat(boundary)
    for row in rows:
        placed = datetime.fromisoformat(row["placed_at"])
        completed = datetime.fromisoformat(row["completed_at"])
        if placed >= cutoff:
            row["split"] = "test"
        elif completed < cutoff:
            row["split"] = "train"
        else:
            row["split"] = "purged"
    return rows


def check_feature_rows(rows, boundary):
    # reject future history, duplicate candidates and any booking appearing in two splits
    pairs = set()
    booking_splits = {}
    counts = Counter()
    for row in rows:
        pair = (row["booking_id"], row["addon_id"])
        check(pair not in pairs, "Duplicate training candidate")
        pairs.add(pair)
        previous_split = booking_splits.setdefault(row["booking_id"], row["split"])
        check(previous_split == row["split"], "Booking crosses splits")
        placed = datetime.fromisoformat(row["placed_at"])
        for name in ["history_latest_completed_at", "baseline_latest_completed_at"]:
            if row[name]:
                check(datetime.fromisoformat(row[name]) < placed, "Future history used")
        if row["split"] == "train":
            check(datetime.fromisoformat(row["completed_at"]) < datetime.fromisoformat(boundary), "Training label not yet known")
        check(set(model_input(row)) == set(FEATURES), "Unexpected model input")
        check(row["added"] in (0, 1), "Invalid label")
        counts[(row["split"], row["added"])] += 1
    for split in ["train", "test"]:
        check(counts[(split, 0)] > 0 and counts[(split, 1)] > 0, f"Missing class in {split}")
    return {
        split: {"bookings": sum(value == split for value in booking_splits.values()),
                "rows": counts[(split, 0)] + counts[(split, 1)],
                "selected": counts[(split, 1)], "not_selected": counts[(split, 0)]}
        for split in ["train", "purged", "test"]
    }


def main():
    # save derived rows separately so the raw history stays unchanged
    parser = argparse.ArgumentParser(description="Build cutoff-safe ML01 candidate rows.")
    parser.add_argument("--raw", type=Path, default=WORKSPACE / "data/raw/ml01-v1")
    parser.add_argument("--output", type=Path, default=WORKSPACE / "data/derived/ml01-v1")
    args = parser.parse_args()
    validate(args.raw)
    tables, raw_manifest = read_tables(args.raw)
    completed = sorted((row for row in tables["bookings"] if row["status"] == "Completed"), key=lambda row: row["placed_at"])
    boundary = completed[int(len(completed) * 0.8)]["placed_at"]
    rows = assign_splits(feature_rows(tables), boundary)
    summary = check_feature_rows(rows, boundary)
    args.output.mkdir(parents=True, exist_ok=False)
    csv_path = args.output / "candidate_rows.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=ROW_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    manifest = {
        "schema_version": "ml01-features-v1", "raw_version": raw_manifest["dataset_version"],
        "raw_manifest_sha256": hashlib.sha256((args.raw / "manifest.json").read_bytes()).hexdigest(),
        "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "features": FEATURES, "categorical": CATEGORICAL_FEATURES, "numeric": NUMERIC_FEATURES,
        "label": "added", "boundary": boundary, "splits": summary,
        "history_rule": "completed_at < current placed_at; completed rentals only",
        "training_rule": "placed_at and completed_at both strictly before boundary",
        "test_rule": "placed_at >= boundary; history updates only after an earlier rental completes",
        "baseline": "rolling earlier category/equipment selection rate, smoothed by (added+1)/(offered+4); overall prior fallback",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
