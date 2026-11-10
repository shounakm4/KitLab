# Day 7 partner handover and whole-kit returns

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

28 October 2026. Shounak B. Implemented on shounak/partner-handover at the student's request. This increment covers collection and return recording plus derived equipment activity. It does not implement Day 8 financial completion.

## Whole-kit scope

The student replaced partial returns with one return of the entire kit and all accepted extras. Each allocated item still receives a Good or Damaged inspection and optional notes; damage requires notes. No subset of units can be saved as a return. The original planning documents remain unchanged and their partial-return criterion is superseded for this implementation by this direct instruction.

## Collection

POST /partner/bookings/<reference>/collect/ requires login, owning shop, CSRF and explicit handover confirmation. The business service reloads and authorizes the booking inside the existing SQLite IMMEDIATE transaction. Only a Confirmed customer purchase can start collection, from 09:00 on its start day through 18:00 on its current end day, inclusive, in Singapore time.

Accepted required quantities, exact allocations, date integrity, active condition, conflicts and physical possession are checked again. Another Collected rental without a return record blocks handover even if date comparisons alone would miss it. No replacement units are selected. State and a Collected BookingEvent with owner/time commit together. A retry returns the already collected booking without another event, including after return or completion.

## Return

GET/POST /partner/bookings/<reference>/return/ uses only allocations loaded from the owning booking. Every allocated unit and every extra must be inspected together. Posted prices, actors, status and shop IDs are ignored. KitReturn is one-to-one with Booking and stores the owner/time. UnitInspection is one-to-one with UnitAllocation, storing condition and notes, and links to that KitReturn. The parent's actor/time apply to every inspection in the single submission.

return_kit(user, reference, inspections, confirmed=True) receives a mapping from exact allocation IDs to condition/notes. It checks the entire ID set, shop links, booking state and inspection validation in the protected transaction. The 30 October integration also reuses allocation_integrity_issues to compare all current reservations with accepted equipment quantities and booking dates before saving any return. Missing reservation rows or altered dates cannot be mistaken for a complete whole-kit return. Damage immediately sets Maintenance; an already Retired item stays Retired rather than being restored. Good inspection never silently restores a Maintenance/Retired item. All rows, damage updates and one Returned event commit or roll back together. Identical retries return the existing record; changed inspection retries are rejected, preserving original evidence.

Reservations and accepted totals remain unchanged. Early returns still block the original reserved interval. A recorded return stops the physical outstanding/overdue hold beyond that interval. New or previously reviewed extensions are rejected after return. Packing pages and partner/customer booking lists show Returned — awaiting completion. This is a display label, not a fifth stored booking state.

## Day 8 completion handoff

A returned booking remains Collected until completion is integrated with Poorvek's earnings operation. Day 8 must authorize/reload the booking, require one complete KitReturn with inspections matching all allocations, reconcile the accepted current total and stored commission (including paid extras/extensions), create one earning and set Completed atomically. Retries must return the same earning without duplicate events or money. No completion API or earnings model is invented in this increment. Employee oversight flags the remaining completion task without reporting a returned kit as overdue. Full PAR05 financial acceptance is not claimed yet.

## Calculated equipment activity

Stored EquipmentUnit.state remains Active, Maintenance or Retired. units_with_rental_status(shop, now=None) adds display-only rental_status, rental_overdue and next_reserved_date attributes. It loads unit allocations and bookings in a batch.

Priority: physically out on a Collected rental without KitReturn means Rented, including overdue equipment. If not physically out, Maintenance/Retired means Unavailable. Otherwise a non-cancelled allocation whose end date is today or later means Reserved, including future reservations and the remaining interval of an early return. Otherwise the unit is Available. Overdue begins strictly after 18:00 on the current return date and is a separate flag. Dates use Singapore time. Condition remains visible even while an item is rented.

Reserved does not mean unavailable on every future date, and Available is not a quote or a reservation guarantee. The existing exact-date availability service remains authoritative for booking dates. Cancelled allocations do not contribute activity. Completed allocations retain their booked interval.

## Files and reasoning

| File under kitlab/kitlabproj | Change and reason |
| --- | --- |
| inventory/models.py | KitReturn and UnitInspection preserve one whole return and individual condition evidence without overwriting allocations. |
| inventory/migrations/0006_whole_kit_returns.py | Adds those two tables after the existing inventory and storefront extension schemas; no historical booking changes. |
| inventory/handover.py | Own-shop authorization, collection window/stock checks, whole-return validation, atomic writes, safe retries and history live in shared functions rather than duplicated views. |
| inventory/forms.py | Required consent and one condition/notes pair for each trusted allocation prevent incomplete inspections and require damage explanations. |
| inventory/rental_status.py | Calculates current activity from possession/reservations, avoiding a stored Rented state that could become stale. |
| inventory/services.py | Overdue detection excludes recorded returns; batched loading includes return records. Reserved dates still apply. |
| inventory/preparation.py | Corrects the strict overdue-date query, treats returned packing as history, and prevents extension after return. |
| inventory/views.py | Adds protected collection/return handlers and supplies labels, action eligibility and history to existing screens. |
| inventory/urls.py | Names the collection and return routes; existing packing GET stays read-only. |
| storefront/extension_service.py | Hides/disallows new extension reviews after return; the shared helper also rejects stale confirmation. |
| storefront/oversight.py | Returned equipment is not overdue; employees see the pending completion task. |
| templates/inventory/handover.html | Reuses plain server-rendered form/error markup for collection errors and whole-kit inspection. |
| templates/inventory/booking_packing.html | Adds collection, return access, saved inspection details and actor/time history. |
| templates/inventory/dashboard.html | Separates condition and calculated rental activity, with overdue and reservation context. |
| templates/inventory/booking_list.html | Shows recorded returns awaiting completion without adding a stored state. |
| templates/storefront/booking_list.html | Gives the owning customer the same return display label. |
| templates/storefront/booking_detail.html | Gives customer detail the same return display label. |
| inventory/test_handover.py | Eighteen behavioural tests cover rules, atomic rollback, ownership/CSRF, derived labels, extension integration and separate-connection duplicate actions. |

Root CODE_REVIEW.md records actual verification and limits. Ignored AGENTS.md records the student-approved return simplification and future lowercase-comment preference. No application dependency, new JavaScript, money record, commit, push or deployment is included.

## Evidence

All 258 project tests pass on an isolated file-backed SQLite test database, including existing booking/cancellation/extension races and the new collection/return duplicate race. Django system check, makemigrations --check --dry-run and git diff --check pass. Before live migrations, SQLite backup was saved under ignored docs/ai-use/2026-10-28-handover/before-migrate.sqlite3. Existing storefront 0004 and new inventory 0006 applied successfully. No fictional preview users or purchases were added to the student's actual database.

Real browser verification used a separate /private/tmp database and server at 127.0.0.1:8007: owner login, Reserved/Available labels, packing list, explicit collection POST, whole-kit form with one Damaged item and four Good items, Maintenance/Unavailable result, individual inspections and actor/time history. Return summary and inventory page were inspected at 390px and 1280px; document width equals viewport width at both sizes. Tab navigation between inventory actions was checked. Screenshots remain local/ignored. This is not full accessibility certification, hosted CI, teammate approval or a full Day 8 completion demo.

An initial test import named a nonexistent oversight function and was removed. A stale-extension test initially collided with a deliberate seeded future reservation; the test now cancels that fixture only in its isolated database before preparing the extension. Both issues were confined to tests; no production data repair was performed. The preview server was restarted after template edits to avoid cached template evidence.

Lecture 6 relationships and Lecture 7 Django forms/GET/POST validation supply the taught application patterns. Existing SQLite protection was retained and checked against Django 5.2: https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes . Plain CSS styling is reused; no stylesheet change was needed.

## Publication request

After this local increment was verified, Shounak explicitly requested committing/pushing the branch, creating a PR and merging it to origin/main. Fresh pre-publication tests passed all 258 tests plus system, migration-drift and diff checks. Financial completion remains outside this PR.
