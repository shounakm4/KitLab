# check extension with fictional records and isolated test data
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from decimal import Decimal
from threading import Barrier
from time import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import close_old_connections, connections
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.access import PLATFORM_EMPLOYEES, PARTNER_APPLICANTS
from inventory.demo_data import load_demo_catalogue
from inventory.models import EquipmentUnit, Package, UnitAllocation
from inventory.preparation import packing_details
from .booking_service import BookingError, REVIEW_SECONDS, confirm_booking, prepare_review
from .extension_service import prepare_extension_review, confirm_extension
from .models import Booking, BookingEvent, Payment, RentalExtension
from .oversight import booking_money
from .tests import CatalogueDataTests


# group the checks for extension tests
class ExtensionTests(CatalogueDataTests):
    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        super().setUp()
        self.customer = self.reservation.customer
        self.client.force_login(self.customer)
        token = prepare_review(self.customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])["review_token"]
        self.booking = confirm_booking(self.customer, self.movie.pk, token, accept_terms=True)
        self.booking.status = "Collected"
        self.booking.save()
        # remove the demo conflict for the happy path, individual tests add their own conflicts
        self.reservation.status = "Cancelled"
        self.reservation.save()
        self.url = reverse("booking_extend", args=[self.booking.reference])
        clock = patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-07T16:00:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    # prepare a signed quote review for the fictional rental
    def review(self, end="2026-11-09"):
        return prepare_extension_review(self.customer, self.booking.reference, end)

    # accept the reviewed rental through the service being tested
    def confirm(self, token):
        return confirm_extension(self.customer, self.booking.reference, token, accept_charge=True)

    # check that the original dates, reservations and payments were preserved
    def assert_unchanged(self):
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.end_date, date(2026, 11, 7))
        self.assertEqual(self.booking.total, Decimal("150.00"))
        self.assertEqual(set(self.booking.allocations.values_list("end_date", flat=True)), {date(2026, 11, 7)})
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(RentalExtension.objects.count(), 0)
        self.assertEqual(BookingEvent.objects.filter(action="Extended").count(), 0)

    # check: quote counts only new days and writes nothing
    def test_quote_counts_only_new_days_and_writes_nothing(self):
        quote = self.review()["extension_quote"]
        self.assertEqual(quote["extra_days"], 2)
        self.assertEqual(quote["charge"], "100.00")
        self.assertEqual(quote["new_total"], "250.00")
        self.assertEqual(self.review("2026-11-08")["extension_quote"]["extra_days"], 1)
        self.assert_unchanged()

    # check: confirm updates same units and adds one payment
    def test_confirm_updates_same_units_and_adds_one_payment(self):
        ids = list(self.booking.allocations.values_list("unit_id", flat=True))
        extension = self.confirm(self.review()["review_token"])
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.end_date, date(2026, 11, 9))
        self.assertEqual(self.booking.total, Decimal("250.00"))
        self.assertEqual(self.booking.initial_total, Decimal("150.00"))
        self.assertEqual(self.booking.initial_end_date, date(2026, 11, 7))
        self.assertEqual(list(self.booking.allocations.values_list("unit_id", flat=True)), ids)
        self.assertEqual(set(self.booking.allocations.values_list("end_date", flat=True)), {date(2026, 11, 9)})
        self.assertEqual(extension.payment.kind, "Extension")
        self.assertEqual(extension.payment.amount, Decimal("100.00"))
        initial = self.booking.payments.get(kind="Initial")
        self.assertEqual(initial.amount, Decimal("150.00"))
        initial.save()
        self.assertEqual(Payment.objects.count(), 2)
        self.assertEqual(BookingEvent.objects.filter(action="Extended").count(), 1)
        self.assertEqual(packing_details(self.booking)["issues"], [])
        self.assertEqual(booking_money(self.booking)["issues"], [])

    # check: multiple extensions keep the original rate and finance chain
    def test_multiple_extensions_keep_the_original_rate_and_finance_chain(self):
        self.confirm(self.review()["review_token"])
        self.confirm(self.review("2026-11-11")["review_token"])
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.total, Decimal("350.00"))
        self.assertEqual(self.booking.initial_total, Decimal("150.00"))
        self.assertEqual(Payment.objects.count(), 3)
        money = booking_money(self.booking)
        self.assertEqual(money["paid"], Decimal("350.00"))
        self.assertEqual(money["issues"], [])

    # check: same request and two review tabs do not charge twice
    def test_same_request_and_two_review_tabs_do_not_charge_twice(self):
        first_token = self.review()["review_token"]
        second_token = self.review()["review_token"]
        first = self.confirm(first_token)
        self.assertEqual(self.confirm(first_token).pk, first.pk)
        self.assertEqual(self.confirm(second_token).pk, first.pk)
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-10T18:00:00+08:00")):
            self.assertEqual(self.confirm(first_token).pk, first.pk)
        with patch("django.core.signing.time.time", return_value=time() + REVIEW_SECONDS + 60):
            self.assertEqual(self.confirm(first_token).pk, first.pk)
        self.assertEqual(Payment.objects.count(), 2)
        self.assertEqual(RentalExtension.objects.count(), 1)

    # check: original catalogue changes do not reprice a collected rental
    def test_original_catalogue_changes_do_not_reprice_a_collected_rental(self):
        self.movie.price = Decimal("200.00")
        self.movie.is_hidden = True
        self.movie.save()
        self.light.price = Decimal("30.00")
        self.light.save()
        quote = self.review()["extension_quote"]
        self.assertEqual(quote["daily_charge"], "50.00")
        extension = self.confirm(self.review()["review_token"])
        self.assertEqual(extension.commission_rate, Decimal("0.1000"))
        self.assertEqual(extension.charge, Decimal("100.00"))

    # check: strict 1700 cutoff and singapore conversion
    def test_strict_1700_cutoff_and_singapore_conversion(self):
        token = self.review()["review_token"]
        for instant in ["2026-11-07T17:00:00+08:00", "2026-11-07T17:00:01+08:00", "2026-11-08T09:00:00+08:00"]:
            with self.subTest(instant=instant), patch("django.utils.timezone.now", return_value=datetime.fromisoformat(instant)):
                with self.assertRaisesMessage(BookingError, "17:00"):
                    self.confirm(token)
                self.assert_unchanged()
        with timezone.override("UTC"), patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-07T08:59:59+00:00")):
            self.assertEqual(self.confirm(token).extra_days, 2)

    # check: only collected purchases can extend
    def test_only_collected_purchases_can_extend(self):
        for state in ["Confirmed", "Completed", "Cancelled"]:
            Booking.objects.filter(pk=self.booking.pk).update(status=state)
            with self.assertRaisesMessage(BookingError, "collected"):
                self.review()
        self.assert_unchanged()

    # check: equal earlier missing and invalid dates are rejected
    def test_equal_earlier_missing_and_invalid_dates_are_rejected(self):
        for end in ["2026-11-07", "2026-11-06", "", "wrong", "2026-02-30"]:
            with self.subTest(end=end):
                with self.assertRaises(BookingError):
                    self.review(end)
        self.assert_unchanged()

    # check: future conflict is not solved by swapping to a spare unit
    def test_future_conflict_is_not_solved_by_swapping_to_a_spare_unit(self):
        unit = self.booking.allocations.get(unit__equipment_type__name="Full HD projector").unit
        self.book_unit(unit, date(2026, 11, 8), date(2026, 11, 9), "FUTURE-RENTAL")
        EquipmentUnit.objects.create(shop=unit.shop, equipment_type=unit.equipment_type, code="SPARE-FOR-NEW-RENTALS")
        with self.assertRaisesMessage(BookingError, "Reserved for another rental"):
            self.review()
        self.assert_unchanged()

    # check: maintenance and missing allocations block extension
    def test_maintenance_and_missing_allocations_block_extension(self):
        allocation = self.booking.allocations.first()
        allocation.unit.state = "Maintenance"
        allocation.unit.save()
        with self.assertRaisesMessage(BookingError, "Maintenance"):
            self.review()
        allocation.unit.state = "Active"
        allocation.unit.save()
        allocation.delete()
        with self.assertRaisesMessage(BookingError, "quantities"):
            self.review()
        self.assert_unchanged()

    # check: conflict appearing after review blocks confirmation
    def test_conflict_appearing_after_review_blocks_confirmation(self):
        token = self.review()["review_token"]
        unit = self.booking.allocations.first().unit
        self.book_unit(unit, date(2026, 11, 8), date(2026, 11, 9), "LATE-CONFLICT")
        with self.assertRaises(BookingError):
            self.confirm(token)
        self.assert_unchanged()

    # check: changed unit identity after review requires another review
    def test_changed_unit_identity_after_review_requires_another_review(self):
        token = self.review()["review_token"]
        allocation = self.booking.allocations.first()
        spare = EquipmentUnit.objects.create(shop=allocation.unit.shop, equipment_type=allocation.unit.equipment_type, code="CHANGED-UNIT")
        allocation.unit = spare
        allocation.save()
        with self.assertRaisesMessage(BookingError, "details changed"):
            self.confirm(token)
        self.assert_unchanged()

    # check: payment or event failure rolls back dates and money
    def test_payment_or_event_failure_rolls_back_dates_and_money(self):
        token = self.review()["review_token"]
        for target in ["storefront.extension_service.record_extension_payment", "storefront.extension_service.BookingEvent.objects.create"]:
            with self.subTest(target=target), patch(target, side_effect=RuntimeError("save failed")):
                with self.assertRaises(RuntimeError):
                    self.confirm(token)
                self.assert_unchanged()

    # check: tampered expired and foreign tokens cannot extend
    def test_tampered_expired_and_foreign_tokens_cannot_extend(self):
        token = self.review()["review_token"]
        with self.assertRaises(BookingError):
            self.confirm(token + "x")
        with patch("django.core.signing.time.time", return_value=time() + REVIEW_SECONDS + 60):
            with self.assertRaisesMessage(BookingError, "expired"):
                self.confirm(token)
        other = get_user_model().objects.create_user(username="other-extension-customer")
        with self.assertRaises(PermissionDenied):
            confirm_extension(other, self.booking.reference, token, accept_charge=True)
        self.assert_unchanged()

    # check: explicit charge acceptance is required
    def test_explicit_charge_acceptance_is_required(self):
        token = self.review()["review_token"]
        with self.assertRaisesMessage(BookingError, "Accept"):
            confirm_extension(self.customer, self.booking.reference, token)
        response = self.client.post(self.url, {"review_token": token})
        self.assertContains(response, "Accept the extra charge")
        self.assertFalse(response.context["confirmation_form"]["accept_charge"].value())
        self.assert_unchanged()

    # check: get is read only and post ignores browser price and units
    def test_get_is_read_only_and_post_ignores_browser_price_and_units(self):
        response = self.client.get(self.url, {"new_end": "2026-11-09"})
        self.assertContains(response, "Your extension quote")
        self.assertContains(response, "17:00")
        self.assert_unchanged()
        response = self.client.post(self.url, {"review_token": response.context["review_token"],
            "accept_charge": "on", "charge": "0.01", "unit_ids": "99999", "customer": "99999"})
        self.assertRedirects(response, reverse("booking_detail", args=[self.booking.reference]))
        self.assertEqual(Payment.objects.get(kind="Extension").amount, Decimal("100.00"))

    # check: csrf and foreign booking reads are protected
    def test_csrf_and_foreign_booking_reads_are_protected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        response = client.get(self.url, {"new_end": "2026-11-09"})
        data = {"review_token": response.context["review_token"], "accept_charge": "on"}
        self.assertEqual(client.post(self.url, data).status_code, 403)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertEqual(client.post(self.url, data).status_code, 302)
        other = get_user_model().objects.create_user(username="foreign-extension-reader")
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, data).status_code, 404)

    # check: anonymous and business roles cannot extend
    def test_anonymous_and_business_roles_cannot_extend(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        employee = get_user_model().objects.create_user(username="extension-employee")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        applicant = get_user_model().objects.create_user(username="extension-applicant")
        applicant.groups.add(Group.objects.get_or_create(name=PARTNER_APPLICANTS)[0])
        for user in [employee, applicant, self.movie.shop.owner]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url, {}).status_code, 403)
        self.assert_unchanged()

    # check: financial review includes extensions without false discrepancies
    def test_financial_review_includes_extensions_without_false_discrepancies(self):
        self.confirm(self.review()["review_token"])
        employee = get_user_model().objects.create_user(username="extension-finance-reviewer")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        self.client.force_login(employee)
        response = self.client.get(reverse("employee_finance"))
        self.assertEqual(response.context["summary"]["paid"], Decimal("250.00"))
        self.assertEqual(response.context["summary"]["needs_attention"], 0)
        Payment.objects.filter(kind="Extension").update(amount=Decimal("1.00"))
        self.assertEqual(self.client.get(reverse("employee_finance")).context["summary"]["needs_attention"], 1)

    # check: excessive extension total is rejected
    def test_excessive_extension_total_is_rejected(self):
        with self.assertRaisesMessage(BookingError, "supported amount"):
            self.review("9998-12-31")
        self.assert_unchanged()


# group the checks for extension race tests
class ExtensionRaceTests(TransactionTestCase):
    # run competing requests so duplicate or conflicting saves can be checked
    def race(self, extension_again=False):
        load_demo_catalogue(date(2026, 10, 27))
        Booking.objects.filter(reference="KITLAB-DEMO-001").update(status="Cancelled")
        movie = Package.objects.get(title="Movie Night Kit")
        presentation = Package.objects.get(title="Presentation Kit")
        customer = get_user_model().objects.create_user(username="ext-race-owner")
        buyer = get_user_model().objects.create_user(username="ext-race-buyer")
        with patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26)):
            token = prepare_review(customer, movie.pk, "2026-11-05", "2026-11-07", [])["review_token"]
            booking = confirm_booking(customer, movie.pk, token, accept_terms=True)
            booking.status = "Collected"
            booking.save()
            with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-07T16:00:00+08:00")):
                extension_token = prepare_extension_review(customer, booking.reference, "2026-11-09")["review_token"]
                if extension_again:
                    second_token = prepare_extension_review(customer, booking.reference, "2026-11-09")["review_token"]
                else:
                    second_token = prepare_review(buyer, presentation.pk, "2026-11-08", "2026-11-09", [])["review_token"]
                barrier = Barrier(2)

                # run one competing request with its own database connection
                def attempt(index):
                    close_old_connections()
                    try:
                        barrier.wait(timeout=10)
                        if index == 0 or extension_again:
                            review_token = extension_token if index == 0 else second_token
                            return ("extension", confirm_extension(customer, booking.reference, review_token, accept_charge=True).pk)
                        return ("booking", confirm_booking(buyer, presentation.pk, second_token, accept_terms=True).pk)
                    except BookingError:
                        return None
                    finally:
                        connections.close_all()

                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(attempt, [0, 1]))
        return booking, results

    # check: two extension reviews cannot charge twice
    def test_two_extension_reviews_cannot_charge_twice(self):
        booking, results = self.race(extension_again=True)
        self.assertTrue(any(result is not None for result in results))
        self.assertEqual(RentalExtension.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 2)
        booking.refresh_from_db()
        self.assertEqual(booking.end_date, date(2026, 11, 9))

    # check: extension and new booking cannot share the last unit
    def test_extension_and_new_booking_cannot_share_the_last_unit(self):
        booking, results = self.race()
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(Payment.objects.count(), 2)
        booking.refresh_from_db()
        if RentalExtension.objects.exists():
            self.assertEqual(booking.end_date, date(2026, 11, 9))
            self.assertEqual(Booking.objects.filter(confirmation_key__isnull=False).count(), 1)
        else:
            self.assertEqual(booking.end_date, date(2026, 11, 7))
            self.assertEqual(Booking.objects.filter(confirmation_key__isnull=False).count(), 2)
