# Shared local demo logins

The eight agreed usernames are kitlab_demo_customer, kitlab_demo_customer_1,
kitlab_demo_customer_2, kitlab_demo_owner_bright, kitlab_demo_owner_party,
kitlab_demo_owner_sound, kitlab_demo_employee_1 and kitlab_demo_employee_2.
Use the private account/setup document for their passwords. Do not commit it.

From this repository root, after normal setup and migration:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_demo_data
kitlab/venv/bin/python kitlab/kitlabproj/manage.py setup_demo_accounts --credentials /absolute/path/to/private-accounts.json
```

The private JSON has an `accounts` list of objects with `username`, `password`
and `role` (`customer`, `owner` or `employee`). Use exactly the eight agreed
usernames and roles. Keep it outside the repository. The command creates missing
accounts, sets passwords only on new/password-disabled accounts, verifies existing
matching passwords, and requires exact role/group/shop ownership. A mismatch rolls
back the whole account operation instead of resetting a user's password or elevating
an existing account. Employees receive only the Platform employees business group;
no staff or superuser privileges are granted.

Customers/employees sign in at /accounts/login/; owners can use /partner/login/.
The custom employee workspace is /employee/. Demo owners' shops are already approved;
use a separate applicant for the approval/rejection/resubmission scenario.


## Trained recommendation rehearsal

After migration, load_demo_data and private shared-account setup, run from this repository root:

```bash
kitlab/venv/bin/python kitlab/kitlabproj/manage.py load_recommendation_demo
```

The command expands the six published demo kits to eight eligible same-shop equipment
extras each, with dedicated fictional stock. It retains existing prices, unit states,
booking snapshots, accounts/passwords and earlier history. Included equipment types are
excluded from each candidate pool. No runtime model code, training data or artifact is replaced.

It creates eight V2 fictional completed Presentation Kit rentals: four with ambient/disco
lighting for kitlab_demo_customer, and four with microphone/screen/cable for customer_1.
Each follows the shared payment/allocation/collection/inspection/completion/earning services
under an explicit historical fixture clock. DEMO-ML01-V2 references and event/inspection
notes label them fictional. If the earlier eight V1 fixtures exist, they remain untouched;
a fresh database receives only the eight V2 fixtures. Finance includes simulated demo money.

For the clearest comparison, sign in with each account and open the same Presentation Kit
future-date link printed by the command. Observed saved-model outputs on 31 October:

| Account | Model-selected subset (three out of eight eligible extras) |
| --- | --- |
| kitlab_demo_customer | Ambient light set; Disco lighting; Wireless microphone |
| kitlab_demo_customer_1 | Wireless microphone; Projection screen; Power extension cable |

The Movie Night Kit also produces different subsets, but the Presentation Kit better shows
the lighting versus audio purchase histories. These are observed predictions for the saved
model and current prices/history, not hard-coded customer output. More history, changed
stock/prices or a revised model can change results. Suggestions still require explicit addition
and quote/checkout stock revalidation. There is no automatic cart filling or live training.

customer_2 is untouched for cold-start fallback unless separately given completed rentals.
The command verifies both returning accounts use source=ranker and different subsets for the
same kit/dates. A missing model, conflicting fixture or identical-subset preview causes an
error and rolls back new changes. Reruns retain the same fixtures/stock/links and print current
available dates; they never erase history or reset a password. Use only coursework/demo data.

The extension cutoff remains strictly before 17:00 Singapore time; return is due at 18:00.
