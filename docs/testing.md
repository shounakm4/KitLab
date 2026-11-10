# Running and reading the tests

Run from the repository root (app/), using Python 3.14.7. Tests are not loaded by
the normal app. They use disposable data, not the working database.

## Full checks

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test accounts inventory storefront --settings=kitlabproj.test_settings --noinput
kitlab/venv/bin/python -m unittest discover -s ml -p test_features.py
node --test scripts/test_calendar_navigation.cjs
kitlab/venv/bin/python ml/verify_artifact.py
kitlab/venv/bin/python scripts/demo.py check
```

This cleanup has 373 application tests: three overlapping support tests were consolidated,
three account checks cover simple demo login/retry, legacy preservation and collisions;
four catalogue-import checks cover bookability/retry preservation, owner collision,
transaction rollback and changed-source refusal, seven offline ML tests and eight calendar tests.
Counts describe this revision; use command output to establish a pass.

## Focused checks

```bash
# registration and partner approval
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test accounts.tests.test_accounts accounts.tests.test_partner_review --settings=kitlabproj.test_settings --noinput
# moderation, oversight and employee cancellation
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test accounts.tests.test_platform accounts.tests.test_employee_cancellation --settings=kitlabproj.test_settings --noinput
# support and completion/earnings
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test storefront.tests.test_support storefront.tests.test_completion --settings=kitlabproj.test_settings --noinput
# trained model and fictional app-history setup
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test storefront.tests.test_ml_recommendations storefront.tests.test_recommendation_demo --settings=kitlabproj.test_settings --noinput
```

## Organisation

| Folder / file | Purpose |
| --- | --- |
| accounts/tests/ | registration, roles, partner review, employee pages/cancellation |
| inventory/tests/test_business_catalogue.py | CSV import, bookable stock, preserved edits/history and failure rollback |
| inventory/tests/ | equipment, catalogue, stock, packing, handover and maintenance |
| inventory/tests/test_rental_journey.py | suggested-extra rental through completion/repair |
| inventory/tests/test_partner_workflows.py | partner history/labels/errors; not application approval |
| storefront/tests/base.py | shared catalogue/clock setup; no test methods |
| storefront/tests/test_catalogue_pages.py | browsing, quotes, availability and calendar |
| storefront/tests/test_customer_forms.py | errors, retained inputs and customer state labels |
| storefront/tests/test_completion.py | inspected returns, earnings, ownership, rollback and competition |
| storefront/tests/test_recommendations.py | eligibility, stock and ranking adapter |
| storefront/tests/test_ml_recommendations.py | actual model/history and failure fallback |
| storefront/tests/test_recommendation_demo.py | repeatable fixtures, history preservation and rollback |

Similar names can test different layers: service, form, page or integrated journey.
Retain meaningful permissions, accepted-price, deadline, retry, rollback, concurrency
and past-only ML checks. These tests do not need to appear in the demonstration.

Shared fixtures use a consistent fictional timeline. Completion creates the booking
before its collection/completion clock; do not weaken the real history guard to fix
a test. kitlabproj.test_settings uses temporary file-backed SQLite to exercise the
app's IMMEDIATE write-lock behaviour. Empty __init__.py files mark Python packages.
