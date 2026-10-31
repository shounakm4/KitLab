# check preparation with fictional records and isolated test data
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connections
from django.test import TransactionTestCase
from django.urls import reverse

from storefront.booking_service import BookingError, confirm_booking, prepare_review
from storefront.cancellation_service import cancel_booking
from storefront.models import Booking, BookingEvent, BookingLine, Payment, Refund
from storefront.tests import CatalogueDataTests
from .demo_data import load_demo_catalogue
from .models import Package, UnitAllocation
from .preparation import check_extension_availability
from .services import check_availability


# check packing pages, warnings and extension stock rules
class PreparationTests(CatalogueDataTests):
    # confirm a sample purchase and sign in as its shop owner
    def setUp(self):
        super().setUp()
        review = prepare_review(self.reservation.customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])
        self.booking = confirm_booking(self.reservation.customer, self.movie.pk, review["review_token"], accept_terms=True)
        self.client.force_login(self.movie.shop.owner)
        self.list_url = reverse("inventory:partner_bookings")
        self.detail_url = reverse("inventory:partner_packing", args=[self.booking.reference])
        clock = patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-06T12:00:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    # check: list detail and exact units exclude stock only demo
    def test_list_detail_and_exact_units_exclude_stock_only_demo(self):
        self.assertContains(self.client.get(self.list_url), self.booking.reference)
        self.assertNotContains(self.client.get(self.list_url), self.reservation.reference)
        response = self.client.get(self.detail_url)
        for allocation in self.booking.allocations.select_related("unit"):
            self.assertContains(response, allocation.unit.code)
        self.assertContains(response, "Ambient light set")
        self.assertNotContains(response, "Needs attention")

    # check: snapshot survives catalogue edits
    def test_snapshot_survives_catalogue_edits(self):
        self.movie.title = "Changed catalogue title"
        self.movie.save()
        component = self.movie.components.first()
        component.quantity += 10
        component.save()
        response = self.client.get(self.detail_url)
        self.assertContains(response, self.booking.package_title)
        self.assertNotContains(response, "Changed catalogue title")
        self.assertNotContains(response, "Needs attention")

    # check: inclusive collection return and status filters
    def test_inclusive_collection_return_and_status_filters(self):
        for filters in [{"start": "2026-11-05", "end": "2026-11-05", "status": "Confirmed"}, {"date_kind": "return", "start": "2026-11-07", "end": "2026-11-07"}]:
            self.assertContains(self.client.get(self.list_url, filters), self.booking.reference)
        for filters in [{"start": "2026-11-06"}, {"end": "2026-11-04"}, {"status": "Cancelled"}]:
            self.assertNotContains(self.client.get(self.list_url, filters), self.booking.reference)

    # check: invalid filters show errors
    def test_invalid_filters_show_errors(self):
        for filters in [{"start": "wrong"}, {"start": "2026-11-08", "end": "2026-11-05"}, {"status": "Invented"}, {"date_kind": "customer_id"}]:
            response = self.client.get(self.list_url, filters)
            self.assertContains(response, "Please check your entries")
            self.assertEqual(response.context["rows"], [])

    # check: ownership anonymous customer and post protection
    def test_ownership_anonymous_customer_and_post_protection(self):
        self.assertEqual(self.client.post(self.detail_url).status_code, 405)
        self.client.force_login(self.party.shop.owner)
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)
        self.assertNotContains(self.client.get(self.list_url, {"shop": self.movie.shop_id}), self.booking.reference)
        self.client.force_login(self.reservation.customer)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.assertEqual(self.client.get(self.detail_url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.detail_url).status_code, 302)

    # check: maintenance and repair never replace units
    def test_maintenance_and_repair_never_replace_units(self):
        ids = list(self.booking.allocations.values_list("unit_id", flat=True))
        unit = self.booking.allocations.first().unit
        unit.state = "Maintenance"
        unit.save()
        self.assertContains(self.client.get(self.detail_url), f"{unit.code}: Maintenance")
        self.assertContains(self.client.get(self.list_url), "Needs attention")
        self.assertEqual(list(self.booking.allocations.values_list("unit_id", flat=True)), ids)
        unit.state = "Active"
        unit.save()
        self.assertNotContains(self.client.get(self.detail_url), "Needs attention")

    # check: overdue reason does not expose other booking
    def test_overdue_reason_does_not_expose_other_booking(self):
        unit = self.booking.allocations.first().unit
        prior = self.book_unit(unit, date(2026, 11, 1), date(2026, 11, 4), "PRIVATE-PRIOR", "Collected")
        response = self.client.get(self.detail_url)
        self.assertContains(response, "earlier overdue rental")
        self.assertNotContains(response, "PRIVATE-PRIOR")
        prior.booking.status = "Completed"
        prior.booking.save()
        self.assertNotContains(self.client.get(self.detail_url), "Needs attention")

    # check: return day 1800 boundary is shared by quotes and packing
    def test_return_day_1800_boundary_is_shared_by_quotes_and_packing(self):
        unit = self.booking.allocations.first().unit
        self.book_unit(unit, date(2026, 11, 1), date(2026, 11, 4), "DUE-TODAY", "Collected")
        for clock, blocked in [("2026-11-04T18:00:00+08:00", False), ("2026-11-04T18:00:01+08:00", True)]:
            with patch("django.utils.timezone.now", return_value=datetime.fromisoformat(clock)):
                self.assertEqual("earlier overdue rental" in self.client.get(self.detail_url).content.decode(), blocked)
                result = check_availability(self.movie, date(2026, 11, 20), date(2026, 11, 21))
                self.assertEqual(result["available"], not blocked)

    # check: missing units and wrong dates are flagged
    def test_missing_units_and_wrong_dates_are_flagged(self):
        self.booking.allocations.first().delete()
        self.assertContains(self.client.get(self.detail_url), "do not match the accepted")
        UnitAllocation.objects.filter(pk=self.booking.allocations.first().pk).update(end_date=date(2026, 11, 8))
        self.assertContains(self.client.get(self.detail_url), "Allocation dates do not match")

    # check: cancelled history has no active packing warning
    def test_cancelled_history_has_no_active_packing_warning(self):
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-04T12:00:00+08:00")):
            cancel_booking(self.booking.customer, self.booking.reference, confirm_cancellation=True)
        response = self.client.get(self.detail_url)
        self.assertContains(response, "no longer reserved")
        self.assertNotContains(response, "Needs attention")
        self.assertEqual(len(response.context["allocations"]), 7)

    # check: pages do not write
    def test_pages_do_not_write(self):
        models = [Booking, UnitAllocation, BookingLine, Payment, Refund, BookingEvent]
        before = [model.objects.count() for model in models]
        self.client.get(self.list_url)
        self.client.get(self.detail_url)
        self.assertEqual(before, [model.objects.count() for model in models])

    # check: extension preserves exact units and has no writes
    def test_extension_preserves_exact_units_and_has_no_writes(self):
        self.assertFalse(check_extension_availability(self.booking, date(2026, 11, 8))["available"])
        self.booking.status = "Collected"
        self.booking.save()
        # The existing demo reservation blocks this exact projector on 8–9 Nov.
        self.assertFalse(check_extension_availability(self.booking, date(2026, 11, 8))["available"])
        self.reservation.status = "Cancelled"
        self.reservation.save()
        before = list(self.booking.allocations.values_list("unit_id", "end_date"))
        result = check_extension_availability(self.booking, date(2026, 11, 8))
        self.assertTrue(result["available"])
        self.assertEqual({pk for ids in result["unit_ids_by_type"].values() for pk in ids}, {pk for pk, end in before})
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.end_date, date(2026, 11, 7))
        self.assertEqual(before, list(self.booking.allocations.values_list("unit_id", "end_date")))
        self.assertEqual(Payment.objects.count(), 1)
        for end in [date(2026, 11, 7), "2026-11-08", None]:
            self.assertFalse(check_extension_availability(self.booking, end)["available"])
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-07T16:59:59+08:00")):
            self.assertTrue(check_extension_availability(self.booking, date(2026, 11, 8))["available"])
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-07T17:00:00+08:00")):
            self.assertFalse(check_extension_availability(self.booking, date(2026, 11, 8))["available"])
        unit = self.booking.allocations.first().unit
        unit.state = "Maintenance"
        unit.save()
        self.assertFalse(check_extension_availability(self.booking, date(2026, 11, 8))["available"])


# check two customers competing for shared equipment
class SharedStockRaceTests(TransactionTestCase):
    # start two booking attempts and allow only one to get the projector
    def test_different_packages_compete_for_last_shared_projector(self):
        load_demo_catalogue(date(2026, 10, 27))
        packages = [Package.objects.get(title=name) for name in ["Movie Night Kit", "Presentation Kit"]]
        users = [get_user_model().objects.create_user(username=f"shared-race-{i}") for i in range(2)]
        with patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26)):
            tokens = [prepare_review(user, package.pk, "2026-11-05", "2026-11-07", [])["review_token"] for user, package in zip(users, packages)]
            barrier = Barrier(2)
            # run one competing request with its own database connection
            def attempt(i):
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    return confirm_booking(users[i], packages[i].pk, tokens[i], accept_terms=True).pk
                except BookingError:
                    return None
                finally:
                    connections.close_all()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(attempt, [0, 1]))
        self.assertEqual(sum(pk is not None for pk in results), 1)
        purchase = Booking.objects.get(confirmation_key__isnull=False)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(BookingEvent.objects.count(), 1)
        self.assertFalse(BookingLine.objects.exclude(booking=purchase).exists())
        required = sum(purchase.lines.get(kind="Base").requirements.values_list("quantity", flat=True))
        self.assertEqual(purchase.allocations.count(), required)
