# KitLab

KitLab is a B2B2C event equipment rental marketplace for the IS2108 project.
Customers book kits and optional extras; partner shops manage equipment and rentals;
platform employees manage approvals, support and financial oversight.

Built with Python 3.14.7, Django 5.2, SQLite, server-rendered HTML and plain CSS.
Team: Shounak, Danial and Poorvek. Payments and earnings are simulated.

## 1. Install and start locally

Use **Python 3.14.7**. The supplied recommendation model checks the exact Python
and package versions. Run every command below from the repository root: the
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

Keep `ml/` beside `kitlab/`: the application requirements include `ml/requirements.txt`
and the application loads the supplied trusted model from `ml/artifacts/ml01-v1/`.
Installation does not train a model. Keep `data/raw/ml01-v1/` for the reproducible
offline dataset. The CSV files are not automatically imported into Django.

## 2. Sign in or prepare demo accounts

For a new customer, choose Register in the application. Partners can apply through
[the partner application page](http://127.0.0.1:8000/accounts/partner/apply/).
Employee access is assigned through trusted local setup; public registration does
not grant it.

For the team's shared fictional accounts, follow [Demo accounts](docs/demo-accounts.md).
That guide explains the private credentials file, roles and optional recommendation
history setup. Obtain the private account file from the team; passwords are not
stored in this repository. The catalogue loader alone does not enable these logins.

After signing in:

| Role | Starting page | Main tasks |
| --- | --- | --- |
| Customer | `/` and `/accounts/` | Browse kits, review quotes, book and manage own rentals |
| Partner | `/partner/` | Manage own catalogue, packing, collection, returns, maintenance and earnings |
| Platform employee | `/employee/` | Review partners/listings, oversee bookings, respond to support and inspect money records |

## 3. Rehearse with disposable data

For a guided demonstration, use either script below after installing dependencies.
Each script creates and checks its own new temporary database, prompts privately
for a rehearsal password, then starts a local server. It never opens or resets
the normal working database. Follow the printed account names, dates and links.

**Customer journey** — catalogue, quote, stock conflict, booking, cancellation,
extension and support:

```bash
kitlab/venv/bin/python scripts/customer_demo.py
```

Open the printed address (default port 8012) and follow the
[Customer rehearsal guide](docs/day11-customer-demo.md).

**Partner journey** — exact allocated units, extension conflict, whole-kit damage
inspection, explicit completion, earnings and repair:

```bash
kitlab/venv/bin/python scripts/partner_demo.py
```

Open the printed address (default port 8015) and follow the
[Partner rehearsal guide](docs/day11-day12-partner-readiness.md).

Stop either server with Ctrl-C. Rerun its script for fresh examples and dates.
The two rehearsals use separate databases; their accounts and booking references
are specific to the script that printed them. These routes support preparation;
they do not establish all-member rehearsal or final submission approval.

## 4. Verify your setup

Run these checks from the repository root:

```bash
kitlab/venv/bin/python -m pip check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run
kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate --check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory storefront accounts --settings=kitlabproj.test_settings --noinput
kitlab/venv/bin/python ml/verify_artifact.py
```

The Django suite uses a separate temporary file-backed SQLite database, including
checks with competing database connections. The artifact verifier checks the
saved model and reload examples without retraining it.

To check the rehearsal fixtures without starting a server or entering passwords:

```bash
kitlab/venv/bin/python scripts/customer_demo.py --prepare-only
kitlab/venv/bin/python scripts/partner_demo.py --prepare-only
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
