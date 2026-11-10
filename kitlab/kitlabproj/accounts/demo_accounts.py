# keep fictional demo identities separate from public registration rules
from django.contrib.auth import get_user_model


DEMO_PASSWORD = "password"
DEMO_ROLES = {
    "customer_demo1": "customer", "customer_demo2": "customer", "customer_demo3": "customer",
    "partner_demo1": "owner", "partner_demo2": "owner", "partner_demo3": "owner",
    "employee_demo1": "employee", "employee_demo2": "employee",
}
DEMO_OWNERS = {"bright": "partner_demo1", "party": "partner_demo2", "sound": "partner_demo3"}
LEGACY_NAMES = {
    "kitlab_demo_customer": "customer_demo1", "kitlab_demo_customer_1": "customer_demo2",
    "kitlab_demo_customer_2": "customer_demo3", "kitlab_demo_owner_bright": "partner_demo1",
    "kitlab_demo_owner_party": "partner_demo2", "kitlab_demo_owner_sound": "partner_demo3",
    "kitlab_demo_employee_1": "employee_demo1", "kitlab_demo_employee_2": "employee_demo2",
}


def rename_legacy_accounts():
    # callers use a transaction; retain user ids so shops, history and roles stay linked
    users = get_user_model()
    for old, new in LEGACY_NAMES.items():
        user = users.objects.filter(username=old).first()
        if user is None:
            continue
        if users.objects.filter(username=new).exists():
            raise ValueError(f"Both {old} and {new} exist. Resolve the demo name collision before setup.")
        user.username = new
        user.save(update_fields=["username"])
