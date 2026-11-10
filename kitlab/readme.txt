KitLab - local setup and demonstration
Updated 10 November 2026
Current source: ../README.md; demo: ../docs/demo-guide.md; code: ../docs/code-guide.md

All payments, refunds, earnings and seeded histories are fictional/simulated.
The final submission still needs group/member/contact details, designated leader
and the reviewed YouTube link. This is the development setup guide.

1. Install from the repository root (app/)

Use Python 3.14.7; the saved recommendation model checks exact runtime/package pins.
  python3.14 -m venv kitlab/venv
  kitlab/venv/bin/python -m pip install -r kitlab/requirements.txt
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py setup_demo_accounts
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_recommendation_demo
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_business_catalogue
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py runserver
Open http://127.0.0.1:8000/.

2. Simple fictional test accounts - all passwords: password

employee_demo1, employee_demo2              platform employees
customer_demo1                            lighting-focused history
customer_demo2                            audio-focused history
customer_demo3                            cold-start fallback
partner_demo1                             Bright Events
partner_demo2                             Party Pals
partner_demo3                             SoundSpace

Customers/employees: /accounts/login/; partners may also use /partner/login/.
Employee workspace: /employee/. Public registration cannot grant employee privileges.
The simple password exception is limited to named demo accounts, not registration.
Old kitlab_demo_* names are renamed while preserving IDs and linked records.

Additional CSV businesses: business_demo01 to business_demo30, password password.
The import adds 30 shops, 120 kits, 300 extras and 4,655 physical units. Reruns skip
existing imported shops rather than resetting records. Raw rental history stays offline.

3. Disposable recording scenarios - no password prompt or private JSON needed

Run each in its own terminal:
  kitlab/venv/bin/python scripts/demo.py customer
  kitlab/venv/bin/python scripts/demo.py partner
  kitlab/venv/bin/python scripts/demo.py employee
Ports: 8012, 8015, 8018. Each uses a separate temporary database and prints its
active account names, references, dates and routes. Password: password.
Use separate browser profiles for roles/servers; localhost cookies span ports.
Stop with Ctrl-C. Rerun for fresh data. The working database is not reset.
The partner rental starts already Collected; prepare live collection separately.

4. Verification

  kitlab/venv/bin/python scripts/demo.py check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run
  kitlab/venv/bin/python kitlab/kitlabproj/manage.py test accounts inventory storefront --settings=kitlabproj.test_settings --noinput
  kitlab/venv/bin/python ml/verify_artifact.py
See ../docs/testing.md for focused tests, offline ML and calendar checks.

5. Important behaviour

Inclusive Singapore rental dates; new starts tomorrow or later. Collection starts
09:00 on the start day, return is due 18:00 on the end day. Extensions close strictly
before 17:00 on the current end day. Physical inspection and financial completion
are separate. Damage causes Maintenance without automatic replacement or a fee.
ML uses earlier Completed choices and optional same-shop, stock-checked extras;
fallback is not proof of trained ranking. Raw CSVs are not website fixtures.

Keep ml/ beside kitlab/; requirements include ../ml/requirements.txt. Models load
from ml/artifacts/ml01-v1/. Test packages sit within each feature app's tests/.
Exclude Git, virtual environments and working databases from final submission.
Verify the actual extracted ZIP and all-member recording before release.
