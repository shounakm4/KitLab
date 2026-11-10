# Simple fictional demo accounts

Every account below uses password **password**. These are fictional coursework
credentials, intentionally simple for local testing.

| Username | Role / use |
| --- | --- |
| employee_demo1 | main platform employee |
| employee_demo2 | spare platform employee |
| customer_demo1 | lighting-focused Completed history |
| customer_demo2 | audio-focused Completed history |
| customer_demo3 | cold-start fallback |
| partner_demo1 | Bright Events owner |
| partner_demo2 | Party Pals owner |
| partner_demo3 | SoundSpace owner |

The optional full-catalogue import adds 30 more fictional partner owners:
**business_demo01** to **business_demo30**, also with password **password**.
These are separate from the eight core accounts. load_business_catalogue creates
them on first import and preserves their passwords on rerun; setup_demo_accounts
continues to manage only the eight core accounts.

## Normal local database

From app/, after installation and migrations:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
kitlab/venv/bin/python kitlab/kitlabproj/manage.py setup_demo_accounts
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_recommendation_demo
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_business_catalogue
kitlab/venv/bin/python kitlab/kitlabproj/manage.py runserver
```

Account setup creates or updates only these eight fictional logins. Legacy
kitlab_demo_* usernames are renamed in place: user IDs, shops, roles and rental
history stay linked. If old and new names both exist, setup stops rather than
merging them. Exact roles/ownership are checked, staff/superuser accounts are refused,
and an existing unprivileged account is not promoted to employee.

The simple-password exception is confined to this named demo setup. Normal public
registration still uses Django password validation. Reruns preserve matching hashes;
default setup deliberately changes these fictional passwords to password if needed.
The catalogue loader alone does not set usable login passwords.

Customers/employees: /accounts/login/. Partners may use /partner/login/.
Custom employee workspace: /employee/. Demo shops are already approved; prepare
a new applicant for approval testing, or use the disposable employee scenario.

## Disposable presentation

```bash
kitlab/venv/bin/python scripts/demo.py employee
```

No private JSON is needed. This prepares all eight simple accounts, a Pending
application, spare listing, cancellable Confirmed booking and actual ML histories
in a separate temporary database. The working database is untouched.
See [demo-guide.md](demo-guide.md) for customer/partner commands and handoffs.

Optional --credentials accepts a JSON accounts list with username/password/role
for exactly the eight new names. Custom mode refuses to reset a differing existing
usable password. Passwords other than the explicit demo password are validated.

## ML history

load_recommendation_demo adds eight labelled V2 Completed Presentation Kit rentals:
four lighting choices for customer_demo1 and four microphone/screen/cable choices
for customer_demo2. Older V1 history remains. Six kits receive eight eligible same-shop
extras; customer_demo3 stays cold-start unless separately given completed rentals.

Use the same printed Presentation Kit/date URL for both returning customers. Setup
requires real source=ranker and different subsets; exact items can vary with prices,
stock and history. Customers explicitly Add to booking and review the updated quote;
no automatic cart filling, live training or real payment occurs. Fictional history
contributes simulated finance records. Reruns retain fixtures and stop on conflicts.
