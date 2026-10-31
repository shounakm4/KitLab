# check shared application rules with fictional records and isolated test data
from datetime import date
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from inventory.demo_data import load_demo_catalogue
from inventory.models import AddOn, EquipmentUnit, Package, PackageAddOn, PackageComponent, Shop, UnitAllocation
from inventory.services import AvailabilityChecker, check_availability
from .models import Booking
from .quote import count_rental_days, get_quote


# group the checks for catalogue data tests
class CatalogueDataTests(TestCase):
    # prepare fictional records so each check starts from a known situation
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


# group the checks for quote tests
class QuoteTests(CatalogueDataTests):
    # check: inclusive days and one day rental
    def test_inclusive_days_and_one_day_rental(self):
        self.assertEqual(count_rental_days(date(2026, 11, 5), date(2026, 11, 7)), 3)
        self.assertEqual(count_rental_days(date(2026, 11, 5), date(2026, 11, 5)), 1)

    # check: total includes selected extras
    def test_total_includes_selected_extras(self):
        quote = get_quote(self.movie, date(2026, 11, 5), date(2026, 11, 7), [self.light, self.mic])
        self.assertEqual(quote["daily_charge"], Decimal("58.00"))
        self.assertEqual(quote["total"], Decimal("174.00"))

    # check: no extra is valid
    def test_no_extra_is_valid(self):
        quote = get_quote(self.movie, date(2026, 11, 5), date(2026, 11, 6), [])
        self.assertEqual(quote["total"], Decimal("80.00"))

    # check: reversed dates have no price
    def test_reversed_dates_have_no_price(self):
        quote = get_quote(self.movie, date(2026, 11, 7), date(2026, 11, 5), [])
        self.assertFalse(quote["available"])
        self.assertEqual(quote["total"], Decimal("0.00"))

    # check: quote does not write bookings or allocations
    def test_quote_does_not_write_bookings_or_allocations(self):
        self.client.force_login(self.reservation.customer)
        before = (Booking.objects.count(), UnitAllocation.objects.count())
        self.client.get(self.checkout_url, self.choices)
        self.assertEqual((Booking.objects.count(), UnitAllocation.objects.count()), before)


# group the checks for home filter tests
class HomeFilterTests(CatalogueDataTests):
    # open the catalogue with the filters supplied by this test
    def get_home(self, **filters):
        return self.client.get(reverse("home"), filters)

    # check: catalogue reads published database kits
    def test_catalogue_reads_published_database_kits(self):
        response = self.get_home()
        self.assertEqual(len(response.context["packages"]), 6)
        self.assertNotContains(response, "Draft Garden Kit")
        self.movie.title = "Updated movie kit"
        self.movie.save()
        self.assertContains(self.get_home(), "Updated movie kit")

    # check: category shop and price combine
    def test_category_shop_and_price_combine(self):
        response = self.get_home(category="Movie night", shop="Bright Events", max_price="50")
        self.assertEqual([kit.pk for kit in response.context["packages"]], [self.movie.pk])

    # check: unapproved shop is hidden in list detail and checkout
    def test_unapproved_shop_is_hidden_in_list_detail_and_checkout(self):
        self.client.force_login(self.reservation.customer)
        for status in ["Pending", "Rejected"]:
            Shop.objects.filter(pk=self.movie.shop_id).update(approval_status=status)
            self.assertNotContains(self.get_home(), "Movie Night Kit")
            self.assertEqual(self.client.get(self.detail_url).status_code, 404)
            self.assertEqual(self.client.get(self.checkout_url, self.choices).status_code, 404)

    # check: stock is shared between kits
    def test_stock_is_shared_between_kits(self):
        response = self.get_home(start="2026-11-08", end="2026-11-09")
        ids = [kit.pk for kit in response.context["packages"]]
        self.assertNotIn(self.movie.pk, ids)
        self.assertNotIn(self.presentation.pk, ids)
        self.assertIn(self.party.pk, ids)

    # check: dated price filter uses total and cards keep dates
    def test_dated_price_filter_uses_total_and_cards_keep_dates(self):
        response = self.get_home(start="2026-11-05", end="2026-11-07", max_price="130")
        self.assertEqual([kit.pk for kit in response.context["packages"]], [self.movie.pk])
        self.assertEqual(response.context["packages"][0].rental_total, Decimal("120.00"))
        self.assertContains(response, "$120.00 for 3 days")
        self.assertContains(response, "start=2026-11-05&amp;end=2026-11-07")

    # check: bad dates and prices are explained and retained
    def test_bad_dates_and_prices_are_explained_and_retained(self):
        for filters in [
            {"start": "2026-11-05"}, {"end": "2026-11-05"},
            {"start": "2026-11-05", "end": "2026-11-04"},
            {"start": "bad", "end": "2026-11-05"},
            {"start": "2026-10-26", "end": "2026-11-05"},
            {"max_price": "abc"}, {"max_price": "²"}, {"max_price": "9" * 5000}, {"max_price": "-5"},
        ]:
            with self.subTest(filters=filters):
                response = self.get_home(**filters)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["filter_errors"])
                self.assertContains(response, "Please fix the filters")
                self.assertEqual(response.context["packages"], [])

    # check: daily price and decimal budget without dates
    def test_daily_price_and_decimal_budget_without_dates(self):
        response = self.get_home(max_price="40.50")
        self.assertEqual([kit.pk for kit in response.context["packages"]], [self.movie.pk])

    # check: empty state and retained filters
    def test_empty_state_and_retained_filters(self):
        response = self.get_home(category="Karaoke", max_price="1")
        self.assertContains(response, "No kits match your filters")
        self.assertEqual(response.context["selected_category"], "Karaoke")

    # check: draft and missing kit ids return 404
    def test_draft_and_missing_kit_ids_return_404(self):
        self.client.force_login(self.reservation.customer)
        for pk in [self.draft.pk, 99999]:
            self.assertEqual(self.client.get(reverse("package_detail", args=[pk])).status_code, 404)
            self.assertEqual(self.client.get(reverse("checkout", args=[pk])).status_code, 404)


# group the checks for availability tests
class AvailabilityTests(CatalogueDataTests):
    # check: free units are real and deterministic
    def test_free_units_are_real_and_deterministic(self):
        result = check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7))
        self.assertTrue(result["available"])
        for ids in result["unit_ids_by_type"].values():
            self.assertEqual(EquipmentUnit.objects.filter(pk__in=ids, shop=self.movie.shop, state="Active").count(), len(ids))
        self.assertEqual(result, check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7)))

    # check: inclusive overlap and enclosing range
    def test_inclusive_overlap_and_enclosing_range(self):
        for start, end in [(8, 8), (9, 9), (7, 8), (5, 10)]:
            with self.subTest(start=start, end=end):
                result = check_availability(self.movie, date(2026, 11, start), date(2026, 11, end))
                self.assertFalse(result["available"])
                self.assertIn("08 Nov 2026 to 09 Nov 2026", result["reason"])
                self.assertEqual(result["unit_ids_by_type"], {})

    # check: day after return is free
    def test_day_after_return_is_free(self):
        self.assertTrue(check_availability(self.movie, date(2026, 11, 10), date(2026, 11, 10))["available"])

    # check: cancelled reservation releases stock
    def test_cancelled_reservation_releases_stock(self):
        Booking.objects.filter(pk=self.reservation.pk).update(status="Cancelled")
        self.assertTrue(check_availability(self.movie, date(2026, 11, 8), date(2026, 11, 9))["available"])

    # check: completed reservation retains original interval
    def test_completed_reservation_retains_original_interval(self):
        Booking.objects.filter(pk=self.reservation.pk).update(status="Completed")
        self.assertFalse(check_availability(self.movie, date(2026, 11, 8), date(2026, 11, 9))["available"])
        self.assertTrue(check_availability(self.movie, date(2026, 11, 10), date(2026, 11, 10))["available"])

    # check: non active units and wrong shop stock are excluded
    def test_non_active_units_and_wrong_shop_stock_are_excluded(self):
        projector = self.movie.components.get(equipment_type__name="Full HD projector").equipment_type
        for state in ["Maintenance", "Retired"]:
            EquipmentUnit.objects.filter(equipment_type=projector).update(state=state)
            self.assertFalse(check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7))["available"])

    def test_extra_and_base_requirements_are_added_by_type(self):
        # karaoke needs both microphones already, selecting one more must fail
        quote = check_availability(self.karaoke, date(2026, 11, 5), date(2026, 11, 7), [self.mic])
        self.assertFalse(quote["available"])
        shortage = quote["shortages"][0]
        self.assertEqual(shortage["required"], 3)
        self.assertEqual(shortage["available"], 2)

    # check: foreign shop units cannot fill a local shortage
    def test_foreign_shop_units_cannot_fill_a_local_shortage(self):
        projector = self.movie.components.get(equipment_type__name="Full HD projector").equipment_type
        EquipmentUnit.objects.filter(equipment_type=projector).update(state="Maintenance")
        # even an invalid legacy link must not count another shop's unit as ours
        EquipmentUnit.objects.create(shop=self.party.shop, equipment_type=projector, code="FOREIGN")
        self.assertFalse(check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7))["available"])

    # check: extra quantity uses physical unit count
    def test_extra_quantity_uses_physical_unit_count(self):
        EquipmentUnit.objects.filter(equipment_type=self.light.equipment_type).first().delete()
        self.assertTrue(check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7))["available"])
        self.assertFalse(check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7), [self.light])["available"])

    # check: foreign inactive unlinked and repeated extras fail
    def test_foreign_inactive_unlinked_and_repeated_extras_fail(self):
        self.light.is_active = False
        self.light.save()
        unlinked = AddOn.objects.create(shop=self.movie.shop, equipment_type=self.mic.equipment_type,
            name="Unlinked", quantity=1, price=Decimal("2.00"))
        for extras in [[self.bubble], [self.light], [unlinked], [self.mic, self.mic]]:
            self.assertFalse(check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7), extras)["available"])

    # check: overdue collected unit blocks future rentals
    def test_overdue_collected_unit_blocks_future_rentals(self):
        projector = self.movie.shop.units.get(equipment_type__name="Full HD projector")
        self.book_unit(projector, date(2026, 10, 20), date(2026, 10, 25), "OVERDUE", "Collected")
        result = check_availability(self.movie, date(2026, 11, 20), date(2026, 11, 21))
        self.assertFalse(result["available"])
        self.assertIn("awaiting return", result["reason"])

    # check: same units must be free for entire range
    def test_same_units_must_be_free_for_entire_range(self):
        projector = self.movie.shop.units.get(equipment_type__name="Full HD projector")
        spare = EquipmentUnit.objects.create(shop=self.movie.shop, equipment_type=projector.equipment_type, code="SPARE")
        Booking.objects.filter(pk=self.reservation.pk).update(status="Cancelled")
        self.book_unit(projector, date(2026, 11, 8), date(2026, 11, 8), "FIRST")
        self.book_unit(spare, date(2026, 11, 9), date(2026, 11, 9), "SECOND")
        self.assertTrue(check_availability(self.movie, date(2026, 11, 8), date(2026, 11, 8))["available"])
        self.assertTrue(check_availability(self.movie, date(2026, 11, 9), date(2026, 11, 9))["available"])
        self.assertFalse(check_availability(self.movie, date(2026, 11, 8), date(2026, 11, 9))["available"])

    # check: unpublished package and invalid dates fail
    def test_unpublished_package_and_invalid_dates_fail(self):
        self.assertFalse(check_availability(self.draft, date(2026, 11, 5), date(2026, 11, 7))["available"])
        self.assertFalse(check_availability(self.movie, date(2026, 11, 7), date(2026, 11, 5))["available"])


# group the checks for quote page tests
class QuotePageTests(CatalogueDataTests):
    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        super().setUp()
        self.client.force_login(self.reservation.customer)

    # wait for valid dates before showing eligible recommendations
    def test_initial_visit_waits_for_dates_before_showing_recommendations(self):
        response = self.client.get(self.detail_url)
        self.assertFalse(response.context["form"].is_bound)
        self.assertIsNone(response.context["quote"])
        self.assertNotContains(response, "Recommended add-ons")
        self.assertContains(response, "Clear all")
        self.assertContains(response, 'min="2026-10-27"')

    # check: valid quote retains choices and has green message
    def test_valid_quote_retains_choices_and_has_green_message(self):
        self.choices["addon"] = [str(self.light.pk), str(self.mic.pk)]
        response = self.client.get(self.detail_url, self.choices)
        self.assertEqual(response.context["quote"]["total"], Decimal("174.00"))
        self.assertContains(response, 'class="availability-notification"')
        self.assertContains(response, "5 Nov 2026 to 7 Nov 2026")
        self.assertContains(response, "<h3>Your quote</h3>", html=True)
        self.assertContains(response, "Review quote")

    # check: missing invalid and reversed dates do not calculate
    def test_missing_invalid_and_reversed_dates_do_not_calculate(self):
        for field, value in [("start", ""), ("end", ""), ("start", "bad"), ("end", "2026-02-30"), ("end", "2026-11-04")]:
            with self.subTest(field=field, value=value), patch("storefront.views.get_quote") as calculate:
                response = self.client.get(self.detail_url, {**self.choices, field: value})
                self.assertIn(field, response.context["form"].errors)
                calculate.assert_not_called()

    # check: today and past are rejected and tomorrow is valid
    def test_today_and_past_are_rejected_and_tomorrow_is_valid(self):
        for start in ["2026-10-25", "2026-10-26"]:
            response = self.client.get(self.detail_url, {**self.choices, "start": start})
            self.assertContains(response, "Choose tomorrow or a later date.")
        response = self.client.get(self.detail_url, {"start": "2026-10-27", "end": "2026-10-27"})
        self.assertEqual(response.context["quote"]["rental_days"], 1)

    # check: foreign unknown repeated and unlinked extras are refused
    def test_foreign_unknown_repeated_and_unlinked_extras_are_refused(self):
        unlinked = AddOn.objects.create(shop=self.movie.shop, equipment_type=self.mic.equipment_type,
            name="Not allowed", quantity=1, price=Decimal("2.00"))
        for ids in [[str(self.bubble.pk)], ["99999"], [str(unlinked.pk)], [str(self.light.pk)] * 2, ["bad"]]:
            response = self.client.get(self.detail_url, {**self.choices, "addon": ids})
            self.assertIn("addon", response.context["form"].errors)
            self.assertIsNone(response.context["quote"])

    # check: inactive extra disappears and cannot be submitted
    def test_inactive_extra_disappears_and_cannot_be_submitted(self):
        self.light.is_active = False
        self.light.save()
        response = self.client.get(self.detail_url, self.choices)
        self.assertIn("addon", response.context["form"].errors)
        self.assertNotContains(response, "Ambient light set")

    # check: stock conflict shows red notice dates and no review
    def test_stock_conflict_shows_red_notice_dates_and_no_review(self):
        response = self.client.get(self.detail_url, {**self.choices, "end": "2026-11-08"})
        self.assertContains(response, "availability-notification-error")
        self.assertContains(response, "Requested: 5 Nov 2026 to 8 Nov 2026")
        self.assertContains(response, "Booked dates: 08 Nov 2026 to 09 Nov 2026.")
        self.assertNotContains(response, "Review quote")

    # check: checkout keeps valid choices and recalculates price
    def test_checkout_keeps_valid_choices_and_recalculates_price(self):
        response = self.client.get(self.checkout_url, {**self.choices, "price": "0.01", "total": "0.01"})
        self.assertTemplateUsed(response, "storefront/checkout.html")
        self.assertEqual(response.context["quote"]["total"], Decimal("150.00"))
        self.assertNotIn("price", response.context["quote_query"])
        self.assertContains(response, "Confirm booking")
        self.assertContains(response, 'name="review_token"')

    # check: invalid or unavailable direct checkout returns to form
    def test_invalid_or_unavailable_direct_checkout_returns_to_form(self):
        for choices in [{}, {**self.choices, "addon": str(self.bubble.pk)}, {**self.choices, "end": "2026-11-08"}]:
            response = self.client.get(self.checkout_url, choices)
            self.assertTemplateUsed(response, "storefront/package_detail.html")


# group the checks for rental calendar tests
class RentalCalendarTests(CatalogueDataTests):
    # index the displayed month by date so availability labels can be checked
    def days(self, response):
        return {day["date"]: day for week in response.context["calendar"]["weeks"] for day in week if day["in_month"]}

    # check: current month disables past and today
    def test_current_month_disables_past_and_today(self):
        response = self.client.get(self.detail_url)
        self.assertTrue(self.days(response)["2026-10-26"]["past"])
        self.assertTrue(self.days(response)["2026-10-27"]["available"])
        self.assertEqual(response.context["calendar"]["previous"], "")

    # check: calendar reads real bookings and shares stock
    def test_calendar_reads_real_bookings_and_shares_stock(self):
        query = {"calendar_month": "2026-11", "browse_calendar": "1"}
        response = self.client.get(self.detail_url, query)
        self.assertFalse(self.days(response)["2026-11-08"]["available"])
        Booking.objects.filter(pk=self.reservation.pk).update(status="Cancelled")
        response = self.client.get(self.detail_url, query)
        self.assertTrue(self.days(response)["2026-11-08"]["available"])

    # check: cross month range catches intervening block
    def test_cross_month_range_catches_intervening_block(self):
        response = self.client.get(self.detail_url, {"calendar_month": "2026-11", "browse_calendar": "1", "start": "2026-10-27"})
        days = self.days(response)
        self.assertTrue(days["2026-11-10"]["available"])
        self.assertIn("Booked dates", days["2026-11-10"]["range_reason"])
        self.assertEqual(days["2026-11-07"]["range_reason"], "")

    # check: navigation retains unfinished choices without errors
    def test_navigation_retains_unfinished_choices_without_errors(self):
        response = self.client.get(self.detail_url, {"calendar_month": "2026-11", "browse_calendar": "1", "start": "2026-10-27", "addon": str(self.light.pk)})
        self.assertFalse(response.context["form"].is_bound)
        self.assertContains(response, 'value="2026-10-27"')
        self.assertEqual(response.context["form"]["addon"].value(), [str(self.light.pk)])

    # check: bad months and year boundary
    def test_bad_months_and_year_boundary(self):
        for month in ["bad", "2026-99", "0001-01", "9999-12", "9" * 100]:
            response = self.client.get(self.detail_url, {"calendar_month": month, "browse_calendar": "1"})
            self.assertEqual(response.context["calendar"]["title"], "October 2026")
        response = self.client.get(self.detail_url, {"calendar_month": "2026-12", "browse_calendar": "1"})
        self.assertEqual(response.context["calendar"]["next"], "2027-01")

    # check: snapshot checks a month without more database queries
    def test_snapshot_checks_a_month_without_more_database_queries(self):
        checker = AvailabilityChecker(self.movie)
        with self.assertNumQueries(0):
            for day in range(1, 29):
                checker.check(date(2026, 11, day), date(2026, 11, day))


# group the checks for demo seed tests
class DemoSeedTests(TestCase):
    # check: seed is repeatable and retains existing edits
    def test_seed_is_repeatable_and_retains_existing_edits(self):
        output = StringIO()
        call_command("load_demo_data", anchor_date=date(2026, 10, 27), stdout=output)
        counts = (Shop.objects.count(), Package.objects.count(), EquipmentUnit.objects.count(), Booking.objects.count(), UnitAllocation.objects.count())
        package = Package.objects.get(title="Movie Night Kit")
        package.price = Decimal("42.00")
        package.save()
        call_command("load_demo_data", anchor_date=date(2026, 10, 28), stdout=output)
        self.assertEqual(counts, (Shop.objects.count(), Package.objects.count(), EquipmentUnit.objects.count(), Booking.objects.count(), UnitAllocation.objects.count()))
        package.refresh_from_db()
        self.assertEqual(package.price, Decimal("42.00"))
        self.assertEqual(Booking.objects.get().start_date, date(2026, 11, 8))
        self.assertEqual(EquipmentUnit.objects.count(), 30)

    # check: empty database shows helpful catalogue empty state
    def test_empty_database_shows_helpful_catalogue_empty_state(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "No kits match your filters")
