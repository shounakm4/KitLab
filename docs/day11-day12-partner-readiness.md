# Partner completion, rehearsal and regression

1 November 2026. Shounak B. Branch: `shounak/partner-release-checks`, starting from merged main `9bdafa2`.

This is a technical handoff and rehearsal guide. It is not the assessed report or a claim of student/teammate review.

## Deliverable status

| Increment | Delivered | Remaining human work |
| --- | --- | --- |
| Days 8–9, PAR04–PAR06 | Real completion/earnings exercised with exact-unit extension, whole-kit inspection, damage, future attention, repair, retries and ownership. Existing recommendation eligibility and model/fallback tests pass. | Review the changes and show the combined journey to teammates. |
| Day 11 partner freeze | Repeatable disposable rehearsal, stock-conflict/damage route, captured browser evidence, release checklist and ranked remaining items below. No new customer/platform feature or application framework. | Shounak rehearses and explains the partner part; group agrees the overall freeze. |
| Day 12 partner checks | Full regression and setup verified in a clean source copy, new Python environment and fresh SQLite databases. Catalogue rerun preserves records. | Poorvek's report proofreading omitted at Shounak's instruction because no draft was available. Group report/release signoff remains group work. |

Poorvek's merged code already implements `storefront.completion.complete_rental`, `Earning`, the partner completion action and own-shop earnings page. This increment strengthens their integration evidence; it does not claim authorship of those features. Completion remains an explicit action after whole-kit inspection, matching the merged handoff. Missing units mean the whole return is rejected; partial returns remain outside the agreed release. The original PRD describes completion after final inspection, while the implemented flow requires the explicit confirmation step; demonstrate and describe that step consistently.

## Start a fresh rehearsal

Run from the repository root:

```bash
kitlab/venv/bin/python scripts/partner_demo.py
```

Choose a local rehearsal password at the private prompt. Open `http://127.0.0.1:8015/accounts/login/`. All four fictional accounts use that chosen password:

| Role | Username |
| --- | --- |
| Bright Events owner | `kitlab_demo_owner_bright` |
| Other shop owner | `kitlab_demo_owner_party` |
| Customer | `partner-demo-customer` |
| Platform employee | `partner-demo-employee` |

The terminal prints the new booking references, relative dates, routes and a temporary `demo-manifest.json` path. No password is saved in that manifest. These accounts exist only in this disposable database. Stop with Ctrl-C and rerun to reset everything. Use `--port 8016` if 8015 is occupied. Prepare the demo on the rehearsal day so its date-dependent actions remain available.

For a passwordless automated setup/rehearsal check:

```bash
kitlab/venv/bin/python scripts/partner_demo.py --prepare-only
```

The tool refuses an existing database or an already configured Django process through the existing `customer_demo.configure` helper. It migrates only the fresh temporary database. It creates fictional accepted purchases using the real services, uses historical clocks only while building historical examples, and serves with the real clock. It never opens or resets the working database. Verification submits CSRF-protected HTTP requests inside a rollback transaction and compares all model rows with their starting values afterward. Do not run with Python's `-O` option: the rehearsal checks use assertions.

## Rehearsal route

Allow approximately five minutes for the partner part, then time your own run against the group's 15-minute total.

1. Sign in as the customer. Use the manifest's `kit` route and `conflict_choices` dates: the future booking already holds the shared projector, so another overlapping kit quote is unavailable. A quote writes no reservation.
2. Open the `extension` route for `rental_reference`. Request `conflicting_extension_end` first: the same assigned units are reserved by the next booking. Then request `extension_end`, review two additional days at the accepted $48/day and explicitly confirm the simulated $96 charge. The rental total becomes $240; the original $144 payment remains separate.
3. Sign out and sign in as the Bright Events owner. Open the manifest's `packing` route. Confirm the six allocated unit codes and accepted microphone requirement.
4. Choose Return entire kit. Mark five units Good and `microphone_code` Damaged. Check the whole-kit confirmation and submit without damage notes: the form rejects it and keeps the selected answers. The error summary links to the notes field. Enter a fictional damage reason and submit. The rental now shows Returned — awaiting completion, with the microphone in Maintenance.
5. Check the completion confirmation and choose Complete rental. Open `/partner/earnings/`: the new rental has gross $240, commission $24 and partner amount $216. A separate older fictional completed rental is present for past-history/model and earnings evidence. Do not add both rows together and call that the new rental's earning.
6. Open `future_packing`: the microphone is flagged, with its original allocated ID retained. Completion of the earlier rental has not repaired the damage. Collection is also blocked until its actual start window.
7. Open `maintenance`, choose Complete repair, enter the completed work and submit. The unit becomes Active and the repair keeps actor/time/reason plus the original damage inspection. Return to `future_packing`: maintenance attention clears, but the reservation still blocks overlapping quotes. No replacement was allocated.
8. Optional cross-role checks: the customer sees Completed and the saved support reply; the employee sees the completed earning in finance. The other shop cannot read the original packing/maintenance record, complete that booking or see its earning.

The automated check additionally verifies missing inspection rejection, completion before return, CSRF rejection, repeated extension/return/completion/repair, exact retained reservations and no duplicate earnings/payment/event. Separate-connection race coverage comes from the full Django suite, not this single-transaction rehearsal.

## Regression and setup commands

From the repository root:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py test inventory storefront accounts --settings=kitlabproj.test_settings --noinput
kitlab/venv/bin/python kitlab/kitlabproj/manage.py check
kitlab/venv/bin/python kitlab/kitlabproj/manage.py makemigrations --check --dry-run
kitlab/venv/bin/python kitlab/kitlabproj/manage.py migrate --check
kitlab/venv/bin/python -m pip check
kitlab/venv/bin/python -m unittest discover -s ml -p test_features.py
kitlab/venv/bin/python ml/verify_artifact.py
kitlab/venv/bin/python scripts/customer_demo.py --prepare-only
kitlab/venv/bin/python scripts/partner_demo.py --prepare-only
```

The file-backed `kitlabproj.test_settings` profile retains SQLite IMMEDIATE transactions for independent-connection locking tests. No test seeds the working database. Optional existing developer checks: `node --test scripts/test_calendar_navigation.cjs`; Node is not an application dependency.

For a fresh environment use exactly Python 3.14.7, create a new virtual environment outside the source directory and install `kitlab/requirements.txt`. The file includes the merged ML pins through `../ml/requirements.txt`, so retain the root `ml/` directory, trusted artifacts and relative layout in any source copy. Run the rehearsal commands with that new environment's Python. They apply the complete migration chain to new databases. Running the partner rehearsal twice produces two independent usable databases; its catalogue loader is also rerun and checked against a full row snapshot.

Actual clean check on 1 November used `/private/tmp/kitlab-partner-clean-source-20261101` with no `.git`, working database, venv or ignored local evidence, and `/private/tmp/kitlab-partner-clean-20261101` for freshly installed pinned packages. All 369 Django tests passed there, both eight-group rehearsals passed, pip/system/migration-drift checks passed and model reload reproduced 65 scores across nine bookings with zero difference. Seven offline feature tests and eight existing calendar tests also passed in the normal reviewed environment. This was a clean source/environment check, not the final submission ZIP or another OS.

The normal local database was separately backed up before applying the already merged `storefront/0006_completion_earnings`. Verification compared every pre-existing table's rows except Django migration/content-type/permission metadata: existing business/auth/session rows were unchanged, the new earning table was empty, and all migrations were applied. No rental was auto-completed or demo-seeded in that database.

## Browser evidence and remaining items

Local ignored evidence is under `docs/ai-use/2026-11-01-partner-readiness/`. Captures use fictional temporary data:

- `01-return-validation.png`: retained inspection choices and linked error summary.
- `02-completed-packing.png`: real Completed rental and preserved damage inspection.
- `03-completed-earnings-desktop.png`: new $240/$24/$216 earning alongside historical demo evidence.
- `04-future-attention-mobile.png`: original future unit is still assigned and flagged Maintenance.
- `05-repair-history-mobile.png`: recorded repair with damage history retained.
- `06-future-after-repair-mobile.png`: Active unit and cleared maintenance warning.
- `07-earnings-mobile.png`: own-shop earnings table with its own horizontal scrolling region.
- `browser-readback.json`: one lifecycle event per action, $240 accepted total/earning and preserved exact IDs `[1, 2, 3, 5, 6, 11]` for both rentals.
- `working-migration-verification.json` and the pre-migration SQLite backup: local setup preservation evidence.

Real browser checks exercised extension conflict/success, invalid and valid whole-kit return, explicit completion, earnings, future attention and repair. Keyboard Enter on the error-summary link focused the microphone notes field. At 390px, future packing, maintenance and earnings had document width equal to viewport; earnings also checked at 1280px. Wide tables scroll within their labelled region. This is browser viewport evidence, not physical-device or full accessibility certification. Full-page captures were saved; desktop earnings and mobile earnings/attention were visually reviewed.

Ranked remaining items at this partner freeze:

1. No unresolved partner code defect was found in the exercised paths and passing suite. If a later critical defect appears, fix and rerun the affected checks before release.
2. Student code review and all-member live acceptance are pending. Explain the shared service flow, accepted snapshots, separate inspection/completion, one earning, damage versus reservation, and SQLite write protection.
3. Group report assembly, final source ZIP/video and final release approval remain the team's deliverables. Poorvek's report proofreading is omitted by request. No teammate approval, hosted CI result or final submission readiness is claimed.

Relevant inspected teaching: Lecture 6 PDF page 52 on foreign keys, and Lecture 7 PDF pages 18/20 on explicit form controls, validation and retaining submitted values. No new application technique, dependency, schema, CSS or JavaScript was introduced by this increment. The demo uses existing developer test/management facilities and the established customer rehearsal pattern.
