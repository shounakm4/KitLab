# Shared catalogue and availability contract

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

Current-status note: the Day 3/4 text below records that increment. Day 5 has since added customer confirmation, accepted snapshots, initial simulated payments, protected allocation and own-booking pages. See [the Day 5 contract](day5-booking-contract.md) for the current purchase interfaces and remaining work.

Implemented locally on 27 October 2026 after Danial explicitly approved taking on the missing shared models, migrations, seed data and availability service. These changes extend Shounak's existing inventory code. Coordinate on this schema before either teammate creates another migration for these entities.

## What this increment covers

Danial's Day 3 catalogue and kit-detail pages now read database records. Category, shop, dates and maximum-price filters combine. With dates, cards and the budget filter use the inclusive base rental total. Without dates, price means the daily price. Invalid dates and amounts are explained and retained. Public lists and direct URLs exclude drafts, empty kits and unapproved shops.

Danial's Day 4 date and allowed-extra selection, calendar, quote calculation and review now use real stock and dated unit allocations. The Recommended Add-ons section is reserved, with an empty state and normal extras selection. No ranking or model inference is claimed.

## Models and field names

| Model | App | Fields added |
| --- | --- | --- |
| Package | inventory | shop, title, category, description, price, is_published, addons through PackageAddOn |
| PackageComponent | inventory | package, equipment_type, quantity |
| AddOn | inventory | shop, equipment_type, name, description, quantity, price, is_active |
| PackageAddOn | inventory | package, addon |
| Booking | storefront | reference, customer, shop, package, start_date, end_date, status, created_at |
| UnitAllocation | inventory | booking, unit, start_date, end_date |

Each record also has Django's id. Package and AddOn prices are daily SGD rates stored in DecimalField(max_digits=8, decimal_places=2). Quantities and prices must be positive. Package/type, package/add-on and booking/unit pairs are unique. Catalogue links and allocations must remain within one shop. Allocation dates must match their booking header.

New inventory records inherit CheckedModel, which runs full_clean before save. Booking does the same. Cross-record checks live in clean methods; database constraints also enforce quantities, prices, uniqueness and date ordering. QuerySet.update and bulk operations bypass model save validation and must not be used to change catalogue relationships without equivalent checks.

A package is created as a draft, components are added, then it can be published. Publication needs an approved shop and at least one same-shop component. Components describe equipment types and quantities, not permanently assigned units.

Booking and UnitAllocation are the minimal foundation needed to store dated stock reservations. The seeded booking is a stock demonstration, not a completed customer purchase. Accepted price/equipment snapshots, line items, events, payments, refunds, extension records and confirmation request keys are still future work. Do not expose these booking headers as a complete customer transaction.

## Availability service

```python
from inventory.services import check_availability

result = check_availability(package, start_date, end_date, addons=None)
```

Inputs are a saved Package, Python dates, and an optional iterable of saved AddOn records. Each selected extra is one configured AddOn, whose quantity describes how many physical units it requires. Foreign, inactive, unlinked and repeated extras are refused. Extras using the same type as the base kit are added to its required quantity.

The result always contains:

```python
{
    "available": True,
    "reason": "",
    "unit_ids_by_type": {type_id: [unit_id]},
    "shortages": [],
}
```

On failure, available is false, unit_ids_by_type is empty, and reason explains the problem. Stock shortages contain type_id, required, available and reason. Reasons may include booked date intervals, but never customer identity or private booking details.

Only Active units belonging to the shop and its equipment types are eligible. Both end days count: requested_start <= reserved_end and requested_end >= reserved_start means overlap. Confirmed, Collected and Completed reservations block their original interval. Cancelled reservations release stock. A Completed booking does not block dates after its reserved interval. Overdue Collected units remain unavailable until the booking is completed; per-unit inspection/release will need integrating when partner returns are implemented.

The same exact units must remain free throughout the whole interval. Having one different spare unit on each day does not make the full interval available.

The service only reads. It does not reserve units, guarantee a future confirmation or provide concurrency protection. Day 5 must recheck inside a database-appropriate protected transaction, save accepted terms, allocations and payment together, and handle duplicate requests.

AvailabilityChecker loads a request-local snapshot once and exposes check(start, end, addons=None). The monthly calendar reuses this object so it does not query the database for each square. Recreate the snapshot for a new request. Calendar colours show base-kit availability; the full quote checks selected extras and the entire interval.

## Migration order

Run the committed migrations with manage.py migrate. Do not generate another set for the same models.

1. inventory 0002 creates catalogue tables and the allocation table shell.
2. storefront 0001 creates the booking header, referring to Package.
3. inventory 0003 links allocations to Booking and EquipmentUnit and adds constraints.

Django split the migrations because inventory and storefront refer to each other. No existing data migration or destructive reset is required.

## Demo setup

From the repository root:

```bash
source venv/bin/activate
cd kitlab/kitlabproj
python manage.py migrate
python manage.py load_demo_data
python manage.py runserver
```

The loader creates three fictional approved shops, six published kits, one draft, configured allowed extras, 30 physical units and one booking header with exact unit allocations. Demo usernames start with kitlab_demo_. Passwords are unusable; no real credentials or financial records are seeded.

On the first run the reservation starts 12 days after the Singapore date and lasts two inclusive days. With --anchor-date 2026-10-27 this is 8 to 9 November 2026. Movie Night Kit and Presentation Kit share the reserved projector, so both become unavailable for an overlapping range. Other kits may still be free.

The command is repeatable. Existing demo records, edited prices and reservation dates/status are retained. It does not reset existing shops or bookings. For a fixed example in a fresh database:

```bash
python manage.py load_demo_data --anchor-date 2026-10-27
```

Check the dates printed by the command rather than assuming an old calendar date. For partner login, use an existing local account or explicitly set a demo account password locally with Django's changepassword command.

## Verification and remaining work

Automated checks cover real catalogue updates, approval/publication, date/total filters, allowed extras, combined quantities, shared equipment, inclusive overlap, cancelled/completed reservations, overdue units, exact-unit continuity, read-only quotes, model validation, repeatable seeding and request-local calendar snapshots. The full Django suite passes 93 tests at this increment.

The 93-test result above records the initial database integration. The partner editor follow-up below records its additional verification.

## Partner catalogue follow-up on 27 October 2026

Shounak's `shounak/package-management` branch adds owner-scoped draft-kit details, component create/edit/remove, add-on create/edit/deactivation, allowed-extra selection and explicit POST-only publish/unpublish controls. Pending and rejected shops can prepare drafts but cannot publish. The last component of a published kit cannot be removed until it is unpublished. Foreign IDs and posted shop/publication values cannot transfer ownership or bypass publication checks.

The partner management page reuses the storefront QuoteForm and the shared check_availability service to show exact eligible physical unit codes or shortage reasons. GET checks do not reserve stock. Customer quotes continue to read the same catalogue records and combine configured extra quantities with base requirements. No new schema, migration, dependency or JavaScript was added.

Booking history currently has no accepted catalogue snapshots or extra lines. As an interim safeguard, partner forms refuse changes to a booked kit's descriptive/price fields, components and allowed-extra links. Details of any extra linked to a booked kit are also protected; it can still be deactivated. Unpublishing and deactivation retain records and allocations. Create a separate draft/extra for a changed offer. This conservative restriction is not the final editable-catalogue-plus-frozen-snapshot design required by PAR03/CUS03; agree and implement those snapshots during booking confirmation, then replace the restriction with snapshot-aware editing. Direct ORM writes are not covered by these partner-form guards. Future transactional confirmation must coordinate concurrent catalogue changes as well as stock allocation.

Verification: 116 automated tests passed, Django system checks reported no issues, and migration consistency reported no changes. A real browser with an isolated temporary database exercised draft creation, empty-publication rejection, component creation, valid publication, extra creation/linking, exact unit output, combined shortage, a three-day SGD quote and unpublishing from discovery. Desktop and 390px mobile layouts were inspected; mobile document and viewport widths both measured 390px. Keyboard traversal from the extra checkbox reached Check availability. Detailed screenshots/evidence remain local under ignored docs/ai-use/. Human/teammate review and hosted CI are not claimed.

Still outside this increment: customer booking confirmation, frozen accepted terms, money records, concurrency/duplicate protection, own-booking list/detail, cancellation, extensions, inspections/returns, support and actual ML suggestions. The old fictional booking-detail screen remains a prototype and contains no real booking data. The previously merged rental_calendar.js is unchanged by this increment; its scope approval remains a team decision under Shounak's current JavaScript restriction.
