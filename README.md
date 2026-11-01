# KitLab

B2B2C event equipment rental marketplace (IS2108 project).

Stack: Django 5.2, Python 3.14.7, SQLite, plain HTML/CSS.
Team: Shounak, Danial, Poorvek.

## Local setup

The outer `kitlab/` folder contains `requirements.txt`, `readme.txt` and the ignored local `venv/`. The Django project is in `kitlab/kitlabproj/`, with its settings package at `kitlab/kitlabproj/kitlabproj/`.

Use Python 3.14.7 to match the reviewed ML artifact's exact-version check. `kitlab/requirements.txt` includes the merged ML pins through `ml/requirements.txt`; `kitlab/requirements-ml.txt` retains the same pins for compatibility. The Django recommendation service is integrated. Virtual environments stay local and are recreated by each teammate.

See [kitlab/readme.txt](kitlab/readme.txt) for setup and run commands. The catalogue, calendar and quotes read database records. Run `load_demo_data` after migrations for fictional demo records. Signed-in customers can confirm a booking with exact units and one simulated payment, then view their own bookings.

The [shared catalogue and availability contract](docs/day3-day4-contract.md) records the new models, migrations, service interface and remaining booking work.

The [Day 5 booking contract](docs/day5-booking-contract.md) covers signed reviews, accepted snapshots, simulated money records, duplicate protection and SQLite transaction locking. The [Day 6 cancellation contract](docs/day6-cancellation-contract.md) adds eligible customer cancellation and full simulated refunds. The [Day 7 extension contract](docs/day7-extension-contract.md) adds collected-rental extensions before 17:00 Singapore time using the same units and original daily rate.

## Offline ML01 preparation

The [ML guide](ml/README.md) covers the fictional raw dataset, history-safe features,
one trained add-on classifier, evaluation and saved-model verification. Raw CSVs
are included under `data/raw/ml01-v1/`; the reviewed pipeline and metadata are in
`ml/artifacts/ml01-v1/`. Offline training can use a separate environment. The saved
bundle is verified on Python 3.14.7; Python 3.13 compatibility is not yet verified.
The shared suggestion interface now calls the trained ML ranker. Setup and shared demo usernames are documented in [docs/demo-accounts.md](docs/demo-accounts.md); passwords remain in the private document.
The [Day 8 customer suggestions contract](docs/day8-recommendations-contract.md) covers optional add-on cards, combined-stock checks and the original adapter/fallback. The merged ranking interface is documented in the [ML ranker contract](docs/ml01-ranker-contract.md).

The [Day 9 booking support contract](docs/day9-support-contract.md) covers private customer cases, employee replies and the tested rental journey. Run migrations after pulling for the new support table.

The [Day 10 customer review](docs/day10-customer-review.md) records mobile/keyboard fixes, regression results and screenshot evidence for the customer report sections.

The [simple code guide](docs/code-guide.md) explains the folders, booking flow and common Django concepts. Short lowercase comments beside the source explain its functions and business rules. The [calendar navigation review](docs/calendar-navigation-review.md) covers month updates without a page reload and their checks.

The [Day 11 customer demo guide](docs/day11-customer-demo.md) records the customer feature freeze, clean screenshots and rehearsal route. Run `kitlab/venv/bin/python scripts/customer_demo.py` from the repository root for a checked, disposable demo with fresh dates; it does not use the working database.

The [partner readiness guide](docs/day11-day12-partner-readiness.md) records Days 8–9 completion integration and the Day 11–12 partner rehearsal, freeze checklist and clean-setup regression. Run `kitlab/venv/bin/python scripts/partner_demo.py` for the disposable stock-conflict, extension, damage, completion/earnings and repair route.

Support and completion integration: see [platform contract](docs/day7-day8-platform-contract.md). Shared support uses storefront 0005; completion earnings uses storefront 0006.
