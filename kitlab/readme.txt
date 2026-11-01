KitLab local development

Imported from Danial's committed Django foundation and storefront sketches.
This is a development readme; formal submission details remain to be supplied.

Layout
  kitlab/venv/                 Local Python virtual environment (ignored)
  kitlab/requirements.txt     Committed dependency versions
  kitlab/kitlabproj/manage.py Django management entry point
  kitlab/kitlabproj/kitlabproj/ Settings package
  kitlab/kitlabproj/storefront/ Customer catalogue, quotes and own bookings
  kitlab/kitlabproj/inventory/  PAR02 shop/type/unit management

Setup (from the repository root; Python 3.14.7)
  python3.14 -m venv kitlab/venv
  kitlab/venv/bin/python -m pip install -r kitlab/requirements.txt
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py runserver

Open http://127.0.0.1:8000/ after starting the server.
The database is local and ignored. load_demo_data adds fictional records without
resetting existing data. The catalogue, calendar and quote now read the database.
Customer confirmation now saves accepted terms, exact units and one simulated
payment together. Sign in as a Customer to use checkout and My Bookings.
Eligible customer cancellation and full simulated refunds are implemented.
Collected-rental extensions are implemented with a strict 17:00 Singapore cutoff.
Completion earnings are implemented. After inspecting the whole kit, the partner
explicitly completes the rental from its packing page. /partner/earnings/ shows
only that shop's accepted gross, commission and partner amount. Repeated
completion does not create another earning, event or payment.
Booking support is available from each customer's booking detail, including
cancelled/completed history. Run migrate for storefront 0005 after pulling.
Customers submit a subject/description and see Open/Resolved status and replies.
Platform employees use /employee/support/ to respond and resolve a case once.
Support itself changes no rental, stock or money records. Eligible employee
cancellation is a separate reasoned action in employee booking oversight.
The development server is for local use.

Calendar month changes update the calendar in place when JavaScript is enabled,
keeping the current page position and rental choices. See docs/code-guide.md
and docs/calendar-navigation-review.md at the repository root for explanations.
Optional developer calendar checks (Node.js 18+; no packages to install):
  node --test scripts/test_calendar_navigation.cjs
Node.js is not required to run the Django application.

Day 11 isolated customer rehearsal (from the repository root)
  kitlab/venv/bin/python scripts/customer_demo.py
Choose a password for the fictional rehearsal accounts when prompted. The
script creates/checks a new temporary database and serves it on localhost:8012.
It never opens the working database. Its printed summary gives fresh dates,
booking references and routes. Rerun for a fresh rehearsal; stop with Ctrl-C.
Use --prepare-only to check the examples without passwords or a server.
See docs/day11-customer-demo.md for the four-minute customer route and screenshots.

Day 11 isolated partner rehearsal (from the repository root)
  kitlab/venv/bin/python scripts/partner_demo.py
Choose a local rehearsal password at the private prompt. The script checks a new
temporary database and starts localhost:8015. The summary lists the four roles,
booking links and fresh dates. Stop with Ctrl-C and rerun to reset the rehearsal.
Use --prepare-only for the same checks without passwords or a server.
See docs/day11-day12-partner-readiness.md for the extension, stock conflict,
whole-kit damage, completion/earnings and repair route, and regression checklist.
The working database is never opened or reset by either rehearsal script.

PAR02 partner inventory
  Open /partner/ after starting the server.
  Local migrations have been applied; a new checkout must run migrate above.
  load_demo_data creates dedicated fictional shop/owner records. Demo accounts
  have unusable passwords until a trusted local developer sets one explicitly.
  The automated tests and browser review used separate temporary databases.

Partner applicants can now register and submit their business at
/accounts/partner/apply/. A trusted developer can alternatively create an
isolated development fixture through Django shell (not an approval shortcut).
Do not use real passwords in source files, shell commands or Git history.

  kitlab/venv/bin/python kitlab/kitlabproj/manage.py shell

Then enter Python interactively, choosing your own local username/password:

  from django.contrib.auth import get_user_model
  from getpass import getpass
  from inventory.models import Shop
  owner = get_user_model().objects.create_user(username=input("Local username: "), password=getpass("Local password: "))
  shop = Shop.objects.create(owner=owner, name="My local shop", contact="Local business contact", description="Local test shop", collection_address="Local collection address", collection_area="Local area")
  exit()

The shop starts Pending. Sign in at /partner/login/. A linked owner may edit
inventory while pending, but this increment adds no publishing or booking flow.
Do not create a second Shop if your account is already linked to one. This
trusted setup is optional development scaffolding; the application/review
workflow is documented below.

Day 12 regression checks (from repository root)
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test --settings=kitlabproj.test_settings --noinput
The test_settings profile uses a new temporary file-backed SQLite database,
separate from the working database. The default settings instead use
test_db.sqlite3 beside manage.py. Django creates and removes the test database.
The file lets competing SQLite connections wait for the write lock during race tests.
Public signup rechecks email inside that same lock to prevent duplicate signups.
This protects the registration route; direct admin/ORM writes still use Django's
standard User model, which has no database-wide unique email constraint.

Checks (from repository root)
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run

Design sketch: docs/design/PAR02-relationship-sketch.html at repository root.
The shared check_availability service now checks active units and dated stock
reservations. Booking and UnitAllocation are the reservation foundation, not a
complete purchase/history workflow. See docs/day3-day4-contract.md at repo root.

ACC01 account increment (local work)
  /accounts/register/   Customer or partner-applicant registration
  /accounts/login/      Shared sign-in
  /accounts/            Account landing; owned shop / employee routing
  /accounts/logout/     CSRF-protected POST only
  /employee/            Trusted employee group entry, not operations yet

A partner applicant does not automatically own a shop. The existing trusted
owner/shop shell setup above remains a development bridge until PAR01 is built.
Existing /partner/login/ and /partner/logout/ remain supported.
Employee access requires active membership in the exact Django Group named
Platform employees, assigned by a trusted developer to an existing verified
account through Django shell. is_staff alone does not grant this business role.
Public registration accepts no employee role or approval field.

Account/ownership tests:
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory accounts

Local check on Poorvek's machine: Python 3.14.7, pinned Django 5.2.18.
Team runtime is now Python 3.14.7; the 29 October verification is recorded below.
No new schema migration or dependency was introduced by the account increment.

Day 5 customer confirmation
  Run migrate after pulling the new storefront 0002 migration.
  Restart runserver so the SQLite IMMEDIATE transaction setting is loaded.
  Sign in or register as a Customer, choose future free dates, Review quote,
  accept the terms and Confirm booking. My Bookings shows only your purchases.
  Demo owners/applicants cannot use customer checkout. Demo accounts still have
  unusable passwords until explicitly set locally.

  A review expires after 20 minutes. Changed prices or contents require another
  review. The request key survives failed-review refreshes; repeated confirmation
  returns the same booking without another simulated payment.

  Confirmation uses a short SQLite immediate transaction and a 10-second lock
  timeout. Do not add external network calls inside it. Allocation and money
  helpers must be called through the protected confirmation service.
  Read docs/day5-booking-contract.md before adding money/booking integrations.

  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test

  Tests include two separate connections competing for the final unit, injected
  rollback failures, ownership/role checks, price changes, CSRF and duplicates.

Day 6 customer cancellation
  Run migrate for storefront 0003 after pulling this increment.
  On an owned future Confirmed booking, choose Cancel booking. The review shows
  the full original simulated payment and the 09:00 start-day cutoff in Singapore.
  Accept the cancellation checkbox and submit. The original payment/allocations
  remain as history, while Cancelled status releases the stock and a Refund records
  the full reversal. Repeated cancellation cannot issue another refund.

  Read docs/day6-cancellation-contract.md for the shared service and money rules.
  All 136 project tests pass, including cutoff, role/ownership, rollback, duplicate
  and separate-connection stock/refund checks. Browser/mobile review is pending.


PAR01 minimal partner application/review (local feature branch)
  /accounts/partner/          Own application and decision history
  /accounts/partner/apply/    Initial application or rejected resubmission
  /employee/partners/        Employee list/status/shop-name filters
  /employee/partners/<id>/    Employee decision and historical details

Schema coordination:
  inventory/0004_partner_approval_history adds Shop.review_revision and
  ApprovalDecision. It was tested in temporary databases; on Poorvek's normal
  database it remains unapplied pending coordination/review with Shounak.
  Reconcile parallel inventory migrations before applying or merging.
  After that review, run migrate before serving this feature normally:
    kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate

Public submissions always start Pending against the signed-in applicant.
Employees need the trusted Platform employees group, cannot review their own
shop, and must record a reason. Rejected owners can correct/resubmit. Existing
shop edits invalidate older review forms. Decision state/history save together.
Catalogue publication now checks shop approval. Employee listing moderation
and booking oversight remain unimplemented.

Combined checks:
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory storefront accounts

27 October integration/readability update
  Partner review now follows inventory migration 0003 as
  0004_partner_approval_history. The normal database is not migrated by this
  update; coordinate 0004 with Shounak before applying reviewed migrations.
  Public catalogue/availability, booking confirmation and the initial simulated
  Payment helper now come from latest main. Reuse these services rather than
  introducing duplicate booking/payment models.
  The partner review resubmission uses ApplicationRevisionForm for integer
  validation; the existing state/revision/ownership checks remain in services.
  The shared environment location is now kitlab/venv; use the setup commands above.

Employee platform scope through Day 6 (current feature branch)
  /employee/listings/           Listing filters and inspection links
  /employee/listings/<id>/      Reasoned Hide/Restore and audit history
  /employee/bookings/           Shop/state/date/attention filters
  /employee/bookings/<ref>/     Accepted terms, allocations, events and money
  /employee/finance/            Simulated payments/refunds and reconciliation

Run the reviewed migration sequence before normal server use. Inventory 0005
adds Package.is_hidden and ListingModeration after the merged approval 0004.
Normal database migration was not performed by this feature increment; its tests
and browser checks used isolated temporary databases.

Keep platform hiding separate from owner publication. Public discovery and
availability/confirmation enforce it; existing bookings stay accessible. Owner
edits/publication save only their own fields so they cannot overwrite a hide.
See docs/platform-oversight-contract.md for shared functions and restrictions.

The financial pages reuse existing Payment/Refund and customer cancellation.
No duplicate financial state machine, real banking, arbitrary adjustment or
completion earnings are added. Employee cancellation/support remains later work.

Application structure
  kitlab/kitlabproj/accounts/    Accounts and employee pages
  kitlab/kitlabproj/inventory/   Shared stock and partner catalogue
  kitlab/kitlabproj/storefront/  Customer booking journey
  kitlab/kitlabproj/kitlabproj/  Project settings, root URLs, ASGI/WSGI

AccountsConfig registers the accounts app. Identity tables still come from
Django auth; moving account views/forms creates no account schema migration.
The shared templates/accounts/ directory and existing web addresses are retained.
Combined test label: inventory storefront accounts

Day 7 collected-rental extensions
  Run migrate for storefront 0004, which preserves original purchase totals/dates
  and adds RentalExtension plus separate Extension payments. Existing payments
  and refunds are retained. The current booking total includes accepted extra days.

  On an owned Collected booking, choose Extend rental before 17:00 Singapore time
  on its current return day. Review and accept the extra-day charge. Return is still
  by 18:00. Exact same units and the original daily rate/commission are preserved.
  Company collection/handover is Shounak's separate Day 7 work, not implemented
  by the customer extension step. Live bookings were not auto-marked Collected.

  All 240 tests pass. File-backed extension/stock races and a populated migration
  preservation check passed. Browser/mobile and human review remain pending.
  Shared details: docs/day7-extension-contract.md.


Python 3.14.7 standardisation - 29 October 2026
  Use exactly Python 3.14.7 for the reviewed model bundle; its verifier checks
  the full patch version. .python-version records this selection for tools that
  support that file. Check python3.14 --version before creating your venv.
  Existing venvs do not upgrade when a newer Python is installed. Recreate the
  local environment and reinstall requirements. Keep databases outside venv/.
  All commands above use kitlab/venv, regardless of shell activation.

  Reviewed ML dependencies (also included by current requirements.txt):
    kitlab/venv/bin/python -m pip install -r kitlab/requirements-ml.txt

  These pins match the merged trusted local model. The storefront now uses its
  ranker for eligible returning customers, with fallback for new customers or
  model failure. Installing packages does not train or regenerate the model.
  Load only the trusted local artifact. Older dated sections above describe
  earlier increments; use the current contracts for implemented behaviour.
  The complete Django suite uses a separate file-backed SQLite test database
  for independent-connection race checks; in-memory SQLite has different locks.
