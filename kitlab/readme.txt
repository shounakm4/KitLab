KitLab - local setup and demonstration
Updated 3 November 2026

KitLab is an IS2108 event equipment rental marketplace for customers, partner
shops and platform employees. All payments, refunds and earnings are simulated.
This is the development run guide. The final submission copy still needs the
assigned group number, required member/contact details, designated leader and
reviewed YouTube demonstration link. Keep personal contact details and private
credentials out of public Git history.

1. Requirements and folder layout

Use exactly Python 3.14.7 to match the supplied recommendation model. Check:
  python3.14 --version

Run ALL commands below from the repository root, one level above this file.
That root contains README.md, kitlab/, ml/, data/, scripts/ and docs/.
Keep these folders together when copying the source:
  kitlab/requirements.txt          Pinned application and ML dependencies
  kitlab/kitlabproj/manage.py       Django management entry point
  kitlab/kitlabproj/kitlabproj/     Settings and root URLs
  kitlab/kitlabproj/accounts/       Accounts and employee workspace
  kitlab/kitlabproj/inventory/      Catalogue, physical units and partner operations
  kitlab/kitlabproj/storefront/     Quotes, bookings, money and recommendations
  ml/artifacts/ml01-v1/            Trusted saved model and metadata
  data/raw/ml01-v1/                Fictional offline dataset and manifest
  scripts/                        Disposable customer and partner rehearsals

The commands use macOS/Linux executable paths. On Windows use the virtual
environment's Scripts/python.exe equivalent. A new environment must use the
correct Python version; an existing environment does not upgrade automatically.

2. Install and start

  python3.14 -m venv kitlab/venv
  kitlab/venv/bin/python -m pip install -r kitlab/requirements.txt
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py runserver

Open http://127.0.0.1:8000/ and stop the server with Ctrl-C.
Run migrate again after receiving new migrations. The database is local and
ignored by Git. load_demo_data adds fictional shops, kits, units and a dated stock
reservation while retaining existing demo records. It creates no usable passwords.

requirements.txt includes ../ml/requirements.txt, so retain the root ml/ directory.
Installation loads no model during pip and does not train or regenerate one.
The running application uses only the supplied trusted local joblib artifact;
never replace it with an untrusted downloaded/uploaded model. The raw CSV dataset
is for offline reproducibility and is not automatically imported into Django.

3. Accounts and starting pages

New customers can register through the application and sign in at:
  /accounts/register/
  /accounts/login/

Partner applicants use /accounts/partner/apply/. Applications start Pending;
employees review them and approved shops may publish eligible packages.
Owners can sign in through /accounts/login/ or /partner/login/.

For shared fictional team accounts, follow docs/demo-accounts.md at the root.
It lists the agreed usernames and setup_demo_accounts command, which requires
the team's private credentials JSON. Obtain that file privately from the team;
do not store it in the repository. Loading the catalogue alone does not enable
shared-account passwords. That guide also explains load_recommendation_demo for
returning-customer histories and comparison with new-customer fallback.

Role starting pages:
  Customer: / and /accounts/ for catalogue and own bookings
  Partner: /partner/ and /partner/bookings/ for own stock and rental operations
  Employee: /employee/ for partner approval, moderation, booking oversight,
            support and finance

Employee business access requires the trusted Platform employees group.
Public registration cannot grant employee access; is_staff alone does not grant
this business role. Use the documented shared-account setup for employee demos.

4. Current rental behaviour

Customers choose a published kit, dates and allowed same-shop optional extras,
review a server-calculated quote and explicitly confirm simulated checkout.
Quotes reserve nothing. Confirmation rechecks stock and accepted terms, saves
exact physical-unit allocations and one payment together. Repeated submissions
do not create duplicate purchases. Changed quotes require another review.

Rental days include both endpoints in Asia/Singapore. Pickup starts at 09:00;
return is due by 18:00. Eligible customer cancellation is before 09:00 on the
start day with a full simulated refund. A Collected rental can be extended
strictly before 17:00 on its current return day, subject to the same exact units
being available. Extensions retain the accepted daily rate and commission.

Partners check packing and record collection in the permitted window. Returns
inspect every allocated item together as Good or Damaged; damage requires notes.
Missing items prevent the whole-kit return. After inspection, the partner must
explicitly complete the rental. /partner/earnings/ shows only that shop's accepted
gross, commission and partner amount. Completion records earnings once.
Damage puts units into Maintenance and flags affected future bookings. Repair
restores Active without deleting the original reservations or inspection history.

Customers submit support from their booking detail and see employee replies.
Employees use /employee/support/; resolving support changes no stock or money.
Eligible reasoned employee cancellation is a separate booking-oversight action.

Recommended Add-ons ranks up to three eligible extras using the supplied trained
classifier for supported returning customers. New customers or model failures use
fallback. Extras remain optional; adding one rechecks combined stock and totals.
To demonstrate trained scoring, use the recommendation fixtures and model verifier;
a working fallback alone is not proof that the saved model loaded.

5. Guided demonstrations with disposable data

After installing dependencies, run ONE rehearsal from the repository root:

Customer (default http://127.0.0.1:8012/):
  kitlab/venv/bin/python scripts/customer_demo.py
  Guide: docs/day11-customer-demo.md

Partner (default http://127.0.0.1:8015/):
  kitlab/venv/bin/python scripts/partner_demo.py
  Guide: docs/day11-day12-partner-readiness.md

Each script creates/checks a fresh temporary database and privately prompts for
a rehearsal password. Use its printed account names, dates, booking references
and links. Neither script opens or resets the normal working database. The two
rehearsals use separate databases and accounts. Stop with Ctrl-C and rerun for
fresh examples. The partner guide includes Day 13-15 checks and recording cues.

For automated preparation without passwords or a server:
  kitlab/venv/bin/python scripts/customer_demo.py --prepare-only
  kitlab/venv/bin/python scripts/partner_demo.py --prepare-only

6. Verification

Run from the repository root:
  kitlab/venv/bin/python -m pip check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate --check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory storefront accounts --settings=kitlabproj.test_settings --noinput
  kitlab/venv/bin/python -m unittest discover -s ml -p test_features.py
  kitlab/venv/bin/python ml/verify_artifact.py

The Django test profile uses a fresh temporary file-backed SQLite database for
independent-connection race checks. The working database is not seeded by tests.
The artifact verifier checks exact versions and saved scoring examples without
retraining. Only claim checks actually run on the checkout being reviewed.

Optional developer calendar checks, if Node.js 18+ is already available:
  node --test scripts/test_calendar_navigation.cjs
Node.js is not required to run KitLab. The existing calendar JavaScript has an
ordinary form-navigation fallback; no frontend package installation is required.

7. Troubleshooting and supporting references

If a model version check fails, confirm Python 3.14.7 and reinstall the pinned
requirements in the correct environment; do not bypass the verifier. Restart the
server after a reviewed artifact change. Model failure falls back while normal
booking continues.
If login fails after catalogue seeding, use shared-account setup or the disposable
rehearsal password. Do not hard-code passwords or grant employee roles publicly.
If a demo port is occupied, pass --port 8016 (or another free port) to its script.

See README.md for the main navigation guide and docs/code-guide.md for data flow.
Current contract references at the repository root:
  docs/day5-booking-contract.md          Checkout and SQLite conflict protection
  docs/day6-cancellation-contract.md     Cancellation/refunds
  docs/day7-extension-contract.md        17:00 extension cutoff
  docs/day7-day8-platform-contract.md    Platform support and completion earnings
  docs/ml01-ranker-contract.md          Trained recommendation interface
  docs/day11-day12-partner-readiness.md  Partner rehearsal, evidence and release checks
  ml/README.md                         Synthetic data, model results and limits

Dated contracts preserve historical increment evidence. Their old test counts or
pending-work notes do not replace verification of the current release. Before
submission, extract the actual final ZIP in a fresh location and follow its own
instructions. Confirm that source, report, readme and accessible <=15-minute team
video agree; group review and submission receipt remain separate human steps.
