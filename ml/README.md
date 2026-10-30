# ML01 — add-on classifier

This folder contains the offline preparation and trained model for history-based
Recommended Add-ons. The Django package/date page now uses this saved classifier
through `storefront/recommendations.py` and `storefront/recommendation_model.py`.
All supplied offline businesses, customers and rentals are fictional; they are not
automatically imported into the application.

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
`kitlab/requirements.txt` includes these pinned ML packages for the Django runtime.
The existing Django environment and trained model were verified together on 3.14.7.
A future team-compatible rebuild must be evaluated and reload-verified in its actual
environment. Missing/incompatible artifacts or packages fall back without blocking booking.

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
## Django integration

On a valid, available package/date quote, `recommend_addons` selects active allowed
same-shop extras, excludes selected/included equipment types and checks stock. It
uses an explicit equipment-name/category vocabulary, accepted historical equipment
names and Completed event timestamps strictly earlier than the request. A completed
status without a completion event does not invent history. Shounak's return service
must write `BookingEvent(action="Completed")` when real completion is implemented.

Returning customers use the saved classifier. Cold starts, missing/incompatible models,
unsupported vocabulary or inference failures use earlier completed extra-choice counts
by category/equipment, then overall equipment counts. Unlike the offline rate baseline,
the runtime fallback does not invent offer denominators: the live schema does not yet
store unselected offers. With no historical counts it uses stable catalogue order and
the page makes no popularity or prediction claim. No raw CSV is read during requests.

The ranked list is capped at three and checked cumulatively with existing selections.
Prices are visible; Add to quote explicitly adds one extra and revalidates the normal
quote. It does not create a booking/payment. Normal signed checkout still rechecks the
full choice set. No eligible extras hides the panel; browsing/search are unchanged.

The loader uses a fixed settings path, reviewed SHA-256, schema/classes and exact
Python/package versions. Successful loads are cached for the process; restart Django
after a reviewed model update and update `ML01_MODEL_SHA256` with its new digest.
The model artifact and its offline results were not changed by runtime integration.

```bash
kitlab/venv/bin/python -m pip install -r kitlab/requirements.txt
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test storefront.test_recommendations
```

The example assumes the local environment is `kitlab/venv/`; adapt that executable
path to an existing team environment. All 253 app tests and seven offline feature tests
pass. The trained path and guest fallback were also checked in a real browser against
an isolated test database, including an explicit extra changing $120 to $150 without
creating another booking or payment. No production collection/return was fabricated.
