import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command, CommandError
from django.test import TestCase

from inventory.demo_data import load_demo_catalogue
from inventory.models import Shop
from storefront.models import Booking
from ..demo_accounts import LEGACY_NAMES
from ..management.commands.setup_demo_accounts import DEMO_ROLES


class DemoAccountTests(TestCase):
    def test_simple_presets_and_retry_keep_roles_and_password_hashes(self):
        # the preset is limited to fictional accounts; repeat setup preserves their hashes
        call_command("setup_demo_accounts", stdout=io.StringIO())
        users = get_user_model().objects.filter(username__in=DEMO_ROLES)
        before = dict(users.values_list("username", "password"))
        self.assertEqual(len(before), 8)
        for user in users:
            self.assertTrue(self.client.login(username=user.username, password="password"))
            self.assertFalse(user.is_staff or user.is_superuser)
            self.assertEqual(user.groups.filter(name="Platform employees").exists(), DEMO_ROLES[user.username] == "employee")
        call_command("setup_demo_accounts", stdout=io.StringIO())
        self.assertEqual(before, dict(users.values_list("username", "password")))

    def test_legacy_rename_preserves_ids_roles_shops_and_booking_history(self):
        # renaming the user leaves foreign keys and completed customer history attached
        self.setup_accounts()
        users = get_user_model()
        ids = dict(users.objects.filter(username__in=DEMO_ROLES).values_list("username", "pk"))
        shops = list(Shop.objects.values_list("pk", "owner_id"))
        bookings = list(Booking.objects.values_list("pk", "customer_id"))
        for old, new in LEGACY_NAMES.items():
            users.objects.filter(username=new).update(username=old)
        call_command("setup_demo_accounts", stdout=io.StringIO())
        self.assertEqual(ids, dict(users.objects.filter(username__in=DEMO_ROLES).values_list("username", "pk")))
        self.assertEqual(shops, list(Shop.objects.values_list("pk", "owner_id")))
        self.assertEqual(bookings, list(Booking.objects.values_list("pk", "customer_id")))
        self.assertFalse(users.objects.filter(username__in=LEGACY_NAMES).exists())

    def test_legacy_name_collision_rolls_back_instead_of_merging_accounts(self):
        # a conflicting new username cannot absorb someone else's history or permissions
        users = get_user_model()
        users.objects.filter(username="partner_demo1").update(username="kitlab_demo_owner_bright")
        users.objects.create_user("partner_demo1")
        before = list(users.objects.order_by("pk").values())
        with self.assertRaisesMessage(CommandError, "Both"):
            call_command("setup_demo_accounts", stdout=io.StringIO())
        self.assertEqual(before, list(users.objects.order_by("pk").values()))

    def setUp(self):
        # use separate test passwords, never the shared document credentials
        load_demo_catalogue()
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "accounts.json"
        self.path.write_text(json.dumps({"accounts": [{"username": name, "role": role, "password": "Local-test!57942"}
                                                      for name, role in DEMO_ROLES.items()]}))

    def setup_accounts(self):
        # silence command output while exercising the real setup operation
        call_command("setup_demo_accounts", credentials=self.path, stdout=io.StringIO())

    def test_setup_and_retry_preserve_passwords_and_employee_scope(self):
        # a second setup verifies the same accounts without resetting passwords
        self.setup_accounts()
        User = get_user_model()
        before = dict(User.objects.filter(username__in=DEMO_ROLES).values_list("username", "password"))
        self.setup_accounts()
        self.assertEqual(before, dict(User.objects.filter(username__in=DEMO_ROLES).values_list("username", "password")))
        self.assertEqual(len(before), 8)
        for user in User.objects.filter(username__in=DEMO_ROLES):
            self.assertFalse(user.is_staff or user.is_superuser)
            self.assertEqual(user.groups.filter(name="Platform employees").exists(), DEMO_ROLES[user.username] == "employee")

    def test_different_existing_password_rolls_back_new_accounts(self):
        # a mismatch cannot overwrite an existing login or leave partial new accounts
        User = get_user_model()
        owner = User.objects.get(username="partner_demo1")
        owner.set_password("Different-test!57942")
        owner.save()
        count = User.objects.count()
        with self.assertRaises(CommandError):
            self.setup_accounts()
        self.assertEqual(User.objects.count(), count)
        owner.refresh_from_db()
        self.assertTrue(owner.check_password("Different-test!57942"))

    def test_existing_unprivileged_account_is_not_promoted(self):
        # a matching username alone cannot grant an existing account employee access
        User = get_user_model()
        User.objects.create_user(username="employee_demo1")
        with self.assertRaises(CommandError):
            self.setup_accounts()
        self.assertFalse(Group.objects.filter(name="Platform employees").exists())

    def test_invalid_new_password_is_a_clear_command_error_and_rolls_back(self):
        # a failed password check leaves no partial accounts or changed existing password
        data = json.loads(self.path.read_text())
        data['accounts'][0]['password'] = '123'
        self.path.write_text(json.dumps(data))
        before = dict(get_user_model().objects.values_list('username', 'password'))
        with self.assertRaisesMessage(CommandError, 'password'):
            self.setup_accounts()
        self.assertEqual(before, dict(get_user_model().objects.values_list('username', 'password')))
