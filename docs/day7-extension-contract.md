# Day 7 customer rental extensions

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

Implemented locally on 28 October 2026 after Danial requested Day 7 and explicitly changed the extension cutoff to 17:00 Singapore time. This decision replaces the older 18:00 extension-request cutoff. Equipment return and overdue timing remain 18:00. The attached reference Word documents were not edited; this file records the newer implementation decision.

## Customer behaviour

An active owning customer can extend a Collected purchase strictly before 17:00 on its current return day. At exactly 17:00 the request is blocked. Confirmed, Completed and Cancelled rentals cannot start an extension. The customer selects a later return date, reviews the extra days and original accepted daily charge, then explicitly accepts a CSRF-protected POST.

Only additional days are charged: moving a return from 7 November to 9 November adds two days, not three. The original base kit and accepted add-ons remain together at the accepted Booking.daily_charge. Catalogue price, publication or moderation changes do not reprice the existing collected rental. The original accepted commission rate is copied to the extension.

The existing physical units must remain available; extension does not choose replacements. The shared helper checks accepted quantities, current allocation dates, Active conditions, outstanding/overdue units and other reservations. Own allocations are excluded from conflicts. No quote writes stock or money.

## Shared service and cutoff

```python
from storefront.extension_service import prepare_extension_review, confirm_extension

review = prepare_extension_review(user, reference, new_end_date)
extension = confirm_extension(user, reference, review["review_token"], accept_charge=True)
```

The signed review contains customer/reference binding, request key, previous and new return dates, extra days, original daily rate/commission, extra charge, previous/new total, exact unit IDs and the current cutoff. New reviews expire after 20 minutes. Invalid, expired, foreign, changed-date or changed-unit reviews cannot save an extension without another review.

Booking.extension_cutoff is the current end date at 17:00 in the configured Singapore timezone. Both customer options and inventory.preparation.check_extension_availability use this deadline with now >= cutoff blocked. The shared helper still only reads; the extension service calls it again inside the existing SQLite IMMEDIATE write transaction.

## Saved records and money meaning

storefront 0004 adds Booking.initial_end_date, Booking.initial_total, RentalExtension and Payment.extension, and allows Initial/Extension payment kinds. Its data migration copies the pre-extension dates/amounts of existing purchases into the initial fields. Stock-only seed headers keep null initial amounts. Existing payments and refunds are not reset or recalculated.

Booking.total now represents the full accepted rental including extensions, and end_date represents the current return date. initial_total and initial_end_date preserve the first accepted purchase. Customer confirmation sets both initial snapshots for new purchases. The original Initial payment remains unchanged and validates against initial_total, not the growing current total.

RentalExtension stores booking, unique request_key, previous_end_date, new_end_date, extra_days, original daily_charge, charge, commission_rate, cutoff_at, performed_by and created_at. A booking/new_end_date pair is unique. Dates, day counts, amounts, actor and original rate are validated. Each Extension Payment links one-to-one to its RentalExtension and must match its booking, charge and request key.

storefront.payments.record_extension_payment(extension) writes only the extra simulated charge and requires a transaction. Employee money reconciliation now checks the one original payment, the ordered extension chain, each extension payment/key/rate and the combined booking total. Valid extensions do not create false discrepancies in platform finance. No completion earnings or real bank transfer are created here.

## Atomic confirmation and duplicate handling

Within one immediate transaction the service authorizes and reloads the owned rental, looks for an existing matching extension, rechecks age, status, time, stock and accepted terms, then saves the extension, new booking end/total, the same allocation rows with extended end dates, one Extension payment and one Extended event. Failures roll back all those records and dates together.

A repeated request key returns its recorded extension without another charge, including after the deadline or review expiry. Two valid review tabs targeting the same return date also return one matching extension rather than charging twice. A stale different target requires review against the new current end date. The signed key is preserved when a failed review is refreshed. No browser amount, unit list, customer ID or earlier clock is trusted.

Allocation row identities, unit IDs, original start date, initial payment, accepted lines/requirements and original fee rate remain unchanged. All future booking/allocation writes must keep using the protected transaction contract.

## UI and integration boundary

New customer route: /bookings/<reference>/extend/ with GET quote and POST confirmation. My Bookings detail links Extend rental only for an eligible Collected purchase, shows recorded extensions and labels Initial versus Extension payments. The current total includes accepted extras and extensions. The new return remains due at 18:00.

The partner collection/handover action is still Shounak's separate Day 7 work. This increment does not mark live Confirmed bookings Collected or fabricate a collection event to make the button appear. Until that UI is available, the customer extension flow can be exercised on a legitimately Collected record through a trusted setup, or in the isolated tests.

## Verification

All 240 project tests pass, including 22 extension tests. Coverage includes extra-day maths, original prices/commission, successive extensions, separate unchanged initial payment, exact units, stale reviews, 16:59:59/17:00 boundary, Singapore/UTC conversion, future conflicts with spare stock, maintenance/missing allocations, consent, CSRF, role/ownership, tampered/expired reviews, rollback before/after payment, employee reconciliation and amount limits.

Two-connection duplicate-extension and extension-versus-new-booking races also passed against a separate file-backed SQLite database. An isolated upgrade from storefront 0003 with an existing purchase verified original amount/date backfill and unchanged payment. Django checks, migration-drift checks and diff checks pass.

The local database was backed up before migrate. Browser/mobile visual review and student/team review remain pending. No commit or push is included. Collection/return/inspection, recommendation inference, support and completion earnings are not implemented by this customer extension increment.
