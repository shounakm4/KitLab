# Day 8 customer add-on suggestions

> Historical development record. Dates, test counts and pending-work statements below describe that increment. Use [the current demo guide](demo-guide.md), [code guide](code-guide.md) and [testing guide](testing.md) for the present checkout.

29 October 2026. Danial's customer increment. The plan assigns completion and maintenance to Shounak and completion earnings/model inference to Poorvek. This increment implements Danial's suggestion flow and working fallback. It does not claim the team's entire Day 8 gate is complete.

## Customer behaviour

After a valid available quote, the kit page displays up to three optional extras. Each card shows its current daily price and additional cost for the inclusive rental period. Add to booking submits the current date/extra form, adds that one choice and recalculates the full quote. It does not save a booking or payment. Existing extras remain selected. Repeating the same add action does not duplicate it. Normal checkboxes also let customers remove extras.

Editing dates or extras hides the old quote and suggestions until a new check. Without JavaScript the external form buttons still work and every request is validated. Invalid dates, invalid extras or an unavailable combined rental produce no suggestions. Search behaviour stays unchanged.

## Eligibility and fallback

One request-local AvailabilityChecker checks the base kit plus existing selections and each candidate. The allowed relationship, active flag, approved/public kit, shop, equipment ownership, positive quantity/price, reservations, maintenance and combined equipment quantities remain authoritative. Recommendation candidates exclude equipment types already in the base kit or selected extras, even if spare units exist. Ordinary manually selected allowed extras still use the shared combined-quantity availability rules. Several displayed suggestions are alternatives checked against current selections, not a promise they all fit together. Adding one recalculates the remaining suggestions.

The panel is hidden when there are no eligible recommendations; the normal quote remains usable. Selected extras never appear again. Anonymous and new customers can receive suggestions. Fallback orders eligible candidates by the customer's past completed purchases, then completed-purchase popularity, then current price and id for a stable tie break. Only real purchases with a confirmation key, Completed status, a return date before today and a creation time before now count. Current, cancelled and stock-only demo reservations do not count. No fictional order history is added to the actual database.

## Ranking integration for Poorvek

No trained model or inference service exists in the checked-out main at 209078b. Live ML integration remains pending that teammate's implementation. The tested connection point is the optional Django setting `KITLAB_ADDON_RANKER`, a dotted path to a trusted local callable:

```python
def rank_addons(*, package, start_date, end_date, selected_addon_ids,
                candidate_ids, customer_id):
    # return integer addon ids, best suggestion first
    ...
```

`customer_id` is None for anonymous browsing. Inputs include only eligible candidate ids. The provider must use past-only features and return an iterable of integer ids. The customer service ignores foreign ids and duplicates, bounds consumed output, fills remaining places from fallback and always uses database prices. Missing settings/artifacts, import errors, malformed results or inference errors fall back without breaking quotes. Exception types alone are logged, without customer inputs or model messages. The default fallback is a rule-based ranking, not a trained ML prediction.

Provider tests use an isolated fake ranker to verify the interface and failure handling. They do not establish Poorvek's artifact accuracy or real integration. Offered-but-unselected candidates are not persisted by this increment and must not be labelled as training negatives from booking lines alone. Agree the offered-candidate history contract before collecting those labels.

## Purchase and money

Recommendations cannot supply prices, quantities, commission or payments. Added extras pass through the existing QuoteForm, signed review, atomic exact-unit allocation and separate explicit booking confirmation. Accepted BookingLine prices and equipment requirements remain copied snapshots. One confirmation request still produces one payment. The original commission rate already applies to the full accepted total, including paid extras and extensions. Completion earnings remain a separate team operation.

## Files

- `storefront/recommendations.py`: eligible candidates, history fallback and ranking adapter.
- `storefront/views.py`: normalize one suggested choice and attach suggestions to valid quotes.
- `templates/storefront/package_detail.html`: optional cards, visible prices and form buttons.
- `static/js/rental_calendar.js`: hide stale suggestions when choices change.
- `static/css/site.css`: reuse the current panel style for suggestion cards.
- `storefront/test_recommendations.py`: stock, ranking, fallback, page and booking integration checks.

No schema changes or migration are required. Simple purpose comments accompany the new logic. The local Q&A remains outside Git.

## Verification and remaining review

All 273 project tests passed using an isolated file-backed SQLite database, including 15 new recommendation tests and the existing booking, extension and handover races. Django system checks, migration drift, JavaScript syntax and git diff checks passed. An initial fixture assumed a single microphone and queried an already reserved historical interval; those tests were corrected to reserve all microphones and query a later free interval. No production stock logic was changed to satisfy fixtures.

A local preview was opened in Chrome Guest on port 8008, but the computer-use surface rendered a blank content area despite the page title loading. Visual/mobile and keyboard interaction review therefore remain pending. Server-rendered responses and complete add-to-quote-to-confirm behaviour were verified by integration tests. No live customer purchase was made. No commit or push is included.


## Partner integration verification 30 October 2026

On shounak/partner-maintenance, local main was fast-forwarded to 050c260 and merged into the feature branch. The included/selected-type filter and empty-panel behaviour match the small eligibility changes inspected in Poorvek's unmerged ml01-django branch; that branch and its model provider were not merged or enabled here. Completion/earnings remains explicitly deferred at Shounak's request.

All 296 inventory/storefront/accounts tests pass on Python 3.14.7 with a temporary file-backed SQLite test database. The partner journey tests trace a suggested microphone through exact-unit packing, maintenance-blocked collection, repair, conflicting/successful extensions, whole-kit damage inspection, a future-booking warning and repair without replacing units or changing accepted prices. Incomplete extra inspection, missing allocation rows and altered allocation dates are rejected atomically. Existing ownership, retry and independent-connection race tests also pass.

Isolated browser verification covered a three-day quote increasing from $120 to $144 after adding the optional microphone, current choices retained, six-unit packing, collection, damaged whole-kit return, future attention and recorded repair clearing the warning. Quote and packing screens were checked at the default desktop size and 390px with no document overflow. Full trained inference and completion/support remain dependent team work; no full Day 8/9 gate is claimed.
