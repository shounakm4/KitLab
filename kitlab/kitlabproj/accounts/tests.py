# check shared application rules with fictional records and isolated test data
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from inventory.models import Shop
from .access import PARTNER_APPLICANTS, PLATFORM_EMPLOYEES
from .forms import RegistrationForm


# group the checks for account tests
class AccountTests(TestCase):
    # prepare fictional records so each check starts from a known situation
    @classmethod
    def setUpTestData(cls):
        # keep separate accounts for each role so permission checks use different users
        User = get_user_model()
        cls.customer = User.objects.create_user(
            username="existing", email="existing@example.test", password="Local-test!57942"
        )
        cls.owner = User.objects.create_user(username="owner", password="Local-test!57942")
        cls.shop = Shop.objects.create(owner=cls.owner, name="Owner shop")
        cls.employee = User.objects.create_user(username="employee", password="Local-test!57942")
        group = Group.objects.create(name=PLATFORM_EMPLOYEES)
        cls.employee.groups.add(group)
        cls.staff = User.objects.create_user(username="staff", is_staff=True)

    # build a complete fictional registration submission for this check
    def registration(self, **changes):
        # builds valid registration data with any overrides needed by the test
        return {"username": "newuser", "email": "new@example.test", "account_type": "customer",
                "password1": "Local-test!57942", "password2": "Local-test!57942", **changes}

    # check: customer registration hashes password and ignores privileges
    def test_customer_registration_hashes_password_and_ignores_privileges(self):
        # checks password hashing and rejects posted attempts to grant extra privileges
        response = self.client.post(reverse("accounts:register"), self.registration(
            is_staff="true", is_superuser="true", groups=PLATFORM_EMPLOYEES,
            owner=self.owner.pk, shop=self.shop.pk, approval_status="Approved",
        ))
        self.assertRedirects(response, reverse("accounts:workspace"))
        user = get_user_model().objects.get(username="newuser")
        self.assertTrue(user.check_password("Local-test!57942"))
        self.assertNotEqual(user.password, "Local-test!57942")
        self.assertFalse(user.is_staff or user.is_superuser or user.groups.exists())
        self.assertFalse(Shop.objects.filter(owner=user).exists())
        self.assertEqual(str(user.pk), self.client.session["_auth_user_id"])
        self.assertContains(self.client.get(reverse("accounts:workspace")), "Customer account")
        self.assertEqual(self.client.get(reverse("employee_workspace")).status_code, 403)

    # check: partner registration creates intent only
    def test_partner_registration_creates_intent_only(self):
        # checks that partner registration creates applicant membership without a shop
        response = self.client.post(reverse("accounts:register"), self.registration(account_type="partner"))
        self.assertRedirects(response, reverse("accounts:workspace"))
        user = get_user_model().objects.get(username="newuser")
        self.assertEqual(list(user.groups.values_list("name", flat=True)), [PARTNER_APPLICANTS])
        self.assertFalse(Shop.objects.filter(owner=user).exists())
        self.assertContains(self.client.get(reverse("accounts:workspace")), "Partner applicant")
        self.assertEqual(self.client.get(reverse("inventory:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("employee_workspace")).status_code, 403)

    # check: invalid registration has no partial account
    def test_invalid_registration_has_no_partial_account(self):
        # checks that invalid registration input leaves no account behind
        for changes in [{"account_type": "employee"}, {"account_type": ""}, {"email": "invalid"},
                        {"username": " "}, {"password2": "Different!57942"},
                        {"password1": "123", "password2": "123"}]:
            with self.subTest(changes=changes):
                response = self.client.post(reverse("accounts:register"), self.registration(**changes))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertFalse(get_user_model().objects.filter(username="newuser").exists())
        self.assertFalse(Group.objects.filter(name=PARTNER_APPLICANTS).exists())

    # check: duplicate username and email are explained
    def test_duplicate_username_and_email_are_explained(self):
        # checks that duplicate account details produce errors on the correct fields
        for changes, field in [({"username": "existing"}, "username"),
                               ({"email": "EXISTING@example.test"}, "email")]:
            response = self.client.post(reverse("accounts:register"), self.registration(**changes))
            self.assertIn(field, response.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 4)

    # check: membership failure rolls back account
    def test_membership_failure_rolls_back_account(self):
        # checks that failed group membership also undoes account creation
        with patch("accounts.views.Group.objects.get_or_create", side_effect=RuntimeError("unavailable")):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse("accounts:register"), self.registration(account_type="partner"))
        self.assertFalse(get_user_model().objects.filter(username="newuser").exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    # check: competing username returns form error
    def test_competing_username_returns_form_error(self):
        # checks the error shown when another request takes the same username
        original = RegistrationForm.is_valid

        # simulate a competing save after validation but before this form is saved
        def validate_then_compete(form):
            # simulates another request saving the username after validation
            valid = original(form)
            if valid:
                get_user_model().objects.create_user(username="newuser")
            return valid

        with patch.object(RegistrationForm, "is_valid", validate_then_compete):
            response = self.client.post(reverse("accounts:register"), self.registration())
        self.assertIn("username", response.context["form"].errors)
        self.assertEqual(get_user_model().objects.filter(username="newuser").count(), 1)
        self.assertNotIn("_auth_user_id", self.client.session)

    # check: an email saved after validation leaves no partial partner account
    def test_competing_email_returns_form_error(self):
        original = RegistrationForm.is_valid

        def validate_then_compete(form):
            valid = original(form)
            if valid:
                get_user_model().objects.create_user(username="competitor", email="NEW@example.test")
            return valid

        with patch.object(RegistrationForm, "is_valid", validate_then_compete):
            response = self.client.post(reverse("accounts:register"), self.registration(account_type="partner"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(get_user_model().objects.filter(email__iexact="new@example.test").count(), 1)
        self.assertFalse(get_user_model().objects.filter(username="newuser").exists())
        self.assertFalse(Group.objects.filter(name=PARTNER_APPLICANTS).exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    # check: unexpected database failure is not mislabelled duplicate
    def test_unexpected_database_failure_is_not_mislabelled_duplicate(self):
        # checks that an unrelated database error is not reported as a duplicate username
        with patch.object(RegistrationForm, "save", side_effect=IntegrityError("unrelated")):
            with self.assertRaises(IntegrityError):
                self.client.post(reverse("accounts:register"), self.registration())
        self.assertFalse(get_user_model().objects.filter(username="newuser").exists())

    # check: login routes each role to correct workspace
    def test_login_routes_each_role_to_correct_workspace(self):
        # checks the landing page for customer, owner and employee sign-ins
        for user, expected in [(self.customer, "Customer account"), (self.owner, "Owner shop"),
                               (self.employee, "Employee workspace")]:
            self.client.logout()
            response = self.client.post(reverse("accounts:login"), {
                "username": user.username, "password": "Local-test!57942"
            }, follow=True)
            self.assertContains(response, expected)

    # check: wrong password and inactive account do not login
    def test_wrong_password_and_inactive_account_do_not_login(self):
        # checks that wrong passwords and inactive accounts cannot start a session
        for password in ["wrong", "Local-test!57942"]:
            if password != "wrong":
                self.customer.is_active = False
                self.customer.save()
            response = self.client.post(reverse("accounts:login"), {
                "username": "existing", "password": password
            })
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
            self.assertNotIn("_auth_user_id", self.client.session)

    # check: employee url checks trusted membership not staff or shop
    def test_employee_url_checks_trusted_membership_not_staff_or_shop(self):
        # checks that employee pages require the business role rather than staff status
        for user in [self.customer, self.owner, self.staff]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("employee_workspace")).status_code, 403)
        self.client.force_login(self.employee)
        self.assertEqual(self.client.get(reverse("employee_workspace")).status_code, 200)
        self.employee.groups.clear()
        self.assertEqual(self.client.get(reverse("employee_workspace")).status_code, 403)

    # check: anonymous protected pages redirect to login
    def test_anonymous_protected_pages_redirect_to_login(self):
        # checks that protected pages send signed-out visitors to sign-in
        for name in ["accounts:workspace", "employee_workspace"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith(reverse("accounts:login")))

    # check: navigation matches access and links real customer bookings
    def test_navigation_matches_access_and_links_real_customer_bookings(self):
        # checks that header links match the signed-in account's permissions
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("accounts:register"))
        for user, partner, employee in [(self.customer, False, False), (self.owner, True, False),
                                        (self.employee, False, True)]:
            self.client.force_login(user)
            response = self.client.get(reverse("home"))
            self.assertEqual("Partner portal" in response.content.decode(), partner)
            self.assertEqual("Employee workspace" in response.content.decode(), employee)
            if user == self.customer:
                self.assertContains(response, "My Bookings")
            else:
                self.assertNotContains(response, "My Bookings")
            self.assertContains(response, reverse("accounts:logout"))

    # check: external next rejected but internal next preserved
    def test_external_next_rejected_but_internal_next_preserved(self):
        # checks that sign-in redirects stay within the application
        for target, expected in [("https://example.invalid/", reverse("accounts:workspace")),
                                 (reverse("package_detail", args=[1]), reverse("package_detail", args=[1]))]:
            self.client.logout()
            response = self.client.post(reverse("accounts:login"), {
                "username": "existing", "password": "Local-test!57942", "next": target,
            })
            self.assertEqual(response.url, expected)

    # check: csrf and post logout end session
    def test_csrf_and_post_logout_end_session(self):
        # checks csrf protection and that signing out requires a submitted form
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("accounts:register"), self.registration()).status_code, 403)
        self.assertEqual(client.post(reverse("accounts:login"), {}).status_code, 403)
        client.force_login(self.customer)
        self.assertEqual(client.get(reverse("accounts:logout")).status_code, 405)
        self.assertEqual(client.post(reverse("accounts:logout")).status_code, 403)
        client.get(reverse("accounts:workspace"))
        response = client.post(reverse("accounts:logout"), {"csrfmiddlewaretoken": client.cookies["csrftoken"].value})
        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", client.session)
        self.assertEqual(client.get(reverse("accounts:workspace")).status_code, 302)

    # check: signed in registration cannot create another account
    def test_signed_in_registration_cannot_create_another_account(self):
        # checks that an already signed-in user cannot register a second account
        self.client.force_login(self.customer)
        self.assertRedirects(self.client.post(reverse("accounts:register"), self.registration()), reverse("accounts:workspace"))
        self.assertFalse(get_user_model().objects.filter(username="newuser").exists())


# separate connections reproduce two real signup requests arriving together
class RegistrationRaceTests(TransactionTestCase):
    def test_simultaneous_signups_keep_one_email(self):
        ready = Barrier(2)
        original = RegistrationForm.is_valid

        def validate_together(form):
            valid = original(form)
            if valid:
                ready.wait(timeout=20)
            return valid

        def signup(number):
            try:
                client = Client()
                response = client.post(reverse("accounts:register"), {
                    "username": f"racer{number}",
                    "email": ["shared@example.test", "SHARED@example.test"][number],
                    "account_type": "partner",
                    "password1": "Local-test!57942", "password2": "Local-test!57942",
                })
                return response.status_code, response.content.decode(), "_auth_user_id" in client.session
            finally:
                connections.close_all()

        with patch.object(RegistrationForm, "is_valid", validate_together):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(signup, [0, 1]))
        self.assertEqual(sorted(result[0] for result in results), [200, 302])
        loser = next(result for result in results if result[0] == 200)
        self.assertIn("An account already uses this email address.", loser[1])
        self.assertFalse(loser[2])
        users = get_user_model().objects.filter(email__iexact="shared@example.test")
        self.assertEqual(users.count(), 1)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(list(users.get().groups.values_list("name", flat=True)), [PARTNER_APPLICANTS])
