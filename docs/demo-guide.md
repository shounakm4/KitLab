# Current demo guide

Use this guide for the current implementation. Dated guides preserve earlier evidence.
All money/history is fictional/simulated. Run from app/ after README installation.

## One entry point, three scenarios

Run each in its own terminal and leave it running:

```bash
kitlab/venv/bin/python scripts/demo.py customer
kitlab/venv/bin/python scripts/demo.py partner
kitlab/venv/bin/python scripts/demo.py employee
```

Each builds a fresh temporary database, checks its examples and prints a manifest
with current dates, accounts, references, links and amounts. No working database is
opened/reset. Passwords never enter the manifest. Stop with Ctrl-C and rerun for a
fresh take. The original customer_demo.py and partner_demo.py commands still work.

| Scenario | URL | Accounts | Main evidence |
| --- | --- | --- | --- |
| A / customer | http://127.0.0.1:8012/ | customer_demo1, employee_demo1 | $150 quote/cancellation, $85 extension, new support issue |
| B / partner | http://127.0.0.1:8015/ | customer_demo1, partner_demo1, employee_demo1 | $144 + $96 extension; $240/$24/$216 earning; damage/repair |
| C / employee | http://127.0.0.1:8018/ | eight kitlab_demo_* usernames | pending approval, spare listing, full refund, trained subsets/fallback |

All fictional demo logins use **password**, with no credential file or prompt.
The employee scenario enables employee_demo1-2, customer_demo1-3 and partner_demo1-3.
Customer/partner scenarios enable the roles printed in their manifests.
See [demo-accounts.md](demo-accounts.md) for the complete table. Custom employee
credentials remain optional using --credentials and the eight new usernames.
Use isolated browser profiles for roles/servers: localhost cookies span ports, so a
new normal tab alone does not isolate a login. Announce changes of prepared scenario;
records do not move between these three databases.

## Optional: loading the 30 CSV businesses

The default demos use only the three core shops. The employee scenario does not
load the 30 additional businesses. If deliberately needed later, import them manually:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_business_catalogue
```

This adds **30 businesses, 120 published kits, 300 add-ons, 360 equipment types and
4,655 physical units**, in addition to the original three demo shops. Browse Kits
shows names such as Lantern Grove Rentals and Cedar Quay Events; filter by shop to inspect one.
Owners are **business_demo01** through **business_demo30**, all with password
**password**. They have partner access only, with no employee/staff privileges.
Business brands, kit titles and Singapore-style collection addresses use a separate
demo display-name file. Addresses are explicitly labelled demo address.

The command verifies six bundled catalogue CSVs against their manifest. Source IDs
map to new Django records, preserving kit components and same-shop extra links.
A failure rolls the entire import back. On rerun, existing imported businesses are
skipped as a whole: edited prices/descriptions, hidden listings, passwords, unit
conditions, reservations and history are not reset. It does not repair manually
deleted catalogue rows; it does not merge conflicting owner usernames.

Fresh imports use the readable names automatically. Update an already loaded
catalogue with:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_business_catalogue --refresh-names
```

This changes live shop names/addresses and recognised kit titles only. Accepted
booking names/addresses stay as originally agreed. Unmatched custom kit titles
are preserved. No stock, prices, passwords or IDs are reset.

The 480 training customers and 3,600 training bookings/payments are **not imported**
as application history. Keep using load_recommendation_demo / the employee scenario
for the explicitly validated Completed histories. Existing trained customer histories
also score eligible equipment from the new shops; no retraining occurs.

## A - Danial's customer journey

Use quote_choices, conflict_dates, confirmed_reference, collected_reference and
extension_end from the manifest.

1. Show catalogue filtering and Movie Night Kit contents.
2. Quote three inclusive days with a light: ($40 + $10)/day = $150.
3. Show prepared stock conflict, then restore free dates.
4. Review/confirm and show saved units, accepted prices and simulated payment.
5. Cancel the older prepared $150 booking, retaining the newly created example.
6. Extend the already Collected Birthday Party rental: $255 + $85 = $340.
7. Submit a **new Open support case**, saving customer/employee links for Poorvek.
   The preloaded Collection instructions case is already Resolved.

## B - Shounak's partner journey

Use rental_reference, future_reference, microphone_code, conflicting_extension_end
and extension_end from the manifest.

1. Show owned shop/catalogue and exact unit codes.
2. Demonstrate live collection with a separate eligible Confirmed rental. The main
   B example starts **already Collected**.
3. As customer_demo1, show extension conflict then accept two days:
   $144 + $96 = $240, preserving original units/rates.
4. As owner, inspect all units; omit a damage note to show retained choices, then
   submit with an explanation for the damaged microphone.
5. Explicitly Complete after inspection; show the target $240/$24/$216 earning.
   Returned alone does not create an earning.
6. Show retained future reservation/attention, then record repair and show Active
   condition/cleared warning. No automatic replacement or damage fee.

Prepare live collection by making a normal booking at least the day before recording.
Collect within 09:00 start day to 18:00 end day. Do not edit status/system time to
claim a live collection. Extensions close strictly before 17:00 on the current end
day; physical return is due at 18:00 Singapore time.

## C - Poorvek's employee and ML journey

C uses the three core shops and automatically prepares the Pending application, spare listing and cancellable
booking. The seeded applicant has no usable login; review its application as employee.
For applicant registration/resubmission itself, use the normal app flow separately.

1. **C / employee_demo1:** open routes.application, approve Demo Lens Rentals
   with a reason, and show actor/time decision history.
2. **C / same employee:** use routes.listing to Hide the spare Birthday Party Kit;
   show storefront absence then Restore. Keep Presentation Kit visible for ML.
3. **A / employee_demo1:** resolve Danial's **new** case after inspecting its
   booking context. Refresh as customer_demo1. Support changes no stock/money.
4. **C / shared employee:** inspect cancellation_reference then routes.cancellation.
   Give a reason/consent and show Cancelled, full refund and event. Read refund_amount
   from the manifest; the seeded three-day no-extra Movie Night example is normally $120.
5. **C -> B:** show C's payment/refund by reference. Switch to employee_demo1
   on B's /employee/finance/; identify Shounak's target $240/$24/$216 earning.
   Overall totals include other fictional history.
6. **C / returning customers:** open the identical Presentation Kit/date route in
   recommendations as customer_demo1 then _1. Briefly show Completed history
   and different subsets. Click **Add to booking** and show revised quote: this
   does not reserve equipment, create a purchase or charge money.
7. **C / customer_demo3:** show eligible fallback. Its future cancellation
   example does not create Completed history. Fallback is not trained personalisation.

Setup verifies source=ranker and different subsets for both returning customers,
plus the cold-start page. History is labelled DEMO-ML01-V2. Saved model precision@3
is about 30.2% versus 29.3% for popularity on fictional held-out data; it is not
overall accuracy or evidence of real sales uplift. No model retraining occurs.

## Check before recording / recover

```bash
# all three preparations, no server or password prompt
kitlab/venv/bin/python scripts/demo.py check
# one preparation, or another port
kitlab/venv/bin/python scripts/demo.py employee --prepare-only
kitlab/venv/bin/python scripts/demo.py employee --port 8019
```

Checks roll back their page actions. C therefore starts Pending/visible/Confirmed
for manual recording. After manually resolving/cancelling/completing a sample,
rerun and save its new manifest. Missing case/earning? Check port, account, filters
and exact reference. Missing trained result? Check Python 3.14.7, pinned packages
and ml/artifacts/ml01-v1/. Do not describe fallback as a working trained path.

Separate scenarios preserve distinct stock/date/money examples. This entry point
standardises preparation, not one continuous database. Timed team rehearsal,
recording, final extracted ZIP and submission acceptance remain human work.
