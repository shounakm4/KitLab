# check cancellation with fictional records and isolated test data
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connections
from django.http import Http404
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from inventory.demo_data import load_demo_catalogue
from inventory.models import Package, UnitAllocation
from inventory.services import check_availability
# reuses the same account roles as the registration and employee pages
from accounts.access import PARTNER_APPLICANTS, PLATFORM_EMPLOYEES
from .booking_service import BookingError, confirm_booking, prepare_review
from .cancellation_service import cancel_booking, cancellation_options
from .models import Booking, BookingEvent, Payment, Refund
from .tests import CatalogueDataTests


# group the checks for cancellation tests
class CancellationTests(CatalogueDataTests):
    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        super().setUp()
        self.customer = self.reservation.customer
        self.client.force_login(self.customer)
        self.token = prepare_review(self.customer, self.movie.pk,
            "2026-11-05", "2026-11-07", [self.light.pk])["review_token"]
        self.booking = confirm_booking(self.customer, self.movie.pk, self.token, accept_terms=True)
        self.cancel_url = reverse("booking_cancel", args=[self.booking.reference])
        self.booking_url = reverse("booking_detail", args=[self.booking.reference])
        # keeps cancellation time before the fixed start day used in these examples
        clock = patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-04T12:00:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)

    # request the owning customers cancellation through the normal service
    def cancel(self):
        return cancel_booking(self.customer, self.booking.reference, confirm_cancellation=True)

    # check that a refused cancellation left the rental and its money unchanged
    def assert_not_cancelled(self):
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "Confirmed")
        self.assertIsNone(self.booking.cancelled_at)
        self.assertEqual(Refund.objects.count(), 0)
        self.assertFalse(BookingEvent.objects.filter(action="Cancelled").exists())

    # check: full refund and release keep the original history
    def test_full_refund_and_release_keep_the_original_history(self):
        original_units = list(self.booking.allocations.values_list("unit_id", flat=True))
        self.assertFalse(check_availability(self.movie, self.booking.start_date, self.booking.end_date, [self.light])["available"])
        result = self.cancel()
        refund = Refund.objects.get()
        self.assertEqual(result.status, "Cancelled")
        self.assertEqual(result.cancelled_at, timezone.now())
        self.assertEqual(refund.amount, Decimal("150.00"))
        self.assertEqual(refund.payment, self.booking.payments.get())
        self.assertEqual(refund.performed_by, self.customer)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(list(self.booking.allocations.values_list("unit_id", flat=True)), original_units)
        self.assertTrue(check_availability(self.movie, self.booking.start_date, self.booking.end_date, [self.light])["available"])
        self.assertTrue(check_availability(self.presentation, self.booking.start_date, self.booking.end_date)["available"])
        self.assertEqual(BookingEvent.objects.filter(action="Cancelled").count(), 1)
        result.refresh_from_db()
        self.assertEqual(result.total, Decimal("150.00"))
        self.assertEqual(result.commission_rate, Decimal("0.1000"))

    # check: repeated cancellation after cutoff does not refund twice
    def test_repeated_cancellation_after_cutoff_does_not_refund_twice(self):
        first = self.cancel()
        timestamp = first.cancelled_at
        reference = Refund.objects.get().reference
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-10T12:00:00+08:00")):
            repeated = self.cancel()
        self.assertEqual(repeated.pk, first.pk)
        self.assertEqual(repeated.cancelled_at, timestamp)
        self.assertEqual(Refund.objects.get().reference, reference)
        self.assertEqual(BookingEvent.objects.filter(action="Cancelled").count(), 1)

    # check: exact cutoff is blocked and one second before is allowed
    def test_exact_cutoff_is_blocked_and_one_second_before_is_allowed(self):
        for instant in ["2026-11-05T09:00:00+08:00", "2026-11-05T09:00:01+08:00"]:
            with self.subTest(instant=instant), patch("django.utils.timezone.now", return_value=datetime.fromisoformat(instant)):
                with self.assertRaisesMessage(BookingError, "09:00"):
                    self.cancel()
                self.assert_not_cancelled()
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-05T08:59:59+08:00")):
            self.assertEqual(self.cancel().status, "Cancelled")

    # check: cutoff is singapore time even with another active timezone
    def test_cutoff_is_singapore_time_even_with_another_active_timezone(self):
        with timezone.override("America/New_York"):
            before = datetime.fromisoformat("2026-11-05T00:59:59+00:00")
            cutoff = datetime.fromisoformat("2026-11-05T01:00:00+00:00")
            self.assertTrue(cancellation_options(self.booking, now=before)["allowed"])
            self.assertFalse(cancellation_options(self.booking, now=cutoff)["allowed"])

    # check: collected and completed bookings cannot be cancelled
    def test_collected_and_completed_bookings_cannot_be_cancelled(self):
        for status in ["Collected", "Completed"]:
            Booking.objects.filter(pk=self.booking.pk).update(status=status)
            with self.assertRaisesMessage(BookingError, "Only a confirmed"):
                self.cancel()
            self.assertEqual(Refund.objects.count(), 0)
            self.assertEqual(Booking.objects.get(pk=self.booking.pk).status, status)

    # check: missing or changed payment blocks cancellation
    def test_missing_or_changed_payment_blocks_cancellation(self):
        payment = self.booking.payments.get()
        Payment.objects.filter(pk=payment.pk).update(amount=Decimal("1.00"))
        with self.assertRaisesMessage(BookingError, "payment record"):
            self.cancel()
        self.assert_not_cancelled()
        Payment.objects.filter(pk=payment.pk).delete()
        with self.assertRaisesMessage(BookingError, "payment record"):
            self.cancel()
        self.assert_not_cancelled()

    # check: catalogue changes do not remove the right to cancel
    def test_catalogue_changes_do_not_remove_the_right_to_cancel(self):
        self.movie.is_published = False
        self.movie.price = Decimal("90.00")
        self.movie.save()
        self.movie.shop.approval_status = "Rejected"
        self.movie.shop.save()
        self.cancel()
        self.assertEqual(Refund.objects.get().amount, Decimal("150.00"))

    # check: refund failure rolls back status timestamp and release
    def test_refund_failure_rolls_back_status_timestamp_and_release(self):
        with patch("storefront.cancellation_service.record_full_refund", side_effect=RuntimeError("refund failed")):
            with self.assertRaises(RuntimeError):
                self.cancel()
        self.assert_not_cancelled()
        self.assertFalse(check_availability(self.movie, self.booking.start_date, self.booking.end_date)["available"])

    # check: event failure rolls back the refund too
    def test_event_failure_rolls_back_the_refund_too(self):
        with patch("storefront.cancellation_service.BookingEvent.objects.create", side_effect=RuntimeError("event failed")):
            with self.assertRaises(RuntimeError):
                self.cancel()
        self.assert_not_cancelled()
        self.assertEqual(self.booking.allocations.count(), 7)

    # check: review get does not cancel or refund
    def test_review_get_does_not_cancel_or_refund(self):
        response = self.client.get(self.cancel_url)
        self.assertContains(response, "$150.00")
        self.assertContains(response, "Singapore time")
        self.assert_not_cancelled()

    # check: explicit cancellation confirmation is required
    def test_explicit_cancellation_confirmation_is_required(self):
        with self.assertRaisesMessage(BookingError, "Confirm"):
            cancel_booking(self.customer, self.booking.reference)
        response = self.client.post(self.cancel_url, {})
        self.assertContains(response, "Confirm that you want to cancel")
        self.assert_not_cancelled()

    # check: post ignores browser amount and redirects to refund history
    def test_post_ignores_browser_amount_and_redirects_to_refund_history(self):
        response = self.client.post(self.cancel_url, {"confirm_cancellation": "on", "amount": "0.01", "customer": "99999"})
        self.assertRedirects(response, self.booking_url)
        self.assertEqual(Refund.objects.get().amount, Decimal("150.00"))
        detail = self.client.get(self.booking_url)
        self.assertContains(detail, "Full simulated refund: $150.00")
        self.assertContains(detail, "Your reservations have been released")
        self.assertNotContains(detail, 'href="' + self.cancel_url + '"')

    # check: review before cutoff does not authorize a late post
    def test_review_before_cutoff_does_not_authorize_a_late_post(self):
        self.assertEqual(self.client.get(self.cancel_url).status_code, 200)
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-05T09:00:00+08:00")):
            response = self.client.post(self.cancel_url, {"confirm_cancellation": "on"})
        self.assertContains(response, "Cancellation is closed")
        self.assert_not_cancelled()

    # check: foreign customer and unknown references are not found
    def test_foreign_customer_and_unknown_references_are_not_found(self):
        other = get_user_model().objects.create_user(username="foreign-canceller")
        self.client.force_login(other)
        for method in [self.client.get, self.client.post]:
            self.assertEqual(method(self.cancel_url, {"confirm_cancellation": "on"}).status_code, 404)
            self.assertEqual(method(reverse("booking_cancel", args=["UNKNOWN"]), {}).status_code, 404)
        with self.assertRaises(Http404):
            cancel_booking(other, self.booking.reference, confirm_cancellation=True)
        self.assert_not_cancelled()

    # check: anonymous and non customer roles cannot cancel
    def test_anonymous_and_non_customer_roles_cannot_cancel(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.cancel_url).status_code, 302)
        self.assertEqual(self.client.post(self.cancel_url, {}).status_code, 302)
        employee = get_user_model().objects.create_user(username="refund-employee")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        applicant = get_user_model().objects.create_user(username="refund-applicant")
        applicant.groups.add(Group.objects.get_or_create(name=PARTNER_APPLICANTS)[0])
        for user in [self.movie.shop.owner, employee, applicant]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.cancel_url).status_code, 403)
            self.assertEqual(self.client.post(self.cancel_url, {"confirm_cancellation": "on"}).status_code, 403)
        self.assert_not_cancelled()

    # check: csrf is required for the cancellation post
    def test_csrf_is_required_for_the_cancellation_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        client.get(self.cancel_url)
        self.assertEqual(client.post(self.cancel_url, {"confirm_cancellation": "on"}).status_code, 403)
        data = {"confirm_cancellation": "on", "csrfmiddlewaretoken": client.cookies["csrftoken"].value}
        self.assertEqual(client.post(self.cancel_url, data).status_code, 302)
        self.assertEqual(Refund.objects.count(), 1)

    # check: replaying original confirmation cannot rebook after cancellation
    def test_replaying_original_confirmation_cannot_rebook_after_cancellation(self):
        self.cancel()
        repeated = confirm_booking(self.customer, self.movie.pk, self.token, accept_terms=True)
        self.assertEqual(repeated.pk, self.booking.pk)
        self.assertEqual(repeated.status, "Cancelled")
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(Refund.objects.count(), 1)

    # check: refund model refuses partial or unowned reversals
    def test_refund_model_refuses_partial_or_unowned_reversals(self):
        payment = self.booking.payments.get()
        # a refund cannot be recorded before the booking has been cancelled
        with self.assertRaises(ValidationError):
            Refund.objects.create(payment=payment, amount=payment.amount, performed_by=self.customer)
        self.cancel()
        with self.assertRaises(ValidationError):
            Refund.objects.create(payment=payment, amount=Decimal("1.00"), performed_by=self.customer)
        self.assertEqual(Refund.objects.count(), 1)


# group the checks for concurrent cancellation tests
class ConcurrentCancellationTests(TransactionTestCase):
    # check: two connections cannot issue two refunds
    def test_two_connections_cannot_issue_two_refunds(self):
        load_demo_catalogue(date(2026, 10, 27))
        movie = Package.objects.get(title="Movie Night Kit")
        customer = get_user_model().objects.create_user(username="race-cancellation")
        with patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26)):
            token = prepare_review(customer, movie.pk, "2026-11-05", "2026-11-07", [])["review_token"]
            booking = confirm_booking(customer, movie.pk, token, accept_terms=True)
            with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-04T12:00:00+08:00")):
                start = Barrier(2)

                # request the owning customers cancellation through the normal service
                def cancel():
                    close_old_connections()
                    try:
                        start.wait(timeout=10)
                        return cancel_booking(customer, booking.reference, confirm_cancellation=True).reference
                    except BookingError:
                        return None
                    finally:
                        connections.close_all()

                with ThreadPoolExecutor(max_workers=2) as pool:
                    attempts = list(pool.map(lambda index: cancel(), [0, 1]))
                self.assertIn(booking.reference, attempts)
                cancel_booking(customer, booking.reference, confirm_cancellation=True)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "Cancelled")
        self.assertEqual(Refund.objects.count(), 1)
        self.assertEqual(BookingEvent.objects.filter(action="Cancelled").count(), 1)
        self.assertEqual(Payment.objects.count(), 1)
