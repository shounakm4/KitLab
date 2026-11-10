# Day 11 customer freeze and demonstration

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

31 October 2026. Danial's customer review, screenshot evidence and rehearsal preparation on `danial/day11-demo-readiness`, based on merged main `e2dcdcd`. The customer feature set is frozen for this increment. No new storefront feature, application dependency or migration was added.

The review found no new blocking customer defect in the exercised paths. It does not mark the whole team ready to release: trained-model integration and booking completion/earnings are still outstanding.

## Start a fresh rehearsal

From the repository root:

```sh
venv/bin/python scripts/customer_demo.py
```

Choose a password for these fictional rehearsal accounts when prompted. The script creates a new temporary database, applies migrations there, prepares the examples and checks the journey before starting `http://127.0.0.1:8012/`. The password is not printed or written to the manifest. Your working database and existing accounts are not used. Node is not needed for this command.

The printed summary gives the exact dates, booking references, account names and routes for this run. It is also saved as `demo-manifest.json` in the printed temporary folder. Every new run starts fresh with dates relative to today in Singapore. Stop with Ctrl-C; rerun before each rehearsal or recording rather than using an old database whose deadlines may have passed. Use `--port 8013` if the default port is occupied.

For the same preparation and eight smoke-check groups without a server or sign-in passwords:

```sh
venv/bin/python scripts/customer_demo.py --prepare-only
```

An expected 404 may be logged while checking that another customer cannot open the booking. Any failed check exits before starting the server. A successful check rolls back its own confirmations, cancellation, extension, return and support actions, and compares the original saved business values afterward. Your manual rehearsal therefore starts from the prepared examples.

| Account | Purpose |
| --- | --- |
| `rehearsal-customer` | Customer pages and both prepared purchases. |
| `rehearsal-employee` | Support queue, final reply and read-only oversight. |
| `kitlab_demo_owner_bright` | Movie kit partner pages. |
| `kitlab_demo_owner_party` | Already collected Birthday Party Kit and return. |

All four use the password you chose for this disposable rehearsal. The script gives no account access to your working database. Other sample owners retain unusable passwords.

## Customer demonstration route

Aim for roughly four minutes for this segment, then coordinate the other members' sections so the full team demonstration remains within 15 minutes. The timings below are a rehearsal target, not a measured recording.

| Step | What to do | What to explain |
| --- | --- | --- |
| 1. Browse, about 25 seconds | Open Browse Kits. Filter to Movie night or Bright Events, then open Movie Night Kit. | Published records and server filters determine the catalogue. |
| 2. Quote, about 40 seconds | Enter `quote_choices.start` and `.end` from the summary. Select Ambient light set. Check availability; move the calendar month forward/back. | $40/day base + $10/day extra = $50/day; three inclusive days = $150. Months update in place and preserve the selected dates/extra. Other recommendations are optional. |
| 3. Stock conflict, about 25 seconds | Before cancelling the prepared booking, check Movie Night Kit using `conflict_dates`. Then restore the free quote dates. | The existing purchase holds the shared projector/screen. Another package cannot promise those same physical units. A quote itself does not reserve equipment. |
| 4. Confirm, about 40 seconds | Sign in as `rehearsal-customer`, review the free quote, accept the terms and confirm. Open its saved details/My Bookings. | Explicit confirmation saves accepted prices, exact units and one simulated payment. The server checks stock again. No real payment takes place. |
| 5. Cancel, about 30 seconds | In My Bookings, open the older prepared Movie Night purchase identified by `confirmed_reference`. Cancel and confirm the full refund. | Cancellation is before 09:00 on the future start day; one $150 simulated refund releases stock. Keep the newly created purchase as the successful example. |
| 6. Extend, about 40 seconds | Open the Collected Birthday Party Kit identified by `collected_reference`. Choose `extension_end`, review and accept the charge. | One extra day costs the original $85/day; $255 becomes $340. The same exact units stay reserved, with a separate extra payment. |
| 7. Support, about 35 seconds | Open a booking's Get booking support page and submit an issue. Also show the preloaded resolved case using `routes.support_reply`. | Only the owning customer and trusted employees can read their respective case pages. Replies show status/time; resolving support does not change money or stock. |

The collected sample was booked and handed over through the normal services using a historical clock only during fixture preparation. The running application uses the real clock. Explain it as pre-existing rehearsal data, not a customer bypass or a live collection done before its start date.

If the partner section follows, sign in as the Party Pals owner and return the whole extended kit with an inspection for every allocation. The customer then sees Returned — awaiting completion. Do not claim Completed or earnings until the separate team integration exists. For the employee support section, use the newly submitted case and record a final response; the customer can then reopen it and see the reply.

## Freeze review

| Story | Technical check at this freeze |
| --- | --- |
| CUS01 Browse and filter kits | Published catalogue, date/price filters, empty/error states and stock conflict exercised. |
| CUS02 Package detail and customisation | Contents, allowed same-shop extras, prices, calendar and retained choices exercised. |
| CUS03 Quote and confirm a booking | $150 accepted quote, signed review, CSRF, exact allocation and repeat confirmation exercised. |
| CUS04 Booking details and cancellation | Owned history, full refund, retry safety and reservation release exercised. |
| CUS05 Extend a collected rental | Existing units, original rate, one extra charge and repeated confirmation exercised. |
| CUS06 Booking support | Customer issue, employee reply, visible resolution and foreign-customer rejection exercised. |
| ML01 Recommended add-ons | Eligible cards and fallback work. Actual trained prediction remains a team release blocker; do not describe fallback as ML. |

The customer technical checks are complete for this increment. The student/team still need to rehearse together, review the evidence and sign off the release. Do not add new features during the freeze.

## Clean screenshot evidence

Captured in a separate Safari private window using fictional local data on 31 October. These are clean customer viewport captures, without the earlier diagnostic frame controls or unrelated browser tabs. They are not full-page exports or physical-device certification.

| Screenshot | Report/demo evidence |
| --- | --- |
| [Catalogue](evidence/day11/01-catalogue.jpg) | CUS01 catalogue, filters and current prices. |
| [Kit and calendar](evidence/day11/02-kit-calendar.jpg) | CUS02 contents, optional extras and December selection after an in-place month change. |
| [Checkout review](evidence/day11/03-checkout-review.jpg) | CUS03 inclusive dates, selected extra, $150 total and explicit simulated-payment consent. |
| [Confirmed booking](evidence/day11/04-confirmed-booking.jpg) | CUS03/CUS04 saved accepted terms, payment and booking actions. |
| [Extension review](evidence/day11/05-extension-review.jpg) | CUS05 original rate, extra day, $85 charge and $340 new total. |
| [Support reply](evidence/day11/06-support-reply.jpg) | CUS06 owned resolved issue, response and timestamps. |

Use these to write your own customer-story explanations and AI reflection, alongside the earlier implementation contracts and tests. The assessed report itself and the team's first combined report draft are not claimed complete by this evidence pack.

## Verification and remaining work

All 298 Django tests and eight calendar JavaScript unit tests passed. The new demo preparation passed its eight smoke-check groups with actual Django HTTP requests, CSRF checks, rollback verification and dates relative to the current day. System and migration-drift checks passed.

The live Safari rehearsal verified sign-in, checkout and saved confirmation, customer support reply, extension review, and next-month calendar replacement with dates/extra/quote retained and the address unchanged. Exact scroll coordinates remain covered by the existing JavaScript unit checks; no new pixel-level measurement or full accessibility audit is claimed. No product defect requiring a customer code change was found during these checks.

The main outstanding team items are trained-model inference/evaluation, completion/earnings, and the planned employee cancellation/refund integration. First combined report, video rehearsal, code review and release signoff need group participation. Day 12 should concentrate on regression from a clean setup and the remaining release blockers.
