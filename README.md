# KitLab

B2B2C event equipment rental marketplace (IS2108 project).

Stack: Django 5.2, Python 3.13, SQLite, plain HTML/CSS.
Team: Shounak, Danial, Poorvek.

## Local setup

The outer `kitlab/` folder contains `requirements.txt` and `readme.txt`. The ignored `venv/` is at the repository root. The Django project is in `kitlab/kitlabproj/`, with its settings package at `kitlab/kitlabproj/kitlabproj/`.

See [kitlab/readme.txt](kitlab/readme.txt) for setup and run commands. The catalogue, calendar and quotes read database records. Run `load_demo_data` after migrations for fictional demo records. Signed-in customers can confirm a booking with exact units and one simulated payment, then view their own bookings.

The [shared catalogue and availability contract](docs/day3-day4-contract.md) records the new models, migrations, service interface and remaining booking work.

The [Day 5 booking contract](docs/day5-booking-contract.md) covers signed reviews, accepted snapshots, simulated money records, duplicate protection and SQLite transaction locking. The [Day 6 cancellation contract](docs/day6-cancellation-contract.md) adds eligible customer cancellation and full simulated refunds. The [Day 7 extension contract](docs/day7-extension-contract.md) adds collected-rental extensions before 17:00 Singapore time using the same units and original daily rate.

## Offline ML01 preparation

The [ML guide](ml/README.md) covers the fictional raw dataset, history-safe features,
one trained add-on classifier, evaluation and saved-model verification. Raw CSVs
are included under `data/raw/ml01-v1/`; the reviewed pipeline and metadata are in
`ml/artifacts/ml01-v1/`. ML dependencies use a separate environment. The saved
bundle is verified on Python 3.14.7; Python 3.13 compatibility is not yet verified.
Django recommendation eligibility, fallback and page integration remain pending.
The [Day 8 customer suggestions contract](docs/day8-recommendations-contract.md) covers optional add-on cards, combined-stock checks, history/popularity fallback and the pending teammate ranking integration.
