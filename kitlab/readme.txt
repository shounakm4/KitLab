KitLab local development

Imported from Danial's committed Django foundation and storefront sketches.
This is a development readme; formal submission details remain to be supplied.

Layout
  venv/                        Local Python virtual environment (ignored)
  kitlab/requirements.txt     Committed dependency versions
  kitlab/kitlabproj/manage.py Django management entry point
  kitlab/kitlabproj/kitlabproj/ Settings package
  kitlab/kitlabproj/storefront/ Customer catalogue, quotes and booking prototype
  kitlab/kitlabproj/inventory/  PAR02 shop/type/unit management

Setup (from the repository root; Python 3.13)
  python3.13 -m venv venv
  venv/bin/python -m pip install -r kitlab/requirements.txt
  venv/bin/python kitlab/kitlabproj/manage.py check
  venv/bin/python kitlab/kitlabproj/manage.py migrate
  venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
  venv/bin/python kitlab/kitlabproj/manage.py runserver

Open http://127.0.0.1:8000/ after starting the server.
The database is local and ignored. load_demo_data adds fictional records without
resetting existing data. The catalogue, calendar and quote now read the database.
Customer booking confirmation and payments are not implemented yet.
The development server is for local use.

PAR02 partner inventory
  Open /partner/ after starting the server.
  Local migrations have been applied; a new checkout must run migrate above.
  load_demo_data creates dedicated fictional shop/owner records. Demo accounts
  have unusable passwords until a trusted local developer sets one explicitly.
  The automated tests and browser review used separate temporary databases.

Until the shared registration/application flow exists, a trusted developer can
create a local owner/shop through Django shell (not public registration).
Do not use real passwords in source files, shell commands or Git history.

  venv/bin/python kitlab/kitlabproj/manage.py shell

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
trusted setup will be replaced by Poorvek's application/account flow.

Checks (from repository root)
  venv/bin/python kitlab/kitlabproj/manage.py test inventory
  venv/bin/python kitlab/kitlabproj/manage.py check
  venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run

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
  venv/bin/python kitlab/kitlabproj/manage.py test inventory kitlabproj.accounts

Local check on Poorvek's machine: Python 3.14.7, pinned Django 5.2.18.
Python 3.13 team-runtime parity remains to be checked on a machine with 3.13.
No new schema migration or dependency was introduced by the account increment.
