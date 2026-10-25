from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from .quote import count_rental_days, get_quote

# a small kit and add-on that only the tests use
KIT = {"title": "Test Kit", "price": Decimal("40.00")}
ADDON = {"name": "Test Light", "price": Decimal("10.00")}


class QuoteTests(SimpleTestCase):
    def test_start_and_end_day_both_count(self):
        # 5 nov to 7 nov is three days
        self.assertEqual(count_rental_days(date(2026, 11, 5), date(2026, 11, 7)), 3)

    def test_one_day_rental(self):
        # same start and end date is one day
        self.assertEqual(count_rental_days(date(2026, 11, 5), date(2026, 11, 5)), 1)

    def test_total_includes_kit_and_addon(self):
        quote = get_quote(KIT, date(2026, 11, 5), date(2026, 11, 7), [ADDON])
        # 40 plus 10 is 50 a day, times 3 days is 150
        self.assertEqual(quote["daily_charge"], Decimal("50.00"))
        self.assertEqual(quote["total"], Decimal("150.00"))
        self.assertTrue(quote["available"])

    def test_quote_without_addons(self):
        quote = get_quote(KIT, date(2026, 11, 5), date(2026, 11, 6), [])
        self.assertEqual(quote["total"], Decimal("80.00"))

    def test_end_before_start_is_refused(self):
        quote = get_quote(KIT, date(2026, 11, 7), date(2026, 11, 5), [])
        self.assertFalse(quote["available"])
        self.assertEqual(quote["total"], Decimal("0.00"))
        self.assertNotEqual(quote["reason"], "")
