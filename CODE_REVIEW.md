# KitLab Sprint Code Review

This log tracks Shounak's work as Member B on KitLab, an event equipment rental marketplace connecting rental shops with consumers. Update it after each reviewed increment so Shounak can explain the purpose, design, behaviour and verification of the code during the IS2108 code review. Keep planned tasks separate from implemented work.

## Current baseline

- Updated: 25 October 2026, Asia/Singapore.
- Project sources: `KitLab_PRD.docx` version 1.2 and `KitLab_15_Day_Team_Plan.docx` version 1.1, both supplied from `/Users/shounak/Downloads/`. The plan's closing source note still refers to PRD 1.1; use the supplied PRD 1.2 for detailed story criteria and the plan for its named allocation/schedule.
- Concept reference: idea 2, KitLab, on page 3 of `IS2108_B2B2C_Project_Ideas_Guide.pdf` in the same Downloads folder. The detailed PRD defines the release scope; broader idea-guide examples do not add features to it.
- Danial is Member A, Shounak is Member B and Poorvek is Member C. Danial owns the customer journey/shared layout and recommendation UI. Poorvek owns accounts, roles, platform operations, money records and ML. Shounak reviews Danial's booking/allocation integration; Poorvek reviews Shounak's partner operations and ownership checks.
- The supplied plan uses 15 relative project days. Calendar start and official submission deadline are not recorded here. Its Day 1 policy defaults still require team agreement.
- Software engineering is the immediate priority. No dataset, training or model implementation is claimed. The updated ML01 uses earlier rental choices to rank up to three optional eligible add-ons after package/date selection, with a popular-eligible-add-on fallback for new customers or model failure. Search stays unchanged; package-category prediction and the event questionnaire are superseded. The plan proposes fictional dated histories later; actual generation/training remains deferred.
- The PRD defines 16 stories with named owners, notes and acceptance criteria, all Planned. There is no premium tier: proposed commission applies to completed accepted charges, including paid add-ons and extensions.
- Danial's foundation was imported from `ac36b180e0bede7ae4f3e7e9d89a0ffc6cbb2e8a`. The requested nested layout, PAR02 inventory increment and design documents were developed on `shounak/partner-inventory`. On 25 October 2026, Shounak explicitly requested committing, publishing a PR and merging to main. Earlier no-commit statements below describe their historical stage; current commit/merge state must be verified in Git.

## Agreed future folder layout

This layout was established locally on 25 October 2026. The approved `inventory` app now sits beside the existing `storefront`; any further app boundaries remain subject to agreement.

```text
IS2108proj/
    CODE_REVIEW.md
    kitlab/                    outer project wrapper
        venv/                  local virtual environment, excluded from Git
        requirements.txt
        readme.txt
        kitlabproj/            Django project directory
            manage.py
            kitlabproj/        inner Django settings package
                __init__.py
                settings.py
                urls.py
                asgi.py
                wsgi.py
            <feature apps>/    alongside manage.py when approved
```

The imported project uses the `kitlabproj` settings package and `storefront` app. Local setup uses Python 3.13.5 with the committed pins: Django 5.2.18, asgiref 3.13.0 and sqlparse 0.6.0. Additional app boundaries remain to be agreed. Danial already created the Git history; no new commit or push was made for this reorganisation.

## Member B responsibilities

| Area | PRD stories and responsibilities |
| --- | --- |
| Shop and inventory | PAR02: own-shop editing, equipment types, physical units and ownership checks |
| Packages and add-ons | PAR03: components, quantities, prices, publication checks and same-shop validation |
| Availability | Shared unit selection, date overlaps, shortages, overdue equipment and conflict protection; supports CUS03 and CUS05 |
| Packing and handover | PAR04 and PAR05: exact allocated unit codes, collection eligibility and actor/time records |
| Returns and maintenance | PAR05 and PAR06: per-unit inspection, missing units, damaged units, maintenance and affected bookings |
| Integration and evidence | Coordinate schema/migrations after agreement; repeatable seed data; review A's booking integration; partner/data-model report evidence and demonstration |
| Recommendation support | Day 2: agree past-choice fields with Poorvek and seed allowed add-ons/dated bookings. Day 8: check same-shop permissions and combined availability with Danial. Poorvek retains model ownership and Danial retains the UI. |

Coordinate PAR06 earnings display with C's money records. B's completion operation must integrate with the single earnings record owned by the shared money workflow.

## First task before implementation

Prepare a small relationship sketch and partner page sketch for the Day 1 team review. Do not begin migrations before the group agrees on the shared records.

1. Sketch how Shop, EquipmentType, EquipmentUnit, Package, PackageComponent, AddOn, Booking, BookingLine and UnitAllocation relate. Include allowed package/add-on links and preserved selected-add-on details. A package describes required equipment types and quantities; a confirmed booking reserves exact physical units.
2. Trace a sample shop with one projector shared by two packages. Explain why overlapping bookings cannot both reserve that projector and why another shop's projector is separate stock.
3. Review the PRD defaults with A and C: inclusive start/end dates, no same-day turnaround, Singapore pickup/return times, Active/Maintenance/Retired unit states and Confirmed/Collected/Completed/Cancelled booking states.
4. Sketch partner inventory, package editor, upcoming bookings/packing list, collection/return and maintenance pages. Identify what each page reads or changes and how it restricts records to the signed-in shop owner.
5. Agree the availability interface with A: shop, required type quantities and dates in; exact eligible unit IDs or shortage reasons out. Record open questions before selecting a transaction/concurrency implementation.
6. Identify the records Poorvek will need for past-choice features: booking placement/completion times, allowed candidate add-ons and frozen selected add-ons. Agree the contract on Day 2; do not generate training data or implement the model now. Recommendation candidates must be allowed by the same shop and pass combined stock checks.

Success for this task means Danial, Shounak and Poorvek can trace one kit from equipment definition through booking allocation and return, and agree on the shared fields, date rules and ownership boundaries. Day 2 then covers reviewed initial models/migrations, repeatable seed records including allowed add-ons/dated bookings, past-choice fields with Poorvek and an allocation prototype. Danial still coordinates Django initialization.

## Rules to explain during code review

- Shared equipment: package stock is derived from physical units, not an independent package counter.
- Inclusive dates: 5 to 7 November is three charged days. Another booking may use the same unit from 8 November, subject to its actual return and state.
- Availability checks: exclude overlapping non-cancelled allocations, inactive units and units still held by overdue rentals. Completed bookings preserve their booked intervals.
- Confirmation: a displayed quote reserves nothing. Confirmation must recheck availability and save booking, exact allocations and simulated payment consistently with A and C.
- Ownership: every read and write checks the signed-in owner's shop. Hiding a button is insufficient.
- History: catalogue edits cannot rewrite the accepted booking contents or prices. Units with booking history must be retained.
- Returns: missing units prevent completion. Damage moves a unit into Maintenance and flags affected future bookings; it does not silently cancel or replace their equipment.
- Concurrency: at most one competing checkout may reserve the final unit. The technique must be agreed and tested for the chosen database before calling allocation safe.

The PRD identifies templates, forms, ORM and sessions as lecture foundations. Specific transaction/concurrency techniques require a separate lecture-scope review before implementation; this log does not approve one.

## Completed changes

### 23 October 2026 Sprint review log established

**Purpose:** Prepare a running explanation of Member B's contribution for the mandatory code review and daily sprint evidence.

**Change:** Created `CODE_REVIEW.md` at the repository root. Recorded the new product sources, Member B ownership, deferred ML data work, requested future folder layout and first design task.

**Reasoning:** A text log can be updated alongside small feature changes and reviewed through Git diffs. It preserves explanations while avoiding claims that planned features already work.

**Verification:** Read the supplied PRD, team plan and idea-guide text. Checked that the local repository had no commits before adding this log. This increment contains documentation only; no Django runtime tests apply.

**Human review:** Shounak to review the ownership summary, folder layout and first task. No feature implementation or teammate review is claimed.

### 23 October 2026 Assignment brief kept local

**Purpose:** Keep the course assignment specification available for local reference without publishing it to GitHub.

**Change:** Added a root `.gitignore` rule for `/IS2108 - AY2627S1 - Pair Project.pdf`. Read all seven pages of the local brief as the authoritative course requirements.

**Reasoning:** An ignore rule excludes the untracked assignment PDF from ordinary Git staging while preserving the local file. Other project PDFs are not excluded by this specific rule.

**Verification:** `git check-ignore -v` identifies the matching rule; `git ls-files` contains no assignment PDF; the file remains present locally. No commit or push was made.

**Course clarification:** Pages 2 and 5 require a trained classification/regression model whose output drives storefront automation, persisted with joblib. Page 5 permits synthetic data and AI assistance for model training/persistence. Page 6 allocates 20 percent of the implementation assessment to ML integration and associated user-story complexity. Software engineering can be prioritised early without omitting the required integrated model.

### 23 October 2026 KitLab working instructions established

**Purpose:** Preserve the universal coursework and human-review rules with the new KitLab context and Shounak's technology restriction.

**Change:** Created local `AGENTS.md` covering source priority, Member B ownership, rental rules, the 15-day plan, requested nested folder layout, approval boundaries, meaningful verification, deliverables and Conventional Commits. Added ignore rules for root `AGENTS.md` and detailed local `docs/ai-use/` evidence, preserving the assignment-PDF rule.

**Reasoning:** Future assisted increments need the current KitLab decisions rather than the deleted FPL backlog. Application work is limited to Django/Python, HTML and plain CSS, with joblib persistence. joblib does not train models; training tooling is unresolved and additional libraries require approval. At this earlier increment the add-on predictor was unselected; the updated-PRD entry below supersedes that ML direction.

**Verification:** Checked required instruction sections, local ignore rules, tracked-file exclusions and the still-unborn Git history. No Django application, dependencies, commit or push was created. Shounak should review the instructions; teammate review is not claimed.

### 23 October 2026 Updated PRD and team plan reconciled

**Purpose:** Align future assisted work with PRD 1.2 and team plan 1.1 without implementing their backlog.

**Change:** Updated local `AGENTS.md` and this log with named ownership, all 16 stories remaining Planned, commission-only revenue, and history-based Recommended Add-ons replacing the package-category questionnaire. Preserved the technology restriction, nested folder layout, local-only exclusions, human-review rules and deferred first commit.

**Effect on Shounak:** Core PAR02–PAR06 and shared availability ownership remain. Day 2 explicitly adds allowed add-ons/dated seed bookings and past-choice field agreement with Poorvek. Day 8 adds same-shop and combined-stock recommendation checks with Danial. Poorvek owns training/inference and Danial owns the recommendation UI. Earnings ownership remains shared as specified: Shounak maintenance/partner integration, Poorvek financial records.

**Reasoning:** Recommendations must reuse real catalogue permissions, accepted booking history and the central allocation rules. They cannot bypass stock checks or add charges automatically. Earlier completed rentals alone supply history features; all candidates from one booking stay together in time-based evaluation.

**Source discrepancy:** The plan is version 1.1 and cites PRD 1.1, while the supplied PRD is version 1.2. The PRD states that 1.2 retains the 1.1 feature direction and expands the same 16 stories. Recorded the discrepancy without editing either source DOCX. PRD wording to minimise JavaScript does not override the student's stricter permitted stack.

**Verification:** Compared extracted updated documents against the earlier version 1.0 text, inspected named daily assignments and detailed story criteria, and checked active instructions for stale package-category/ownership claims. Git exclusions and unborn history remain intact. Documentation only; no application tests, dependency installation, source-DOCX edits, commits or pushes apply to this increment.

**First action:** Prepare the Day 1 relationship/rules/partner-page sketch for Danial/Poorvek to review. Include allowed add-ons and identify history timestamps/selected-item records for the Day 2 contract. No model generation or Django initialization is authorized by this documentation update.

## Future change entry format

Append an entry for each meaningful increment when reviewing subsequent work. Record only changes inspected in the working files or verified in Git; do not infer completion from the sprint day.

- Date and title
- Owner and reviewer
- Story ID and acceptance criterion
- Files changed and commit or PR reference once one exists
- Problem addressed and resulting behaviour
- Design explanation and data flow through URL, view, form, model/service and template where applicable
- Lecture connection and any separately approved untaught technique
- Normal, invalid, boundary and permission checks, with actual commands/results or manual steps
- Human review/modifications and remaining limitations
- What Shounak should be able to explain in code review

Keep detailed AI prompts and reflections in the separately maintained local AI-use evidence rather than committing them in this log. An assisted implementation entry should reference that evidence without exposing private material.

## Verification milestones

- Day 3: approved partner can create equipment and publish a real package; foreign-shop requests fail.
- Day 6: shared stock, inclusive date boundaries, competing last-unit reservations, cancellation and role separation pass. Separate connections/requests are required for the concurrency check.
- Day 9: collection, multi-unit return, missing equipment, maintenance conflicts and customer/platform integration work together.
- Day 11: freeze features; document any explicitly agreed scope deferral.
- Days 12 to 15: regression tests, repeatable setup from the extracted source ZIP, demonstration and release checks.

No milestone is marked complete by this initial documentation entry.


### 25 October 2026 Import Danial's foundation and restore agreed local layout

**Owner/story:** Shounak B, setup/collaboration increment supporting future PAR02/PAR03; no new product story completed. Human review by Shounak is pending; teammate review is not claimed.

**Authorization:** Shounak requested importing Danial's committed Django foundation into this local folder in the previously agreed organisation.

**Source:** Fetched `origin/main` at `ac36b180e0bede7ae4f3e7e9d89a0ffc6cbb2e8a` and established local `main` tracking it, preserving existing history. Local instructions, assignment PDF and review notes were backed up before import.

**Files/change:** Moved root `kitlabproj/` to `kitlab/kitlabproj/` and root `requirements.txt` to `kitlab/requirements.txt`. Created local ignored `kitlab/venv/` using Python 3.13.5 and installed the existing pinned requirements. Added `kitlab/readme.txt` and a root README setup link. Combined remote ignore rules with local exclusions for AGENTS.md, the assignment PDF and docs/ai-use/. Updated this review log. No commit, push, feature app or ML dependency added.

**Explanation:** The outer `kitlab/` groups setup files and environment; `kitlab/kitlabproj/` contains manage.py, templates, static assets and the existing storefront app; the inner `kitlabproj/` remains the settings package. Existing BASE_DIR-relative template, static and SQLite paths remain valid after relocation. All 22 moved project files and the requirements file were byte-compared with the source commit and are unchanged. Application logic was preserved. This is project organisation using the existing Django project; no new application technique introduced.

**Actual checks:** Python 3.13.5 / Django 5.2.18; pip check: no broken requirements; manage.py check: no issues; makemigrations --check --dry-run: no changes detected. Django test-client GETs returned 200 for /, /kits/1/, /kits/2/, /kits/3/, /kits/1/checkout/ and /bookings/KL-240118/; invalid kit/booking references returned 404. Shared CSS and base template resolve from relocated paths. git check-ignore confirms all required local exclusions and venv; git ls-files confirms protected local files are not tracked. HEAD and origin/main match at the imported SHA; working changes remain unstaged.

**Limits/talking points:** Smoke checks are not browser visual QA, booking correctness, hosted CI or teammate review. No application models/tests or real booking operations were added. Database migrations were not applied. Existing JavaScript was imported unchanged; Shounak subsequently approved the existing date_range.js and its template integration on 25 October 2026 (see decision entry below). Local layout differs from remote until a separately authorized commit/push. Explain manage.py versus settings package, BASE_DIR, venv isolation and how source history was preserved. Detailed local AI evidence: docs/ai-use/2026-10-25-import-layout.md.


### 25 October 2026 Date script exception and local layout confirmed

**Authorization/decision:** Shounak explicitly approved Danial's existing date_range.js and reaffirmed the previously requested local folder organisation. Updated local AGENTS.md to retain this bounded exception and the local-layout decision. No application code changed and no story status changed. Additional JavaScript is not authorized by this exception. The tomorrow-or-later rule and server-side validation requirement remain.

**Verification:** Confirmed kitlab/ contains requirements.txt, readme.txt, venv/ and kitlabproj/; the latter contains manage.py, the settings package and storefront app. Confirmed the approved script remains present. Documentation-only decision update; no runtime retest needed. No commit/push performed. Human review is the student's explicit annotation approval; teammate review is not claimed.


### 25 October 2026 PAR02 owner-scoped inventory and relationship sketch

**Owner/story:** Shounak B; PAR02 criteria 1–2 implemented for existing trusted shop-owner links, with criterion 3 inventory groundwork. Human review by Shounak pending; Poorvek teammate review and Danial shared-model review not claimed. PRD status not edited.

**Authorization:** User requested the relationship sketch and PAR02 on `shounak/<branch_name>`. Created `shounak/partner-inventory`. Shounak separately approved the proposed three-model schema, Django authentication and compound database uniqueness via the in-chat choice. No commit/push. The earlier uncommitted local-layout reorganisation was preserved.

**Files:** inventory/{models,forms,views,urls,services,tests,apps}.py and migrations/0001_initial.py; project settings/URLs; templates/inventory/*; shared header and site.css; kitlab/readme.txt; docs/design/PAR02-relationship-sketch.html. Local AGENTS.md and ignored AI evidence also updated.

**Behaviour/design:** Shop owner is one-to-one with settings.AUTH_USER_MODEL; owner and approval are absent from partner forms. Pending is the model default. Type/unit shop is server assigned. Every record URL queries inside the signed-in owner's shop, so foreign IDs return 404. Unlinked customer/staff accounts receive 403. Anonymous users are sent to Django sign-in. No public role/owner/approval provisioning and no delete endpoint or inventory admin registration. Basic auth uses Django's built-ins, not custom password handling. Poorvek retains registration/application/review.

A type describes equipment; a unit is one physical item. Unit code is exact/case-sensitive and unique per shop, with both useful form feedback and a database UniqueConstraint. Units keep their database IDs and shop/type on partner edits, while code/state/notes can change. RESTRICT protects referenced owner/shop/type records. State choices are Active/Maintenance/Retired. active_units_for_shop is a deterministic state-only query, explicitly not full availability. Future trusted ORM imports must call model validation; direct bulk writes do not enforce cross-table shop equality automatically.

**Request data flow:** URL → authentication → shop by request.user → record lookup restricted to shop → ModelForm with explicit fields/type choices → validated save → redirect. POSTs require CSRF. GETs do not mutate. The duplicate-code save is inside atomic so an IntegrityError rolls back before showing a useful error; this does not establish safe booking reservation. Templates extend Danial's base and reuse shared cards/buttons/colours. Form labels, linked error/help text, table headers, hidden action labels and focus styles support keyboard/screen-reader use.

**Sketch:** Includes relationship cardinalities, same-shop package/add-on links, frozen booking requirements, exact unit allocations, the shared projector example, inclusive date/time defaults, proposed availability inputs/outputs and quote-vs-confirmation distinction, partner page flow, ownership/approval boundary and future ML history fields. Only Shop/EquipmentType/EquipmentUnit were migrated. Other records are explicitly proposed for teammate review.

**Lecture/reference connection:** Lecture 6 demos/models.py shows ForeignKey(RESTRICT) and OneToOneField; Lecture 7 demos/forms.py and demo06/demo07 show ModelForm editing/validation. Auth helpers and compound uniqueness were separately approved because not confirmed in inspected examples. Verified matching Django 5.2 official auth, ModelForm, constraint and RESTRICT documentation; links in design sketch.

**Actual checks:** Python 3.13.5 / Django 5.2.18. `manage.py test inventory`: 29 tests passed. Coverage includes owner/foreign/anonymous/customer/staff access, foreign type linking, invalid/blank fields, duplicate codes within/across shops, database rejection without forms, a save-after-validation duplicate race, preserved unit identity/state updates, rollback/no partial save, state-only filtering, restricted referenced deletion, missing delete endpoints, escaped text, CSRF, login/logout/unsafe next URL, empty/pending inventory and existing storefront routes. Initial run had two assertions expecting 403 for dashboard POST; corrected to 405 because the dashboard is read-only. That was a test expectation correction, not an access bypass.

`manage.py check`: no issues. `makemigrations --check --dry-run`: no changes detected. `pip check`: no broken requirements. Initial migration applied successfully to the local database after backup; all Django built-in migrations applied too. No local account/shop/demo records created. Tests use a separate test database.

**Browser evidence:** Separate temporary fixture/database on loopback only; never used as real team records. Signed in, created a type/unit, rejected a duplicate-code edit, saved a corrected Maintenance state, edited own shop contact and checked Tab focus reaches Save changes. Inspected at desktop 1280px and mobile 390px. Mobile overflow from absolutely positioned hidden table labels was fixed by positioning the table scroll region; a fresh-origin check confirmed document width equals viewport width (390px). The wide table scrolls inside its region. Evidence under ignored docs/ai-use/screenshots/par02-*.png. No all-browser accessibility certification claimed.

**Limits/next review:** PAR02's real booking-history/non-active allocation integration awaits Booking/UnitAllocation and date-aware availability. Future UnitAllocation→EquipmentUnit must use restricted deletion. No booking concurrency, approval/rejection audit flow, packages, publication, financial records, ML or teammate review implemented here. Customer storefront remains sample data. Read the design with Danial/Poorvek before integrating their records; confirm account model before additional team migrations. No hosted CI run or commit/push.

**Code-review talking points:** Explain type vs unit vs component; how request.user restricts every lookup; why explicit form fields prevent owner/approval tampering; why a database constraint complements form validation; why unit IDs/retirement preserve identity; why state filtering and a small atomic save do not prove booking availability/concurrency.


### 25 October 2026 Current Chen ERD

**Owner/purpose:** Shounak B; requested Chen ERD documenting the current PAR02 records and app placement. Documentation only; no model or migration change.

**Files:** docs/design/KitLab-current-Chen-ERD.svg and .png, editable draw_chen_erd.py and evidence .spec.json. Diagram uses rectangles for entities, diamonds for relationships, attribute ovals and underlined primary keys; min/max participation labels preserve optionality. All inventory scalar fields are shown; auth.User is abbreviated to id/username, with foreign key columns represented by relationships. Current storefront has no ORM records, so future packages/bookings are explicitly excluded.

**Verification:** Compared saved inventory/models.py and Django user relationship. Rendered SVG and 2x PNG; inspected color and grayscale renders; moved two participation labels away from diagonal lines. SVG visual_qa.py preflight passed. No application tests required for this documentation-only increment. Human/teammate diagram review pending; no commit/push.


### 25 October 2026 Whole-app conceptual Chen/EER diagram

**Purpose/authorization:** User requested adding Customer/Shop Owner as User subtypes and the customer's additional relationships so the ERD represents the whole application. Design/documentation increment only; not authorization to implement the proposed schema.

**Files:** docs/design/KitLab-whole-app-Chen-ERD.svg/.png, KitLab-whole-app-ERD.html viewer, six KitLab-Chen-0* SVG/PNG detail sheets, editable draw_whole_app_chen.py and .spec.json. Added a link from the existing relationship sketch. Preserved the current-model-only ERD.

**Coverage:** User ISA Customer/Shop Owner/Employee; ownership and approval decisions; shared equipment types/physical units; package components and allowed add-ons; bookings, accepted source lines/requirements and offered eligible add-on candidates; exact unit allocations; collection/history/returns/maintenance; extensions, simulated payments/full refunds/one completed earning; owned-booking support and employee moderation. Selected attributes are shown, not a full physical column specification. Repeated entities refer to the same record type across six views. Logical domains do not fix future Django app names.

**Decisions/limits:** Roles are conceptual, not newly created inheritance tables. Overlapping vs disjoint and total vs partial specialisation remain unconfirmed. Existing User, Shop, EquipmentType and EquipmentUnit are solid teal; other entities/roles are explicitly proposed/dashed. Same-shop links, extension/support customer equality, line source Package XOR AddOn, one initial payment, one completed earning and immutable accepted history are documented. Quote/availability/recommendation functions and the trusted joblib artifact are behaviour/artifacts rather than extra database entities. No extra excluded marketplace feature introduced.

**Verification:** Re-read PRD 1.2 detailed ACC01/PAR01/CUS02–CUS06/PAR04–PAR06/ADM01–ADM02/ML01 criteria and compared saved inventory models. Corrected draft-package component participation to allow drafts, while retaining publication checks. Reviewed all six color views plus grayscale; repaired clipped participation labels, grouped attribute labels and a booking-line routing conflict. Seven SVG preflights passed; all 26 expected entity/role labels present. Details in ignored docs/ai-use/2026-10-25-whole-app-chen-qa.json. No runtime changes/tests required. Human and teammate design review remain pending; no commit/push or model/migration edits.


### 25 October 2026 PAR02 sketch PDF export

**Request/files:** Converted the saved docs/design/PAR02-relationship-sketch.html to output/pdf/PAR02-relationship-sketch.pdf. Original HTML unchanged. Preserved sections, relationship/availability/page-flow blocks, table, lists and hyperlinks in an A4 print layout with headers/page numbers.

**Verification:** Four pages; all nine section headings present including the whole-app ERD link. PDF text bounds checked with pdfplumber; rendered pages visually inspected, including full-size table/code view. Fixed heading/code-block page breaks. Links retained as PDF annotations. No application/model/migration changes or runtime tests; no commit/push.


### 25 October 2026 Prepare PAR02 commit and PR integration

**Authorization:** Shounak explicitly requested a Conventional Commit, PR and merge of shounak/partner-inventory into main/origin. Includes the existing kitlab/ wrapper reorganisation, partner inventory implementation, setup instructions, design/ERD artifacts and the requested PDF export. Root AGENTS.md, assignment brief, venv, personal database and detailed AI-use evidence remain ignored/local.

**Pre-publication verification:** Refreshed origin; main, origin/main and branch base all matched ac36b180e0bede7ae4f3e7e9d89a0ffc6cbb2e8a. All 29 inventory tests passed again; Django check and migration consistency passed; pip check found no broken requirements. No existing hosted workflow/checks identified. Earlier manual browser evidence remains in the local-only evidence directory. Teammate review is not claimed.

**Scope/reviewer notes:** The PR must call out the moved manage.py/requirements paths for teammates. No training dependencies were added. PAR02 does not yet integrate Booking/UnitAllocation history, date-aware allocation or last-unit concurrency; the whole-app Chen ERD is a design proposal, not proof of implemented stories. Merge against the reviewed head SHA and verify local main against origin/main afterward; record publication results in local AI evidence.

**Artifact portability/checks:** Updated the PDF's local-only file link to the repository document URL before publication. Added .gitattributes marking PDF/PNG artifacts binary because Git otherwise interpreted PDF structural whitespace as a text diff error; PDF content/layout was preserved.


### 27 October 2026 PAR03 partner package management and availability

**Owner/story/authorization:** Shounak B requested completion of his Day 4 deliverables after explicitly requesting a feature-named branch and Conventional Commits. Work is on `shounak/package-management`, based on main `1318ddf`. Scope: PAR03 partner catalogue controls and the shared availability output supporting CUS02; no Day 5 confirmation/money/concurrency implementation. The pre-existing 38 review-note lines and untracked docs/design/team-integration-contract.txt are preserved separately.

**Requirements and taught approach:** Re-read the current team plan's Day 4 allocations, PRD 1.2 PAR03/CUS02 and brief pages 5–6. Lecture 7 demos/forms.py and demos/views.py show explicit ModelForm fields, validation and saving; Lecture 6 demos/models.py shows ForeignKey/RESTRICT and many-to-many relationships. Reused the existing owner-scoped inventory pattern, model validators, shared storefront QuoteForm and availability service. No dependency, model schema, migration or JavaScript added.

**Files/purpose:** inventory/forms.py adds kit, component, extra and allowed-extra forms; inventory/views.py and urls.py add owner-scoped editing, POST-only publication/component removal and a read-only unit preview. templates/inventory/{dashboard,edit,package_manage}.html and static/css/site.css provide semantic forms, CSRF tokens, labels/errors, scoped lists and responsive controls. inventory/services.py corrects Completed allocation handling. inventory/test_package_management.py and storefront/tests.py verify behaviour. docs/day3-day4-contract.md describes the actual interface and limits.

**Data flow/talking points:** request.user -> owned Shop -> owned Package/AddOn/component -> explicit form fields and shop-filtered equipment/extra choices -> validation -> save -> management page. A draft is saved before components; publishing calls existing model validation for approval, positive price and components. Unpublishing stops public list/detail/checkout access without deleting catalogue, booking or allocation records. Components specify required equipment types, not independent stock. Configured add-ons are selected once; their physical quantity is added to base requirements. The preview reuses customer date/extra validation and the same read-only service; it displays exact free unit codes or shortage reasons, never reserves them. Completed allocations retain their original interval, Cancelled allocations release stock, and Collected overdue holds remain.

**History boundary:** Accepted prices/descriptions/components/extra lines do not exist in current Booking. Partner forms therefore protect details, components and permitted-extra links for kits with any booking history; extras linked to such kits protect details while permitting deactivation. Unpublish remains available. Changed offers need new drafts/extras. This is an interim safeguard, not full PAR03 criterion 3 snapshot support: snapshot-aware editing remains dependent on Danial's agreed CUS03 schema. Direct ORM writes bypass these form guards. Future confirmation must protect against concurrent catalogue/stock changes. No concurrency claim is made for these guards or ordinary atomic form saves.

**Automated verification:** From kitlab/kitlabproj, `../venv/bin/python manage.py test inventory storefront kitlabproj.accounts` passed 116 tests; `manage.py check` reported no issues; `makemigrations --check --dry-run` reported no changes. Coverage includes all new endpoints' authentication, role/ownership and CSRF enforcement; foreign/mismatched IDs and field tampering; invalid prices/quantities/duplicate components; pending/rejected/empty publication; last-component removal; valid detail/component/extra edits; allowed-extra replacement and failed-selection preservation; history guards; repeated publish/unpublish; retained booking/allocations; exact/combined stock output, no-write checks, invalid dates/extras, escaping and real decimal quote integration. The previous Completed-reservation test encoded the wrong rule; replaced it with distinct cancellation-release and completion-interval tests. Added a regression check that availability submits to the management URL even after a publication error.

**Manual verification:** Actual Django HTTP/browser flow on localhost:8004 with a separate temporary SQLite database and fictional partner account. Created Presentation Kit at SGD25.50/day; empty publication failed; added one projector component and published; created/configured an extra; verified two exact unit codes for base1+extra1; changing extra quantity to2 reported need3/available2; customer base-only 5–7 November quote was exactly SGD76.50 for three inclusive days; unpublishing removed the kit from discovery. Desktop 1280px and mobile390px inspected with document width equal to viewport390px; checkbox Tab reached Check availability. Screenshot evidence under ignored docs/ai-use/screenshots/par03-*.png. Not a full accessibility or all-browser certification.

**Local runtime:** Existing team migrations inventory0002 -> storefront0001 -> inventory0003 applied successfully to local database after SQLite backup to /private/tmp/kitlab-before-package-management.sqlite3. No migration generated and no demo/user records added to the student's database; browser data is isolated. Setup tests used separate Django test databases.

**Review/limits:** Shounak must review/explain the increment; teammate review, hosted CI, full frozen-history support and safe booking confirmation are pending. Poorvek's approval/moderation UI and shared money contract remain dependencies for the whole journey. Existing rental_calendar.js was not changed; its scope approval remains unresolved under the current no-new-JavaScript instruction. No push, PR, merge or deployment is included. Detailed AI-use evidence stays ignored/local. Commit only this entry and this increment's files, preserving prior uncommitted notes.


### 27 October 2026 Day 5–6 shared allocation verification and PAR04 booking preparation

**Owner/story/authorization:** Shounak B explicitly requested fast-forwarding local main, creating a feature-named branch and completing his Day 5–6 work on Danial's shared implementation. Current branch is `shounak/partner-booking-preparation`; user explicitly requires shounak/ for branch names. Main fast-forwarded from af7c1c5 to fetched origin/main baab945. Pre-existing 38 CODE_REVIEW lines and untracked docs/design/team-integration-contract.txt preserved. The student subsequently explicitly requested committing this increment, opening a PR on origin and merging after conflict/check verification.

**Requirement and teaching:** Re-read PRD 1.2 PAR04 and CUS03/CUS04/CUS05 and team-plan Day 5–6. Lecture 6 demos/models.py supplies ForeignKey/related records; Lecture 7 demos/forms.py and views.py demonstrate Django forms, ORM and server rendering. Reused these and existing owner-scoped inventory patterns. Reused Danial's SQLite IMMEDIATE transaction strategy, checked against Django 5.2 database documentation (linked in docs/day5-day6-partner-contract.md); no new database protection technique/dependency introduced.

**Files and behaviour:** inventory/preparation.py computes packing details from accepted BookingLine/BookingRequirement snapshots and exact UnitAllocation identities; flags non-Active units, overdue/conflicting reservations, missing quantities and mismatched dates without replacing/deleting units. inventory/forms.py adds validated collection/return date and status filters. inventory/views.py and urls.py add GET-only own-shop list/detail; templates/inventory/booking_list.html and booking_packing.html render semantic forms, headings and table; dashboard links to them; static/css/site.css adds wrapping filters and attention notices. Query scope derives from authenticated shop ownership, ignoring submitted shop IDs. Stock-only legacy reservations have no accepted snapshots and are excluded. Cancelled/Completed records remain historical.

**Shared Day 5 integration:** Kept Danial's confirm_booking -> allocate_units -> initial Payment + event transaction and cancel_booking -> full Refund + event transaction. Added check_extension_availability(booking,new_end_date) as a trusted internal read-only interface: Collected only, later date, through 18:00 end day, same exact units, own allocation excluded, conflicts/conditions checked, no price/date/money writes. Future customer extension must authorize/reload and recheck inside protected transaction, then update dates/charge/history together. Full CUS05 is Day 7 and is not claimed. Contract documented for Danial/Poorvek review; teammate agreement not fabricated.

**Minimal repair:** Date-boundary checks found quote overdue detection waited until the next date. inventory/services.py now shares allocation_is_overdue with preparation: an outstanding Collected unit is overdue strictly after its 18:00 Singapore due time, including the same evening. Exact 18:00/18:00:01 behaviour is tested in quote and packing paths. The earlier 403/404 regression had already been fixed in incoming main; no duplicate repair made here.

**Actual verification:** 193 tests passed using separate file-backed /private/tmp/kitlab-preparation-full-test.sqlite3 via DiscoverRunner (inventory, storefront, kitlabproj.accounts). New inventory/test_preparation.py adds 13 tests covering snapshots, exact identities, date/status boundaries, malformed filters, owner/foreign/customer/anonymous/POST protection, maintenance/repair, overdue privacy, inconsistent allocations, retained cancellation history, read-only GETs, extension identity/deadline/conflicts and separate-connection two-package shared-projector race. Race proves exactly one purchase/payment/event, no losing lines and expected allocated quantity. Existing confirmation/cancellation race and rollback/duplicate tests also pass. manage.py check passes; makemigrations --check --dry-run reports no changes; git diff --check passes. Backed up actual local SQLite database under ignored docs/ai-use/2026-10-27-preparation/before-migrate.sqlite3, then applied incoming inventory 0004 and storefront 0002/0003 successfully; no new schema generated.

**Manual/evidence:** Isolated /private/tmp preview database: owner login, booking list, status filtering/empty results, accepted quantities, exact-unit table and Maintenance warning checked in real browser at its existing roughly 604px viewport. Screenshots under ignored docs/ai-use/2026-10-27-preparation/. 390px mobile and full customer-to-partner manual journey remain unverified. No hosted CI/student/teammate signoff claimed. An initial test-file creation used a repository-relative path from manage.py's directory and failed before writing; corrected from repository root. Preview setup initially selected a unit code without shop scope, encountered multiple matches, then correctly scoped by shop; no incorrect unit was changed. Localhost binding required sandbox approval and then succeeded.

**Talking points and limits:** Accepted requirement snapshots say what the customer bought; allocations say which physical units were reserved; unit state says current condition. Needs attention is computed, never a new booking state. Read-only checks do not promise later stock: confirmation must recheck in the transaction. This finishes Shounak's bounded Day 5–6 implementation/checks, subject to human review; it does not claim all-member Day 6 signoff. Collection, returns, extension transaction/UI/payment schema, earnings, employee oversight and ML remain later/other-owner work. Explain the existing 10% commission as inherited implementation pending policy review, not new team approval.

### 27 October 2026 Simple comments for Shounak's source files

**Request and scope:** Shounak requested brief, simple lowercase comments throughout his work. Git history identified the partner inventory, package management and booking preparation contributions (a8a523b, 690cfae, 07aa539). Added comments across 21 source files: inventory apps/forms/models/views/services/preparation/routes, three inventory test modules, eight partner templates, partner CSS sections and two diagram-generation scripts. In shared files, comments focus on Shounak's contribution; imported teammate code and generated migrations were retained. Existing helpful comments were preserved; one outdated comment about missing accepted extra lines was replaced with an accurate description of the existing guard.

**Explanation and checks:** Short comments describe function purpose, ownership filters, saved booking requirements, exact units, form validation, test setup and diagram helpers. Template comments use Django's hidden comment syntax. Python AST comparison confirms identical executable syntax in all changed Python files; template/CSS comparison after removing comments and normalizing whitespace confirms unchanged content/rules. Django system check passes and all 70 existing inventory tests pass. No new test, dependency, migration, application behaviour or UI change. No visual rerun needed for hidden comments; no current live-database migration performed.

**Review status:** Local uncommitted changes on main; no commit/push/PR requested for this increment. Earlier local review notes and untracked docs/design/team-integration-contract.txt remain intact. Shounak should read the comments alongside the functions and ask about any unclear terms. Detailed local evidence: docs/ai-use/2026-10-27-simple-comments.md.



### 28 October 2026 Publish explanation comments

**Owner/scope:** Shounak B explicitly requested committing and pushing the existing explanation-comment changes to main. Includes 21 source files and their comment-review entry; unrelated historical local notes and the untracked integration contract remain local. No application behaviour, dependency or migration changes.

**Verification:** Rechecked Python AST equality and template/CSS content after removing comments: all 21 files retain identical executable content. The updated main with these edits passed all 240 tests against a separate file-backed SQLite database during the Day 7 review; Django system checks, migration-drift and diff checks passed. Hosted CI and human review are not claimed.

**New scope decision:** Shounak assumes a returned kit is returned in full to reduce complexity. This supersedes the earlier partial-return planning for the next PAR05 increment; no collection/return implementation is included in this comment commit. PRD/team acceptance criteria still need reconciliation before implementing that increment.


### 28 October 2026 Day 7 partner collection, whole-kit return and calculated rental activity

**Owner/story/authorization:** Shounak B explicitly requested implementing his Day 7 work and explaining each changed file; then confirmed using a separate branch bearing his name. Work is on shounak/partner-handover, based on main 8772010. Pre-existing local review notes and untracked docs/design/team-integration-contract.txt remain preserved. No commit/push requested for this increment.

**Scope and requirement decisions:** Re-read Day 7–9 allocation and PAR04/PAR05/PAR06 criteria. Direct student instructions replace partial returns with an entire-kit return, while preserving per-unit Good/Damaged inspections, and add calculated Available/Reserved/Rented labels. No new stored booking state or Rented condition is added. Collection/return recording completes this Day 7 increment; financial completion/earnings remain the separately scheduled Day 8 integration with Poorvek. No full PAR05 completion claim is made.

**Implementation/data flow:** inventory/handover.py reloads the owning purchase inside the existing SQLite IMMEDIATE transaction. Collection checks Singapore 09:00 start through 18:00 current end, exact snapshot quantities/dates, unit condition and other physical outstanding rentals, then saves Collected plus actor/time event once. Whole-kit return requires all allocation IDs and consent, saves one KitReturn and per-allocation UnitInspection rows with notes, sets damaged items Maintenance (never reactivates Retired), and records one Returned event together. Equal retries reuse the record; changed retries cannot overwrite history. Exceptions roll back the whole operation. No price, payment or allocation interval is changed. Return leaves Collected plus a visible returned/awaiting-completion label until earnings and Completed can commit together in Day 8.

**Shared integration:** inventory/services.py ignores recorded returns for physical overdue holds but preserves inclusive reservations. preparation.py corrects an overdue-query boundary, treats returned packing as history and rejects returned-kit extensions. storefront/extension_service.py disallows new extension reviews after return; existing confirmation rechecks the helper. storefront/oversight.py stops false overdue flags and exposes pending completion. Customer/partner list/detail templates show consistent return labels. inventory/rental_status.py batches allocations and derives Rented first for physically out units; otherwise non-Active is Unavailable, current/future non-cancelled reservation is Reserved, and no remaining reservation is Available. Condition remains separate; Overdue is a calculated flag. Exact-date stock checks still govern quotes.

**Files/teaching:** See docs/day7-partner-contract.md for the file-by-file reasons and exact service/Day 8 handoff. New models/migration, services, dynamic form fields, two protected routes, reused server-rendered templates and tests follow inspected Lecture 6 relationships and Lecture 7 form validation/GET/POST examples. Existing transaction strategy was checked against official Django 5.2 SQLite documentation. No new dependency, frontend framework, JavaScript or earnings model added. New handwritten code includes simple lowercase explanation comments; ignored local AGENTS.md and a user-requested memory update retain that preference.

**Actual verification:** All 258 tests passed on separate file-backed /private/tmp/kitlab-handover-final-test.sqlite3 via DiscoverRunner for inventory/storefront/accounts, including 18 new tests covering exact collection boundaries/timezone, ownership and CSRF, invalid states/consent, missing equipment, whole-kit completeness, damage notes/maintenance and future warnings, unchanged snapshots/reservation intervals, collection/return rollback, identical and changed retries, stale extension rejection, return of extended rental, employee completion flags, derived labels and two independent database connections racing collection/return. Existing confirmation, cancellation and extension races also pass. System checks, migration drift and diff checks pass. Applied incoming storefront 0004 and new inventory 0006 to local database after SQLite backup at docs/ai-use/2026-10-28-handover/before-migrate.sqlite3; no preview fixtures added to actual data.

**Manual verification:** Isolated preview database/server at 127.0.0.1:8007; real login, inventory labels, packing, collection, five-item whole return (one damaged projector), Maintenance/Unavailable, inspections and actor/time history verified in browser. Inspected 390px mobile and 1280px desktop, document widths match viewport; inventory keyboard Tab focus checked. Screenshots and detailed evidence remain under ignored docs/ai-use/2026-10-28-handover/. Preview template cache required a server restart before final screenshot. Initial test-only import and seeded-future-conflict fixture mistakes were corrected before the successful full run.

**Limits/talking points:** Explain physical condition versus rental activity; a return versus financial completion; why early returns retain reserved dates; one parent return with all per-unit inspections; why an atomic transaction and database uniqueness protect repeat requests; and why no new UI label is a stored booking state. Day 8 must create exactly one earning and Completed/event atomically from accepted totals, including paid extensions. Separate human review, teammate integration, hosted CI and complete end-to-end Day 8 verification remain pending. Original planning documents were not edited; their partial-return acceptance language needs team reconciliation with the student's new assumption.


### 28 October 2026 Partner handover publication review

Shounak explicitly requested creating a PR from shounak/partner-handover and merging it to origin/main. Reviewed the full Day 7 application diff and retained the documented whole-kit return and Day 8 financial-completion boundaries. Fresh pre-publication verification passed all 258 inventory/storefront/accounts tests using a separate file-backed SQLite database, including duplicate handover/return and existing last-unit races. Django system checks, migration-drift and diff checks passed. The earlier isolated browser evidence remains the manual verification; no fresh browser run is claimed here. No changes to dependencies, JavaScript or GitHub settings. Unrelated historical CODE_REVIEW notes and the untracked integration contract remain local. The GitHub connector returned repository 404; authenticated GitHub CLI access was verified for publication. Hosted checks and the final merge result must be verified from the actual PR; this entry does not preclaim them.


### 29 October 2026 Day 8 partial maintenance and partner attention

**Owner/story/authorization:** Shounak B requested reasoned maintenance/retirement, recorded repair, affected-booking and overdue attention handling with simple lowercase code comments on a separate branch. Implements the maintenance part of PAR06 and partner attention under PAR04. Branch: shounak/partner-maintenance, based on main 209078b. The later direct instruction explicitly withdraws merging: keep the branch for the rest of Day 8 after teammates provide earnings/recommendation dependencies. No completion/earnings or recommendation feature is claimed. No PR, push or merge is included in this partial increment.

**Requirement and teaching:** Re-read PRD 1.2 PAR06 criteria 1-2 and the Day 8 Member B tasks. Lecture 6 demos/models.py supplies relational ForeignKey/RESTRICT patterns; Lecture 7 demos/forms.py supplies Form/ModelForm field validation. Reuse the existing approved SQLite IMMEDIATE transaction/idempotency pattern rather than introducing a new framework or concurrency technique. Official references: https://docs.djangoproject.com/en/5.2/topics/db/transactions/ and https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes . Whole-kit returns and the existing 17:00 extension/18:00 return distinction are preserved.

**Behaviour and data flow:** Owner request -> owner-filtered physical unit -> validated action/reason/expected condition/request key -> fresh authorization and condition read inside the protected transaction -> one UnitConditionEvent plus condition update, or rollback. Active -> Maintenance; Active/Maintenance -> Retired; Maintenance -> Active only through Complete repair. Repair is blocked while equipment is physically out on any unreturned Collected rental. Retired is terminal. Identical retries return the original event even after a later repair; changed payload/key reuse is rejected. Bookings, allocation IDs/dates, accepted prices and money are unchanged. Automatic damage still has its existing UnitInspection/return evidence; no historical maintenance events are fabricated.

**Files and explanations:**
- inventory/models.py and migrations/0007_unit_condition_history.py add UnitConditionEvent with unit, action, previous/new condition, required reason, owner, timestamp and unique UUID key. The additive migration does not rewrite unit conditions or booking history.
- inventory/maintenance.py holds owner checks, unresolved real-purchase allocations, valid transitions, safe retries and atomic condition/audit writes. Allocation and collection services continue to reject unusable units; repairs preserve existing reservations and overdue/physical holds.
- inventory/forms.py adds UnitConditionForm and the attention filter. EquipmentUnitForm displays condition as disabled; newly added items start Active. Condition cannot be posted through the ordinary detail editor.
- inventory/views.py connects the maintenance GET/POST flow, history and affected bookings. Ordinary edits save only code/notes so a stale form cannot overwrite concurrent maintenance. Partner list/detail combine stock-integrity reasons with overdue/uncollected/physical-possession warnings.
- inventory/preparation.py adds partner_attention. Collected rentals without KitReturn become overdue strictly after 18:00 on the return day; Confirmed bookings still uncollected after that deadline require employee follow-up. Returned rentals are not physically overdue. The same overdue physical hold is not displayed twice.
- inventory/urls.py and templates/inventory/maintenance.html expose the protected maintenance page, visible instructions, explicit CSRF form, affected-booking links and escaped audit/damage notes. Existing templates/inventory/dashboard.html, booking_list.html and booking_packing.html link to maintenance and show/filter attention. Existing plain CSS is reused; no JavaScript added.
- inventory/test_maintenance.py adds 16 tests covering transitions, audit, retry/stale actions, invalid/foreign IDs, CSRF/methods, escaping, rollback, physical return before repair, reserved intervals, ordinary-editor bypass/stale saves, time boundaries/filters and separate-connection races. inventory/tests.py updates the earlier editor expectations for the deliberate condition-action separation.

**Actual verification:** Both kitlab/venv Python 3.13.5 and isolated Python 3.14.7 passed all 274 inventory/storefront/accounts tests against distinct temporary file-backed SQLite databases, including duplicate-maintenance and maintenance-versus-confirmation races. Django system checks, migration-drift checks and git diff --check pass. Initial new tests used the incorrect fixture type name Projector; corrected to the actual Full HD projector before successful runs. Live database backed up to ignored docs/ai-use/2026-10-29-maintenance/before-migrate.sqlite3; inventory 0007 applied. Existing business/user table counts are unchanged; Django's expected new content type and four model permissions were verified separately. No preview users/bookings/actions were inserted into the live database.

**Manual evidence:** Isolated preview database/server at 127.0.0.1:8008: owner sign-in; record Maintenance with reason/time/actor; affected bookings and overdue filter; repair blocked while physically out; whole-kit return; successful recorded repair; reservation retained; overdue filter empty after return. Maintenance and filter screens inspected at default 1280px and 390px; mobile page width equals viewport width. Keyboard Tab order verified action -> reason -> submit. Screenshots remain local/ignored. No full accessibility audit, hosted CI or teammate review is claimed.

**Python compatibility experiment, not an environment switch:** User confirms the team selected Python 3.14, and authorizes testing before deciding whether to adopt the new venv. Downloaded Python 3.14.7 using existing uv into /private/tmp/kitlab-python314-test/python and created a separate temporary venv. Installed unchanged Django pins plus Poorvek's published ML pins into that venv only. All 274 Django tests, seven ML history/feature tests, pip check, system/migration checks pass. Trusted branch model hash a1229350224d5eb070b0e7557b10bc7e72c1d498a3b2bd3a4660c75796c0cd44 reloaded successfully: 65 probes over nine bookings, exact scores (maximum absolute difference 0.0) and unchanged top-three ranks. Only ml/ files were extracted from branch 2735f3e for this test; that branch was not merged and its other application edits were not tested. Existing kitlab/venv, application requirements and default interpreter remain unchanged. Separate venvs coexist; activation/interpreter selection and shared database use need care. Python 3.14.x versions other than 3.14.7, other operating systems, and Django recommendation integration are unverified. Final dependency adoption is still coordinated with Poorvek.

**Review status and next work:** Local partial Day 8 only; completion with one earning and recommendation integration remain dependent work. Shounak should review the condition service, state/audit transaction, code/notes-only ordinary save, and derived attention flags. Preserve the pre-existing CODE_REVIEW.md edits and untracked docs/design/team-integration-contract.txt separately. Do not merge this branch into main until a later direct request.


### 29 October 2026 Adopt Python 3.14.7 and publish the unmerged Day 8 branch

**Authorization/scope:** Shounak requested adopting the tested upgraded venv, removing the previous venv only if safe, and publishing the branch without merging. Interpret publishing as origin/shounak/partner-maintenance; origin/main is not updated. This increment standardises development setup only; it adds no application story, ML inference, training or recommendation UI.

**Environment:** Installed Python 3.14.7 into uv's permanent user runtime directory, without changing system Python or the default global interpreter. Recreated the ignored kitlab/venv at its existing path with that permanent interpreter. Installed the unchanged Django pins plus the seven ML pins already tested against Poorvek's trusted artifact. Both sets have no dependency conflict. No running KitLab process was using the prior environment; its package inventory contained only the three reproducible Django pins and its directory contained standard venv files. After the replacement passed all checks, archived the old environment to ignored docs/ai-use/2026-10-29-python314-switch/python313-venv-recovery.tar.gz, verified its pyvenv metadata, and removed the old venv directory. Python 3.13 itself remains installed for other work. Databases and project code are outside the venv and were retained.

**Files/explanation:** .python-version records exact Python 3.14.7 for supporting tools. README.md and kitlab/readme.txt describe Python 3.14.7 and correct the stale root-venv commands to kitlab/venv. kitlab/requirements-ml.txt records optional reviewed model dependency pins separately from unchanged kitlab/requirements.txt; installing those packages alone does not integrate or train ML. Ignored AGENTS.md records the approved environment switch and branch-only publication. No runtime application source, frontend code or migration was changed by this environment increment.

**Actual verification on the permanent replacement:** Python 3.14.7; all 274 inventory/storefront/accounts tests passed against a temporary file-backed SQLite database. All seven ML feature/history tests passed. Trusted model reload verified 65 probes across nine bookings with maximum score difference 0.0 and identical top-three ranks. pip check found no broken requirements; Django system checks, makemigrations --check --dry-run, migrate --check and git diff --check passed. The old venv was removed only after these results. Current interpreter's base path is in the permanent user runtime directory, not /private/tmp. Detailed package inventory, original venv pins/metadata, model report and recovery archive remain ignored under docs/ai-use/2026-10-29-python314-switch/.

**Review/limits:** Team must create their own local environment; venv binaries are never published. Use kitlab/venv/bin/python or activate that venv; Python 3.13/3.14 system installations can coexist. The exact ML verifier still rejects other patch versions. Incoming Poorvek ML requirements/service integration require reconciliation when his work is pulled; no merged inference or full ML story is claimed. Preserve pre-existing CODE_REVIEW.md edits, the untracked integration document and the unrelated newline-only project URLs edit. No PR or main merge is requested.


### 30 October 2026 Day 8 and 9 partner integration after main sync

**Owner/story/request:** Shounak B requested updating local main, integrating main into his active Day 8/9 branch and completing available partner tasks. The active branch is shounak/partner-maintenance; the older partner-handover branch is the already merged Day 7 history. On clarification, Shounak explicitly chose to leave Poorvek's earnings/completion dependency pending and finish the other partner tasks. No shared earnings schema, financial completion, support or trained model provider is implemented in this increment. No merge of the feature branch into main is authorized.

**Git integration:** Fetched origin. Local main was exactly two commits behind and fast-forwarded from 209078b to 050c260 (Danial PR #20). Returned to shounak/partner-maintenance and merged updated main with commit 2e60214, chore: sync main into partner maintenance. The only content merge was clean in README.md. Pre-existing CODE_REVIEW.md edits were saved, temporarily stashed, then restored byte-for-byte. Untracked docs/design/team-integration-contract.txt and ignored credentials/evidence were retained. No working application source was overwritten. main remains at fetched origin/main; future feature commits stay on this branch.

**Requirements/teaching:** Re-read PRD 1.2 PAR04, PAR05, PAR06 and ML01 and the Member B Day 8/9 plan. Preserve the approved whole-kit simplification: reject incomplete inspections, rather than adding partial-return storage. Lecture 6 model relationships and Lecture 7 explicit Django form fields/validation remain the application patterns; this increment introduces no framework, dependency, schema migration or JavaScript. Reuse existing server-rendered controls and SQLite IMMEDIATE transactions.

**Code/data flow:**
- storefront/recommendations.py excludes equipment types already included in the kit or selected extras before calling the ranker. Spare stock must not make duplicate-type recommendations eligible. The ordinary manual extra selector and combined availability service are unchanged. The small filter matches the interface and type set inspected in Poorvek's later unmerged branch to reduce integration divergence.
- templates/storefront/package_detail.html hides the panel without eligible recommendations while leaving normal quotes/checkout usable. storefront/tests.py updates the old initial-placeholder expectation. No new browser script is written.
- inventory/preparation.py extracts allocation_integrity_issues to compare accepted snapshot quantities and booking dates with physical allocations. packing_details reuses it, preserving the existing reasons and current/future maintenance/overdue checks.
- inventory/handover.py calls that same helper inside the return transaction before KitReturn/UnitInspection writes. A deleted reservation or changed allocation date cannot be accepted as a complete return. Maintenance and retired conditions still allow inspection on return; damage/repair rules are unchanged. Failed validation leaves every inspection, damage update, Returned event and physical return record unsaved.
- inventory/test_day89_integration.py traces the HTTP/service journey for a suggested microphone: $144 original accepted total, six physical units, maintenance-blocked collection, recorded repair, conflicting extension, successful exact-unit extension to $240 with a separate payment, whole-kit damage, a later booking flagged, repair clearing attention, stable allocations/history and no duplicate return. A second test rejects an omitted microphone inspection without partial records. The completed return deliberately remains Collected pending financial completion.
- inventory/test_handover.py adds missing-allocation and altered-date return tests. storefront/test_recommendations.py adds spare-stock base-type/selected-type exclusion and empty-panel quote tests. docs/day7-partner-contract.md and docs/day8-recommendations-contract.md explain these final rules and boundaries.

**Actual checks:** All 296 inventory/storefront/accounts tests pass on the permanent Python 3.14.7 environment using a separate temporary file-backed SQLite database. This includes seven new tests and the existing independent-connection confirmation/cancellation/extension/handover/maintenance races. Targeted 49 tests passed before the full run. Django check, makemigrations --check --dry-run, migrate --check, pip check and git diff --check passed. No application migration or dependency change was required.

**Manual evidence:** Isolated temporary database/server on 127.0.0.1:8009. The customer quote increased from $120 to $144 for a three-day rental when the optional microphone was added, with its checkbox retained. Partner packing showed the exact six base/extra units; collection and whole-kit inspection succeeded; damaged microphone set Maintenance and flagged the unchanged later booking; recorded repair restored Active and cleared the warning. Quote/packing screens inspected at the default desktop size and 390px, with page width equal to viewport width at 390px. The default desktop viewport was 1155px in the evidence. Screenshots and all preview users, purchases and inspection actions remain in ignored evidence or the temporary database; the user's actual database was not seeded or changed for this preview. Full accessibility, hosted CI and teammate sign-off are not claimed.

**Dependencies and review limits:** A new origin/poorvek/ml01-django branch at 5d48603 was found during fetch. Its contract describes trained inference, category/equipment fallback and matching stock eligibility. It is unmerged and was inspected only; no model setting, artifact, historical data or unrelated account changes were imported into this branch. Poorvek still needs to deliver the completion/earnings operation. Full Day 8/9 team acceptance also needs support/employee cancellation, live model integration and the all-member demonstration. Only Shounak's independent partner work is verified complete here; earnings, full ML and support are not reported complete. Human review is pending. This feature increment is saved locally; no new push or PR/main merge is included.

**Code-review talking points:** Explain why ordinary manually selected permitted extras may share types but recommendations exclude already represented types; why missing physical allocations must be compared with accepted snapshots; why return validation runs inside the protected transaction; why repair restores condition without releasing reservation dates; and why Returned awaiting completion is not the stored Completed state.


### 30 October 2026 Day 9 customer support and rental journey

**Request and scope:** Danial explicitly requested completing his Day 9 work, a simple explanation, then commit/push. Work is on `danial/booking-support` from main `050c260`. Re-read the KitLab PRD 1.2 CUS06/support acceptance criteria, Day 9 allocation, official brief and Lecture 6/7 model/form/template material. This increment adds private booking support and a minimal employee final-response screen needed for the customer reply journey. Separate team completion/earnings, trained inference and employee cancellation work is not claimed. The pre-existing settings comment edit and untracked documents remain outside this increment.

**AI assistance used:** Codex generated the bounded support model/migration, forms, services, customer/employee views and templates, tests and integration notes. Customer support is linked from booking detail; the employee workspace links its queue. Simple comments explain relationships, ownership and retry behavior. No dependency or JavaScript added. User approval precedes implementation and publication; independent human code review/modification and reflection remain for the student and teammates, not claimed here.

**How it works:** SupportCase belongs to one real purchase; its customer is derived through that booking. GET is read-only; validated CSRF-protected POST creates an Open case. A booking-scoped UUID prevents duplicate retries; altered payloads under an accepted key cannot replace the issue. Only the owning customer or a trusted platform employee can access the appropriate case routes. Employees enter one required final reply and atomically save Resolved, actor and time; equal retries reuse the same outcome and changed retries cannot overwrite it. Existing SQLite IMMEDIATE transactions protect concurrent writes. No support operation changes rental dates/status, reservations, physical conditions, payments, refunds or booking events. Templates escape entered text and reuse existing responsive form/grid styles.

**Verification:** All 292 project tests passed on an isolated file-backed SQLite database (273 existing plus 19 new). New tests cover field bounds, foreign booking/case IDs, customer/partner/employee separation, demo-history exclusion, cancelled/completed history eligibility, ignored forged fields, CSRF, escaping, duplicate/changed retries, full business-data invariance, rollback injection, pagination/filtering and separate-connection concurrent creation/resolution. The combined HTTP journey exercises quote, checkout, partner collection, same-unit extension, whole-kit return, support submission, employee resolution and customer reply display. It deliberately retains Returned — awaiting completion pending the teammate earnings operation. Existing handover tests cover damage/missing units/maintenance conflicts. System, migration-drift and diff checks pass. An initial test helper collided with an inherited `detail_url` instance attribute; renamed the helper and reran successfully. No business logic was changed to satisfy that fixture error.

**Manual and migration evidence:** Safari on an isolated temporary SQLite database at port 8009 verified customer login/form/list, keyboard navigation between subject and description, submission redirect, employee login/queue, saved final response, customer re-login and visible resolved reply/timestamps. Desktop screenshots were inspected; mobile/full accessibility review remain pending. Browser AX `setValue` did not fill the response textarea on the first attempt; typing into the field and resubmitting succeeded. No preview records were added to the working database. Backed up the working database to ignored `docs/ai-use/2026-10-30-support/before-migrate.sqlite3`, then applied 0005. A first all-table comparison detected Django's expected new content type/four permissions; a subsequent comparison confirmed all existing business data and old auth/content-type rows were preserved.

**Talking points and limits:** Be able to explain a foreign key, ownership-scoped lookup, form validation, CSRF, POST/redirect/GET, UUID retry protection, one atomic final response, and why resolving a case has no financial effect. See `docs/day9-support-contract.md` for routes, services, data contract and remaining team handoffs. No hosted CI, teammate signoff, full Day 9 team gate or merged PR is preclaimed.

### 30 October 2026 Day 10 customer polish and evidence

**Request and bounded scope:** Danial explicitly requested his Day 10 customer work, commit/push and a GitHub description. Started `danial/customer-polish` from merged Day 9 `ec77604`. Existing PRD/plan scope and inspected Lecture 6/7 form/template material guide this increment. It refines existing customer pages, records customer evidence and reviews the existing money paths. The unrelated settings comment and untracked documents remain local.

**AI assistance and explanation:** Codex generated the small shared error-summary template/focus enhancement, skip link/focus styles, responsive CSS corrections, immediate stale-quote invalidation, persistent dismissible feedback, one-day wording and the customer Completed-label correction. `Booking.display_status` is presentation logic; no booking transition or earning is created. Return records are joined for the customer list/detail. No dependency, schema migration or new business feature. The only new JavaScript file focuses an existing server-rendered error summary; existing calendar/date scripts were adjusted. The student should explain how server validation, error links, keyboard focus and CSS layout cooperate, and why editing a quote never reserves stock.

**Checks and actual results:** All 298 project tests passed on isolated file-backed SQLite (292 existing plus six new). New checks verify one-day duration/server price despite a forged total, error links and preserved input, invalid-extra recovery, returned/completed labels on both customer pages, support text preservation and invalid extension dates without a payment. Existing concurrency and transactional tests pass. System checks, migration drift, JavaScript syntax and diff checks pass. The first patch attempt failed to match a forms hunk and made no changes; corrected before implementation checks.

**Browser evidence:** Safari with a separate fictional database/server at port 8010. A temporary same-origin frame harness measured the real application's viewport and document widths: 320px catalogue errors and checkout, 390px quote/support, 700px catalogue and 1024px checkout all matched without horizontal overflow. Long unbroken title/description and a $999999.99 one-day kit also fit 320px; restored the isolated stress fixture afterward. Verified error-summary focus, Option-Tab/Return to the end-date error target, visible skip-link focus/Return to main content, add-on anchor focus and old quote/suggestions disappearing after an extra changes. Five browser screenshot files are in `docs/evidence/day10/`, containing fictional local data and diagnostic harness controls. Browser access intermittently returned stale/no-window state; refreshing the relevant app state and interacting with the page yielded usable captures. Chrome was unavailable, so no Chrome/device-specific claim is made.

**Money review:** Inspected initial/extension payment helpers, cancellation/refund transaction and financial reconciliation alongside model constraints. Accepted server amounts, original-payment preservation, customer cutoff/ownership checks and duplicate protection remain intact in the inspected paths; no further money defect was identified. Existing passing regression tests are the runtime evidence. Employee cancellation and completion earnings are still separate unimplemented handoffs.

**Report evidence and limits:** `docs/day10-customer-review.md` records changes, browser matrix, source/test evidence, screenshot mapping and prompts for the student's own customer-story report text. The assessed report and personal reflection were not written as a substitute for student work. Human review, full screen-reader/accessibility testing, physical-device testing and hosted CI remain unclaimed. The temporary harness/SAMEORIGIN override never entered application settings or Git; no preview data was inserted into the working database. Day 11 remains feature freeze, critical defects and a clean customer demo route, subject to the outstanding team integrations.


### 30 October 2026 Publish partner branch after support and customer polish sync

**Request/scope:** Shounak explicitly requested pushing the new partner updates and ensuring local main and the feature branch are current. Fresh fetch found main advancing from 050c260 to 7ef07df with merged PR #21 (booking support/employee final responses) and PR #22 (customer form/mobile polish). Local main was fast-forwarded, then integrated into shounak/partner-maintenance. This is a feature-branch sync/publication, not a merge of partner work into main.

**Conflict resolution:** All application files merged automatically. CODE_REVIEW.md had an append-only content conflict; both the existing partner entries and incoming customer/support/polish entries were retained. Local historical review edits were separately stashed before switching branches and are restored after the integration commit. The untracked integration contract and all ignored credentials/evidence remain local.

**Actual verification:** All 321 inventory/storefront/accounts tests passed on Python 3.14.7 with a temporary file-backed SQLite database, including existing partner, support, customer-polish and separate-connection races. Django check, makemigrations --check --dry-run and diff checks passed. Backed up the actual database under ignored docs/ai-use/2026-10-30-publish-sync/before-support-sync.sqlite3, applied storefront 0005_supportcase and passed migrate --check. Compared all pre-existing business/user rows before and after: unchanged. Old content-type/permission rows are preserved, with only expected new model metadata added; the new support table is empty. No preview or customer records were fabricated. No new dependency, manual browser run or hosted CI success is claimed for this sync.

**Remaining boundary:** Completion/earnings and merging Poorvek's trained inference remain separate dependencies; no financial schema or model provider is introduced by this sync. Incoming support provides a final employee reply, not eligible employee booking cancellation. No PR/main merge is requested. The feature branch is published only after the local combined checks pass.
### 30 October 2026 Calendar month navigation and lowercase explanations

**Request and authorization:** Danial requested month changes without a whole-page refresh or jump to the top, simple lowercase explanations throughout the source, then commit/push and a GitHub description. Started `danial/calendar-navigation-comments` from the Day 10 work and fast-forwarded to its merged main `7ef07df` without changing the working edits. The pre-existing settings comment and untracked documents are preserved outside publication.

**Behaviour:** The calendar requests the existing read-only kit page using current unsaved dates/extras, validates the returned month/fragment, then replaces only its calendar contents. The form, current quote and other sections remain on the page. It updates the hidden month field, restores the current scroll coordinates, preserves keyboard arrow focus without scrolling and uses a delegated listener for replacement arrows/day buttons. One pending request prevents duplicate navigation; editing choices aborts the old request and invalidates the old quote/suggestions. Failed or incomplete responses leave the old month usable with a retry message. Normal links retain an anchor fallback. Django stock/range rules remain authoritative; no reservation, payment, migration, new endpoint or installed dependency is introduced.

**Explanations and learning:** Added short lowercase purpose comments to uncovered modules, business functions, model/form options, test helpers/scenarios, migration files and customer/employee templates. Existing useful explanations in inventory, styles, design scripts and project setup are retained. All 78 tracked Python files have unchanged executable ASTs against the committed baseline; comment-only templates and the date helper retain their markup/executable content. Generated migration operations are unchanged. `docs/code-guide.md` provides a simple folder map and explains the page/form/service/model path, ownership, transactions, signed reviews, request keys, money and calendar flow. It is student-requested learning support, not assessed-report text or a claim of independent human review.

**Tests and limitations:** All 298 Django tests pass on isolated file-backed SQLite. Eight additional Node built-in tests in `scripts/test_calendar_navigation.cjs` pass: scroll/date/extra/quote preservation in both directions, focus preservation, duplicate clicks/current scroll while pending, failure/retry, incomplete responses, aborted stale choices, replacement-day selection and cross-month stock warnings. The first fixture omitted bubbling from date controls to the form; fixed the fake event propagation and reran successfully without changing production behaviour for that test mistake. System checks, migration drift, JavaScript syntax and whitespace checks pass. Node is optional developer testing only, not an application runtime requirement.

**Browser evidence:** An isolated fictional Safari preview loaded the real November calendar, date fields and extra choice. Native computer-use access subsequently lost element frames and returned blank screenshots; a later action reported that the user changed Safari, so no further interference was attempted. Full real-browser scroll/failure verification is not claimed. Exact scroll/focus assertions come from the new fake-browser tests. The temporary harness, response-failure controls, isolated database and SAMEORIGIN setting are outside the repository. No working-database fixtures or settings changes were added. Full student/teammate review and hosted CI remain unclaimed.


### Final publication sync: calendar update

Main advanced again during publication to e2dcdcd (PR #23). Fast-forwarded local main and merged it into the existing partner-maintenance branch. Retained both review histories; resolved comment/test-context conflicts by keeping the partner code-validation and recommendation tests, with updated explanatory comments. Application files merged automatically. All 321 Django tests passed on isolated file-backed SQLite; all eight calendar navigation tests passed with Node built-in testing. Django system checks, migration drift, migration application status and whitespace checks passed. No new dependency or database migration was needed for this final calendar sync. Local historical review edits and the untracked integration contract remain outside the commit. This publishes the feature branch only; completion/earnings remains pending and partner work is not merged into main. Hosted CI and a new manual browser walkthrough are not claimed.


### 31 October 2026 Partner integration review and evidence (Day 10)

**Owner/story/request:** Shounak B explicitly requested the Day 10 review, defect fixes, partner-story screenshots and data-model evidence on a new branch. Created from partner-maintenance 50756be; renamed to shounak/partner-review at his request. Existing local CODE_REVIEW edits and untracked docs/design/team-integration-contract.txt are preserved. Shounak subsequently requested committing this increment and publishing the new branch to origin. No main merge requested.

**Sources and rationale:** Re-read PRD 1.2 CUS03-CUS05/PAR04-PAR06, Member B Day 10 in plan 1.1, assessment brief page 6, Lecture 6 PDF page 52 (foreign keys) and Lecture 7 PDF pages 18/20 (form validation and preserving submitted values). Keep the later 17:00 extension cutoff recorded in docs/day7-extension-contract.md, with 18:00 return timing and approved whole-kit return semantics. Reuse existing Django templates/forms and the shared status property; no new technique, dependency, schema, CSS or JavaScript.

**Changes and explanation:** templates/inventory/booking_list.html and booking_packing.html previously treated any return record as awaiting completion, including Completed history. Both now use Booking.display_status; completed packing retains its inspections without current pending-completion wording. Historical event notes are preserved. templates/inventory/form_fields.html reuses partials/form_errors.html so errors link to their inputs and the existing common feedback script can focus the summary. Inline errors and submitted values remain. inventory/test_partner_review.py adds four behavioural checks: HTTP cancellation followed by exact-stock rebooking and preserved packing histories; returned/Completed fixture labels on list/detail; missing damage-note links with retained choices and no partial inspection/condition/event writes; and invalid maintenance/filter error targets with no condition action. inventory/test_preparation.py updates its old summary-wording assertion. No allocation or return transaction defect was identified in the inspected services and passing regression suite.

**Verification:** Python 3.14.7 / Django 5.2.18. All 325 inventory/storefront/accounts tests pass using /private/tmp/kitlab-partner-review/tests.sqlite3 (file-backed SQLite IMMEDIATE), including existing independent-connection booking/extension/cancellation/handover/maintenance races. Four targeted tests passed first. Django check, makemigrations --check --dry-run, migrate --check on the isolated preview, and git diff --check passed. The first full run found one old wording assertion (Please correct); updated it to the reused summary's wording and reran successfully. The expected ranker-failure test logs fallback during the passing suite. No hosted CI claim.

**Browser evidence:** Real localhost browser at port 8014 uses a separate fictional /private/tmp database and scenario clock. Verified owner login, extended six-unit packing ($144 original + $96 extension = $240), rejected damage-without-notes preserving all choices, focused error summary, keyboard Enter on its link focusing the damage-notes field, valid whole-kit return, microphone Maintenance, later booking attention without replacement, recorded repair and cleared attention with reservation retained. Width measurements: 390px error/maintenance/packing; 320px affected packing; 1280px desktop packing/maintenance, all document width equal to viewport. The unit table retains its own horizontal scroll region. Seven captures were visually inspected; screenshot 07 was recaptured at full page after resetting the temporary viewport. Isolated readback confirms one return/six inspections/one Returned event/one repair event; the original and future booking retain units 1,2,3,5,6,11; an overlapping quote remains unavailable after repair. Working database was not seeded, migrated or modified for this evidence.

**Evidence and human review:** docs/partner-review.md maps reviewed integration behaviour, actual model relationships, screenshot prompts, reproduction steps and remaining handoff. Detailed AI-use evidence, logs, preview scripts, snapshots and screenshots stay ignored under docs/ai-use/2026-10-31-partner-review. AGENTS.md and the brief remain ignored/untracked. The evidence outline is not a finished assessed report section; personal reflection prompts remain for Shounak to answer from his own experience. Human review/modifications and teammate signoff are pending, not fabricated.

**Limits and talking points:** Explain the difference between persisted state and display label, accepted requirements and current catalogue, dated allocation history and reusable cancelled stock, and unit condition versus rental activity. Completed status is a display fixture only: financial completion, exactly one earning and own-shop earnings integration still depend on Poorvek. Full Day 8/9 acceptance, trained inference, main merge and joint release signoff are not claimed. Latest inspected origin/main 04e73b6 contains newer customer evidence, not imported by this review branch.


### 31 October 2026 Day 11 customer freeze and rehearsal readiness

**Request and scope:** Danial requested reviewing/completing his Day 11 work and committing/pushing after successful checks. Pulled merged main `e2dcdcd` and created `danial/day11-demo-readiness`. Reviewed the actual CUS01–CUS06/ML01 story titles, existing customer implementation/contracts and the Day 11 freeze target. No new blocking customer defect was found in the inspected/exercised paths, so no product feature or customer business logic was changed. The unrelated settings comment edit and untracked documents are retained locally.

**AI-assisted output:** Added `scripts/customer_demo.py`, a standalone disposable rehearsal tool, plus `docs/day11-customer-demo.md`, six clean screenshots and setup links. It refuses an already configured Django session or existing target database, selects repository settings before Django setup, creates a fresh temporary SQLite database and applies migrations only there. It prompts privately for a fictional-account password only when starting an interactive preview; the manifest contains no password. No new dependency or migration. New source comments remain short/lowercase.

**Fixture and learning boundaries:** Existing services create the future Movie Night purchase, historical collected Birthday Party rental and resolved support example. Only fixture preparation uses a historical clock for booking/handover; the running application uses real Singapore time. Relative dates keep cancellation and extension examples usable on the preparation day. The script does not fake Completed status, earnings or trained inference. The guide gives account roles, exact manifest inputs, a roughly four-minute customer route, expected $150 checkout/$85 extension, screenshot mapping and explicit remaining team handoffs. It provides evidence/planning support rather than writing the assessed report or personal reflection for the student.

**Verification:** All 298 Django inventory/storefront/accounts tests passed on separate file-backed SQLite; all eight existing Node calendar tests pass. The new tool passed eight grouped real Django HTTP smoke checks with CSRF enforcement: catalogue/quote/extras/calendar choices, shared-stock conflict, checkout/idempotent confirmation, eligible full-refund cancellation and stock release, same-unit original-rate extension, partner whole-kit return/customer label, customer support/employee reply/foreign-customer rejection, and complete rollback of rehearsal writes to the starting records. Full saved booking, event, payment, refund, extension, support, return, allocation, inspection and unit-condition values are compared after rollback. Both passwordless preparation and interactive/password-enabled preparation were run successfully. An expected ownership 404 appears in the check logs. System checks, migration drift, script syntax and whitespace checks pass.

**Actual browser evidence:** Used a separate Safari private window on the disposable preview at port 8012 to avoid unrelated tabs and diagnostic harness controls. Checked the catalogue, three-day quote, November-to-December calendar replacement with unchanged address/dates/extra/quote, sign-in, explicit simulated checkout and saved $150 booking details, collected-rental $85 extension review/$340 total, and the customer-visible resolved support reply. Six viewport JPEG captures in `docs/evidence/day11/` were visually inspected before saving. No real purchase/payment was made. Browser form confirmation changed only the disposable rehearsal database. This is a desktop rehearsal, not new pixel-level scroll measurement, physical-device coverage or full accessibility certification.

**Freeze and next responsibilities:** Customer technical demo/evidence preparation is ready for student review/rehearsal. Trained ML, completion/earnings and planned employee cancellation remain outstanding team integrations; the first combined report, all-member recording rehearsal and release signoff remain group work. No hosted CI, independent human code review, complete team Day 11 gate or final-release approval is claimed. The working database was not migrated, seeded or reset by this increment.

### 31 October 2026 Day 12 regression fixes

**Request and scope:** Danial requested fixing the three issues found during Day 12 testing, then committing and pushing. Started `danial/day12-regression-fixes` from merged main `04e73b6`. AI-assisted changes cover public-registration email races, the default SQLite test database and two date-sensitive test fixtures. The existing settings comment edit and untracked documents remain outside this commit.

**Behaviour and explanation:** Registration repeats the case-insensitive email check inside the existing SQLite IMMEDIATE transaction before saving either the user or partner group. Competing requests wait for the write lock; the loser sees an email field error and receives no account or login. The same explicit SQLite configuration requirement used by booking services protects this assumption. This is registration-route protection; Django's standard User email column still permits duplicates through direct admin/ORM writes. No migration or dependency was added. The normal test command now uses a separate file-backed `test_db.sqlite3`, allowing competing connections to wait instead of failing immediately on in-memory table locks. Django creates/removes this ignored test file; the working database is unchanged.

**Date fixtures:** Recommendation history uses explicit creation/history clocks. An overdue Collected kit correctly yields no suggestions while it holds its units; Confirmed/Cancelled purchases remain excluded from completed-history popularity. The support-history fixture cancels before its fictional deadline, independent of the computer date. Production cancellation, overdue-stock and recommendation rules are unchanged. Added short lowercase comments and setup instructions to explain these choices.

**Verification:** The normal `manage.py test --noinput` command passes all 300 tests, including a new deterministic competing-email check and two real simultaneous mixed-case email submissions on separate connections. The full 300-test suite also passes with `timezone.now` advanced 45 days, using a separate temporary test database. All eight Node calendar checks and eight disposable customer-demo check groups pass. Django system checks, migration drift and whitespace checks pass. The demo's foreign-customer 404 is expected ownership enforcement. No new browser or independent human review is claimed.


### 31 October 2026 Integrate current main into partner review

**Request/scope:** Shounak requested integrating newer main into shounak/partner-review and rerunning combined checks. Merged origin/main 7e13087 (Danial Day 11 demo readiness and Day 12 regression fixes) into partner-review based on 6beac00. This is integration into the feature branch; no merge into main, earnings work or ML provider adoption.

**Preservation and conflict:** Saved the pre-existing local CODE_REVIEW patch and untracked integration contract to ignored evidence, then stashed only the review edits. Application files merged automatically. The only conflict was appended CODE_REVIEW content; retained both the partner review and incoming customer entries. Incoming signup code rechecks case-insensitive email uniqueness within SQLite IMMEDIATE registration transactions; incoming tests fix date-dependent history/overdue expectations. Existing partner return safeguards, maintenance, status labels and error navigation are retained.

**Verification:** Python 3.14.7 / Django 5.2.18: all 327 inventory/storefront/accounts tests passed using the isolated file-backed SQLite test settings, including independent-connection races. All eight calendar navigation tests passed. scripts/customer_demo.py --prepare-only passed all eight HTTP rehearsal groups, including checkout/retry, stock conflict, cancellation/refund, same-unit extension, whole-kit return, private support and rollback preservation. Django system check, migration drift and whitespace checks passed. No new migration or dependency was introduced. Rehearsal data uses a fresh temporary database; the working database was not modified. Existing fallback-failure and foreign-booking test diagnostics were expected. No new manual browser walkthrough, hosted CI or teammate signoff is claimed.

**Evidence/remaining work:** Logs and preservation copies remain ignored under docs/ai-use/2026-10-31-partner-main-sync. Completion/earnings, trained-model integration, employee cancellation and full joint acceptance remain separate work. Restore and verify the earlier local review edits after saving the merge. The branch can then be reviewed for a later explicitly authorized main merge.
