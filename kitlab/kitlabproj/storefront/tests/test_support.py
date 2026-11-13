# check support with fictional records and isolated test data
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import Client, TransactionTestCase
from django.urls import reverse

from accounts.access import PARTNER_APPLICANTS, PLATFORM_EMPLOYEES
from inventory.models import EquipmentUnit, UnitAllocation
from inventory.demo_data import load_demo_catalogue
from ..booking_service import BookingError, confirm_booking, prepare_review
from ..cancellation_service import cancel_booking
from ..models import Booking, BookingEvent, Payment, Refund, SupportCase
from ..support_service import open_case, resolve_case
from .base import CatalogueTestCase


class SupportTests(CatalogueTestCase):
    def setUp(self):
        super().setUp()
        self.customer = self.reservation.customer
        self.booking = confirm_booking(self.customer, self.movie.pk,
            prepare_review(self.customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])["review_token"],
            accept_terms=True)
        self.client.force_login(self.customer)
        self.url = reverse("booking_support", args=[self.booking.reference])
        self.employee = get_user_model().objects.create_user("support-employee")
        self.employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        self.partner = self.movie.shop.owner
        self.data = {"request_key": str(uuid4()), "subject": "Collection question", "description": "Where should I collect the kit?"}

    # open the fictional customers support issue through the normal service
    def create_case(self):
        return open_case(self.customer, self.booking.reference, self.data)

    # build the customer address for this bookings support case
    def case_url(self, case):
        return reverse("support_detail", args=[self.booking.reference, case.pk])

    # build the employee address for the same support case
    def partner_url(self, case):
        return reverse("inventory:partner_support_detail", args=[case.pk])

    def money_and_stock(self):
        # compare actual values as well as counts, so hidden updates cannot go unnoticed
        return {
            "booking": list(Booking.objects.values()),
            "payments": list(Payment.objects.values()),
            "refunds": list(Refund.objects.values()),
            "allocations": list(UnitAllocation.objects.values()),
            "units": list(EquipmentUnit.objects.values()),
            "events": list(BookingEvent.objects.values()),
        }

    def test_get_writes_nothing_and_booking_links_to_support(self):
        self.assertContains(self.client.get(reverse("booking_detail", args=[self.booking.reference])), self.url)
        self.assertContains(self.client.get(self.url), "No support requests")
        self.assertEqual(SupportCase.objects.count(), 0)

    def test_submit_redirects_to_open_case_and_ignores_forged_fields(self):
        data = {**self.data, "status": "Resolved", "response": "Forged", "resolved_by": self.customer.pk,
            "booking": self.reservation.pk, "customer": self.movie.shop.owner.pk}
        result = self.client.post(self.url, data)
        case = SupportCase.objects.get()
        self.assertRedirects(result, self.case_url(case))
        self.assertEqual(case.booking, self.booking)
        self.assertEqual((case.status, case.response, case.resolved_by, case.resolved_at), ("Open", "", None, None))
        self.assertContains(self.client.get(self.case_url(case)), "awaiting a response from")
        self.assertRedirects(self.client.post(self.url, data), self.case_url(case))
        self.assertEqual(SupportCase.objects.count(), 1)
        self.assertContains(self.client.get(self.url), self.data["subject"])

    def test_blank_oversized_and_invalid_key_inputs_are_rejected(self):
        for field, value in [("subject", " "), ("description", "\n\t"), ("subject", "a" * 121),
                ("description", "a" * 4001), ("request_key", "invalid"), ("request_key", "")]:
            with self.subTest(field=field, value=value[:10]):
                result = self.client.post(self.url, {**self.data, field: value})
                self.assertEqual(result.status_code, 200)
                self.assertTrue(result.context["form"].errors)
                self.assertEqual(SupportCase.objects.count(), 0)

    def test_duplicate_submission_reuses_case_and_changed_retry_is_rejected(self):
        first = self.create_case()
        self.assertRedirects(self.client.post(self.url, self.data), self.case_url(first))
        result = self.client.post(self.url, {**self.data, "description": "Changed issue"})
        self.assertContains(result, "already submitted")
        with self.assertRaises(BookingError):
            open_case(self.customer, self.booking.reference, {**self.data, "description": "Changed issue"})
        with self.assertRaises(PermissionDenied):
            open_case(self.movie.shop.owner, self.booking.reference, self.data)
        first.refresh_from_db()
        self.assertEqual(first.description, self.data["description"])
        self.assertEqual(SupportCase.objects.count(), 1)
        self.client.post(self.url, {**self.data, "request_key": str(uuid4())})
        self.assertEqual(SupportCase.objects.count(), 2)

    def test_foreign_booking_and_case_are_private_on_get_and_post(self):
        case = self.create_case()
        other = get_user_model().objects.create_user("other-support-customer")
        self.client.force_login(other)
        for method in [self.client.get, self.client.post]:
            self.assertEqual(method(self.url, self.data).status_code, 404)
        self.assertEqual(self.client.get(self.case_url(case)).status_code, 404)
        self.client.force_login(self.customer)
        second = confirm_booking(self.customer, self.movie.pk,
            prepare_review(self.customer, self.movie.pk, "2026-11-15", "2026-11-16", [])['review_token'], accept_terms=True)
        wrong_path = reverse("support_detail", args=[second.reference, case.pk])
        self.assertEqual(self.client.get(wrong_path).status_code, 404)

    def test_anonymous_partner_applicant_and_employee_cannot_use_customer_support(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        applicant = get_user_model().objects.create_user("support-applicant")
        applicant.groups.add(Group.objects.get_or_create(name=PARTNER_APPLICANTS)[0])
        for user in [applicant, self.movie.shop.owner, self.employee]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertEqual(SupportCase.objects.count(), 0)

    def test_stock_only_demo_reservations_are_not_supportable(self):
        url = reverse("booking_support", args=[self.reservation.reference])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.data).status_code, 404)

    def test_support_available_for_cancelled_and_completed_history(self):
        # keep cancellation before the fictional deadline even when this test runs later
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-10-26T12:00:00+08:00")):
            cancel_booking(self.booking.shop.owner, self.booking.reference, confirm_cancellation=True, partner_reason="Customer requested refund")
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        # a historical completed fixture tests support eligibility, not the pending earnings operation
        Booking.objects.filter(pk=self.booking.pk).update(status="Completed")
        self.assertEqual(self.client.post(self.url, {**self.data, "request_key": str(uuid4())}).status_code, 302)
        self.assertEqual(SupportCase.objects.count(), 2)

    def test_customer_employee_and_foreign_partner_cannot_resolve_cases(self):
        case = self.create_case()
        from inventory.models import Shop
        foreign = Shop.objects.exclude(owner=self.partner).first().owner
        for user, expected in [(self.customer, 403), (self.employee, 403), (foreign, 404)]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.partner_url(case)).status_code, expected)
            self.assertEqual(self.client.post(self.partner_url(case), {"response": "Forged"}).status_code, expected)
            with self.assertRaises(PermissionDenied if expected == 403 else Http404):
                resolve_case(user, case.pk, "Forged")
        self.client.force_login(foreign)
        self.assertNotContains(self.client.get(reverse("inventory:partner_support_list")), self.data["subject"])
        self.client.force_login(self.employee)
        self.assertEqual(self.client.get(reverse("employee_support_list")).status_code, 403)
        self.assertEqual(self.client.post(reverse("employee_support_detail", args=[case.pk]), {"response": "Forged"}).status_code, 403)

    def test_partner_response_is_visible_with_status_and_timestamps(self):
        case = self.create_case()
        self.client.force_login(self.partner)
        self.assertContains(self.client.get(reverse("inventory:partner_support_list")), self.data["subject"])
        # the queue is read-only; only the case detail can record a final response
        self.assertEqual(self.client.post(reverse("inventory:partner_support_list"), {"status": "Resolved"}).status_code, 405)
        case.refresh_from_db()
        self.assertEqual(case.status, "Open")
        result = self.client.post(self.partner_url(case), {"response": "Collect at the address on your booking."})
        self.assertRedirects(result, self.partner_url(case))
        case.refresh_from_db()
        self.assertEqual(case.status, "Resolved")
        self.assertEqual(case.resolved_by, self.partner)
        self.assertIsNotNone(case.resolved_at)
        self.assertNotContains(self.client.get(reverse("inventory:partner_support_list")), self.data["subject"])
        self.assertContains(self.client.get(reverse("inventory:partner_support_list"), {"status": "Resolved"}), self.data["subject"])
        self.client.force_login(self.customer)
        page = self.client.get(self.case_url(case))
        self.assertContains(page, "Collect at the address")
        self.assertContains(page, "Resolved")
        self.assertContains(page, "Singapore time")

    def test_invalid_response_does_not_resolve_and_completed_reply_is_immutable(self):
        case = self.create_case()
        self.client.force_login(self.partner)
        for response in [" ", "a" * 4001]:
            result = self.client.post(self.partner_url(case), {"response": response})
            self.assertTrue(result.context["form"].errors)
        case.refresh_from_db()
        self.assertEqual(case.status, "Open")
        first = resolve_case(self.partner, case.pk, "Final outcome")
        other = get_user_model().objects.create_user("second-support-employee")
        other.groups.add(Group.objects.get(name=PLATFORM_EMPLOYEES))
        with self.assertRaises(PermissionDenied):
            resolve_case(other, case.pk, "Final outcome")
        again = resolve_case(self.partner, case.pk, "Final outcome")
        self.assertEqual((again.pk, again.resolved_by, again.resolved_at), (first.pk, self.partner, first.resolved_at))
        result = self.client.post(self.partner_url(case), {"response": "Overwrite"})
        self.assertContains(result, "cannot be replaced")
        case.refresh_from_db()
        self.assertEqual(case.response, "Final outcome")

    def test_support_does_not_change_money_stock_or_booking_history(self):
        before = self.money_and_stock()
        case = self.create_case()
        resolve_case(self.partner, case.pk, "Please follow the collection instructions.")
        self.assertEqual(self.money_and_stock(), before)

    def test_customer_and_partner_posts_require_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.customer)
        self.assertEqual(browser.post(self.url, self.data).status_code, 403)
        case = self.create_case()
        browser.force_login(self.partner)
        self.assertEqual(browser.post(self.partner_url(case), {"response": "No token"}).status_code, 403)
        case.refresh_from_db()
        self.assertEqual(case.status, "Open")

    def test_issue_and_response_are_escaped(self):
        self.data.update(subject="<script>alert(1)</script>", description="<img src=x onerror=alert(1)>")
        case = self.create_case()
        resolve_case(self.partner, case.pk, "<script>response()</script>")
        result = self.client.get(self.case_url(case))
        self.assertContains(result, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertContains(result, "&lt;img")
        self.assertNotContains(result, "<script>response()")

    def test_database_rejects_incomplete_resolution_and_service_checks_fields(self):
        case = self.create_case()
        with self.assertRaises(IntegrityError), transaction.atomic():
            SupportCase.objects.filter(pk=case.pk).update(status="Resolved")
        with self.assertRaises(ValidationError):
            open_case(self.customer, self.booking.reference, {**self.data, "subject": " "})

    def test_case_list_paginates_and_invalid_employee_filter_is_safe(self):
        for i in range(11):
            open_case(self.customer, self.booking.reference, {**self.data, "request_key": str(uuid4()), "subject": f"Issue {i}"})
        page = self.client.get(self.url)
        self.assertEqual(len(page.context["page"]), 10)
        self.assertContains(page, "Next")
        self.assertEqual(len(self.client.get(self.url, {"page": 2}).context["page"]), 1)
        self.client.force_login(self.partner)
        result = self.client.get(reverse("inventory:partner_support_list"), {"status": "invalid"})
        self.assertTrue(result.context["form"].errors)
        self.assertEqual(len(result.context["page"]), 0)

    def test_failed_save_rolls_back_submission_and_resolution(self):
        save = SupportCase.save

        # raise a test error after saving so the surrounding rollback can be checked
        def fail_after_write(instance, *args, **kwargs):
            save(instance, *args, **kwargs)
            raise RuntimeError("Injected failure")

        with patch.object(SupportCase, "save", fail_after_write), self.assertRaises(RuntimeError):
            self.create_case()
        self.assertEqual(SupportCase.objects.count(), 0)
        case = self.create_case()
        with patch.object(SupportCase, "save", fail_after_write), self.assertRaises(RuntimeError):
            resolve_case(self.partner, case.pk, "Final outcome")
        case.refresh_from_db()
        self.assertEqual((case.status, case.response, case.resolved_by, case.resolved_at), ("Open", "", None, None))


class SupportRaceTests(TransactionTestCase):
    def test_concurrent_submission_and_resolution_keep_one_record(self):
        load_demo_catalogue(date(2026, 10, 27))
        reservation = Booking.objects.get(reference="KITLAB-DEMO-001")
        with patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26)):
            booking = confirm_booking(reservation.customer, reservation.package_id,
                prepare_review(reservation.customer, reservation.package_id, "2026-11-05", "2026-11-07", [])["review_token"],
                accept_terms=True)
        employee = get_user_model().objects.create_user("race-support-employee")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        data = {"request_key": str(uuid4()), "subject": "Retry question", "description": "One issue, two requests."}

        # run competing requests so duplicate or conflicting saves can be checked
        def race(operation):
            barrier = Barrier(2)

            # run one competing request with its own database connection
            def attempt(index):
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    return operation()
                finally:
                    connections["default"].close()

            with ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(attempt, [0, 1]))

        ids = race(lambda: open_case(reservation.customer, booking.reference, data).pk)
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(SupportCase.objects.count(), 1)
        resolutions = race(lambda: resolve_case(booking.shop.owner, ids[0], "One final outcome").resolved_at)
        self.assertEqual(resolutions[0], resolutions[1])
        self.assertEqual(SupportCase.objects.get().status, "Resolved")


class CustomerJourneyTests(CatalogueTestCase):
    def test_customer_checkout_partner_collection_extension_return_and_support(self):
        customer = self.reservation.customer
        owner = self.movie.shop.owner
        self.client.force_login(customer)
        # start with the public quote, then explicitly accept the checkout review
        self.assertContains(self.client.get(self.detail_url, self.choices), "Movie Night Kit")
        checkout = self.client.get(self.checkout_url, self.choices)
        result = self.client.post(self.checkout_url, {"review_token": checkout.context["review_token"], "accept_terms": "on"})
        booking = Booking.objects.get(confirmation_key__isnull=False)
        self.assertRedirects(result, reverse("booking_detail", args=[booking.reference]))
        unit_ids = list(booking.allocations.values_list("unit_id", flat=True))

        self.client.force_login(owner)
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-05T10:00:00+08:00")):
            result = self.client.post(reverse("inventory:partner_collect", args=[booking.reference]), {"confirm_handover": "on"})
            self.assertEqual(result.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "Collected")

        # the demo reservation would otherwise conflict with these extra days
        self.reservation.status = "Cancelled"
        self.reservation.save()
        self.client.force_login(customer)
        extend_url = reverse("booking_extend", args=[booking.reference])
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-07T16:00:00+08:00")):
            review = self.client.get(extend_url, {"new_end": "2026-11-09"})
            result = self.client.post(extend_url, {"review_token": review.context["review_token"], "accept_charge": "on"})
            self.assertEqual(result.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.end_date.isoformat(), "2026-11-09")
        self.assertEqual(list(booking.allocations.values_list("unit_id", flat=True)), unit_ids)
        self.assertEqual(booking.payments.count(), 2)

        self.client.force_login(owner)
        inspections = {"confirm_return": "on"}
        for allocation in booking.allocations.all():
            inspections[f"condition_{allocation.pk}"] = "Good"
            inspections[f"notes_{allocation.pk}"] = ""
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-09T15:00:00+08:00")):
            result = self.client.post(reverse("inventory:partner_return", args=[booking.reference]), inspections)
            self.assertEqual(result.status_code, 302)
        self.assertEqual(booking.return_record.inspections.count(), len(unit_ids))
        self.client.force_login(customer)
        detail = self.client.get(reverse("booking_detail", args=[booking.reference]))
        self.assertContains(detail, "Returned — awaiting completion")
        result = self.client.post(reverse("booking_support", args=[booking.reference]),
            {"request_key": str(uuid4()), "subject": "Return question", "description": "Please confirm you received the kit."})
        case = SupportCase.objects.get()
        self.assertEqual(result.status_code, 302)
        employee = get_user_model().objects.create_user("journey-employee")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        self.client.force_login(owner)
        self.assertEqual(self.client.post(reverse("inventory:partner_support_detail", args=[case.pk]),
            {"response": "Your whole-kit return has been recorded."}).status_code, 302)
        self.client.force_login(customer)
        self.assertContains(self.client.get(reverse("support_detail", args=[booking.reference, case.pk])), "whole-kit return has been recorded")
        # earnings/completion is a separate teammate integration, never fabricated by support
        booking.refresh_from_db()
        self.assertEqual(booking.status, "Collected")
        self.assertEqual(booking.payments.count(), 2)
        self.assertEqual(Refund.objects.count(), 0)
