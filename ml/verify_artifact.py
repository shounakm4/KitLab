import argparse
from collections import defaultdict
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform

import joblib
import numpy as np

from build_features import FEATURES
from generate_raw_data import WORKSPACE
from validate_raw_data import check


def ranks(examples, scores):
    # compare ordering within each booking rather than across unrelated shops
    groups = defaultdict(list)
    for row, score in zip(examples, scores, strict=True):
        groups[row["booking_id"]].append((row["addon_id"], float(score)))
    return {booking: [addon_id for addon_id, score in sorted(rows, key=lambda pair: (-pair[1], pair[0]))[:3]]
            for booking, rows in groups.items()}


def verify(folder):
    # verify the trusted local bundle before loading its saved python object
    metadata = json.loads((folder / "metadata.json").read_text())
    model_path = folder / "addon_classifier.joblib"
    probe_path = folder / "reload_examples.json"
    check(metadata["features"] == FEATURES and metadata["schema_version"] == "ml01-features-v1", "Unsupported feature schema")
    check(platform.python_version() == metadata["python"], "Python version differs from training")
    for name, expected in metadata["dependencies"].items():
        check(version(name) == expected, f"Dependency version differs: {name}")
    check(hashlib.sha256(model_path.read_bytes()).hexdigest() == metadata["model_sha256"], "Model hash mismatch")
    check(hashlib.sha256(probe_path.read_bytes()).hexdigest() == metadata["reload_examples_sha256"], "Reload examples changed")
    examples = json.loads(probe_path.read_text())
    for row in examples:
        check(set(row["inputs"]) == set(FEATURES), "Unexpected reload input")
    pipeline = joblib.load(model_path)
    check(list(pipeline.classes_) == [0, 1], "Unexpected model classes")
    scores = pipeline.predict_proba([row["inputs"] for row in examples])[:, 1]
    expected = np.array([row["expected_score"] for row in examples])
    check(np.isfinite(scores).all() and ((scores >= 0) & (scores <= 1)).all(), "Invalid scores")
    check(np.allclose(scores, expected, rtol=0, atol=1e-12), "Fresh scores differ from training process")
    actual_ranks = ranks(examples, scores)
    check(actual_ranks == ranks(examples, expected), "Fresh top-three ordering changed")
    return {
        "result": "PASS", "model_version": metadata["model_version"], "model_sha256": metadata["model_sha256"],
        "examples": len(examples), "bookings": len(actual_ranks),
        "max_absolute_score_difference": float(np.max(np.abs(scores - expected))),
        "top_three_ids": actual_ranks, "dependencies_checked": metadata["dependencies"],
        "scope": "Loads saved pipeline and probe inputs only; no raw data, fitting or Django access.",
    }


def main():
    # a separate invocation proves that predictions do not depend on the trainer's memory
    parser = argparse.ArgumentParser(description="Reload a trusted local ML01 artifact and verify its predictions.")
    parser.add_argument("--artifact-dir", type=Path, default=WORKSPACE / "kitlab/kitlabproj/ml_artifacts/ml01-v1")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = verify(args.artifact_dir)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
