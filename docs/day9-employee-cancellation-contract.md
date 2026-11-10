# Employee cancellation and support integration

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

The existing shared support implementation from main provides case creation, employee
status filtering/detail, a final response/resolution with actor/time, immutable replies,
and customer response display. This increment reuses it; it does not claim that work
as a new Poorvek implementation.

## One shared financial write

```python
from storefront.cancellation_service import cancel_booking

cancel_booking(employee, reference, confirm_cancellation=True,
               employee_reason="Shop cannot fulfil the rental.")
```

Omit employee_reason for the existing customer policy. Supplying it requires an active
Platform employees member, explicit consent and a nonblank reason of at most 200 characters.
The employee policy permits an uncollected Confirmed purchase after the customer cutoff.
Collected/Completed, stock-only reservations and invalid payment totals are rejected.
The accepted full initial payment is refunded once. The stored refund actor/reason and
Cancelled booking event identify the employee. No browser amount/customer is accepted.
Retries preserve the first refund/reason. SQLite IMMEDIATE serializes cancellation and
collection; failure rolls back state, refund, event and logical stock release together.

## Routes

- GET/POST `/employee/bookings/<reference>/cancel/`: review accepted full refund,
  require reason/checkbox and delegate to the shared cancellation service.
- Employee booking oversight links to the review when currently eligible.
- Employee support detail links to the separate cancellation review for Confirmed bookings.
- Resolving support never cancels/refunds; cancelling never resolves support.

Refund.clean now accepts a reasoned active employee actor as well as the owning customer.
No database schema change is required. Financial views display the refund actor/reason.
Support remains a single final response, not a messaging thread or an adjustment workflow.

## Checks and limits

365 app tests pass using `--settings=kitlabproj.test_settings`; seven offline ML tests pass.
Eleven new tests cover post-cutoff permission, reason/consent, immutable retries, ownership,
CSRF, accepted amounts, bad payments, rollback, separate support effects, partial-refund
rejection, duplicate employee requests and collection/cancellation on separate connections.

Browser rehearsal uses a disposable separate database, not the working database. It shows
one $150 refund, separately resolved support visible to its customer, and a completed extended
rental of $340 gross/$34 commission/$306 partner share. Normal customer cancellation cutoff,
accepted rates, model artifacts and allocation identities are unchanged by this increment.

Coordinate future storefront migrations after shared 0005_supportcase and 0006_completion_earnings.
The unpublished older 0005_support_and_completion_earnings schema is superseded; a local backup
and checked migration preserved the existing local case. Never fake-apply across the two schemas.
