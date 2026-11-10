# Day 10 customer review and evidence

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

30 October 2026. Danial's customer polish and review increment, based on merged Day 9 main `ec77604`. Scope: existing customer dates/prices/errors, narrow layouts, keyboard navigation and evidence preparation. No new customer story, dependency, schema migration or financial policy.

## What changed

- Catalogue, kit quote, extension and customer support forms show an error summary with links to the fields needing correction. Existing values and inline errors remain. A four-line progressive enhancement focuses the summary after a rejected request; the links and validation work without JavaScript.
- The shared layout has a keyboard skip link and consistent visible focus outlines. Hidden stale results stay hidden even if their component CSS defines a display rule.
- Phone date fields stack vertically. Grid children and long names/references can shrink and wrap. Narrow price/detail rows stack labels above values, and form controls use a readable phone font size.
- Availability results no longer disappear on a timer. Dismissal remains explicit. Typing or changing dates/extras hides the old quote, notification and suggestions until another availability check.
- Checkout correctly says “1 day”. The catalogue labels the budget as a base price and its empty state suggests trying other dates as well as other filters.
- `Booking.display_status` shows Returned — awaiting completion only for a Collected rental with a return record. Completed history now shows Completed on the customer list/detail. Those queries join the return record instead of fetching it separately for each booking. This changes the label only; it does not introduce a completion/earnings operation.

## Verification

All **298 inventory/storefront/accounts tests passed** on an isolated file-backed SQLite database: 292 existing and six new regression tests. The added checks cover one-day server pricing despite a forged browser total, retained invalid form inputs and error targets, invalid add-ons without checkout, returned-to-completed display, support issue preservation and invalid extension dates without another payment. Existing cancellation, payment, allocation, extension, ownership and concurrency tests continue to pass. Django system checks, migration drift, JavaScript syntax and whitespace checks passed.

Safari browser checks used fictional data on a separate temporary SQLite database at localhost port 8010. A temporary review page embedded the real application in fixed-width same-origin frames and displayed measured viewport/document widths. The harness and its SAMEORIGIN frame setting exist only in that preview process; production settings were not changed.

| Check | Observed result |
| --- | --- |
| Catalogue errors at 320px | Viewport/document both 320px; no overflow; summary received focus; submitted start/budget preserved. |
| Kit quote at 390px | Viewport/document both 390px; readable stacked price rows and extras; changing an extra removed the old quote and suggestions. |
| Catalogue at 700px | Viewport/document both 700px; filters and cards wrap within the page. |
| Checkout at 1024px and 320px | Viewport/document match both widths; one-day duration and $40.00 base price correct; responsive columns/stacking. No purchase submitted. |
| Booking support at 390px | Viewport/document both 390px; subject/description form and customer navigation fit. |
| Long title/description and $999999.99 kit at 320px | Viewport/document both 320px and no overflow. Fictional stress fixture was restored afterward. |
| Keyboard navigation | Safari Option-Tab revealed a focused skip link; Return moved to `#main-content`. A rejected form focused its summary; Option-Tab/Return followed its first error link to `#end`. Add-on anchor focus outline was visible. |

These are browser layout viewport checks, not physical iPhone/Android device certification or a complete screen-reader/WCAG audit. The working database was not seeded or migrated for this increment. Human teammate review and hosted CI remain separate checks.

## Money review for the team

Read `storefront/payments.py`, `cancellation_service.py`, the extension confirmation transaction and `oversight.py` alongside Payment/Refund constraints. Initial and extension entries derive amounts from accepted server records inside their rental transaction. Customer cancellation rechecks status/cutoff/ownership, preserves the original payment and records one full refund; retries reuse the recorded outcome. Oversight reconciles accepted daily totals, the original charge, extension chain, payment keys and refunds. No additional money defect was identified in these inspected paths; the existing regression suite provides the runtime evidence. This is not a claim that future employee cancellation or completion earnings are implemented.

## Screenshot evidence and report prompts

These captures contain fictional local preview data. The outer review controls/diagnostics identify the layout viewport; they are not product UI. Screenshots are viewport captures rather than full-page exports.

| Evidence | What the student can explain in the report |
| --- | --- |
| [320px error summary](evidence/day10/mobile-errors-320.jpg) | Missing end date and negative budget are explained; error links and retained input help recovery. |
| [390px quote and extras](evidence/day10/mobile-quote-390.jpg) | Extras remain optional, prices are readable, and accepted dates determine the inclusive total. |
| [1024px checkout](evidence/day10/desktop-checkout-1024.jpg) | One-day price/duration, explicit consent and simulated checkout review. |
| [390px support](evidence/day10/mobile-support-390.jpg) | A customer opens support from an owned booking; the form fits a phone layout. |
| [Keyboard skip link](evidence/day10/keyboard-skip-link.jpg) | Keyboard users can bypass the repeated navigation with a visible focus indicator. |

Use these as evidence notes when writing your own customer-story sections. For each selected screenshot, explain the customer's goal, the input, the visible outcome and the server check that protects it. Pair the quote/checkout evidence with the existing booking transaction tests, and support evidence with the Day 9 privacy/reply tests. Describe the completed-label fixture as a display test, not a completed financial workflow. Add your own review/modifications and AI-use reflection; this document is not a finished assessed report section.

Day 11 is feature freeze and critical defect fixing, plus a clean customer demonstration route. The team's completion/earnings and trained-model integration remain outstanding release dependencies.
