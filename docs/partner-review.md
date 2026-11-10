# Partner integration review and evidence

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

31 October 2026. Shounak B, Day 10. Branch: `shounak/partner-review`, based on partner-maintenance `50756be`. This is a technical review and evidence outline for the student's own report contribution, not a finished assessed report section.

Update, 1 November: this page retains the historical Day 10 findings. Partner review is now merged, and Poorvek's real completion/earnings and ML integration are also in main. See [current partner readiness](day11-day12-partner-readiness.md) for the completed integration tests, real completion evidence, repeatable demo and Day 11–12 checks. The Completed display test now exercises the real completion service rather than assigning a fixture status.

## Scope and decisions

Reviewed Danial's confirmation, cancellation and extension integration with shared stock, packing, whole-kit return and maintenance. This supports CUS03-CUS05 and PAR04-PAR06. No allocation/return transaction defect was identified in the inspected paths and passing regression suite. Two presentation issues were corrected:

- Partner booking list and packing detail previously labelled every booking with a return record as awaiting completion, even if its stored state was Completed. They now use the existing `Booking.display_status`. Pending returns retain their pending label; completed history shows Completed. Historical return-event notes remain unchanged.
- Partner forms now include the existing shared error-summary template. Each visible field error links to its input; existing inline errors, submitted answers and server validation remain. The existing common feedback script focuses the summary; this increment adds no JavaScript or CSS.

The extension contract records Danial's later 17:00 Singapore request cutoff, superseding the original PRD's 18:00 request rule. Return/overdue timing remains 18:00. The approved whole-kit return simplification remains: every allocated unit must be inspected together. Neither source DOCX was edited.

Sources inspected: PRD 1.2 detailed CUS03-CUS05/PAR04-PAR06; team plan 1.1 Member B Day 10; local assessment brief page 6; Lecture 6 PDF page 52 (slide 51, foreign keys); Lecture 7 PDF pages 18/20 (slides 17/19, form validation and retaining submitted values). This increment reuses those Django form/template/relationship patterns; existing transaction protection is retained.

## Review findings and checks

| Integration | Behaviour checked | Evidence |
| --- | --- | --- |
| Confirmation -> allocation | Quote is read-only; confirmation reloads current terms/approval/combined stock and saves accepted lines, requirements, exact allocations, payment and event together. | Existing `storefront.test_booking` tests, including stale terms, failure rollback and independent-connection last-unit competition. |
| Cancellation -> reusable stock | Eligible customer cancellation keeps allocation history but excludes it from active stock conflicts; one refund and event are saved with Cancelled. A fresh purchase can reserve those same units. | Existing `storefront.test_cancellation`; new partner review HTTP cancellation/rebooking test checks both packing histories and two payments/one refund. |
| Extension -> partner packing | Check the same units against the extra dates; preserve accepted daily rate and commission. Save extended dates, separate payment and event together. No replacement unit is chosen. | Existing `storefront.test_extension`, including extension versus new-booking competition, deadline, stale review and payment/event rollback; packing screenshot 01. |
| Return -> maintenance | Missing/invalid inspections save nothing. Successful whole-kit return saves one return, six inspections and one event; damage sets Maintenance and flags the later booking. | Existing `inventory.test_handover` and `inventory.test_day89_integration`; new error-navigation/no-write test; browser evidence 02-05. |
| Repair -> reservations | Repair restores condition and clears the maintenance warning; dated allocations continue blocking overlapping quotes. | Existing `inventory.test_maintenance`; browser evidence 06-07 and isolated database verification. |
| Completed history | A completed returned booking shows Completed in both partner list and detail. | New `inventory.test_partner_review` fixture test. This sets a historical status directly for display verification; it does not exercise financial completion. |

## Data-model evidence to explain

These are inspected implemented relationships, not proposed new tables. See `inventory/models.py` and `storefront/models.py` in the Django project.

| Records and relationship | Why it exists / invariant |
| --- | --- |
| User -> Shop (one-to-one); Shop -> EquipmentType/EquipmentUnit/Package/AddOn (one-to-many) | Ownership starts from the signed-in account. Submitted shop IDs cannot grant another shop's access. |
| EquipmentType -> EquipmentUnit (one-to-many) | A type describes a kind of item; a unit is a particular physical item with code and condition. Unit code is unique within its shop. |
| Package -> PackageComponent -> EquipmentType | Components specify quantities. Packages share physical stock; there is no independent package stock counter. Each package/type pair is unique. |
| Package -> PackageAddOn -> AddOn | The through table records permitted extras, with one link per package/extra pair and same-shop validation. AddOn references an equipment type and quantity. |
| Booking -> BookingLine -> BookingRequirement | Accepted names, descriptions, daily prices and required quantities are frozen independently of later catalogue edits. One Base line and unique selected extras are constrained. |
| Booking -> UnitAllocation -> EquipmentUnit | A dated allocation reserves an exact unit. Booking/unit pairs are unique; service validation compares dates, shop and total quantities with the accepted requirements. |
| Booking -> Payment / RentalExtension / BookingEvent | Initial and extension payments remain separate. Extensions keep prior/new dates and original rate. Events preserve actor and time. Unique request keys make retries safe. |
| Payment -> Refund (one-to-one) | A cancellation reverses the original payment once; it does not erase payment/allocation history. |
| Booking -> KitReturn (one-to-one); KitReturn -> UnitInspection (one-to-many); UnitAllocation -> UnitInspection (one-to-one) | One whole-kit return groups one condition/notes result per allocation. Missing units/requirements block the operation; all writes roll back together on failure. |
| EquipmentUnit -> UnitConditionEvent (one-to-many) | Deliberate maintenance/retirement/repair actions keep actor, reason, previous/new states and a unique request key. Damage evidence remains in UnitInspection. |

Physical condition is persisted as Active/Maintenance/Retired. Available/Reserved/Rented, overdue and attention labels are derived. A recorded return is not a fifth booking state. Accepted currency totals use Decimal values; commission is a stored fractional rate. At the original Day 10 review, financial completion/earnings was missing. It is now implemented as Booking -> Earning (one-to-one), preserving accepted gross, commission rate, commission and partner amount; the new readiness guide covers its actual verification.

## Local screenshot evidence

All captures use fictional records in `/private/tmp/kitlab-partner-review/preview.sqlite3`, not the working database. The scenario clock is 5 November 2026 10:00 Singapore; the original purchase was made at the preceding day's fictional time. Screenshots and detailed AI evidence are local and ignored, so these links require Shounak's checkout and are not portable report assets until the group deliberately selects/copies them.

| Capture | Explain in your own words |
| --- | --- |
| 01 extended packing, desktop (`ai-use/2026-10-31-partner-review/01-extended-packing-desktop.jpg`; local evidence unavailable in this checkout) | Three original days at $48/day = $144; two extra days = $96; total $240. The six exact units and accepted optional microphone remain assigned through 9 November. |
| 02 invalid inspection, 390px (`ai-use/2026-10-31-partner-review/02-return-errors-mobile.jpg`; local evidence unavailable in this checkout) | The error summary focuses after rejection; its link reaches the missing damage-notes input. The Good/Damaged choices remain filled. |
| 03 recorded return, 390px (`ai-use/2026-10-31-partner-review/03-whole-kit-return-mobile.jpg`; local evidence unavailable in this checkout) | Every unit has a result; damaged microphone is Maintenance. Returned remains awaiting financial completion. The unit table has its own horizontal scroll region on phones. |
| 04 affected future booking, 390px (`ai-use/2026-10-31-partner-review/04-damage-attention-mobile.jpg`; local evidence unavailable in this checkout) | The later booking stays Confirmed with its original microphone; the warning identifies the problem rather than silently replacing equipment. |
| 05 maintenance before repair, 390px (`ai-use/2026-10-31-partner-review/05-maintenance-before-repair-mobile.jpg`; local evidence unavailable in this checkout) | A condition action needs a reason; the screen connects damage evidence and affected bookings. Damage is recorded in the inspection, so there is no separate manual maintenance event yet. |
| 06 repair history, desktop (`ai-use/2026-10-31-partner-review/06-repair-history-desktop.jpg`; local evidence unavailable in this checkout) | The owner records completed repair; the Active condition, actor/time/reason and original damage inspection are all visible. |
| 07 future booking after repair, desktop (`ai-use/2026-10-31-partner-review/07-future-booking-after-repair-desktop.jpg`; local evidence unavailable in this checkout) | Maintenance attention clears while original dates and exact assigned units remain. Collection still waits for its allowed date/time. |

Browser checks measured document width equal to viewport at 390px on return error/maintenance/affected packing pages, 320px on affected packing and 1280px on desktop packing/maintenance. Keyboard activation of the error link focused the microphone notes field. These are browser viewport checks, not physical-device or full accessibility certification.

Isolated database readback after the browser journey confirmed one return, six inspections, one Returned event, one repair event, unchanged original $144 payment plus $96 extension payment and total $240. Both bookings retain exact units `[1, 2, 3, 5, 6, 11]`. The repaired future reservation still blocks an overlapping quote. The returned booking remains Collected.

## Reproduce automated verification

Run from `kitlab/kitlabproj` using the approved Python 3.14.7 environment. Use a disposable settings module importing `kitlabproj.settings` and overriding the SQLite `TEST.NAME` to a separate file. Retain the configured IMMEDIATE transaction mode. A file-backed test database is necessary for the existing separate-connection races; a shared in-memory database can instead produce table-lock errors.

```text
../venv/bin/python manage.py test inventory storefront accounts --settings=<isolated_settings> --noinput
../venv/bin/python manage.py check --settings=<isolated_settings>
../venv/bin/python manage.py makemigrations --check --dry-run --settings=<isolated_settings>
```

Actual local commands and logs are retained in ignored evidence. Final results: 325 tests passed; system check and migration drift checks passed; migrations applied in the temporary preview database; no application dependency, schema or JavaScript change. The expected ranker-failure regression logs a fallback warning during the suite; this is not trained-model integration evidence.

## Student review and report outline

Choose a small set of the screenshots above, then write your own account of the partner's goal, actions, outcome and server-side protection. Use the relationship table to explain why requirements and physical units are separate and how customer actions affect packing. Refer to tests for rollback/concurrency claims; a screenshot alone cannot establish them.

Personal reflection prompts, intentionally unanswered: Which generated changes did you inspect? What did you change or reject? How did you verify the status-label fix and error links yourself? What did you learn about snapshots, allocation history and transactions? Which part still depends on a teammate? Record your actual review/modifications and learning; do not present generated notes as your own reflection.

## Historical handoff at the Day 10 review

Poorvek's financial completion must verify the full return, reconcile accepted total/commission including paid extras/extensions, create exactly one earning, set Completed and record history atomically. Integrate the partner action and own-shop earnings view against that agreed interface, then test retries, permissions, rollback and a full joint journey. Existing display fixtures do not satisfy that requirement.

Shounak subsequently requested committing this increment and publishing `shounak/partner-review` to origin. The branch remains separate from main; no main merge, hosted CI result or teammate signoff is claimed. Existing local CODE_REVIEW edits and the untracked team integration contract are preserved. A subsequent integration brought origin/main `7e13087` into this branch, including Day 11 customer evidence and Day 12 regression fixes. Combined verification passed 327 Django tests, eight calendar tests and all eight isolated customer rehearsal groups. System and migration-drift checks passed. No new manual browser walkthrough or hosted CI result is claimed for this sync.
