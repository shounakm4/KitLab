# KitLab demo guide

## Current role responsibilities

Customers browse, book, extend collected rentals and submit support or refund
requests. The booking shop's partner resolves support and approves refunds.
Employees review partner applications, moderate listings and inspect bookings and
financial records. Employee support and refund approval URLs deny access.

A customer cancellation request leaves its Confirmed booking, payment and stock
reservation unchanged. The owning partner confirms one full refund with a reason.
Collected or Completed rentals cannot be cancelled through this action. Resolve
the support case separately to record the partner's final explanation.

All financial records are local coursework ledger entries; there is no bank or
card integration. The interface labels recorded payments as completed.

## Shared three presenter rehearsal

From the repository root, after the README installation:

```bash
kitlab/venv/bin/python scripts/team_demo.py
```

This prepares and verifies one disposable database, then starts:

| Presenter role | URL | Prepared account |
| --- | --- | --- |
| Customer | http://127.0.0.1:8012/ | customer_demo1 |
| Bright Events partner | http://127.0.0.1:8015/partner/ | partner_demo1 |
| SoundSpace partner | http://127.0.0.1:8015/partner/ | partner_demo3 |
| Employee | http://127.0.0.1:8018/employee/ | employee_demo1 |

Prepared passwords are `password`. Each port has different session and CSRF cookie
names, so roles can stay signed in in the same browser. All ports share the same
database: refresh after another person saves. The pages do not refresh automatically.
The localhost addresses work on the machine running the servers.

The terminal prints the generated database folder and `team-manifest.json` with
current dates, references and routes. Do not commit these temporary files. A new
run creates new examples and references, including fictional historical rentals.
It does not touch the normal working database or automatically clear recording data.
Stop the launcher with Ctrl-C to stop all three servers.

Follow [the 13 minute recording script](team-presentation-script.md). Use one main
rental through collection, extension, return and completion, and a separate future
booking for refunds. Use actual amounts and references from the current take.

## Partner support and refund approval

1. Customer opens Get booking support and submits a new request. For an eligible
   future booking, Request cancellation and refund creates an Open refund request.
2. The owning partner opens Partner portal, Booking support and the new case.
   Other shops cannot see or resolve it.
3. For a question, enter an answer and Send response and resolve. For a refund,
   Review cancellation and full refund, enter a reason and confirm the full refund.
4. Resolve the refund support case with its outcome. Refresh as the customer to
   show the reply and recorded refund. Support replies alone move no stock or money.
5. Employees can inspect the financial results but cannot approve either action.

## Dates and collection

The default clock is real Singapore time. Customer checkout starts tomorrow or
later. Collect during 09:00 on the start day through 18:00 on the return day.
Extensions close strictly before 17:00 on the current end day; return is due at 18:00.

For a staged rehearsal clock, place `demo-runtime.json` beside the generated
`demo.sqlite3`, for example:

```json
{"clock_start": "2026-11-12T10:00:00+08:00"}
```

The clock advances from this file's modification time. Restart each role server
against the same existing database with the internal launcher arguments:

```bash
kitlab/venv/bin/python scripts/team_demo.py --serve /absolute/demo/folder/demo.sqlite3 --port 8012
kitlab/venv/bin/python scripts/team_demo.py --serve /absolute/demo/folder/demo.sqlite3 --port 8015
kitlab/venv/bin/python scripts/team_demo.py --serve /absolute/demo/folder/demo.sqlite3 --port 8018
```

Remove `clock_start` and restart all three to restore actual time. These overrides
apply only to the explicitly selected demo server processes. Do not change the
computer clock. A staged date is rehearsal data, not proof of real elapsed days.

## Independent scenarios

The older separate scenarios remain available:

```bash
kitlab/venv/bin/python scripts/demo.py customer
kitlab/venv/bin/python scripts/demo.py partner
kitlab/venv/bin/python scripts/demo.py employee
```

These use separate databases and do not sync records. Use isolated browser profiles
for these older commands because their login cookies are shared across ports.
The employee scenario also prepares a cancellation example that its shop partner
must approve. Read the manifest for its route and reference.

To verify all independent preparations without starting servers:

```bash
kitlab/venv/bin/python scripts/demo.py check
```

The shared scenario can also be checked with `scripts/team_demo.py --prepare-only`
when the three default ports are free. Check actions roll back to their prepared
state. Manual recordings change state; use a fresh preparation for a new take.

## Recommendations and optional catalogue

The employee and shared preparations include verified Completed histories for
customer_demo1 and customer_demo2, with different trained subsets on identical
Presentation Kit dates. customer_demo3 has no Completed history and uses fallback.
Add to booking only updates the quote. No model retraining occurs during setup.
Held-out top-three precision is about 30.2 percent versus 29.3 percent for popularity
on fictional data; this is not overall accuracy or demonstrated sales uplift.
Deleting rental histories removes the returning-customer personalisation examples.

The optional `load_business_catalogue` management command adds the 30 fictional
businesses described in the README. It is not part of the default rehearsal and
does not import the offline training rental histories.
