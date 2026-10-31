# check catalogue with fictional records and isolated test data
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from .demo_data import load_demo_catalogue
from .models import AddOn, Package, PackageAddOn, PackageComponent, UnitAllocation


# group the checks for catalogue model tests
class CatalogueModelTests(TestCase):
    # prepare fictional records so each check starts from a known situation
    @classmethod
    def setUpTestData(cls):
        load_demo_catalogue(date(2026, 10, 27))
        cls.movie = Package.objects.get(title="Movie Night Kit")
        cls.party = Package.objects.get(title="Birthday Party Kit")

    # check: empty draft cannot be published
    def test_empty_draft_cannot_be_published(self):
        draft = Package.objects.get(title="Draft Garden Kit")
        draft.is_published = True
        with self.assertRaises(ValidationError):
            draft.save()

    # check: unapproved shop cannot publish
    def test_unapproved_shop_cannot_publish(self):
        self.movie.shop.approval_status = "Pending"
        self.movie.shop.save()
        self.movie.shop.refresh_from_db()
        with self.assertRaises(ValidationError):
            self.movie.save()

    # check: components and extras cannot cross shops
    def test_components_and_extras_cannot_cross_shops(self):
        foreign_type = self.party.components.first().equipment_type
        with self.assertRaises(ValidationError):
            PackageComponent.objects.create(package=self.movie, equipment_type=foreign_type, quantity=1)
        with self.assertRaises(ValidationError):
            AddOn.objects.create(shop=self.movie.shop, equipment_type=foreign_type, name="Foreign", quantity=1, price=Decimal("5.00"))
        with self.assertRaises(ValidationError):
            PackageAddOn.objects.create(package=self.movie, addon=self.party.addons.first())

    # check: zero or negative prices and quantities fail
    def test_zero_or_negative_prices_and_quantities_fail(self):
        for price in [Decimal("0.00"), Decimal("-1.00")]:
            self.movie.price = price
            with self.assertRaises(ValidationError):
                self.movie.save()
        component = self.movie.components.first()
        component.quantity = 0
        with self.assertRaises(ValidationError):
            component.save()
        addon = self.movie.addons.first()
        addon.quantity = 0
        with self.assertRaises(ValidationError):
            addon.save()

    # check: duplicate component and allowed extra pair fail
    def test_duplicate_component_and_allowed_extra_pair_fail(self):
        component = self.movie.components.first()
        with self.assertRaises(ValidationError):
            PackageComponent.objects.create(package=self.movie, equipment_type=component.equipment_type, quantity=1)
        with self.assertRaises(ValidationError):
            PackageAddOn.objects.create(package=self.movie, addon=self.movie.addons.first())

    # check: allocations reject wrong shop dates and duplicate unit
    def test_allocations_reject_wrong_shop_dates_and_duplicate_unit(self):
        original = UnitAllocation.objects.first()
        foreign_unit = self.party.shop.units.first()
        with self.assertRaises(ValidationError):
            UnitAllocation.objects.create(booking=original.booking, unit=foreign_unit,
                start_date=original.start_date, end_date=original.end_date)
        original.end_date = date(2026, 11, 10)
        with self.assertRaises(ValidationError):
            original.save()
