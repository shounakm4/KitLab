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
The shared suggestion interface now calls the trained ML ranker. Setup and shared demo usernames are documented in [docs/demo-accounts.md](docs/demo-accounts.md); passwords remain in the private document.
The [Day 8 customer suggestions contract](docs/day8-recommendations-contract.md) covers optional add-on cards, combined-stock checks, history/popularity fallback and the pending teammate ranking integration.
The package/date page now loads model-ranked eligible extras for returning customers,
with earlier-rental popularity for cold starts or model failure. The shared availability
checker validates existing selections and all suggestions together. Adding an extra
only updates the quote; checkout revalidates it. History requires a saved Completed
event and accepted booking lines. The current partner return/completion workflow is
still separate work, so accounts without that history receive fallback suggestions.

The [support/completion contract](docs/day7-day8-platform-contract.md) adds owned
support cases, an employee read queue, explicit post-return completion, one simulated
earning per completed booking, partner earnings and employee financial visibility.
Use the file-backed test profile documented there for independent-connection races.
