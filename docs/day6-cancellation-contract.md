# Day 6 customer cancellation and refund

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

Implemented locally on 27 October 2026 at Danial's request. This is the customer part of Day 6, building on the shared Day 5 booking and payment records. Partner packing/booking lists and other teammates' review work are separate.

## Customer flow and policy

An owning customer opens My Bookings, views a booking and selects Cancel booking. The review shows the kit, rental dates, full original simulated payment and cutoff in Singapore time. The customer must explicitly confirm a CSRF-protected POST. Opening the page does not change stock or money.

New cancellation is allowed only for an owned customer purchase in Confirmed state, strictly before 09:00 on the start day. At exactly 09:00 it is blocked. Collected and Completed bookings are not customer-cancellable. The service rechecks the current status and clock after obtaining the database write reservation, so an earlier review does not authorize a late POST.

The refund is the complete original accepted charge, including selected add-ons. No commission or fee is deducted. Original amounts and the accepted commission rate remain historical values, not zeroed or recalculated from current catalogue prices. Cancellation creates no earnings; future completion earnings must require Completed state.

## Records and migration

storefront 0003 adds Booking.cancelled_at and Refund. The migration has simple header comments describing its purpose. Use the committed migration rather than regenerating a competing schema.

Refund contains a one-to-one payment link, unique reference, positive Decimal amount, performed_by, reason and created_at. Its model checks that the payment is Initial, the full amount matches both payment and accepted booking total, the booking is Cancelled and the actor is its owning customer. These are customer-refund rules; employee cancellation is not implemented here.

One-to-one uniqueness permits at most one refund for a payment. The original Payment is retained. UnitAllocation rows are also retained as history. Availability already excludes allocations belonging to Cancelled bookings, so changing the status releases them without deleting reservations or erasing physical unit identity.

Legacy stock-only demo reservations have no purchase key/payment and cannot use customer cancellation. Missing or inconsistent payment history fails closed instead of inventing a refund. This increment does not backfill or reset money records.

## Service interfaces

```python
from storefront.cancellation_service import cancellation_options, cancel_booking

options = cancellation_options(booking)
cancelled = cancel_booking(user, reference, confirm_cancellation=True)
```

cancellation_options is a read-only display helper returning allowed, reason, cutoff, amount and payment_id. It checks for exactly one consistent Initial payment as well as the state/time policy. The cutoff uses the configured Singapore project timezone, even if an unrelated active display timezone is different. The write service uses timezone.now itself; a browser cannot supply an earlier time or another refund amount.

cancel_booking authorizes the current active customer and filters the lookup by customer and confirmation_key. Foreign/missing references return 404. Business roles are denied. Inside a short SQLite IMMEDIATE atomic transaction it reloads the booking, checks the policy, marks it Cancelled, sets cancelled_at, records the full refund and writes one Cancelled event. Any failure rolls back the status, timestamp, refund and history together, so stock remains reserved if cancellation fails.

record_full_refund(payment, customer) in storefront/payments.py records the simulated reversal inside that transaction. It uses the stored original payment amount and refuses calls outside a transaction. It is not a live payment-provider refund or payout.

## Duplicate and conflict protection

The existing SQLite IMMEDIATE transaction mode serializes competing writers before they read status. A second completed-cancellation request returns the same owned Cancelled booking when its full refund already exists. This remains safe after the cutoff. It creates no additional refund or event and does not change the original cancelled_at value. A temporary database busy error is retryable.

The refund's one-to-one payment link supplies the operation's uniqueness; no customer-supplied refund key or amount is trusted. Replaying the original Day 5 confirmation after cancellation still returns that Cancelled booking, without another payment or re-reservation.

Cancellation and new allocation must continue using the same protected transaction configuration. Once cancellation commits, a fresh availability snapshot can choose those freed units for another eligible rental. Normal tomorrow-or-later booking rules still apply.

## UI and verification

New route: /bookings/<reference>/cancel/ with GET review and POST confirmation. Booking detail shows cancellation eligibility, the original payment, refund receipt, Cancelled event and released-reservation notice. Refunds do not erase accepted prices, equipment quantities or allocations.

All 136 project tests pass. The 19 cancellation tests cover full refunds, stock release and retained history, exact cutoff, Singapore/UTC conversion, invalid states, catalogue edits, missing/changed payments, consent, CSRF, roles/ownership, browser amount tampering, late submissions, repeated requests and rollback failures. Concurrent cancellation and final-unit confirmation tests also passed against a separate file-backed SQLite database.

Browser/mobile visual review and student code review remain pending. The local database was backed up before migrate. No real money moves. Extensions, completion earnings, partner collection/returns, support and employee cancellation are still later work. Day 5 price-change review and stock-conflict tests remain in the full regression suite.
