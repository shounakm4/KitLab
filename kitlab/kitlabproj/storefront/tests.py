from datetime import date
from decimal import Decimal
from copy import deepcopy
from unittest.mock import patch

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


class QuotePageTests(SimpleTestCase):
    def setUp(self):
        # keep today's date fixed so these checks still work after november
        today = patch("storefront.forms.timezone.localdate", return_value=date(2026, 11, 1))
        today.start()
        self.addCleanup(today.stop)
        self.choices = {"start": "2026-11-05", "end": "2026-11-07", "addon": ["1"]}
        self.detail_url = reverse("package_detail", args=[1])
        self.checkout_url = reverse("checkout", args=[1])

    def test_first_visit_has_no_errors_or_quote(self):
        response = self.client.get(self.detail_url)
        self.assertFalse(response.context["form"].is_bound)
        self.assertIsNone(response.context["quote"])
        self.assertContains(response, 'min="2026-11-02"')

    def test_quote_uses_selected_dates_and_all_selected_addons(self):
        self.choices["addon"] = ["1", "2"]
        response = self.client.get(self.detail_url, self.choices)
        self.assertEqual(response.context["quote"]["total"], Decimal("174.00"))
        self.assertEqual(response.context["form"]["addon"].value(), ["1", "2"])
        self.assertContains(response, 'value="2026-11-05"')
        self.assertContains(response, "Available for these dates")
        self.assertContains(response, 'class="availability-notification"')
        self.assertContains(response, "5 Nov 2026 to 7 Nov 2026")
        self.assertContains(response, "<h3>Your quote</h3>", html=True)
        self.assertContains(response, "Review quote")

    def test_quote_without_addons_and_same_day_rental(self):
        response = self.client.get(self.detail_url, {"start": "2026-11-05", "end": "2026-11-05"})
        self.assertEqual(response.context["quote"]["rental_days"], 1)
        self.assertEqual(response.context["quote"]["total"], Decimal("40.00"))

    def test_missing_and_invalid_dates_do_not_reach_quote_calculation(self):
        for field, value in [("start", ""), ("end", ""), ("start", "bad"), ("end", "2026-02-30")]:
            with self.subTest(field=field, value=value), patch("storefront.views.get_quote") as calculate:
                response = self.client.get(self.detail_url, {**self.choices, field: value})
                self.assertIn(field, response.context["form"].errors)
                self.assertIsNone(response.context["quote"])
                calculate.assert_not_called()

    def test_today_and_past_start_dates_are_refused(self):
        for start in ["2026-11-01", "2026-10-31"]:
            response = self.client.get(self.detail_url, {**self.choices, "start": start})
            self.assertContains(response, "Choose tomorrow or a later date.")
            self.assertIsNone(response.context["quote"])

    def test_tomorrow_is_allowed(self):
        response = self.client.get(self.detail_url, {"start": "2026-11-02", "end": "2026-11-02"})
        self.assertTrue(response.context["quote"]["available"])

    def test_reversed_dates_keep_choices_and_show_error(self):
        response = self.client.get(self.detail_url, {**self.choices, "end": "2026-11-04"})
        self.assertContains(response, "The end date cannot be before the start date.")
        self.assertContains(response, 'value="2026-11-04"')
        self.assertEqual(response.context["form"]["addon"].value(), ["1"])
        self.assertNotContains(response, "Review quote")

    def test_foreign_unknown_and_repeated_addon_ids_are_refused(self):
        for addon in [["3"], ["999"], ["1", "1"], ["1", "3"]]:
            with self.subTest(addon=addon):
                response = self.client.get(self.detail_url, {**self.choices, "addon": addon})
                self.assertIn("addon", response.context["form"].errors)
                self.assertIsNone(response.context["quote"])

    def test_inactive_addon_is_hidden_and_refused(self):
        from .views import SAMPLE_PACKAGES

        packages = deepcopy(SAMPLE_PACKAGES)
        packages[0]["addons"][0]["is_active"] = False
        with patch("storefront.views.SAMPLE_PACKAGES", packages):
            response = self.client.get(self.detail_url, self.choices)
            self.assertIn("addon", response.context["form"].errors)
            self.assertNotContains(response, "Ambient light set")

    def test_sample_stock_conflict_has_no_review_link(self):
        response = self.client.get(self.detail_url, {**self.choices, "end": "2026-11-08"})
        self.assertContains(response, "Unavailable for these dates")
        self.assertContains(response, "availability-notification-error")
        self.assertContains(response, "Requested: 5 Nov 2026 to 8 Nov 2026")
        self.assertContains(response, "Booked dates: 08 Nov 2026 to 09 Nov 2026.")
        self.assertContains(response, "All Full HD projector units are booked")
        self.assertNotContains(response, "Review quote")

    def test_review_link_carries_choices_to_checkout(self):
        from urllib.parse import parse_qs

        self.choices["addon"] = ["1", "2"]
        response = self.client.get(self.detail_url, self.choices)
        query = response.context["quote_query"]
        self.assertEqual(parse_qs(query)["addon"], ["1", "2"])
        review = self.client.get(self.checkout_url + "?" + query)
        self.assertTemplateUsed(review, "storefront/checkout.html")
        self.assertEqual(review.context["quote"]["total"], Decimal("174.00"))
        self.assertEqual(review.context["start_date"], date(2026, 11, 5))
        self.assertContains(review, "Wireless microphone")
        self.assertContains(review, 'type="button" disabled')

    def test_checkout_recalculates_price_instead_of_trusting_url(self):
        response = self.client.get(self.checkout_url, {**self.choices, "total": "0.01", "price": "0.01"})
        self.assertEqual(response.context["quote"]["total"], Decimal("150.00"))

    def test_checkout_without_valid_available_choices_returns_to_form(self):
        for choices in [{}, {**self.choices, "addon": "3"}, {**self.choices, "end": "2026-11-08"}]:
            with self.subTest(choices=choices):
                response = self.client.get(self.checkout_url, choices)
                self.assertTemplateUsed(response, "storefront/package_detail.html")
                self.assertNotContains(response, "Booking confirmation coming soon")

    def test_draft_and_unknown_kits_cannot_reach_checkout(self):
        for package_id in [4, 99]:
            response = self.client.get(reverse("checkout", args=[package_id]), self.choices)
            self.assertEqual(response.status_code, 404)


class RentalCalendarTests(SimpleTestCase):
    def setUp(self):
        today = patch("storefront.forms.timezone.localdate", return_value=date(2026, 10, 26))
        today.start()
        self.addCleanup(today.stop)
        self.url = reverse("package_detail", args=[1])

    def calendar_days(self, response):
        return {
            day["date"]: day
            for week in response.context["calendar"]["weeks"]
            for day in week if day["in_month"]
        }

    def test_first_month_marks_today_and_past_as_unselectable(self):
        response = self.client.get(self.url)
        self.assertEqual(response.context["calendar"]["title"], "October 2026")
        days = self.calendar_days(response)
        self.assertTrue(days["2026-10-26"]["past"])
        self.assertFalse(days["2026-10-26"]["available"])
        self.assertTrue(days["2026-10-27"]["available"])
        self.assertEqual(response.context["calendar"]["previous"], "")

    def test_booked_days_are_unavailable_in_the_right_kit_calendar(self):
        query = {"calendar_month": "2026-11", "browse_calendar": "1"}
        response = self.client.get(self.url, query)
        days = self.calendar_days(response)
        self.assertTrue(days["2026-11-07"]["available"])
        self.assertFalse(days["2026-11-08"]["available"])
        self.assertFalse(days["2026-11-09"]["available"])
        self.assertTrue(days["2026-11-10"]["available"])
        other = self.client.get(reverse("package_detail", args=[2]), query)
        self.assertTrue(self.calendar_days(other)["2026-11-08"]["available"])

    def test_month_navigation_keeps_unfinished_choices_without_errors(self):
        response = self.client.get(self.url, {
            "calendar_month": "2026-11", "browse_calendar": "1",
            "start": "2026-10-27", "addon": ["1", "2"],
        })
        self.assertFalse(response.context["form"].is_bound)
        self.assertContains(response, 'value="2026-10-27"')
        self.assertEqual(response.context["form"]["addon"].value(), ["1", "2"])
        self.assertIsNone(response.context["quote"])

    def test_calendar_catches_a_block_between_start_and_free_end_day(self):
        response = self.client.get(self.url, {
            "calendar_month": "2026-11", "browse_calendar": "1", "start": "2026-10-27",
        })
        days = self.calendar_days(response)
        self.assertTrue(days["2026-11-10"]["available"])
        self.assertIn("booked", days["2026-11-10"]["range_reason"])
        self.assertEqual(days["2026-11-07"]["range_reason"], "")

    def test_typed_range_still_cannot_bypass_blocked_calendar_days(self):
        response = self.client.get(self.url, {"start": "2026-10-27", "end": "2026-11-10"})
        self.assertFalse(response.context["quote"]["available"])
        self.assertNotContains(response, "Review quote")

    def test_bad_month_input_falls_back_without_crashing(self):
        for month in ["bad", "2026-99", "0001-01", "9999-12", "9" * 100]:
            with self.subTest(month=month):
                response = self.client.get(self.url, {"calendar_month": month, "browse_calendar": "1"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["calendar"]["title"], "October 2026")

    def test_navigation_across_year_boundary(self):
        response = self.client.get(self.url, {"calendar_month": "2026-12", "browse_calendar": "1"})
        self.assertEqual(response.context["calendar"]["next"], "2027-01")
