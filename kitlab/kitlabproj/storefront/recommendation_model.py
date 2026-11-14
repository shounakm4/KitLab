from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

from django.conf import settings


FEATURES = ["package_category", "equipment_type", "rental_days", "addon_daily_price",
            "prior_completed_rentals", "prior_type_added_count", "prior_type_added_rate"]


# reuse the verified pipeline on later requests instead of loading it each time
@lru_cache(maxsize=1)
def load_pipeline(folder, expected_digest):
    # load the reviewed local pipeline once, never a path supplied by a customer
    folder = Path(folder)
    metadata = json.loads((folder / "metadata.json").read_text())
    if metadata["features"] != FEATURES or metadata["schema_version"] != "ml01-features-v1":
        raise ValueError("Unsupported recommendation inputs")
    path = folder / "addon_classifier.joblib"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_digest or digest != metadata["model_sha256"]:
        raise ValueError("Recommendation artifact changed")
    probe_path = folder / "reload_examples.json"
    if hashlib.sha256(probe_path.read_bytes()).hexdigest() != metadata["reload_examples_sha256"]:
        raise ValueError("Recommendation reload examples changed")
    # keep the optional imports here so a missing model environment cannot break booking
    import joblib
    pipeline = joblib.load(path)
    if list(pipeline.classes_) != [0, 1]:
        raise ValueError("Unsupported recommendation classes")
    # check behaviour instead of exact versions: the loaded model must reproduce
    # the scores saved at training time, so a different patch release still works
    examples = json.loads(probe_path.read_text())
    scores = pipeline.predict_proba([row["inputs"] for row in examples])[:, 1]
    for score, row in zip(scores, examples, strict=True):
        if abs(float(score) - row["expected_score"]) > 1e-6:
            raise ValueError("Recommendation model does not reproduce its training scores")
    return pipeline


def score_candidates(inputs):
    # scores rank optional extras; the 0.5 evaluation threshold does not filter suggestions
    for row in inputs:
        if set(row) != set(FEATURES):
            raise ValueError("Unexpected recommendation input")
    pipeline = load_pipeline(str(settings.ML01_ARTIFACT_DIR), settings.ML01_MODEL_SHA256)
    # column one is the probability of added, because the checked classes are [0, 1]
    probabilities = pipeline.predict_proba(inputs)
    scores = [float(row[1]) for row in probabilities]
    if len(scores) != len(inputs):
        raise ValueError("Invalid recommendation scores")
    for score in scores:
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Invalid recommendation scores")
    return scores
