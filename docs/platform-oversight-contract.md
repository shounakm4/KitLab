# Employee moderation, oversight and financial read interfaces

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

Day 7 update: [collected-rental extensions](day7-extension-contract.md) now add separate Extension payments. Financial reads reconcile the preserved initial charge, extension chain and current total. The original scope notes below describe the earlier platform increment.

This branch adds employee platform pages for ADM01 and the financial checks supporting Days 5–6. The customer confirmation/cancellation flows remain the shared storefront services.

## Schema and permissions

Inventory migration 0005_listing_moderation follows the merged 0004_partner_approval_history. It adds Package.is_hidden (default False) and ListingModeration(package, employee, action, reason, unique request_key, created_at). Coordinate any parallel inventory migration before integration. Normal server use requires the migration to be applied.

Only an active user in Platform employees may access the new pages or moderation service. is_staff alone does not grant business access. No public role assignment, account deletion/suspension or financial adjustment endpoint is added.

## Visibility integration

```python
from inventory.moderation import moderate_listing

entry = moderate_listing(user, package_id, action, reason, request_key)
```

Action is Hide or Restore. A nonblank reason and UUID request key are required. Visibility and audit save atomically. An identical request-key retry returns the original event, including after a later action; a different payload/actor with that key is denied. Repeating a current state with a fresh key creates no duplicate audit event.

Customer eligibility combines published, approved shop, valid contents/price and is_hidden=False. The shared public queryset and AvailabilityChecker enforce the hidden state, so direct requests, quotes, calendars and confirmation rechecks cannot bypass it. Restoring does not publish a draft. Existing Booking/Payment/Refund/allocation records remain untouched.

Owner PackageForm saves only its declared editable fields; owner publication saves only is_published. Keep these restricted updates so a request loaded before moderation cannot overwrite platform visibility. Owner forms must not expose is_hidden.

## Employee routes

- /employee/listings/ — shop/title/visibility filters; paginated list.
- /employee/listings/<package_id>/ — details, reasoned Hide/Restore and audit history.
- /employee/bookings/ — shop/state/inclusive rental-period/attention filters; paginated list.
- /employee/bookings/<reference>/ — accepted terms/lines, exact units, events and money records.
- /employee/finance/ — filtered payments, full refunds, net simulated receipts and discrepancies.

All list/detail/financial reads are GET-only. Listing moderation uses GET display and CSRF-protected POST. Invalid filters show errors with no results. Legacy stock-only demo reservations are labelled in oversight and excluded from financial totals.

## Read helpers

```python
from storefront.oversight import booking_money, booking_attention, oversight_rows, financial_summary
```

booking_money(booking) returns payments, refunds, paid, refunded, net and issues. It checks the accepted purchase/payment/request key and full cancellation refund without changing records. Net is paid minus refunded, not commission or earnings.

booking_attention(booking, money, now=None) returns overdue, uncollected, needs_attention and reasons. Confirmed pickup attention starts at 09:00 on the start day; Collected overdue starts strictly after 18:00 on the end day. These flags use the configured Singapore timezone and do not change Booking.status. Non-active allocated units and financial inconsistencies also require attention.

Callers preload payments__refund and allocations__unit for lists. Details additionally preload accepted lines/requirements and event actors. financial_summary sums one row per purchase rather than through multi-row allocation joins.

## Money and cancellation integration

Reuse storefront.booking_service.prepare_review/confirm_booking, inventory.services.allocate_units, storefront.payments.record_initial_payment, storefront.cancellation_service.cancel_booking and storefront.payments.record_full_refund. No duplicate payment/refund model is introduced.

Customer cancellation remains owned, Confirmed and strictly before the 09:00 start-day cutoff. It saves one full simulated refund, Cancelled state/timestamp and event in the protected transaction. Allocation history stays stored; availability releases it by excluding Cancelled bookings. Failed/repeated requests must not leave partial/duplicate records.

Employee cancellation after the customer cutoff is not enabled by these read-only pages. The current Refund model authorises the owning customer; employee support cancellation needs an explicit later extension of that rule. Support, extensions, return inspection/completion earnings and ML remain outside this increment.
