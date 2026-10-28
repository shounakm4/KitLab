# ML01 — add-on classifier

This folder contains the offline preparation and trained model for history-based
Recommended Add-ons. It does not yet expose a Django recommendation service or
customer-facing panel. All supplied businesses, customers and rentals are fictional.

## Included files

- `../data/raw/ml01-v1/`: ten synthetic CSV tables and their manifest. There are
  30 businesses, four kits and ten add-ons per business, 480 customer profiles and
  3,600 dated bookings. These files are not automatically imported into Django.
- `catalogue_definitions.py`, `generate_raw_data.py`: reproducible scenario generator.
- `validate_raw_data.py`: raw schema, ownership, timing, money and aggregate-stock checks.
- `build_features.py`: seven permitted model inputs and a chronological booking split.
- `test_features.py`: seven tests for history timing, leakage and grouped splits.
- `train_model.py`: one fixed logistic classifier and a historical-popularity comparison.
- `verify_artifact.py`: fresh-process verification of the trusted saved pipeline.
- `artifacts/ml01-v1/`: fitted joblib pipeline, metadata, evaluation, reload examples
  and exact dependencies. This reviewed small model bundle is deliberately committed.
- `requirements.txt`: exact offline ML package versions; separate from Django dependencies.

Derived candidate exports are reproducible and ignored under `../data/derived/`.
Virtual environments, databases, backups and personal evidence are not included.

## Set up and verify

Run from the repository root (`app/` in the parent coursework workspace):

```bash
python3 -m venv ml/.venv
ml/.venv/bin/python -m pip install -r ml/requirements.txt
ml/.venv/bin/python ml/validate_raw_data.py
ml/.venv/bin/python -m unittest discover -s ml -p test_features.py -v
ml/.venv/bin/python ml/verify_artifact.py
```

The supplied bundle was trained and reloaded with Python **3.14.7** on macOS arm64.
The loader checks that Python and package versions match the metadata. The team's
Python 3.13 environment is not verified for this artifact; do not claim it is.
Core Django setup remains separate and does not load this model yet. A future
team-compatible rebuild must be evaluated and reload-verified in its actual environment.

Only load the reviewed local joblib artifact. The saved hashes detect accidental
changes; editable metadata cannot establish trust in a model from another source.

## Reproduce offline preparation

The committed raw files can be used directly. Regenerate them to a fresh directory
if needed; commands refuse to overwrite existing dataset/model output directories.

```bash
ml/.venv/bin/python ml/generate_raw_data.py --output /tmp/kitlab-raw-new
ml/.venv/bin/python ml/validate_raw_data.py /tmp/kitlab-raw-new
ml/.venv/bin/python ml/build_features.py --raw /tmp/kitlab-raw-new --output /tmp/kitlab-features-new
ml/.venv/bin/python ml/train_model.py --features /tmp/kitlab-features-new --output /tmp/kitlab-model-new
ml/.venv/bin/python ml/verify_artifact.py --artifact-dir /tmp/kitlab-model-new
```

The default raw seed is 2108 and snapshot is 28 October 2026 at 00:00 Singapore
time. Generation is byte-reproducible in the verified environment. Training does
not connect to Django, import live records or change the raw data.

## Data and feature meaning

Raw tables represent businesses, customers, equipment types with aggregate stock,
packages, components, add-ons, allowed package/add-on links, bookings, eligible
offered add-ons and final selected add-ons. IDs join these records; they are not
estimator inputs. Prices are daily SGD amounts and rental dates are inclusive.
`booking_addon_choices.quantity=1` means choosing the extra once; the extra's
physical equipment quantity is in the offer/add-on record.

Each completed booking and eligible offer becomes one candidate row. The label
is 1 if selected and 0 if offered but not selected. Never-offered extras are not
negative labels. Cancelled/unfinished rentals are excluded from the first training pass.

The seven model inputs are:

| Input | Meaning |
| --- | --- |
| `package_category` | Selected kit category |
| `equipment_type` | Shared candidate equipment code |
| `rental_days` | Inclusive rental length |
| `addon_daily_price` | Offered daily extra price |
| `prior_completed_rentals` | Earlier completed customer rentals |
| `prior_type_added_count` | Earlier selected extras of this equipment type |
| `prior_type_added_rate` | That count divided by earlier completed rentals; zero with no history |

History requires completion strictly before the current placement. Current final
choices, total, IDs, timestamps and baseline scores never enter the estimator.
The model pipeline encodes categories, scales inputs and fits logistic regression.
Preprocessing is fitted on training rows only.

The time boundary is 21 August 2026 at 17:29 Singapore time. All candidates for a
booking stay together. Training uses 2,468 bookings / 17,865 rows; 74 earlier-placed
bookings / 530 rows are purged because completion was not known at the boundary;
636 later bookings / 4,549 rows form the test set. During test decisions, observed
history grows only after earlier rentals complete. Neither method sees future outcomes
and the classifier is not refitted on test labels.

## Results and limits

| Held-out metric | Classifier | Popularity baseline |
| --- | ---: | ---: |
| Precision at fixed threshold 0.5 | 50.75% | 0.00% |
| Recall at fixed threshold 0.5 | 2.97% | 0.00% |
| Mean top-three precision, all bookings | 30.19% | 29.30% |
| Mean top-three recall, bookings selecting extras | 51.95% | 49.94% |
| Top-three hit rate, bookings selecting extras | 77.62% | 75.49% |

Popularity uses earlier completed category/equipment selection rates with smoothing
and an overall-history fallback. Full class counts, definitions, confusion matrices
and cold-start/returning results are in `artifacts/ml01-v1/evaluation.json`.

Improvement is modest and yes/no recall is low. Accuracy alone is misleading because
always predicting Not added already achieves 74.87%. The fixed 0.5 threshold is for
offline classification evaluation; the later feature ranks scores rather than requiring
that threshold to display an extra. No held-out threshold tuning or hyperparameter search
was used. Synthetic results do not establish real demand or revenue uplift.

The scenario has a static catalogue and aggregate stock. It omits extensions,
maintenance and late returns, and is not evidence of physical-unit concurrency safety.
The Django integration still needs equipment/category mapping, earlier-history queries,
same-shop eligibility, combined-stock checks, cold-start/model-failure popularity fallback,
and explicit priced customer additions followed by quote revalidation.
