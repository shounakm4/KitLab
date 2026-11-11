# KitLab code walkthrough

Start with a user action and follow its data. The current implementation includes
trained recommendations, employee cancellation, support resolution and completion/earnings.

## Folder map

```text
kitlab/kitlabproj/
    manage.py               Django commands
    kitlabproj/             settings and root URLs
    accounts/               registration, roles and employee pages
    inventory/              partner catalogue and physical equipment lifecycle
    storefront/             customer bookings, money and recommendations
    templates/              server-rendered pages, grouped by app
    static/                 plain CSS and small browser scripts
```

Each app has a `tests/` folder. Tests are developer checks, not a normal page request.
Feature apps stay alongside manage.py; the inner kitlabproj package is configuration.
The local virtual environment/database are not source to edit or submit.

Outside Django, scripts/demo.py selects a rehearsal; ml/ prepares/trains/verifies
its saved model. data/raw/ml01-v1/ holds fictional offline training CSVs, not
an automatic import of website shops or customer rental history.

The explicit `load_business_catalogue` management command now imports the six
catalogue CSVs as 30 additional shops, their kits, components, extras and physical
units. It does not import training rental history. Read it in
`inventory/management/commands/load_business_catalogue.py`. It is optional and is not called by the employee rehearsal; existing imported
shops are retained on retry.

## Read one flow in this order

```text
URL -> view -> form -> business service -> models -> template
```

The view checks access and GET/POST. The form checks browser inputs. The service
applies business rules and groups related writes in a transaction. Models define
records/constraints; templates display the outcome. A successful POST redirects,
so refreshing the result page does not submit the form again.

## Story-to-code map

Paths are relative to kitlab/kitlabproj/. Root employee URLs are in
kitlabproj/urls.py; customer/partner URLs are in the feature apps.

| Story / owner | Start here | Rules and records | Screen evidence |
| --- | --- | --- | --- |
| ACC01 / Poorvek | accounts/views.py, forms.py, access.py | Django users/groups, shop ownership | registration, workspace, navigation |
| PAR01 / Poorvek | accounts/partner_views.py | inventory/partner_review.py; Shop, ApprovalDecision | application status, employee review detail |
| ADM01 / Poorvek | accounts/platform_views.py, platform_forms.py | inventory/moderation.py; storefront/oversight.py | listing and booking oversight details |
| ADM02 / shared support, Poorvek oversight | accounts/support_views.py; storefront/support_views.py | storefront/support_service.py, cancellation_service.py, oversight.py | support detail, employee cancellation, finance |
| CUS01-02 / Danial + Shounak catalogue | storefront/views.py, forms.py | quote.py, calendar.py; inventory/services.py | home, package detail |
| CUS03-05 / Danial + shared stock/money | storefront/views.py | booking_service.py, cancellation_service.py, extension_service.py, payments.py | checkout, booking detail, extension |
| PAR02-04 / Shounak | inventory/views.py, forms.py | catalogue models, services.py, preparation.py | dashboard, package management, packing |
| PAR05-06 / Shounak + Poorvek earnings | inventory/views.py | handover.py, maintenance.py; storefront/completion.py | handover, maintenance, earnings |
| ML01 / Poorvek + shared storefront | storefront/recommendations.py | ml_ranker.py, recommendation_model.py | package detail, revised quote |

## Poorvek's six presentation traces

1. **Approval:** review_detail validates the decision form. record_decision checks
   employee access and application version, saving state and actor/reason/time together.
   Public registration cannot grant employee access.
2. **Moderation:** listing_detail passes a reasoned Hide/Restore action to
   moderate_listing. Owner publication and platform visibility are separate;
   accepted bookings remain readable.
3. **Support:** customer booking_support calls open_case for an owned booking.
   Employee support_detail calls resolve_case. One final reply reaches the customer;
   resolving it changes no money, stock or booking state.
4. **Cancellation:** employee booking_cancel requires reason and consent. Shared
   cancel_booking checks an uncollected Confirmed rental and saves one full refund,
   state change and event together. Customer and employee eligibility differ.
5. **Earnings:** complete_rental requires ownership and inspection of every allocated
   unit. Accepted charges, including extensions, produce one earning and Completed
   event. finance displays receipts/refunds separately from earnings; no bank payout.
6. **ML:** recommend_addons filters eligible same-shop extras and combined stock.
   rank_addons builds seven inputs from earlier Completed choices; score_candidates
   uses the trusted classifier. Up to three suggestions remain optional. Add to
   booking recalculates a quote, not a payment. Cold-start/model failure uses fallback.

## Rules to explain at the relevant line

- Server values determine roles, prices, shop/customer identity and booking state.
- Quotes read stock; explicit confirmation rechecks and reserves exact units.
- SQLite IMMEDIATE transactions protect competing writes; this is database-specific.
- Request identities prevent duplicate charges/refunds/earnings; failed writes roll back.
- Extensions preserve units/rates and close strictly before 17:00 on the current end
  day; physical return is due by 18:00 Singapore time.
- Inspection and completion are separate. Damage creates Maintenance without a fee
  or automatic replacement.
- Actual earlier Completed events establish ML history; final selection is a training
  label, never an input for the same booking.

## Tests and historical records

Use [testing.md](testing.md) for focused/full checks. storefront/tests/base.py holds
shared fictional catalogue setup without test methods. File-backed test settings
exercise independent-connection SQLite competition.

Use [demo-guide.md](demo-guide.md) to rehearse. Dated contracts/reviews describe past
increments; their old pending-work statements are not current feature status.
