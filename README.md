# KitLab

KitLab is a B2B2C event equipment rental marketplace for the IS2108 project.
Customers book kits and optional extras; partner shops manage equipment and rentals;
platform employees manage approvals, listing moderation and financial oversight.
Each shop partner handles support and refund approvals for its own bookings.

Built with Python 3.14.7, Django 5.2, SQLite, server-rendered HTML and plain CSS.
Team: Shounak, Danial and Poorvek. Payments and earnings are simulated.

## 1. Install and start locally

Use **Python 3.12 or newer** (developed on 3.14.7). The app checks that the saved
model reproduces its training scores rather than requiring exact versions; keep the
scikit-learn pin. Run every command below from the repository root: the
folder containing this README, `kitlab/`, `ml/`, `data/` and `scripts/`.

```bash
python3.14 --version
python3.14 -m venv kitlab/venv
kitlab/venv/bin/python -m pip install -r kitlab/requirements.txt
kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
kitlab/venv/bin/python kitlab/kitlabproj/manage.py runserver
```

Open [KitLab locally](http://127.0.0.1:8000/). Stop the server with Ctrl-C.
These executable paths are for macOS/Linux; on Windows use the virtual
environment's `Scripts/python.exe` equivalent.

`load_demo_data` adds fictional shops, kits, equipment and a dated stock reservation.
It retains existing demo records and does not create usable login passwords.
Migrations prepare the local database; run them again after pulling new migrations.

The saved model lives inside the Django project at `kitlab/kitlabproj/ml_artifacts/ml01-v1/`,
and `kitlab/requirements.txt` lists every dependency, so `kitlab/` runs on its own
(this is the folder submitted as source). Installation does not train a model.
`data/raw/ml01-v1/` keeps the reproducible offline dataset for the `ml/` scripts;
the optional catalogue loader reads its reviewed copy in `kitlabproj/demo_data/catalogue/`.

To add the full fictional CSV catalogue to the website:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_business_catalogue
```

This adds 30 businesses, 120 kits, 300 extras and 4,655 physical units alongside the
original three demo shops. Imported owners use business_demo01 to business_demo30,
password `password`. Reruns retain their existing catalogue and booking data.
Fresh imports have readable fictional brands, kit names and Singapore-style demo
addresses. To update labels on an existing import, add `--refresh-names`.
This import is optional and excluded from the default employee rehearsal. Training rental histories
remain offline; see [the demo guide](docs/demo-guide.md) for the exact distinction.

## 2. Sign in or prepare demo accounts

For a new customer, choose Register in the application. Partners can apply through
[the partner application page](http://127.0.0.1:8000/accounts/partner/apply/).
Employee access is assigned through trusted local setup; public registration does
not grant it.

For the eight simple fictional test accounts, run:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py setup_demo_accounts
```

All use **password**: employee_demo1-2, customer_demo1-3 and partner_demo1-3.
See [demo accounts](docs/demo-accounts.md) for roles, history and legacy-name handling.
This exception is confined to fictional demo setup; public registration rules remain.
The catalogue loader alone does not enable logins.

After signing in:

| Role | Starting page | Main tasks |
| --- | --- | --- |
| Customer | `/` and `/accounts/` | Browse kits, review quotes, book and manage own rentals |
| Partner | `/partner/` | Manage own catalogue, packing, collection, returns, support, refunds, maintenance and earnings |
| Platform employee | `/employee/` | Review partners/listings, oversee bookings and inspect money records |

## 3. Rehearse with disposable data

For one connected three-person demonstration, run:

```bash
kitlab/venv/bin/python scripts/team_demo.py
```

Ports 8012, 8015 and 8018 share a new disposable database and use separate login
cookies. Refresh after another role saves a change. The default clock is actual
Singapore time. See the [demo guide](docs/demo-guide.md) for rehearsal clock
configuration and the [recording script](docs/team-presentation-script.md).
Customer refund requests wait for the owning shop partner's confirmation; employees
have financial oversight but cannot resolve support or approve refunds.


Use one entry point for the three scenarios. Run each in a separate terminal:

```bash
kitlab/venv/bin/python scripts/demo.py customer
kitlab/venv/bin/python scripts/demo.py partner
kitlab/venv/bin/python scripts/demo.py employee
```

These create separate disposable databases on ports 8012, 8015 and 8018.
Each uses the simple fictional password `password`, checks its prepared examples,
and prints accounts, current dates, references and links. The employee scenario
also prepares a pending application, spare listing, cancellable booking and actual
trained recommendation histories. The working database is not opened or reset.

No private credential file is needed. Optional custom employee credentials use the
eight new usernames. Use isolated browser sessions: localhost cookies span ports.

Follow the [current demo guide](docs/demo-guide.md) for the run order and handoffs.
Stop with Ctrl-C; rerun for fresh examples. The original customer/partner script
commands remain supported. Preparation is not all-member release signoff.

## 4. Verify your setup

Run these checks from the repository root:

```bash
kitlab/venv/bin/python -m pip check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run
kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate --check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory storefront accounts --settings=kitlabproj.test_settings --noinput
kitlab/venv/bin/python ml/verify_artifact.py  # strict check: needs the exact training Python 3.14.7
```

Tests now live in each app's `tests/` folder. See the [testing guide](docs/testing.md)
for focused commands. The Django suite uses a temporary file-backed SQLite database, including
checks with competing database connections. The artifact verifier checks the
saved model and reload examples without retraining it.

To check the rehearsal fixtures without starting a server or entering passwords:

```bash
kitlab/venv/bin/python scripts/demo.py check
```

Recommended Add-ons uses the saved classifier for eligible returning customers,
with fallback for new customers or model failure. Extras remain optional and stock
is rechecked. To demonstrate trained ranking, use the recommendation setup in
[Demo accounts](docs/demo-accounts.md); fallback alone does not verify model loading.

## 5. Understand the code and business rules

Start with the [Simple code guide](docs/code-guide.md) for the folders and data flow,
and the [ML guide](ml/README.md) for model inputs, synthetic data, evaluation and limits.

Current rental behaviour includes inclusive rental dates, pickup from 09:00 and
return by 18:00 Singapore time. Extensions close strictly before 17:00 on the current
return day. Partners inspect the whole kit, then explicitly complete the rental;
completion records earnings once. Damage puts equipment into maintenance without
removing future reservations.

The code guide maps user stories to views, forms, services, records and screens.
Detailed contracts record decisions and evidence from individual increments.
Dated test counts and pending-work statements describe those increments; use the
current source and rerun the checks above for the present checkout.

| Area | Supporting reference |
| --- | --- |
| Catalogue and shared availability | [Catalogue contract](docs/day3-day4-contract.md) |
| Booking, accepted terms and conflict protection | [Booking contract](docs/day5-booking-contract.md) |
| Cancellation and refunds | [Cancellation contract](docs/day6-cancellation-contract.md) |
| Same-unit extensions | [Extension contract](docs/day7-extension-contract.md) |
| Optional recommendations | [Suggestions contract](docs/day8-recommendations-contract.md), [Model ranker contract](docs/ml01-ranker-contract.md) |
| Support and employee cancellation | [Support contract](docs/day9-support-contract.md), [Employee cancellation contract](docs/day9-employee-cancellation-contract.md) |
| Platform and completion earnings | [Platform contract](docs/day7-day8-platform-contract.md) |
| Calendar navigation | [Calendar review](docs/calendar-navigation-review.md) |

## Submission preparation

This README describes the development checkout. The final group report, video,
submission README and ZIP need the team's separate review. Verify the actual
extracted submission ZIP using its own setup instructions before release.
Required personal contact details and private credentials must stay out of public
Git history. See [kitlab/readme.txt](kitlab/readme.txt) for the plain-text run guide.
