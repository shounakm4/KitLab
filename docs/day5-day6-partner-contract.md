# Partner booking preparation and shared allocation handoff

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

Day 7 update, 28 October 2026: customer extension confirmation is now implemented in [the extension contract](day7-extension-contract.md). Danial changed the request cutoff to strictly before 17:00 Singapore time. Return/overdue timing stays 18:00. Partner collection is still separate work.

27 October 2026 — Shounak B, Day 5–6, PAR04 and CUS03/CUS04/CUS05 integration.

Built on merged main baab945. Danial's confirmation, accepted snapshots, allocation, initial payment, customer cancellation and refund implementations are retained. Poorvek's approval work is also present. No new models, migrations, dependencies or JavaScript are added by this increment. Existing database migrations were applied locally after an ignored SQLite backup.

## Partner routes

- GET /partner/bookings/: own-shop customer purchases, ordered by collection date; inclusive From/To filters target either collection or return date, with optional status.
- GET /partner/bookings/<reference>/: accepted booking lines and required equipment quantities, plus exact allocated unit codes/current conditions. Lookup is scoped by the authenticated owner's shop before rendering. No browser-supplied shop ID is used. Stock-only seed headers are excluded because they have no accepted purchase snapshots.
- The inventory dashboard links to the list. Invalid filters show errors and no results. Views are GET-only and do not reserve, charge, replace or change equipment.

`inventory.preparation.packing_details(booking)` reads accepted BookingLine/BookingRequirement records rather than current package definitions. Confirmed/Collected rentals receive Needs attention reasons for Maintenance/Retired units, overdue outstanding allocations, competing reservations, missing/mismatched quantities or allocation dates. No other customer's identity or booking reference is included. Cancelled/Completed packing lists remain historical. Cancellation releases stock through the existing booking status rule and retains allocations.

## Shared write contract retained

Purchase writes continue through `storefront.booking_service.confirm_booking`; it calls `inventory.services.allocate_units` inside the existing SQLite IMMEDIATE atomic transaction. Payment, snapshots, allocations and event commit or roll back together. Unique confirmation keys prevent duplicate purchases. Cancellation uses `storefront.cancellation_service.cancel_booking`; refund, state, timestamp and event commit together. A fresh availability check ignores Cancelled allocations. Do not create parallel allocation/payment/refund implementations.

Django 5.2 documents transaction_mode=IMMEDIATE and SQLite's lack of select_for_update row locking: https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes . Reused existing database protection; this increment does not select another database technique.

Overdue detection is now shared with quote availability through `inventory.services.allocation_is_overdue`: Collected equipment remains outstanding strictly after 18:00 on the return day in Singapore, including that same evening. Previously quotes only detected it on the next calendar day. The exact boundary is tested.

## Extension availability interface for Danial's Day 7

```python
from inventory.preparation import check_extension_availability
result = check_extension_availability(booking, new_end_date)
```

Trusted internal helper, not an HTTP endpoint. Caller must retrieve and authorize the owned booking. Returns available, reason, unit_ids_by_type and shortages (empty; failures describe already assigned units rather than searching replacements). Accepts a date later than the existing end, only for Collected bookings, strictly before 17:00 on the current end day in the project's Singapore timezone. Checks accepted quantities and current allocation integrity, then the additional interval starting the following day. Excludes this booking's own reservations. Other non-cancelled reservations, overdue outstanding units and non-Active conditions block extension. It never swaps units or changes prices, dates, allocations or money.

Future extension confirmation must reload the authorized booking and call this helper again inside the protected write transaction; commit expanded booking/allocation dates, accepted-original-rate charge and history together with duplicate protection. Price calculations and extension payment/schema/UI are Day 7 work, not implemented here. Poorvek and Danial must review that integration contract; no teammate approval is claimed.

## Verification

193 tests pass using a separate file-backed SQLite database, including original booking/cancellation races and the new two-package shared-projector race. The new race uses independent thread-local connections and proves exactly one purchase/payment/event and no losing booking lines. Tests also cover partner ownership/ID tampering, filters, snapshots after catalogue edits, exact units, warning/repair/overdue behaviour, retained cancellation history, read-only requests and extension identity/deadline/conflict boundaries. Django check passes; makemigrations --check --dry-run reports no changes; git diff --check passes.

Real browser verification used an isolated temporary database and an actual confirmed purchase: owner login, booking list, status filter/empty results, maintenance warning and packing detail/exact unit table. Screenshots remain ignored under docs/ai-use/2026-10-27-preparation/. Full 390px mobile verification, human/teammate review and hosted CI are not claimed. No handover/return/earnings, full extension flow, employee oversight or ML is implemented by this increment.
