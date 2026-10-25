from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase
from django.urls import reverse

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


class HomeFilterTests(SimpleTestCase):
    def get_home(self, **filters):
        # opens the browse kits page with the given filters, like ?category=karaoke
        return self.client.get(reverse("home"), filters)

    def test_no_filters_shows_every_kit(self):
        response = self.get_home()
        self.assertEqual(len(response.context["packages"]), 3)

    def test_category_filter(self):
        response = self.get_home(category="Karaoke")
        titles = [kit["title"] for kit in response.context["packages"]]
        self.assertEqual(titles, ["Karaoke Night Kit"])

    def test_shop_filter(self):
        response = self.get_home(shop="Bright Events")
        self.assertEqual(len(response.context["packages"]), 2)

    def test_max_price_filter(self):
        # only the 40.00 and 85.00 kits cost 90 or less
        response = self.get_home(max_price="90")
        self.assertEqual(len(response.context["packages"]), 2)

    def test_filters_combine(self):
        response = self.get_home(shop="Bright Events", max_price="50")
        titles = [kit["title"] for kit in response.context["packages"]]
        self.assertEqual(titles, ["Movie Night Kit"])

    def test_bad_max_price_is_ignored(self):
        # text, an odd digit and a huge number should not crash or filter anything
        for bad in ["abc", "\u00b2", "9" * 5000, "-5"]:
            response = self.get_home(max_price=bad)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.context["packages"]), 3)

    def test_no_match_shows_empty_message(self):
        response = self.get_home(max_price="1")
        self.assertEqual(len(response.context["packages"]), 0)
        self.assertContains(response, "No kits match your filters")

    def test_chosen_filters_stay_in_the_form(self):
        response = self.get_home(category="Birthday")
        self.assertEqual(response.context["selected_category"], "Birthday")
