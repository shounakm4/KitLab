# Support foundation and completion earnings

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

## Shared schema

`storefront/0006_completion_earnings` depends on storefront 0004 and
inventory 0006 (whole-kit returns) and storefront 0005 (shared support). It adds Earning. Coordinate this
migration name before integrating another storefront schema branch. No existing
rental is automatically marked completed and no historical earnings are fabricated.

The shared SupportCase belongs to an owned booking and stores a submission UUID,
subject, description, Open/Resolved status, response and resolver/time. Danial's shared customer and employee pages already provide final response/resolution.
Employee cancellation remains the next increment. Case creation/retries change
no booking, allocation, payment or refund.

Earning is one-to-one with Booking and preserves gross, commission_rate, commission,
partner_amount and creation time. Monetary parts are nonnegative and balance to gross.
Commission rounds once to cents with ROUND_HALF_UP. It is not a bank payout.

## Completion service

```python
from storefront.completion import complete_rental

earning = complete_rental(owner, reference, confirmed=True)
```

The active linked shop owner must explicitly confirm. Only a Collected purchase with
a KitReturn and exactly one inspection for every allocated unit can complete. Accepted
prices/payments/extensions must reconcile first. One SQLite IMMEDIATE transaction saves
Completed status, one earning and one Completed BookingEvent. Repeating a successful
completion returns that earning without another event/charge. Another owner is denied.
Failure rolls the whole completion back, leaving the already recorded return intact.

Return/inspection remains the existing partner operation. The packing page now offers
Complete rental after return. This keeps the financial completion action explicit and
allows pending returns from the earlier increment to be completed. Damaged equipment
stays in Maintenance; there is no damage fee or partial refund. Accepted extension
charges and the original commission rate are included; catalogue edits do not reprice it.
The Completed event naturally enables earlier-history recommendations in later requests.

## Routes

- `/bookings/<reference>/support/`: owned customer form, case history, idempotent POST.
- `/employee/support/`: employee-only filtered queue with case detail and final response/resolution.
- `/partner/bookings/<reference>/complete/`: owner-only explicit POST.
- `/partner/earnings/`: own-shop completed earning rows.
- `/employee/finance/`: filtered completed earnings alongside receipts/refunds.

## Checks

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory storefront accounts --settings=kitlabproj.test_settings --noinput
kitlab/venv/bin/python -m unittest discover -s ml -p test_features.py
```

The file-backed test profile is important for real independent-connection SQLite
locking; the in-memory shared-cache database does not reproduce the app's locking
behaviour. After integrating latest main, all 354 app tests and seven offline tests pass. Completion races prove one
earning and Completed event. Tests cover consent/ownership/inspection, extensions,
rounding, damage, financial mismatch, rollback, role pages, support ownership/retries
and forged support fields. The normal database contains no test completion/earning/case.
