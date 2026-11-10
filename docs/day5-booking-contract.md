# Day 5 booking confirmation contract

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

Current-status note: customer cancellation and refunds have since been added in [the Day 6 contract](day6-cancellation-contract.md). The Day 5 text below records its original scope and remains the confirmation interface reference.

Implemented locally on 27 October 2026 after Danial requested the agreed Day 5 confirmation and own-booking flow. This builds on the shared Day 3/4 schema. Coordinate with Shounak and Poorvek on these interfaces before creating overlapping allocation or money implementations.

## Customer behaviour

Public catalogue browsing and quote calculation remain read-only. Checkout now requires an active customer account, excluding shop owners, platform employees and partner applicants. Review supplies a signed, customer/kit-bound deal and a UUID request key. The form requires accepted collection/cancellation terms and a CSRF-protected POST.

Confirmation rechecks the customer role, date policy, publication, approval, allowed extras, combined stock, current prices, component quantities, collection details, policy text and commission rate. A changed deal requires another review and unchecked terms acceptance. An unavailable deal saves nothing. Successful confirmation redirects to the saved booking detail.

My Bookings and booking detail query only the current customer's purchases. Foreign/missing references return 404. Foundation demo stock reservations have no confirmation_key and are excluded. The public fictional booking prototype has been removed.

## Shared interfaces

```python
from storefront.booking_service import prepare_review, confirm_booking

review = prepare_review(user, package_id, start_date, end_date, addon_ids)
booking = confirm_booking(user, package_id, review["review_token"], accept_terms=True)
```

prepare_review reloads and validates the choices and returns the current package, quote, dates, rental terms and review_token. It writes no booking, payment or allocation. A new purchase review creates a new request key. Refreshing a failed review passes the existing signed confirmation_key so old tabs remain idempotent.

The signed payload contains version, customer_id, key and terms. It is signed, not encrypted. A new purchase requires a review no older than 20 minutes. A valid signed retry whose key already has an owned booking returns that booking even after expiry or catalogue edits; it never charges again.

confirm_booking is the entry point for purchase writes. It returns the original booking on duplicate requests. BookingError represents an expected recoverable failure. PermissionDenied represents a wrong owner, kit or business role. Unexpected errors still propagate after transaction rollback.

```python
from inventory.services import allocate_units
from storefront.payments import record_initial_payment
```

allocate_units(booking, addons=None) rechecks combined availability and writes exact UnitAllocation records. It refuses to run outside the configured protected transaction or on a booking that already has allocations. record_initial_payment(booking) writes one simulated Initial Payment using the accepted total and confirmation key; it also requires a transaction. These helpers are called by confirmation, not by quote GET requests.

## SQLite conflict protection

The project remains on SQLite. DATABASES.default.OPTIONS now sets transaction_mode to IMMEDIATE and timeout to 10 seconds. Django's SQLite backend starts an outer atomic block with BEGIN IMMEDIATE, acquiring the write reservation before the availability reads. Competing writers wait or receive a retryable busy error. The service then sees committed allocations before choosing units.

This intentionally serializes SQLite writers and is suitable for the current local application. It is not a claim that select_for_update provides SQLite row locks. No external network call occurs inside confirmation. The setting also affects other atomic transactions. If the database backend or transaction mode changes, implement and verify the corresponding locking strategy; this service refuses unsupported modes.

All future allocation/extension/cancellation writes must use protected transactions and the same reservation rules. Direct shell/bulk writes can bypass these business checks and are not a booking API.

## Added purchase records

All new records live in storefront unless noted otherwise. Use the committed storefront 0002 migration instead of generating another migration for these entities.

| Record | Purpose and key fields |
| --- | --- |
| Booking additions | unique nullable confirmation_key; accepted package/shop names, category, address/area, daily_charge, total, commission_rate and rental_terms |
| BookingLine | booking, Base/AddOn kind, exactly one package/addon source, copied name, description and daily_price |
| BookingRequirement | line, equipment_type, copied equipment_name and positive quantity |
| Payment | booking, unique reference, unique request_key, Initial kind, positive amount and created_at |
| BookingEvent | booking, performed_by, action, note and timestamp |

Prices/amounts use DecimalField(max_digits=8, decimal_places=2). The frozen commission rate uses DecimalField(max_digits=5, decimal_places=4), default 0.1000. Reviews exceeding the supported amount are refused before purchase. No float calculations, live payment or payout are introduced.

Each purchase has one base line and optional unique add-on lines. Requirements snapshot the accepted equipment types and quantities. Allocation records identify exact physical units. Initial payment amount and request key must match the booking. Database uniqueness allows only one Initial payment per booking. The confirmation event records the actor and simulated payment reference.

Old stock-only demo Booking rows retain null confirmation_key and null accepted amounts. They continue blocking stock through their allocations, but are not exposed as complete customer purchases. No invented payment/history backfill is performed.

## Transaction sequence

Within one immediate atomic transaction:

1. Reload and authorize the active customer.
2. Return an existing booking for the same owned request key, if any.
3. Check review age and reload/validate current catalogue, dates and stock.
4. Compare the current deal with the signed reviewed deal.
5. Save Booking, accepted lines and requirements.
6. Recheck and allocate the exact physical units.
7. Save one simulated initial Payment.
8. Save the confirmation event and commit.

Failures in any save roll back all new purchase records. A successful POST redirects, so refreshing the detail is a GET. Replaying the original POST is still safe because the unique request key is checked on the server.

## Verification and boundaries

The full project suite passes 117 tests. Tests cover signed/tampered/expired reviews, role changes, foreign references, CSRF and terms, browser money tampering, price/content/location changes, stock conflicts, accepted snapshots, duplicate/old-tab retries and failures before/after payment. The two-connection final-unit race also passed using a separate file-backed SQLite test database.

Manual browser/mobile visual review remains pending. There are no refunds, cancellation endpoint, extensions, completion earnings, partner handover/return inspection, support actions or live recommendation inference in this increment. Offered-candidate recommendation history also needs agreeing with Poorvek before ML integration; accepted add-on choices are already stored as booking lines.
