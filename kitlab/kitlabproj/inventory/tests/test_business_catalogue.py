import csv
from datetime import timedelta
from decimal import Decimal
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from storefront.booking_service import confirm_booking, prepare_review
from storefront.models import Booking, Payment
from ..management.commands import load_business_catalogue as importer
from ..models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn, PackageComponent, Shop
from ..services import check_availability


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class BusinessCatalogueTests(TestCase):
    def load_catalogue(self, **options):
        # run the same command a teammate uses, without printing its summary in every test
        output = io.StringIO()
        call_command("load_business_catalogue", stdout=output, **options)
        return output.getvalue()

    def test_import_is_bookable_and_retry_preserves_edited_records_and_history(self):
        # import actual CSVs, make a real purchase and ensure reruns do not reset it
        self.load_catalogue()
        self.assertEqual((Shop.objects.count(), Package.objects.count(), AddOn.objects.count()), (30, 120, 300))
        self.assertEqual((EquipmentType.objects.count(), PackageComponent.objects.count(), PackageAddOn.objects.count()), (360, 306, 865))
        with (importer.DATA_DIR / "equipment_types.csv").open() as stream:
            expected_units = sum(int(row["stock_quantity"]) for row in csv.DictReader(stream))
        self.assertEqual(EquipmentUnit.objects.count(), expected_units)
        owner = authenticate(username="business_demo01", password="password")
        self.assertIsNotNone(owner)
        self.assertFalse(owner.is_staff or owner.is_superuser or owner.groups.exists())
        self.client.force_login(owner)
        self.assertEqual(self.client.get("/partner/").status_code, 200)
        response = self.client.get("/", {"shop": owner.shop.name})
        self.assertEqual({item.pk for item in response.context["packages"]}, set(owner.shop.packages.values_list("pk", flat=True)))
        package = Package.objects.filter(shop=owner.shop).first()
        start = timezone.localdate() + timedelta(days=2)
        self.assertTrue(check_availability(package, start, start, addons=[])["available"])
        customer = get_user_model().objects.create_user("import-customer")
        review = prepare_review(customer, package.pk, start.isoformat(), start.isoformat(), [])
        booking = confirm_booking(customer, package.pk, review["review_token"], accept_terms=True)
        package.price = Decimal("999.00")
        package.save()
        unit = booking.allocations.first().unit
        unit.state = "Maintenance"
        unit.save()
        owner.set_password("changed-demo-password")
        owner.save()
        before = {model.__name__: list(model.objects.order_by("pk").values()) for model in
                  [get_user_model(), Shop, EquipmentType, EquipmentUnit, Package, PackageComponent, AddOn, PackageAddOn, Booking, Payment]}
        self.assertIn("0 created, 30 retained", self.load_catalogue())
        for model in [get_user_model(), Shop, EquipmentType, EquipmentUnit, Package, PackageComponent, AddOn, PackageAddOn, Booking, Payment]:
            self.assertEqual(before[model.__name__], list(model.objects.order_by("pk").values()))
        # refresh an older catalogue without rewriting accepted names, prices or reserved units
        old_title = "Presentation Essentials Kit" if package.category == "Presentation" else importer.KIT_NAMES[package.category]
        package.title = "Lantern Grove " + old_title
        package.save(update_fields=["title"])
        shop = owner.shop
        shop.name = "Fictional Kit Rental 01"
        shop.collection_address = "1 Demo Street, Queenstown, Singapore (fictional)"
        shop.save()
        accepted = list(Booking.objects.values())
        reserved = list(booking.allocations.values())
        self.load_catalogue(refresh_names=True)
        shop.refresh_from_db()
        package.refresh_from_db()
        self.assertEqual(shop.name, "Lantern Grove Rentals")
        self.assertIn("Lantern Grove Walk", shop.collection_address)
        self.assertEqual(package.title, importer.KIT_NAMES[package.category])
        self.assertEqual(package.price, Decimal("999.00"))
        self.assertEqual(accepted, list(Booking.objects.values()))
        self.assertEqual(reserved, list(booking.allocations.values()))

    def test_existing_username_collision_rolls_back_all_new_businesses(self):
        # business one is created first, but a collision at business two rolls it back too
        user = get_user_model().objects.create_user("business_demo02", password="existing-password")
        with self.assertRaisesMessage(CommandError, "outside this imported catalogue"):
            self.load_catalogue()
        self.assertEqual(get_user_model().objects.count(), 1)
        user.refresh_from_db()
        self.assertTrue(user.check_password("existing-password"))
        self.assertFalse(Shop.objects.exists() or EquipmentUnit.objects.exists())

    def test_failure_after_stock_creation_leaves_no_partial_import(self):
        # a later model failure must not strand owners, shops or physical equipment
        with patch.object(PackageComponent.objects, "create", side_effect=RuntimeError("Injected failure")):
            with self.assertRaisesMessage(RuntimeError, "Injected failure"):
                self.load_catalogue()
        for model in [get_user_model(), Shop, EquipmentType, EquipmentUnit, Package, AddOn]:
            self.assertFalse(model.objects.exists())

    def test_changed_source_is_refused_before_any_database_writes(self):
        # protect the reproducible source files rather than silently importing a changed dataset
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "manifest.json").write_bytes((importer.DATA_DIR / "manifest.json").read_bytes())
            (path / "businesses.csv").write_text("changed source")
            with patch.object(importer, "DATA_DIR", path):
                with self.assertRaisesMessage(CommandError, "differs from its manifest"):
                    self.load_catalogue()
        self.assertFalse(get_user_model().objects.exists() or Shop.objects.exists())
