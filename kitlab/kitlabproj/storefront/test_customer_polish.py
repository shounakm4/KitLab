# check customer polish with fictional records and isolated test data
from datetime import datetime
from unittest.mock import patch

from django.urls import reverse

from inventory.handover import collect_booking, return_kit
from .booking_service import confirm_booking, prepare_review
from .models import Booking, SupportCase
from .tests import CatalogueDataTests


# group the checks for customer polish tests
class CustomerPolishTests(CatalogueDataTests):
    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        super().setUp()
        self.customer = self.reservation.customer
        self.client.force_login(self.customer)

    # confirm a fictional purchase through the normal booking service
    def purchase(self):
        return confirm_booking(self.customer, self.movie.pk,
            prepare_review(self.customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])["review_token"],
            accept_terms=True)

    # check: one day checkout has correct duration and server price
    def test_one_day_checkout_has_correct_duration_and_server_price(self):
        response = self.client.get(self.checkout_url, {"start": "2026-11-05", "end": "2026-11-05",
            "addon": [self.light.pk], "total": "0.01"})
        self.assertContains(response, "1 day (start and end day both count)")
        self.assertNotContains(response, "1 days")
        self.assertContains(response, "Confirm booking &middot; $50.00")

    # check: catalogue errors link to fields and keep valid input
    def test_catalogue_errors_link_to_fields_and_keep_valid_input(self):
        response = self.client.get(reverse("home"), {"start": "2026-11-05", "max_price": "-1"})
        self.assertContains(response, 'id="form-errors"')
        self.assertContains(response, 'href="#end"')
        self.assertContains(response, 'href="#id_max_price"')
        self.assertContains(response, 'value="2026-11-05"')
        self.assertContains(response, 'value="-1"')
        self.assertNotContains(response, "0 kits found")

    # check: invalid extra has a real error target and no checkout
    def test_invalid_extra_has_a_real_error_target_and_no_checkout(self):
        response = self.client.get(self.detail_url, {**self.choices, "addon": self.bubble.pk})
        self.assertContains(response, 'href="#addon-errors"')
        self.assertContains(response, 'id="addon-errors" tabindex="-1"')
        self.assertContains(response, "Optional add-ons: Choose only")
        self.assertNotContains(response, "Review quote")

    # check: returned then completed status is correct on both customer pages
    def test_returned_then_completed_status_is_correct_on_both_customer_pages(self):
        booking = self.purchase()
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-05T10:00:00+08:00")):
            collect_booking(self.movie.shop.owner, booking.reference, confirmed=True)
            return_kit(self.movie.shop.owner, booking.reference,
                {a.pk: {"condition": "Good", "notes": ""} for a in booking.allocations.all()}, confirmed=True)
        detail = reverse("booking_detail", args=[booking.reference])
        for url in [detail, reverse("booking_list")]:
            self.assertContains(self.client.get(url), "Returned — awaiting completion")
        # a completed history fixture checks display only; earnings remain a separate integration
        Booking.objects.filter(pk=booking.pk).update(status="Completed")
        for url in [detail, reverse("booking_list")]:
            response = self.client.get(url)
            self.assertContains(response, '<span class="badge">Completed</span>', html=True)
            self.assertNotContains(response, "Returned — awaiting completion")

    # check: support errors keep issue and link to required field
    def test_support_errors_keep_issue_and_link_to_required_field(self):
        booking = self.purchase()
        url = reverse("booking_support", args=[booking.reference])
        key = self.client.get(url).context["form"].initial["request_key"]
        response = self.client.post(url, {"request_key": str(key), "subject": " ", "description": "Keep this issue text"})
        self.assertContains(response, 'href="#id_subject"')
        self.assertContains(response, "Keep this issue text")
        self.assertEqual(SupportCase.objects.count(), 0)

    # check: extension date error links to picker without changing booking
    def test_extension_date_error_links_to_picker_without_changing_booking(self):
        booking = self.purchase()
        booking.status = "Collected"
        booking.save()
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-06T10:00:00+08:00")):
            response = self.client.get(reverse("booking_extend", args=[booking.reference]), {"new_end": "2026-11-06"})
        self.assertContains(response, 'href="#id_new_end"')
        self.assertContains(response, "Choose a return date later")
        self.assertNotContains(response, "Confirm extension")
        booking.refresh_from_db()
        self.assertEqual(booking.end_date.isoformat(), "2026-11-07")
        self.assertEqual(booking.payments.count(), 1)
