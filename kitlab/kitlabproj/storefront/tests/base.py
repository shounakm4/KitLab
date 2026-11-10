# share fictional catalogue setup without importing another test suite
from datetime import date
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from inventory.demo_data import load_demo_catalogue
from inventory.models import Package, UnitAllocation
from storefront.models import Booking


class CatalogueTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_demo_catalogue(date(2026, 10, 27))
        cls.movie = Package.objects.get(title="Movie Night Kit")
        cls.party = Package.objects.get(title="Birthday Party Kit")
        cls.karaoke = Package.objects.get(title="Karaoke Night Kit")
        cls.presentation = Package.objects.get(title="Presentation Kit")
        cls.draft = Package.objects.get(title="Draft Garden Kit")
        cls.light = cls.movie.addons.get(name="Ambient light set")
        cls.mic = cls.movie.addons.get(name="Wireless microphone")
        cls.bubble = cls.party.addons.get(name="Bubble machine")
        cls.reservation = Booking.objects.get(reference="KITLAB-DEMO-001")

    def setUp(self):
        # fixing today keeps the seeded november examples useful in future test runs
        clock = patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26))
        clock.start()
        self.addCleanup(clock.stop)
        self.choices = {"start": "2026-11-05", "end": "2026-11-07", "addon": [str(self.light.pk)]}
        self.detail_url = reverse("package_detail", args=[self.movie.pk])
        self.checkout_url = reverse("checkout", args=[self.movie.pk])

    # reserve one exact fictional unit for the dates needed by this test
    def book_unit(self, unit, start, end, reference, status="Confirmed"):
        booking = Booking.objects.create(reference=reference, customer=self.reservation.customer,
            shop=self.movie.shop, package=self.movie, start_date=start, end_date=end, status=status)
        return UnitAllocation.objects.create(booking=booking, unit=unit, start_date=start, end_date=end)
