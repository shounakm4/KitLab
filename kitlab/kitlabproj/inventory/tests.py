# check shared application rules with fictional records and isolated test data
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import RestrictedError
from django.test import Client, TestCase
from django.urls import reverse

from .forms import EquipmentUnitForm
from .models import EquipmentType, EquipmentUnit, Package, PackageComponent, Shop
from .services import active_units_for_shop


# check inventory access, validation and saved records
class InventoryTests(TestCase):
    # create two shops to test ownership boundaries
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_user(username="owner", password="test-only-password")
        cls.other = User.objects.create_user(username="other", password="test-only-password")
        cls.customer = User.objects.create_user(username="customer", password="test-only-password")
        cls.staff = User.objects.create_user(username="staff", is_staff=True)
        cls.shop = Shop.objects.create(
            owner=cls.owner, name="Bright Events", contact="Shop contact",
            description="Event rental equipment", collection_address="18 Example Road",
            collection_area="Queenstown", approval_status="Approved",
        )
        cls.foreign_shop = Shop.objects.create(
            owner=cls.other, name="Other shop", contact="Other contact",
            description="Other inventory", collection_address="2 Example Road",
            collection_area="Bishan",
        )
        cls.kind = EquipmentType.objects.create(shop=cls.shop, name="Projector")
        cls.foreign_kind = EquipmentType.objects.create(shop=cls.foreign_shop, name="Foreign speaker")
        cls.unit = EquipmentUnit.objects.create(shop=cls.shop, equipment_type=cls.kind, code="PROJ-001")
        cls.foreign_unit = EquipmentUnit.objects.create(
            shop=cls.foreign_shop, equipment_type=cls.foreign_kind, code="FOREIGN-001"
        )

    # sign in as the shop owner before each test
    def setUp(self):
        self.client.force_login(self.owner)

    # build sample unit details with optional changes
    def unit_data(self, **changes):
        return {"equipment_type": self.kind.pk, "code": "PROJ-002", "state": "Active", "notes": "", **changes}

    # check: dashboard contains only own shop inventory
    def test_dashboard_contains_only_own_shop_inventory(self):
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertContains(response, "PROJ-001")
        self.assertNotContains(response, "FOREIGN-001")
        self.assertNotContains(response, "Foreign speaker")

    # check: anonymous is redirected from every inventory operation
    def test_anonymous_is_redirected_from_every_inventory_operation(self):
        self.client.logout()
        urls = [reverse("inventory:dashboard"), reverse("inventory:shop_edit"),
                reverse("inventory:type_add"), reverse("inventory:type_edit", args=[self.kind.pk]),
                reverse("inventory:unit_add"), reverse("inventory:unit_edit", args=[self.unit.pk])]
        for url in urls:
            for method in [self.client.get, self.client.post]:
                with self.subTest(url=url, method=method.__name__):
                    response = method(url)
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(response.url.startswith(reverse("inventory:login")))

    # check: no shop account and staff have no implicit partner access
    def test_no_shop_account_and_staff_have_no_implicit_partner_access(self):
        for user in [self.customer, self.staff]:
            self.client.force_login(user)
            for name in ["dashboard", "shop_edit", "type_add", "unit_add"]:
                for method in [self.client.get, self.client.post]:
                    with self.subTest(user=user.username, name=name, method=method.__name__):
                        # The read-only dashboard rejects POST before reading any records.
                        expected = 405 if name == "dashboard" and method == self.client.post else 403
                        self.assertEqual(method(reverse("inventory:" + name)).status_code, expected)

    # check: foreign record ids return 404 for get and post
    def test_foreign_record_ids_return_404_for_get_and_post(self):
        for name, pk in [("type_edit", self.foreign_kind.pk), ("unit_edit", self.foreign_unit.pk)]:
            for method in [self.client.get, self.client.post]:
                with self.subTest(name=name, method=method.__name__):
                    response = method(reverse("inventory:" + name, args=[pk]), self.unit_data())
                    self.assertEqual(response.status_code, 404)
        self.foreign_unit.refresh_from_db()
        self.assertEqual(self.foreign_unit.code, "FOREIGN-001")

    # check: edit own shop ignores posted owner and approval
    def test_edit_own_shop_ignores_posted_owner_and_approval(self):
        data = {"name": "Updated shop", "contact": "New contact", "description": "New description",
                "collection_address": "New address", "collection_area": "New area",
                "owner": self.other.pk, "approval_status": "Rejected", "shop": self.foreign_shop.pk}
        self.assertRedirects(self.client.post(reverse("inventory:shop_edit"), data), reverse("inventory:dashboard"))
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, "Updated shop")
        self.assertEqual(self.shop.owner_id, self.owner.pk)
        self.assertEqual(self.shop.approval_status, "Approved")

    # check: blank shop details fail without saving
    def test_blank_shop_details_fail_without_saving(self):
        response = self.client.post(reverse("inventory:shop_edit"), {"name": " "})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, "Bright Events")

    # check: create type uses authenticated shop
    def test_create_type_uses_authenticated_shop(self):
        response = self.client.post(reverse("inventory:type_add"), {
            "name": "Screen", "description": "Portable", "shop": self.foreign_shop.pk,
        })
        self.assertRedirects(response, reverse("inventory:dashboard"))
        self.assertEqual(EquipmentType.objects.get(name="Screen").shop_id, self.shop.pk)

    # check: edit type preserves its shop and unit links
    def test_edit_type_preserves_its_shop_and_unit_links(self):
        self.client.post(reverse("inventory:type_edit", args=[self.kind.pk]), {
            "name": "HD projector", "description": "Updated", "shop": self.foreign_shop.pk,
        })
        self.kind.refresh_from_db()
        self.unit.refresh_from_db()
        self.assertEqual(self.kind.name, "HD projector")
        self.assertEqual(self.kind.shop_id, self.shop.pk)
        self.assertEqual(self.unit.equipment_type_id, self.kind.pk)

    # check: blank type rejected without partial record
    def test_blank_type_rejected_without_partial_record(self):
        before = EquipmentType.objects.count()
        response = self.client.post(reverse("inventory:type_add"), {"name": "  "})
        self.assertIn("name", response.context["form"].errors)
        self.assertEqual(EquipmentType.objects.count(), before)

    # check: create unit uses owner shop and trims code
    def test_create_unit_uses_owner_shop_and_trims_code(self):
        response = self.client.post(reverse("inventory:unit_add"), self.unit_data(
            code="  PROJ-002  ", shop=self.foreign_shop.pk
        ))
        self.assertRedirects(response, reverse("inventory:dashboard"))
        self.assertEqual(EquipmentUnit.objects.get(code="PROJ-002").shop_id, self.shop.pk)

    # check: foreign type is not offered or accepted
    def test_foreign_type_is_not_offered_or_accepted(self):
        response = self.client.get(reverse("inventory:unit_add"))
        self.assertNotContains(response, "Foreign speaker")
        before = EquipmentUnit.objects.count()
        response = self.client.post(reverse("inventory:unit_add"), self.unit_data(equipment_type=self.foreign_kind.pk))
        self.assertIn("equipment_type", response.context["form"].errors)
        self.assertEqual(EquipmentUnit.objects.count(), before)

    # check: model validation rejects cross shop type
    def test_model_validation_rejects_cross_shop_type(self):
        unit = EquipmentUnit(shop=self.shop, equipment_type=self.foreign_kind, code="BAD")
        with self.assertRaises(ValidationError):
            unit.full_clean()

    # check: duplicate code in same shop shows error
    def test_duplicate_code_in_same_shop_shows_error(self):
        response = self.client.post(reverse("inventory:unit_add"), self.unit_data(code="PROJ-001"))
        self.assertContains(response, "This unit code is already used by your shop.")
        self.assertEqual(self.shop.units.count(), 1)

    # check: database rejects duplicate even without form
    def test_database_rejects_duplicate_even_without_form(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EquipmentUnit.objects.create(shop=self.shop, equipment_type=self.kind, code="PROJ-001")

    # check: another shop can use same unit code
    def test_another_shop_can_use_same_unit_code(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("inventory:unit_add"), self.unit_data(
            equipment_type=self.foreign_kind.pk, code="PROJ-001"
        ))
        self.assertRedirects(response, reverse("inventory:dashboard"))
        self.assertEqual(EquipmentUnit.objects.filter(code="PROJ-001").count(), 2)

    # check: duplicate save after validation is a useful error
    def test_duplicate_save_after_validation_is_a_useful_error(self):
        original_is_valid = EquipmentUnitForm.is_valid

        # simulate a competing save after validation but before this form is saved
        def validate_then_compete(form):
            valid = original_is_valid(form)
            if valid:
                EquipmentUnit.objects.create(shop=self.shop, equipment_type=self.kind, code="PROJ-002")
            return valid

        with patch.object(EquipmentUnitForm, "is_valid", validate_then_compete):
            response = self.client.post(reverse("inventory:unit_add"), self.unit_data())
        self.assertContains(response, "This unit code is already used by your shop.")
        self.assertEqual(self.shop.units.filter(code="PROJ-002").count(), 1)

    # check: unit edit preserves primary key shop and type
    def test_unit_edit_preserves_primary_key_shop_and_type(self):
        alternate = EquipmentType.objects.create(shop=self.shop, name="Alternative")
        for state in ["Maintenance", "Retired", "Active"]:
            response = self.client.post(reverse("inventory:unit_edit", args=[self.unit.pk]), self.unit_data(
                code="PROJ-001", state=state, notes="Inspected", shop=self.foreign_shop.pk,
                equipment_type=alternate.pk,
            ))
            self.assertRedirects(response, reverse("inventory:dashboard"))
            self.unit.refresh_from_db()
            # ordinary edits cannot change condition without a maintenance action
            self.assertEqual(self.unit.state, "Active")
            self.assertEqual(self.unit.notes, "Inspected")
            self.assertEqual(self.unit.shop_id, self.shop.pk)
            self.assertEqual(self.unit.equipment_type_id, self.kind.pk)
        self.assertEqual(self.shop.units.count(), 1)

    # check: duplicate update does not partially change state
    def test_duplicate_update_does_not_partially_change_state(self):
        EquipmentUnit.objects.create(shop=self.shop, equipment_type=self.kind, code="OTHER")
        response = self.client.post(reverse("inventory:unit_edit", args=[self.unit.pk]), self.unit_data(
            code="OTHER", state="Maintenance"
        ))
        self.assertIn("code", response.context["form"].errors)
        self.unit.refresh_from_db()
        self.assertEqual((self.unit.code, self.unit.state), ("PROJ-001", "Active"))

    # reject blank and overlong unit codes without saving
    def test_invalid_codes_are_rejected_without_save(self):
        for changes in [{"code": " "}, {"code": "X" * 41}]:
            response = self.client.post(reverse("inventory:unit_add"), self.unit_data(**changes))
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
        self.assertEqual(self.shop.units.count(), 1)

    # check: active unit filter excludes other states and other shops
    def test_active_unit_filter_excludes_other_states_and_other_shops(self):
        for state in ["Maintenance", "Retired"]:
            EquipmentUnit.objects.create(shop=self.shop, equipment_type=self.kind, code=state, state=state)
        self.assertEqual(list(active_units_for_shop(self.shop)), [self.unit])

    # check: referenced owner shop and type cannot be deleted
    def test_referenced_owner_shop_and_type_cannot_be_deleted(self):
        for obj in [self.owner, self.shop, self.kind]:
            with self.subTest(model=type(obj).__name__), self.assertRaises(RestrictedError):
                obj.delete()
        self.assertTrue(EquipmentUnit.objects.filter(pk=self.unit.pk).exists())

    # check: no delete endpoint and get does not mutate
    def test_no_delete_endpoint_and_get_does_not_mutate(self):
        for path in [f"/partner/units/{self.unit.pk}/delete/", f"/partner/types/{self.kind.pk}/delete/", "/partner/shop/delete/"]:
            self.assertEqual(self.client.post(path).status_code, 404)
        self.client.get(reverse("inventory:unit_edit", args=[self.unit.pk]), {"state": "Retired"})
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Active")

    # check: empty inventory has useful next step
    def test_empty_inventory_has_useful_next_step(self):
        self.client.force_login(self.other)
        # A new trusted owner/shop has no inventory; no end-user deletion is used.
        User = get_user_model()
        new_owner = User.objects.create_user(username="empty")
        Shop.objects.create(owner=new_owner, name="New shop")
        self.client.force_login(new_owner)
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertContains(response, "No equipment types yet.")
        self.assertContains(response, "No physical units yet.")

    # check: pending shop can prepare inventory but cannot self approve
    def test_pending_shop_can_prepare_inventory_but_cannot_self_approve(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertContains(response, "must be approved")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("approval_status", self.client.get(reverse("inventory:shop_edit")).context["form"].fields)

    # check: text is escaped in dashboard
    def test_text_is_escaped_in_dashboard(self):
        self.kind.name = '<script>alert("x")</script>'
        self.kind.save()
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, self.kind.name)

    # check: csrf required for changes and logout
    def test_csrf_required_for_changes_and_logout(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(reverse("inventory:unit_add"), self.unit_data()).status_code, 403)
        self.assertEqual(client.post(reverse("inventory:logout")).status_code, 403)
        self.assertEqual(self.shop.units.count(), 1)
        client.get(reverse("inventory:unit_add"))
        token = client.cookies["csrftoken"].value
        response = client.post(reverse("inventory:unit_add"), self.unit_data(csrfmiddlewaretoken=token))
        self.assertEqual(response.status_code, 302)

    # check: login failure success and post logout
    def test_login_failure_success_and_post_logout(self):
        self.client.logout()
        login = reverse("inventory:login")
        response = self.client.post(login, {"username": "owner", "password": "wrong"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(login, {"username": "owner", "password": "test-only-password"})
        self.assertRedirects(response, reverse("inventory:dashboard"))
        self.assertEqual(self.client.get(reverse("inventory:logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("inventory:logout")), login)
        self.assertNotIn("_auth_user_id", self.client.session)

    # check: external login next is not followed
    def test_external_login_next_is_not_followed(self):
        self.client.logout()
        response = self.client.post(reverse("inventory:login"), {
            "username": "owner", "password": "test-only-password", "next": "https://example.invalid/"
        })
        self.assertRedirects(response, reverse("inventory:dashboard"))

    def test_storefront_pages_render_with_real_catalogue_data(self):
        # kit pages now need a real published record instead of a hardcoded sample id
        package = Package.objects.create(shop=self.shop, title="Test kit", category="Presentation",
            description="Test equipment", price="40.00")
        PackageComponent.objects.create(package=package, equipment_type=self.kind, quantity=1)
        package.is_published = True
        package.save()
        for path in ["/", reverse("package_detail", args=[package.pk])]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get(reverse("checkout", args=[package.pk])).status_code, 403)
