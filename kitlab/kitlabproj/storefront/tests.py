from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase
from django.urls import reverse

from .availability import check_availability
from .quote import count_rental_days, get_quote

# a small kit and add-on that only the tests use
KIT = {"title": "Test Kit", "price": Decimal("40.00")}
ADDON = {"name": "Test Light", "price": Decimal("10.00")}
# kit number 1 has made up bookings on 8 and 9 nov, see availability.py
BLOCKED_KIT = {"id": 1, "title": "Blocked Kit", "price": Decimal("40.00")}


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


class AvailabilityTests(SimpleTestCase):
    def test_free_dates_are_available(self):
        result = check_availability(BLOCKED_KIT, date(2026, 11, 5), date(2026, 11, 7))
        self.assertTrue(result["available"])
        self.assertEqual(result["shortages"], [])

    def test_booked_dates_are_not_available(self):
        result = check_availability(BLOCKED_KIT, date(2026, 11, 8), date(2026, 11, 8))
        self.assertFalse(result["available"])
        # the shortage names the equipment type that ran out
        self.assertEqual(result["shortages"][0]["available"], 0)

    def test_end_day_of_a_rental_counts_as_booked(self):
        # ending on the 8th clashes with the booking that starts on the 8th
        result = check_availability(BLOCKED_KIT, date(2026, 11, 6), date(2026, 11, 8))
        self.assertFalse(result["available"])

    def test_other_kits_are_not_blocked(self):
        other_kit = {"id": 2, "title": "Other Kit", "price": Decimal("40.00")}
        result = check_availability(other_kit, date(2026, 11, 8), date(2026, 11, 9))
        self.assertTrue(result["available"])

    def test_quote_for_booked_dates_has_no_price(self):
        quote = get_quote(BLOCKED_KIT, date(2026, 11, 8), date(2026, 11, 9), [])
        self.assertFalse(quote["available"])
        self.assertEqual(quote["total"], Decimal("0.00"))
        self.assertIn("booked", quote["reason"])


class KitPageTests(SimpleTestCase):
    def test_published_kit_page_opens(self):
        response = self.client.get(reverse("package_detail", args=[1]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Movie Night Kit")

    def test_draft_kit_page_is_not_found(self):
        # kit 4 is a draft, customers must not reach it by typing the address
        response = self.client.get(reverse("package_detail", args=[4]))
        self.assertEqual(response.status_code, 404)

    def test_draft_kit_is_not_in_the_catalogue(self):
        response = self.client.get(reverse("home"))
        titles = [kit["title"] for kit in response.context["packages"]]
        self.assertNotIn("Draft Garden Kit", titles)

    def test_unknown_kit_is_not_found(self):
        response = self.client.get(reverse("package_detail", args=[99]))
        self.assertEqual(response.status_code, 404)
