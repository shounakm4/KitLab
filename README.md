# KitLab

An event equipment rental platform built for the **IS2108 AY2026/27 Semester 1 project, Group PP01**.

Customers rent event kits and optional extras from partner shops. Partners manage their catalogue, physical equipment and rentals. Platform employees review businesses, moderate listings and oversee bookings and financial records.

**[Watch our demonstration video](https://youtu.be/sKMeRmr9YQs)**

All payments, refunds, earnings and prepared rental histories are fictional or simulated.

## Contents

- [Team](#team)
- [Features](#features)
- [Requirements](#requirements)
- [Install and run](#install-and-run)
- [Demo accounts and navigation](#demo-accounts-and-navigation)
- [Suggested walkthrough](#suggested-walkthrough)
- [Machine learning](#machine-learning)
- [Checks and troubleshooting](#checks-and-troubleshooting)
- [Project structure](#project-structure)

## Team

| Member | Role |
| --- | --- |
| Mirji Shounak Dhananjay | Group leader |
| Danial-Zanefy Bin Azman | Group member |
| Devireddy Poorvek Reddy | Group member |

The coursework setup guide and group details are in [kitlab/readme.txt](kitlab/readme.txt).

## Features

| Role | Main workflows |
| --- | --- |
| Customer | Browse and filter kits, check rental availability, review optional add-ons, book, track rentals, extend collected rentals and request support or refunds |
| Shop partner | Manage listings and physical units, prepare bookings, record collection, inspect whole-kit returns, complete rentals, manage maintenance, resolve support and approve eligible refunds |
| Platform employee | Review partner applications, moderate listings, inspect marketplace bookings and review payments, refunds and completed earnings |

The application uses Django templates, plain CSS and limited JavaScript, with SQLite and Django ORM models. A saved logistic regression classifier ranks optional add-ons for eligible returning customers.

## Requirements

- **Python 3.12 or newer**, as specified in the application setup guide. The previously verified environment used **Python 3.14.7**.
- Internet access to install the pinned packages in [kitlab/requirements.txt](kitlab/requirements.txt).
- A terminal and web browser. No separate database server or payment account is needed.

The model and demo catalogue are bundled inside the Django project. Keep the supplied project files together. Setup loads the existing model and does not retrain it.

## Install and run

Start in the repository root, the folder containing this README and `kitlab/`.

### 1. Create and activate a virtual environment

**macOS / Linux**

```bash
cd kitlab
python3 --version
python3 -m venv venv
source venv/bin/activate
```

**Windows PowerShell**

```powershell
cd kitlab
py --version
py -m venv venv
.\venv\Scripts\Activate.ps1
```

Confirm your Python version meets the requirement above. **Run the remaining setup commands from inside `kitlab/`, with the virtual environment active.**

### 2. Install dependencies and prepare the database

```bash
python -m pip install -r requirements.txt
python kitlabproj/manage.py check
python kitlabproj/manage.py migrate
```

### 3. Load the demonstration data

Run these commands in order:

```bash
python kitlabproj/manage.py load_demo_data
python kitlabproj/manage.py setup_demo_accounts
python kitlabproj/manage.py load_recommendation_demo
```

The first command creates the fictional catalogue. The second prepares the eight demo logins. The third creates fictional Completed rental histories and verifies trained recommendations, printing `source=ranker` with example kit URLs.

The catalogue loader alone does not set usable login passwords. Recommendation setup does not train a new model.

To add 30 further fictional shops and their kits, optionally run:

```bash
python kitlabproj/manage.py load_business_catalogue
```

This imports catalogue records, not the offline training rental histories.

### 4. Start the website

```bash
python kitlabproj/manage.py runserver
```

Open **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)**. Keep the terminal open while using the site. Press **Ctrl-C** to stop the server.

For later sessions, activate the same environment and run the server command again from `kitlab/`. The local database retains your changes. Run `migrate` again after pulling new migrations. Use `deactivate` to leave the virtual environment.

## Demo accounts and navigation

All eight fictional accounts use the password **`password`**.

| Username | Role or prepared example |
| --- | --- |
| `customer_demo1` | Customer with lighting-focused history |
| `customer_demo2` | Customer with audio-focused history |
| `customer_demo3` | New customer using fallback recommendations |
| `partner_demo1` | Bright Events shop partner |
| `partner_demo2` | Party Pals shop partner |
| `partner_demo3` | SoundSpace shop partner |
| `employee_demo1` | Platform employee |
| `employee_demo2` | Platform employee |

| Page | Local URL |
| --- | --- |
| Storefront | [Browse kits](http://127.0.0.1:8000/) |
| Sign in | [Account login](http://127.0.0.1:8000/accounts/login/) |
| Account workspace | [My account](http://127.0.0.1:8000/accounts/) |
| Partner portal | [Partner workspace](http://127.0.0.1:8000/partner/) |
| Employee workspace | [Employee workspace](http://127.0.0.1:8000/employee/) |

Sign in using an account matching the workspace. Public registration does not grant employee privileges. Sign out before changing roles, or use separate browser profiles to keep different roles signed in.

## Suggested walkthrough

1. **Customer:** Sign in as `customer_demo1`, browse kits and select available dates. Review optional recommendations, update the quote and confirm a booking. Open the booking to view accepted terms or request support.
2. **Partner:** Sign in as the owner of the booked kit's shop. Explore catalogue and stock management, booking preparation, collection and returns. Inspect the entire returned kit, then explicitly complete the rental to record earnings.
3. **Employee:** Sign in as `employee_demo1`. Explore partner review, listing moderation, booking oversight and finance. Shop partners handle support resolution and refund approvals.
4. **Recommendations:** Compare `customer_demo1` and `customer_demo2` on the same Presentation Kit and dates. Use the verified URLs printed by `load_recommendation_demo`. Sign in as `customer_demo3` to see the new-customer fallback.

### Rental dates and refunds

- Rental timing follows **Singapore time**. New bookings start tomorrow or later.
- Collection opens at **09:00 on the start date**. Equipment is due back at **18:00 on the end date**.
- Extension requests close strictly before **17:00 on the current end date**. Only collected, unreturned rentals can be extended.
- Future bookings cannot be collected immediately. Collection becomes available from their start date.
- Submitting a cancellation request leaves the booking and reserved stock unchanged. The owning partner must approve an eligible full refund. Resolving the support case is a separate action.

## Machine learning

The trusted joblib model is bundled in [`kitlab/kitlabproj/ml_artifacts/ml01-v1/`](kitlab/kitlabproj/ml_artifacts/ml01-v1/).

For eligible returning customers, the classifier uses earlier Completed rental choices to rank optional extras. Suggestions remain optional, and the application checks stock availability. Guests, customers without completed history and model failures use fallback suggestions.

On first model use, the application verifies the artifact and reload-example hashes and checks that the model reproduces the saved example scores. If loading or verification fails, the site continues with fallback suggestions and logs the problem in the server terminal.

The training data is fictional. Model scores rank candidates and do not establish real customer demand or revenue uplift.

## Checks and troubleshooting

From `kitlab/`, with the virtual environment active:

```bash
python -m pip check
python kitlabproj/manage.py check
python kitlabproj/manage.py migrate --check
python kitlabproj/manage.py makemigrations --check --dry-run
```

To run the application tests:

```bash
python kitlabproj/manage.py test accounts inventory storefront --settings=kitlabproj.test_settings --noinput
```

| Problem | What to check |
| --- | --- |
| Missing Django or another package | Activate the environment and install `requirements.txt`. |
| Cannot find `manage.py` or the requirements | Run the setup commands from `kitlab/`. |
| Missing database tables | Stop the server, run `migrate`, then restart. |
| Empty catalogue or failed demo login | Run `load_demo_data`, then `setup_demo_accounts`. |
| Only fallback recommendations appear | Run `load_recommendation_demo` and inspect the server output. Keep the bundled model files and pinned dependencies together. |
| Port 8000 is occupied | Run `python kitlabproj/manage.py runserver 8001` and open `http://127.0.0.1:8001/`. |
| PowerShell blocks activation | Replace `python` in subsequent commands with `.\venv\Scripts\python.exe`. |

## Project structure

```text
KitLab/
├── README.md
├── kitlab/
│   ├── readme.txt
│   ├── requirements.txt
│   └── kitlabproj/
│       ├── manage.py
│       ├── kitlabproj/       # Settings and root URL configuration
│       ├── accounts/         # Registration, roles and employee workflows
│       ├── inventory/        # Partner catalogue, stock and rental operations
│       ├── storefront/       # Customer bookings and recommendations
│       ├── templates/       # Django page templates
│       ├── static/          # CSS and limited JavaScript
│       ├── ml_artifacts/    # Saved model, metadata and evaluation
│       └── demo_data/       # Bundled fictional catalogue
├── ml/                     # Offline model preparation and verification scripts
└── data/                   # Offline fictional training data
```

For the plain-text coursework setup guide, see [kitlab/readme.txt](kitlab/readme.txt).
