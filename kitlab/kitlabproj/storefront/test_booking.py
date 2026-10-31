# check booking with fictional records and isolated test data
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from time import time
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connections
from django.test import Client, TransactionTestCase
from django.urls import reverse

from inventory.demo_data import load_demo_catalogue
from inventory.models import Package, UnitAllocation
from inventory.services import allocate_units
# reuses the same account roles as the registration and employee pages
from accounts.access import PARTNER_APPLICANTS, PLATFORM_EMPLOYEES
from .booking_service import BookingError, REVIEW_SECONDS, confirm_booking, prepare_review
from .booking_service import read_review
from .models import Booking, BookingEvent, BookingLine, BookingRequirement, Payment
from .tests import CatalogueDataTests


# group the checks for booking confirmation tests
class BookingConfirmationTests(CatalogueDataTests):
    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        super().setUp()
        self.customer = self.reservation.customer
        self.client.force_login(self.customer)

    # prepare a signed quote review for the fictional rental
    def review(self, addon_ids=None):
        return prepare_review(self.customer, self.movie.pk, "2026-11-05", "2026-11-07",
            [self.light.pk] if addon_ids is None else addon_ids)

    # accept the reviewed rental through the service being tested
    def confirm(self, token):
        return confirm_booking(self.customer, self.movie.pk, token, accept_terms=True)

    # count real purchases separately from stock-only demo reservations
    def purchase_count(self):
        return Booking.objects.filter(confirmation_key__isnull=False).count()

    # check: confirmation saves one atomic purchase
    def test_confirmation_saves_one_atomic_purchase(self):
        booking = self.confirm(self.review()["review_token"])
        self.assertEqual(booking.status, "Confirmed")
        self.assertEqual(booking.customer, self.customer)
        self.assertEqual(booking.total, Decimal("150.00"))
        self.assertEqual(booking.daily_charge, Decimal("50.00"))
        self.assertEqual(booking.commission_rate, Decimal("0.1000"))
        self.assertEqual(booking.lines.count(), 2)
        self.assertEqual(BookingRequirement.objects.filter(line__booking=booking).count(), 5)
        self.assertEqual(booking.allocations.count(), 7)
        self.assertEqual(booking.payments.get().amount, Decimal("150.00"))
        self.assertEqual(booking.payments.get().request_key, booking.confirmation_key)
        self.assertEqual(booking.events.get().performed_by, self.customer)

    # check: allocation helper cannot add another set to the same booking
    def test_allocation_helper_cannot_add_another_set_to_the_same_booking(self):
        booking = self.confirm(self.review()["review_token"])
        with self.assertRaisesMessage(ValidationError, "already has reserved units"):
            allocate_units(booking, [self.light])
        self.assertEqual(booking.allocations.count(), 7)

    # check: repeated confirmation returns same booking and payment
    def test_repeated_confirmation_returns_same_booking_and_payment(self):
        token = self.review()["review_token"]
        first = self.confirm(token)
        self.movie.is_published = False
        self.movie.save()
        # retries keep returning the accepted booking after catalogue or review-age changes
        with patch("django.core.signing.time.time", return_value=time() + REVIEW_SECONDS + 60):
            second = self.confirm(token)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(self.purchase_count(), 1)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(BookingEvent.objects.count(), 1)

    # check: changed price requires another review
    def test_changed_price_requires_another_review(self):
        token = self.review()["review_token"]
        self.movie.price = Decimal("60.00")
        self.movie.save()
        with self.assertRaisesMessage(BookingError, "changed"):
            self.confirm(token)
        self.assertEqual(self.purchase_count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    # check: changed contents and collection address require review
    def test_changed_contents_and_collection_address_require_review(self):
        token = self.review()["review_token"]
        component = self.movie.components.get(equipment_type__name="Extension cable")
        component.quantity = 3
        component.save()
        with self.assertRaisesMessage(BookingError, "changed"):
            self.confirm(token)
        fresh = self.review()["review_token"]
        self.movie.shop.collection_address = "New collection location"
        self.movie.shop.save()
        with self.assertRaisesMessage(BookingError, "changed"):
            self.confirm(fresh)
        self.assertEqual(self.purchase_count(), 0)

    # check: unpublishing blocks new confirmation
    def test_unpublishing_blocks_new_confirmation(self):
        token = self.review()["review_token"]
        self.movie.is_published = False
        self.movie.save()
        with self.assertRaises(BookingError):
            self.confirm(token)
        self.assertEqual(self.purchase_count(), 0)

    # check: stock conflict has no orphan records
    def test_stock_conflict_has_no_orphan_records(self):
        token = self.review()["review_token"]
        unit = self.movie.shop.units.get(equipment_type__name="Full HD projector")
        self.book_unit(unit, date(2026, 11, 5), date(2026, 11, 7), "COMPETING")
        counts = (Booking.objects.count(), UnitAllocation.objects.count())
        with self.assertRaisesMessage(BookingError, "free for the whole rental"):
            self.confirm(token)
        self.assertEqual(counts, (Booking.objects.count(), UnitAllocation.objects.count()))
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(BookingLine.objects.count(), 0)

    # check: tampered expired and foreign reviews fail
    def test_tampered_expired_and_foreign_reviews_fail(self):
        token = self.review()["review_token"]
        with self.assertRaises(BookingError):
            self.confirm(token + "x")
        with patch("django.core.signing.time.time", return_value=time() + REVIEW_SECONDS + 60):
            with self.assertRaisesMessage(BookingError, "expired"):
                self.confirm(token)
        other = get_user_model().objects.create_user(username="another-customer")
        with self.assertRaises(PermissionDenied):
            confirm_booking(other, self.movie.pk, token, accept_terms=True)
        with self.assertRaises(PermissionDenied):
            confirm_booking(self.customer, self.party.pk, token, accept_terms=True)
        self.assertEqual(self.purchase_count(), 0)

    # check: terms are required by service and form
    def test_terms_are_required_by_service_and_form(self):
        token = self.review()["review_token"]
        with self.assertRaisesMessage(BookingError, "Accept"):
            confirm_booking(self.customer, self.movie.pk, token)
        response = self.client.post(self.checkout_url, {"review_token": token})
        self.assertContains(response, "Accept the collection and cancellation terms")
        self.assertEqual(self.purchase_count(), 0)

    # check: payment failure rolls back booking and units
    def test_payment_failure_rolls_back_booking_and_units(self):
        token = self.review()["review_token"]
        counts = (Booking.objects.count(), UnitAllocation.objects.count())
        with patch("storefront.booking_service.record_initial_payment", side_effect=RuntimeError("payment failed")):
            with self.assertRaises(RuntimeError):
                self.confirm(token)
        self.assertEqual(counts, (Booking.objects.count(), UnitAllocation.objects.count()))
        self.assertEqual(BookingLine.objects.count(), 0)
        self.assertEqual(BookingRequirement.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    # check: failure after payment rolls everything back
    def test_failure_after_payment_rolls_everything_back(self):
        token = self.review()["review_token"]
        with patch("storefront.booking_service.BookingEvent.objects.create", side_effect=RuntimeError("event failed")):
            with self.assertRaises(RuntimeError):
                self.confirm(token)
        self.assertEqual(self.purchase_count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(BookingLine.objects.count(), 0)

    # check: allocation failure rolls back purchase
    def test_allocation_failure_rolls_back_purchase(self):
        token = self.review()["review_token"]
        with patch("storefront.booking_service.allocate_units", side_effect=ValidationError("stock changed")):
            with self.assertRaises(BookingError):
                self.confirm(token)
        self.assertEqual(self.purchase_count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    # check: post redirects to owned booking and ignores browser money
    def test_post_redirects_to_owned_booking_and_ignores_browser_money(self):
        response = self.client.post(self.checkout_url, {"review_token": self.review()["review_token"],
            "accept_terms": "on", "total": "0.01", "customer": "99999"})
        booking = Booking.objects.get(confirmation_key__isnull=False)
        self.assertRedirects(response, reverse("booking_detail", args=[booking.reference]))
        self.assertEqual(booking.total, Decimal("150.00"))
        self.assertEqual(booking.customer, self.customer)

    # check: price change post requires accepting new review
    def test_price_change_post_requires_accepting_new_review(self):
        token = self.review()["review_token"]
        self.movie.price = Decimal("60.00")
        self.movie.save()
        response = self.client.post(self.checkout_url, {"review_token": token, "accept_terms": "on"})
        self.assertContains(response, "Review the updated quote")
        self.assertEqual(response.context["quote"]["total"], Decimal("210.00"))
        self.assertFalse(response.context["confirmation_form"]["accept_terms"].value())
        self.assertEqual(self.purchase_count(), 0)
        new_token = response.context["review_token"]
        self.assertEqual(read_review(token, self.customer, self.movie.pk)["key"],
            read_review(new_token, self.customer, self.movie.pk)["key"])
        response = self.client.post(self.checkout_url, {"review_token": new_token, "accept_terms": "on"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Payment.objects.get().amount, Decimal("210.00"))
        old_tab = self.client.post(self.checkout_url, {"review_token": token, "accept_terms": "on"})
        self.assertEqual(old_tab.status_code, 302)
        self.assertEqual(Payment.objects.count(), 1)

    # check: role or activation change after review blocks confirmation
    def test_role_or_activation_change_after_review_blocks_confirmation(self):
        token = self.review()["review_token"]
        group = Group.objects.get_or_create(name=PARTNER_APPLICANTS)[0]
        self.customer.groups.add(group)
        with self.assertRaises(PermissionDenied):
            self.confirm(token)
        self.customer.groups.clear()
        get_user_model().objects.filter(pk=self.customer.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            self.confirm(token)
        self.assertEqual(self.purchase_count(), 0)

    # check: shop rejection after review blocks confirmation
    def test_shop_rejection_after_review_blocks_confirmation(self):
        token = self.review()["review_token"]
        self.movie.shop.approval_status = "Rejected"
        self.movie.shop.save()
        with self.assertRaises(BookingError):
            self.confirm(token)
        self.assertEqual(Payment.objects.count(), 0)

    # check: anonymous customer pages redirect to login
    def test_anonymous_customer_pages_redirect_to_login(self):
        self.client.logout()
        for url in [self.checkout_url, reverse("booking_list"), reverse("booking_detail", args=["GUESS"])]:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(self.client.post(self.checkout_url, {}).status_code, 302)

    # check: partner employee and applicant cannot book
    def test_partner_employee_and_applicant_cannot_book(self):
        employee = get_user_model().objects.create_user(username="platform-person")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        applicant = get_user_model().objects.create_user(username="applicant-person")
        applicant.groups.add(Group.objects.get_or_create(name=PARTNER_APPLICANTS)[0])
        for user in [self.movie.shop.owner, employee, applicant]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.checkout_url, self.choices).status_code, 403)
            self.assertEqual(self.client.post(self.checkout_url, {}).status_code, 403)
            self.assertEqual(self.client.get(reverse("booking_list")).status_code, 403)
        self.assertEqual(self.purchase_count(), 0)

    # check: foreign booking reference is denied
    def test_foreign_booking_reference_is_denied(self):
        booking = self.confirm(self.review()["review_token"])
        other = get_user_model().objects.create_user(username="foreign-customer")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[booking.reference])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("booking_list")), booking.reference)

    # check: stock only seed reservations are not customer purchases
    def test_stock_only_seed_reservations_are_not_customer_purchases(self):
        self.assertContains(self.client.get(reverse("booking_list")), "No bookings yet")
        self.assertEqual(self.client.get(reverse("booking_detail", args=[self.reservation.reference])).status_code, 404)
        booking = self.confirm(self.review()["review_token"])
        self.assertContains(self.client.get(reverse("booking_list")), booking.reference)

    # check: accepted details survive catalogue changes
    def test_accepted_details_survive_catalogue_changes(self):
        booking = self.confirm(self.review()["review_token"])
        self.movie.title = "Changed kit"
        self.movie.price = Decimal("90.00")
        self.movie.save()
        self.light.name = "Changed extra"
        self.light.price = Decimal("20.00")
        self.light.save()
        component = self.movie.components.get(equipment_type__name="Full HD projector")
        component.equipment_type.name = "Changed equipment name"
        component.equipment_type.save()
        self.movie.shop.name = "Changed shop"
        self.movie.shop.collection_address = "Changed address"
        self.movie.shop.save()
        response = self.client.get(reverse("booking_detail", args=[booking.reference]))
        for accepted in ["Movie Night Kit", "Ambient light set", "Full HD projector", "Bright Events", "$150.00"]:
            self.assertContains(response, accepted)
        self.assertNotContains(response, "Changed")
        self.assertEqual(booking.payments.get().amount, Decimal("150.00"))

    # check: csrf is required and valid form can confirm
    def test_csrf_is_required_and_valid_form_can_confirm(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        response = client.get(self.checkout_url, self.choices)
        data = {"review_token": response.context["review_token"], "accept_terms": "on"}
        self.assertEqual(client.post(self.checkout_url, data).status_code, 403)
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertEqual(client.post(self.checkout_url, data).status_code, 302)
        self.assertEqual(self.purchase_count(), 1)

    # check: unsupported total is refused before purchase
    def test_unsupported_total_is_refused_before_purchase(self):
        self.movie.price = Decimal("999999.99")
        self.movie.save()
        with self.assertRaisesMessage(BookingError, "supported amount"):
            self.review(addon_ids=[])
        self.assertEqual(self.purchase_count(), 0)


class ConcurrentConfirmationTests(TransactionTestCase):
    # use separate connections so this checks a real stock race, not a mocked result
    def test_two_connections_cannot_both_book_the_last_projector(self):
        load_demo_catalogue(date(2026, 10, 27))
        movie = Package.objects.get(title="Movie Night Kit")
        users = [get_user_model().objects.create_user(username="race-one"),
                 get_user_model().objects.create_user(username="race-two")]
        with patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26)):
            tokens = [prepare_review(user, movie.pk, "2026-11-05", "2026-11-07", [])["review_token"] for user in users]
            start = Barrier(2)

            # accept the reviewed rental through the service being tested
            def confirm(index):
                close_old_connections()
                try:
                    start.wait(timeout=10)
                    booking = confirm_booking(users[index], movie.pk, tokens[index], accept_terms=True)
                    return booking.reference
                except BookingError:
                    return None
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(confirm, [0, 1]))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(Booking.objects.filter(confirmation_key__isnull=False).count(), 1)
        self.assertEqual(Payment.objects.count(), 1)
