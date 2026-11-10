# Day 9 booking support and customer journey

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

30 October 2026. Danial's Day 9 customer increment, CUS06. Requested implementation, explanation, commit and push. Includes the small employee response/resolve screen needed to exercise the customer reply flow with Poorvek. It does not claim the entire team's Day 9 gate is complete.

## Using support

My bookings > booking detail > Get booking support. An active customer can submit a subject (120 characters) and description (4000 characters) for an owned purchase. Empty/whitespace-only or oversized values fail validation. Past cancelled/completed purchases remain eligible. Old stock-only demo reservations are excluded.

The booking's support page lists its cases, ten per page. A case detail shows the original issue, Open/Resolved status, submission time and the final employee reply/resolution time in Singapore time. Customers cannot edit a case, resolve it or read anyone else's case by guessing a booking reference or case number. Partner owners/applicants cannot use customer support or employee support routes.

Employees enter through Employee workspace > Booking support, with an Open queue by default and an optional Open/Resolved/all filter. They can inspect the existing booking oversight page, enter a required response (4000 characters) and explicitly Send response and resolve. This stores one final reply, employee identity and timestamp. The customer sees the same reply. This is a single issue/final-outcome flow, without chat, uploads or email.

## Data and safe retries

`storefront.SupportCase` has a required booking, request UUID, subject, description, status, response, created timestamp and nullable resolving employee/time. Customer ownership is derived from the booking rather than duplicated. Migration `storefront/0005_supportcase.py` creates only the new table and its constraints; it does not modify existing purchases.

The customer form carries a new UUID per form. `(booking, request_key)` is unique. Repeating the same key and normalized content returns the existing case, including after it was resolved; changing content under an already used key produces an error instead of overwriting history. A fresh form can create another case for a different issue. The key is not authorization: the service reloads and checks the owned purchase on every write.

`open_case(user, reference, data)` and `resolve_case(user, case_id, response)` live in `storefront/support_service.py`. Both validate inside an atomic transaction and inherit the existing SQLite IMMEDIATE transaction setting. Concurrent writers are serialized by that write reservation, not SQLite row locks. Repeated equal resolutions return the original response/actor/time; a different later response is rejected. Database constraints require consistent Open/Resolved fields. Injected post-save failures roll back the operation. Busy database failures display a retry message. Trusted employee access is checked inside the resolution service as well as the view.

All mutations require POST and CSRF. User text is escaped by Django templates. Browser-supplied booking, customer, status, response or employee fields are ignored on submission. Opening/resolving support never changes bookings, allocations, unit condition, booking events, payments or refunds. Employee cancellation must remain a separately authorized money operation.

## Files and concepts to explain

- `storefront/models.py` and migration 0005: the new support record, relationship and consistency constraints.
- `storefront/forms.py`: validated subject/description and retry key.
- `storefront/support_service.py`: ownership, retries and atomic writes.
- `storefront/support_views.py` and routes: the private booking form/list and read-only case detail.
- `accounts/support_views.py` and project routes: employee queue/filter and final response.
- Support templates and `partials/support_case.html`: labels, CSRF, escaped text, shared display and reused site layout. Booking detail and employee workspace link into the flow. Existing responsive grid/form styles are reused with two small support text rules.
- `storefront/test_support.py`: privacy, validation, history, retries, CSRF, escaping, rollback, concurrent writes and a customer/partner/employee journey.

The model relationship, Django ORM, Form validation, GET/POST handling and template include/extends follow the inspected Lecture 6/7 material. Transactions and request UUIDs reuse the established booking implementation. No dependency or JavaScript is added.

## Verification and limits

All 292 inventory/storefront/accounts tests passed on an isolated file-backed SQLite database, including 19 new support/journey tests and existing booking, cancellation, extension and handover concurrency tests. Django system checks, migration drift and diff whitespace checks passed. The new tests compare full existing booking/payment/refund/allocation/unit/event values before and after support operations.

The journey test follows HTTP requests through public quote, signed checkout/confirmation, partner collection, customer extension with the same units, whole-kit return, support submission, employee resolution and customer reply display. Existing handover tests cover damaged/missing units and maintenance blocking. It correctly stops the rental at Returned — awaiting completion: no fake earning or Completed transition is introduced. The Completed support-eligibility test uses a historical status fixture, not an implemented financial completion operation.

Safari verification on an isolated local database/port 8009 covered customer login, the support form/list, subject-to-description keyboard navigation, submission redirect, employee login/queue, response/resolve and customer re-login to see the saved reply/status/timestamps. Desktop pages were visually inspected. No fixtures were added to the working database. Mobile-width review, full keyboard/accessibility review, human review and hosted CI are not claimed.

The working SQLite database was backed up under ignored `docs/ai-use/2026-10-30-support/` before applying 0005. All existing business rows were preserved. Django's normal post-migrate hook added the SupportCase content type and four permission records; existing auth/content-type records were also preserved.

Team work still pending: completion and earnings integration, actual trained-model inference, employee cancellation/refund integration and joint Day 9 signoff. These are outside Danial's customer increment. Day 10 customer work is edge-case/mobile/form polish and report evidence.
