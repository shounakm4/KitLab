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
