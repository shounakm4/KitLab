# check package management with fictional records and isolated test data
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from storefront.models import Booking
from .models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn, PackageComponent, Shop, UnitAllocation


# check kit editing, publication, extras and stock previews
class PackageManagementTests(TestCase):
    # create sample shops, kits, equipment and extras
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.owner = users.objects.create_user(username="kit-owner")
        cls.other = users.objects.create_user(username="other-kit-owner")
        cls.customer = users.objects.create_user(username="kit-customer")
        cls.shop = Shop.objects.create(owner=cls.owner, name="Kit shop", approval_status="Approved")
        cls.foreign_shop = Shop.objects.create(owner=cls.other, name="Foreign shop", approval_status="Approved")
        cls.kind = EquipmentType.objects.create(shop=cls.shop, name="Projector")
        cls.foreign_kind = EquipmentType.objects.create(shop=cls.foreign_shop, name="Foreign equipment")
        cls.units = [EquipmentUnit.objects.create(shop=cls.shop, equipment_type=cls.kind, code=f"PROJ-{i}") for i in [1, 2]]
        cls.package = Package.objects.create(shop=cls.shop, title="Presentation", category="Meeting", description="Own kit", price="10.00")
        cls.component = PackageComponent.objects.create(package=cls.package, equipment_type=cls.kind, quantity=1)
        cls.foreign_package = Package.objects.create(shop=cls.foreign_shop, title="Foreign kit", category="Meeting", description="Foreign", price="20.00")
        cls.foreign_component = PackageComponent.objects.create(package=cls.foreign_package, equipment_type=cls.foreign_kind, quantity=1)
        cls.addon = AddOn.objects.create(shop=cls.shop, equipment_type=cls.kind, name="Extra projector", quantity=1, price="3.00")
        cls.foreign_addon = AddOn.objects.create(shop=cls.foreign_shop, equipment_type=cls.foreign_kind, name="Foreign extra", quantity=1, price="4.00")

    # sign in as the owner and fix the test date
    def setUp(self):
        self.client.force_login(self.owner)
        clock = patch("django.utils.timezone.localdate", return_value=date(2026, 10, 27))
        clock.start()
        self.addCleanup(clock.stop)

    # build a partner page address for the test
    def url(self, name, *args):
        return reverse("inventory:" + name, args=args)

    # build sample kit details with optional changes
    def package_data(self, **changes):
        return {"title": "Presentation", "category": "Meeting", "description": "Own kit", "price": "10.00", **changes}

    # build sample extra details with optional changes
    def addon_data(self, **changes):
        return {"name": "Extra projector", "description": "", "equipment_type": self.kind.pk,
                "quantity": 1, "price": "3.00", "is_active": "on", **changes}

    # submit a request to publish the sample kit
    def publish(self):
        return self.client.post(self.url("package_publication", self.package.pk), {"action": "publish"})

    # save a sample reservation and its exact unit
    def book(self):
        booking = Booking.objects.create(reference="PAR03-HISTORY", customer=self.customer, shop=self.shop,
            package=self.package, start_date=date(2026, 11, 5), end_date=date(2026, 11, 7))
        UnitAllocation.objects.create(booking=booking, unit=self.units[0], start_date=booking.start_date, end_date=booking.end_date)
        return booking

    # list the partner pages and actions to test
    def endpoint_cases(self):
        return [
            ("package_add", [], False), ("package_manage", [self.package.pk], False),
            ("package_edit", [self.package.pk], False), ("package_publication", [self.package.pk], True),
            ("package_addons", [self.package.pk], False), ("component_add", [self.package.pk], False),
            ("component_edit", [self.package.pk, self.component.pk], False),
            ("component_remove", [self.package.pk, self.component.pk], True),
            ("addon_add", [], False), ("addon_edit", [self.addon.pk], False),
        ]

    # check: all endpoints require login
    def test_all_endpoints_require_login(self):
        self.client.logout()
        for name, args, _ in self.endpoint_cases():
            for method in [self.client.get, self.client.post]:
                with self.subTest(name=name, method=method.__name__):
                    response = method(self.url(name, *args))
                    self.assertEqual(response.status_code, 302)
                    self.assertTrue(response.url.startswith(self.url("login")))

    # check: no shop or staff account cannot manage catalogue
    def test_no_shop_or_staff_account_cannot_manage_catalogue(self):
        staff = get_user_model().objects.create_user(username="catalogue-staff", is_staff=True)
        for user in [self.customer, staff]:
            self.client.force_login(user)
            for name, args, post_only in self.endpoint_cases():
                with self.subTest(user=user.username, name=name):
                    self.assertEqual(self.client.post(self.url(name, *args)).status_code,
                                     405 if name == "package_manage" else 403)
                    self.assertEqual(self.client.get(self.url(name, *args)).status_code, 405 if post_only else 403)

    # check: foreign ids and mismatched component ids are rejected
    def test_foreign_ids_and_mismatched_component_ids_are_rejected(self):
        targets = [
            ("package_manage", [self.foreign_package.pk]), ("package_edit", [self.foreign_package.pk]),
            ("package_publication", [self.foreign_package.pk]), ("package_addons", [self.foreign_package.pk]),
            ("component_add", [self.foreign_package.pk]),
            ("component_edit", [self.package.pk, self.foreign_component.pk]),
            ("component_remove", [self.package.pk, self.foreign_component.pk]),
            ("addon_edit", [self.foreign_addon.pk]),
        ]
        for name, args in targets:
            with self.subTest(name=name):
                self.assertEqual(self.client.post(self.url(name, *args)).status_code, 405 if name == "package_manage" else 404)
                if name not in ["package_publication", "component_remove"]:
                    self.assertEqual(self.client.get(self.url(name, *args)).status_code, 404)

    # check: create draft ignores posted shop and publication
    def test_create_draft_ignores_posted_shop_and_publication(self):
        response = self.client.post(self.url("package_add"), self.package_data(
            title="New draft", shop=self.foreign_shop.pk, is_published="on"))
        package = Package.objects.get(title="New draft")
        self.assertRedirects(response, self.url("package_manage", package.pk))
        self.assertEqual(package.shop_id, self.shop.pk)
        self.assertFalse(package.is_published)

    # check: edit details and exact decimal price
    def test_edit_details_and_exact_decimal_price(self):
        response = self.client.post(self.url("package_edit", self.package.pk), self.package_data(price="19.95"))
        self.assertRedirects(response, self.url("package_manage", self.package.pk))
        self.package.refresh_from_db()
        self.assertEqual(self.package.price, Decimal("19.95"))

    # check: bad prices and blank details do not create partial drafts
    def test_bad_prices_and_blank_details_do_not_create_partial_drafts(self):
        before = Package.objects.count()
        for changes in [{"price": "0"}, {"price": "-1"}, {"price": "1.234"}, {"price": "1000000"}, {"title": " "}, {"category": ""}]:
            with self.subTest(changes=changes):
                response = self.client.post(self.url("package_add"), self.package_data(**changes))
                self.assertTrue(response.context["form"].errors)
        self.assertEqual(Package.objects.count(), before)

    # check: pending and rejected shops can prepare drafts but cannot publish
    def test_pending_and_rejected_shops_can_prepare_drafts_but_cannot_publish(self):
        for state in ["Pending", "Rejected"]:
            self.shop.approval_status = state
            self.shop.save()
            response = self.publish()
            self.assertContains(response, "Only an approved shop")
            self.package.refresh_from_db()
            self.assertFalse(self.package.is_published)
        self.assertEqual(self.client.get(self.url("package_edit", self.package.pk)).status_code, 200)

    # check: empty package cannot publish
    def test_empty_package_cannot_publish(self):
        self.component.delete()
        response = self.publish()
        self.assertContains(response, "Add at least one component")
        self.assertContains(response, 'method="get" action="' + self.url("package_manage", self.package.pk) + '"')
        self.package.refresh_from_db()
        self.assertFalse(self.package.is_published)

    # check: publication is post only explicit and repeatable
    def test_publication_is_post_only_explicit_and_repeatable(self):
        url = self.url("package_publication", self.package.pk)
        self.assertEqual(self.client.get(url, {"action": "publish"}).status_code, 405)
        self.assertContains(self.client.post(url, {"action": "invalid"}), "Choose Publish or Unpublish")
        for _ in range(2):
            self.assertRedirects(self.publish(), self.url("package_manage", self.package.pk))
        self.package.refresh_from_db()
        self.assertTrue(self.package.is_published)

    # check: add and edit components reject foreign type and bad quantities
    def test_add_and_edit_components_reject_foreign_type_and_bad_quantities(self):
        own_type = EquipmentType.objects.create(shop=self.shop, name="Screen")
        url = self.url("component_add", self.package.pk)
        for data in [{"equipment_type": self.foreign_kind.pk, "quantity": 1},
                     {"equipment_type": own_type.pk, "quantity": 0},
                     {"equipment_type": own_type.pk, "quantity": -1},
                     {"equipment_type": self.kind.pk, "quantity": 2}]:
            response = self.client.post(url, data)
            self.assertTrue(response.context["form"].errors)
        self.assertEqual(self.package.components.count(), 1)
        self.assertEqual(self.client.post(url, {"equipment_type": own_type.pk, "quantity": 2}).status_code, 302)
        screen = self.package.components.get(equipment_type=own_type)
        self.client.post(self.url("component_edit", self.package.pk, screen.pk), {"equipment_type": own_type.pk, "quantity": 3})
        screen.refresh_from_db()
        self.assertEqual(screen.quantity, 3)

    # check: cannot remove last published component but can remove after unpublishing
    def test_cannot_remove_last_published_component_but_can_remove_after_unpublishing(self):
        self.publish()
        url = self.url("component_remove", self.package.pk, self.component.pk)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertContains(self.client.post(url), "Unpublish this kit")
        self.assertTrue(PackageComponent.objects.filter(pk=self.component.pk).exists())
        self.client.post(self.url("package_publication", self.package.pk), {"action": "unpublish"})
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(PackageComponent.objects.filter(pk=self.component.pk).exists())

    # check: create and edit addon rejects foreign shop and invalid fields
    def test_create_and_edit_addon_rejects_foreign_shop_and_invalid_fields(self):
        url = self.url("addon_add")
        for changes in [{"quantity": 0}, {"quantity": -1}, {"price": 0}, {"price": -1},
                        {"equipment_type": self.foreign_kind.pk}]:
            response = self.client.post(url, self.addon_data(**changes))
            self.assertTrue(response.context["form"].errors)
        response = self.client.post(url, self.addon_data(name="New extra", quantity=2, shop=self.foreign_shop.pk))
        self.assertRedirects(response, self.url("dashboard"))
        extra = AddOn.objects.get(name="New extra")
        self.assertEqual((extra.shop_id, extra.quantity), (self.shop.pk, 2))
        self.client.post(self.url("addon_edit", extra.pk), self.addon_data(name="Updated extra", quantity=3))
        extra.refresh_from_db()
        self.assertEqual((extra.name, extra.quantity), ("Updated extra", 3))

    # check: allowed extra selection is scoped and replaces links
    def test_allowed_extra_selection_is_scoped_and_replaces_links(self):
        url = self.url("package_addons", self.package.pk)
        self.assertNotContains(self.client.get(url), "Foreign extra")
        self.assertTrue(self.client.post(url, {"addons": [self.foreign_addon.pk]}).context["form"].errors)
        self.assertEqual(self.package.addons.count(), 0)
        self.assertEqual(self.client.post(url, {"addons": [self.addon.pk]}).status_code, 302)
        self.assertEqual(list(self.package.addons.all()), [self.addon])
        self.client.post(url, {})
        self.assertEqual(self.package.addons.count(), 0)

    # check: failed extra selection keeps existing links
    def test_failed_extra_selection_keeps_existing_links(self):
        PackageAddOn.objects.create(package=self.package, addon=self.addon)
        self.client.post(self.url("package_addons", self.package.pk), {"addons": [self.addon.pk, self.foreign_addon.pk]})
        self.assertEqual(list(self.package.addons.all()), [self.addon])

    # check: history protects details components and allowed extra links
    def test_history_protects_details_components_and_allowed_extra_links(self):
        booking = self.book()
        targets = [
            ("package_edit", [self.package.pk], self.package_data(price="50.00")),
            ("component_add", [self.package.pk], {"equipment_type": self.foreign_kind.pk, "quantity": 1}),
            ("component_edit", [self.package.pk, self.component.pk], {"equipment_type": self.kind.pk, "quantity": 2}),
            ("component_remove", [self.package.pk, self.component.pk], {}),
            ("package_addons", [self.package.pk], {"addons": [self.addon.pk]}),
        ]
        for name, args, data in targets:
            with self.subTest(name=name):
                self.assertContains(self.client.post(self.url(name, *args), data), "booking history")
        self.package.refresh_from_db()
        self.component.refresh_from_db()
        self.assertEqual(self.package.price, Decimal("10.00"))
        self.assertEqual(self.component.quantity, 1)
        self.assertEqual(self.package.addons.count(), 0)
        self.assertEqual(booking.allocations.count(), 1)

    # check: booked extra details protected but deactivation is allowed
    def test_booked_extra_details_protected_but_deactivation_is_allowed(self):
        PackageAddOn.objects.create(package=self.package, addon=self.addon)
        self.book()
        url = self.url("addon_edit", self.addon.pk)
        self.assertContains(self.client.post(url, self.addon_data(price="8.00")), "details are protected")
        self.assertEqual(self.client.post(url, self.addon_data(is_active="")).status_code, 302)
        self.addon.refresh_from_db()
        self.assertFalse(self.addon.is_active)
        self.assertEqual(self.addon.price, Decimal("3.00"))
        self.assertTrue(PackageAddOn.objects.filter(package=self.package, addon=self.addon).exists())

    # check: unpublish hides public urls and preserves booking and allocations
    def test_unpublish_hides_public_urls_and_preserves_booking_and_allocations(self):
        self.publish()
        booking = self.book()
        self.assertEqual(self.client.get(reverse("package_detail", args=[self.package.pk])).status_code, 200)
        for _ in range(2):
            self.client.post(self.url("package_publication", self.package.pk), {"action": "unpublish"})
        # checks the customer flow separately because shop owners cannot check out
        self.assertEqual(self.client.get(reverse("checkout", args=[self.package.pk])).status_code, 403)
        self.client.force_login(self.customer)
        for name in ["package_detail", "checkout"]:
            self.assertEqual(self.client.get(reverse(name, args=[self.package.pk])).status_code, 404)
        self.assertTrue(Booking.objects.filter(pk=booking.pk).exists())
        self.assertEqual(booking.allocations.count(), 1)
        self.assertEqual(self.package.components.count(), 1)

    # check: preview uses combined stock and returns exact unit codes without writes
    def test_preview_uses_combined_stock_and_returns_exact_unit_codes_without_writes(self):
        self.publish()
        PackageAddOn.objects.create(package=self.package, addon=self.addon)
        url = self.url("package_manage", self.package.pk)
        data = {"start": "2026-11-05", "end": "2026-11-07", "addon": [self.addon.pk]}
        response = self.client.get(url, data)
        self.assertContains(response, "PROJ-1")
        self.assertContains(response, "PROJ-2")
        self.assertTrue(response.context["availability"]["available"])
        self.units[1].state = "Maintenance"
        self.units[1].save()
        response = self.client.get(url, data)
        self.assertContains(response, "need 2, but only 1")
        self.assertEqual(response.context["availability"]["unit_ids_by_type"], {})
        self.assertEqual(Booking.objects.count(), 0)
        self.assertEqual(UnitAllocation.objects.count(), 0)

    # check: partner preview rejects today reversed dates and foreign extra
    def test_partner_preview_rejects_today_reversed_dates_and_foreign_extra(self):
        self.publish()
        url = self.url("package_manage", self.package.pk)
        for data in [{"start": "2026-10-27", "end": "2026-10-28"},
                     {"start": "2026-11-07", "end": "2026-11-05"},
                     {"start": "2026-11-05", "end": "2026-11-07", "addon": [self.foreign_addon.pk]}]:
            response = self.client.get(url, data)
            self.assertTrue(response.context["form"].errors)
            self.assertIsNone(response.context["availability"])

    # check: owner changes reach real storefront quote
    def test_owner_changes_reach_real_storefront_quote(self):
        self.client.post(self.url("package_edit", self.package.pk), self.package_data(price="19.95"))
        self.client.post(self.url("package_addons", self.package.pk), {"addons": [self.addon.pk]})
        self.publish()
        response = self.client.get(reverse("package_detail", args=[self.package.pk]), {
            "start": "2026-11-05", "end": "2026-11-07", "addon": [self.addon.pk],
        })
        self.assertEqual(response.context["quote"]["total"], Decimal("68.85"))
        self.assertTrue(response.context["quote"]["available"])

    # check: dashboard and manage pages escape user text and hide other shop data
    def test_dashboard_and_manage_pages_escape_user_text_and_hide_other_shop_data(self):
        self.package.title = '<script>alert("kit")</script>'
        self.package.save()
        for url in [self.url("dashboard"), self.url("package_manage", self.package.pk)]:
            response = self.client.get(url)
            self.assertContains(response, "&lt;script&gt;")
            self.assertNotContains(response, self.package.title)
            self.assertNotContains(response, "Foreign extra")
            self.assertNotContains(response, "Foreign kit")

    # check: all mutations require csrf
    def test_all_mutations_require_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        for name, args, _ in self.endpoint_cases():
            with self.subTest(name=name):
                self.assertEqual(browser.post(self.url(name, *args)).status_code, 403)
