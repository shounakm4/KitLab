import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import sys

import joblib
import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from build_features import FEATURES, check_feature_rows, model_input
from generate_raw_data import WORKSPACE
from validate_raw_data import check


def load_rows(folder):
    # verify the derived file before selecting the already defined train and test bookings
    manifest = json.loads((folder / "manifest.json").read_text())
    path = folder / "candidate_rows.csv"
    check(hashlib.sha256(path.read_bytes()).hexdigest() == manifest["csv_sha256"], "Feature file changed")
    check(manifest["features"] == FEATURES, "Unsupported input schema")
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["added"] = int(row["added"])
    summary = check_feature_rows(rows, manifest["boundary"])
    check(summary == manifest["splits"], "Split counts changed")
    return rows, manifest


def classification_metrics(rows, scores):
    # keep the decision threshold fixed instead of choosing it from test results
    actual = [row["added"] for row in rows]
    predicted = [int(score >= 0.5) for score in scores]
    precision, recall, f1, _ = precision_recall_fscore_support(actual, predicted, average="binary", zero_division=0)
    auc = float(roc_auc_score(actual, scores)) if len(set(actual)) == 2 else None
    return {
        "rows": len(rows), "selected": sum(actual), "not_selected": len(actual) - sum(actual),
        "threshold": 0.5, "precision": float(precision), "recall": float(recall), "f1": float(f1),
        "accuracy": float(accuracy_score(actual, predicted)), "roc_auc": auc,
        "confusion_matrix_true_rows_predicted_columns_0_1": confusion_matrix(actual, predicted, labels=[0, 1]).tolist(),
    }


def ranking_metrics(rows, scores):
    # rank only the extras offered for the same booking, with a stable tie order
    groups = defaultdict(list)
    for row, score in zip(rows, scores, strict=True):
        groups[row["booking_id"]].append((row, float(score)))
    precision_sum = 0
    recall_sum = 0
    positive_bookings = 0
    hit_bookings = 0
    for candidates in groups.values():
        ranked = sorted(candidates, key=lambda pair: (-pair[1], pair[0]["addon_id"]))
        recommended = ranked[:3]
        hits = sum(row["added"] for row, score in recommended)
        positives = sum(row["added"] for row, score in candidates)
        precision_sum += hits / len(recommended)
        if positives:
            positive_bookings += 1
            recall_sum += hits / positives
            hit_bookings += hits > 0
    return {
        "bookings": len(groups), "bookings_with_selected_extras": positive_bookings,
        "precision_at_3_all_bookings": precision_sum / len(groups),
        "recall_at_3_positive_bookings": recall_sum / positive_bookings if positive_bookings else 0,
        "hit_rate_at_3_positive_bookings": hit_bookings / positive_bookings if positive_bookings else 0,
    }


def evaluate(rows, model_scores):
    # compare both methods on exactly the same held-out candidates
    baseline_scores = np.array([float(row["baseline_score"]) for row in rows])
    report = {}
    for name, scores in [("classifier", model_scores), ("popular_baseline", baseline_scores)]:
        results = {"classification": classification_metrics(rows, scores), "ranking": ranking_metrics(rows, scores)}
        for group, is_cold in [("cold_start", True), ("returning", False)]:
            indices = [index for index, row in enumerate(rows) if (float(row["prior_completed_rentals"]) == 0) == is_cold]
            if indices:
                selected_rows = [rows[index] for index in indices]
                selected_scores = scores[indices]
                results[group] = {
                    "classification": classification_metrics(selected_rows, selected_scores),
                    "ranking": ranking_metrics(selected_rows, selected_scores),
                }
        report[name] = results
    return report


def save_bundle(pipeline, test_rows, test_scores, evaluation, manifest, folder):
    # save preprocessing and the trained classifier together, with versions and reload examples
    folder.mkdir(parents=True, exist_ok=False)
    model_path = folder / "addon_classifier.joblib"
    joblib.dump(pipeline, model_path, compress=3)
    # use several complete bookings so reloading can verify rankings as well as scores
    probe_ids = []
    for row in test_rows:
        if row["booking_id"] not in probe_ids:
            probe_ids.append(row["booking_id"])
        if len(probe_ids) == 8:
            break
    cold_booking = next((row["booking_id"] for row in test_rows if float(row["prior_completed_rentals"]) == 0), None)
    if cold_booking and cold_booking not in probe_ids:
        probe_ids.append(cold_booking)
    probes = []
    for row, score in zip(test_rows, test_scores, strict=True):
        if row["booking_id"] in probe_ids:
            probes.append({"booking_id": row["booking_id"], "addon_id": row["addon_id"],
                           "inputs": model_input(row), "expected_score": float(score)})
    probe_path = folder / "reload_examples.json"
    probe_path.write_text(json.dumps(probes, indent=2) + "\n")
    (folder / "evaluation.json").write_text(json.dumps(evaluation, indent=2) + "\n")
    packages = ["scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl", "narwhals", "cloudpickle"]
    dependencies = {name: version(name) for name in packages}
    requirements = "\n".join(f"{name}=={value}" for name, value in sorted(dependencies.items())) + "\n"
    (folder / "requirements.txt").write_text(requirements)
    metadata = {
        "model_version": "ml01-logistic-v1", "schema_version": manifest["schema_version"],
        "raw_version": manifest["raw_version"], "features": FEATURES, "label": "added", "positive_label": 1,
        "algorithm": "DictVectorizer + StandardScaler(with_mean=False) + LogisticRegression(C=1, max_iter=1500)",
        "seed": 2108, "classification_threshold": 0.5, "hyperparameter_search": False,
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "reload_examples_sha256": hashlib.sha256(probe_path.read_bytes()).hexdigest(),
        "feature_csv_sha256": manifest["csv_sha256"], "raw_manifest_sha256": manifest["raw_manifest_sha256"],
        "boundary": manifest["boundary"], "splits": manifest["splits"],
        "python": platform.python_version(), "platform": platform.platform(), "dependencies": dependencies,
        "history_rule": manifest["history_rule"], "training_rule": manifest["training_rule"],
        "test_rule": manifest["test_rule"], "baseline": manifest["baseline"],
        "source_sha256": {str(path.relative_to(WORKSPACE)): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in sorted((WORKSPACE / "ml").glob("*.py"))},
        "limitations": ["Fictional scenario results, not evidence of real demand or revenue uplift.",
                        "Scores rank candidates; they are not guaranteed or independently calibrated purchase probabilities.",
                        "No Django recommendation service, fallback, stock filtering or customer interface is implemented here.",
                        "Only locally generated, trusted joblib files may be loaded; dependency versions must match.",
                        "Python 3.13 and other platforms have not been verified."],
    }
    (folder / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")


def main():
    # fit preprocessing only on training rows, then score the untouched later bookings once
    parser = argparse.ArgumentParser(description="Train one offline ML01 binary classifier and compare popularity.")
    parser.add_argument("--features", type=Path, default=WORKSPACE / "data/derived/ml01-v1")
    parser.add_argument("--output", type=Path, default=WORKSPACE / "kitlab/kitlabproj/ml_artifacts/ml01-v1")
    args = parser.parse_args()
    rows, manifest = load_rows(args.features)
    train = [row for row in rows if row["split"] == "train"]
    test = [row for row in rows if row["split"] == "test"]
    pipeline = Pipeline([
        ("encode", DictVectorizer()),
        ("scale", StandardScaler(with_mean=False)),
        ("classifier", LogisticRegression(C=1.0, max_iter=1500, random_state=2108)),
    ])
    pipeline.fit([model_input(row) for row in train], [row["added"] for row in train])
    check(int(pipeline.named_steps["classifier"].n_iter_[0]) < 1500, "Classifier did not converge")
    test_scores = pipeline.predict_proba([model_input(row) for row in test])[:, 1]
    evaluation = {
        "dataset": "fictional KitLab ml01-raw-v1", "boundary": manifest["boundary"], "splits": manifest["splits"],
        "threshold_selected_before_evaluation": 0.5,
        "history": "Rolling observed history for both methods; no retraining or future completions.",
        "ranking_definitions": {
            "precision_at_3": "Mean hits/min(3, offered extras) across all test bookings, including bookings selecting none.",
            "recall_at_3": "Mean hits/selected extras over bookings selecting at least one extra.",
            "hit_rate_at_3": "Fraction of bookings selecting extras where at least one selected extra appears in the top three.",
            "ties": "addon_id ascending; candidates remain within their own booking",
        },
        "majority_not_added_accuracy": sum(row["added"] == 0 for row in test) / len(test),
        "results": evaluate(test, test_scores),
    }
    save_bundle(pipeline, test, test_scores, evaluation, manifest, args.output)
    print(json.dumps({name: result["ranking"] for name, result in evaluation["results"].items()}, indent=2))


if __name__ == "__main__":
    main()
