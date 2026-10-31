# check platform with fictional records and isolated test data
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from inventory.demo_data import load_demo_catalogue
from inventory.models import EquipmentUnit, ListingModeration, Package, Shop, UnitAllocation
from inventory.moderation import moderate_listing
from inventory.services import check_availability
from storefront.booking_service import BookingError, confirm_booking, prepare_review
from storefront.cancellation_service import cancel_booking
from storefront.models import Booking, BookingEvent, Payment, Refund
from storefront.oversight import booking_attention, booking_money
from .access import PARTNER_APPLICANTS, PLATFORM_EMPLOYEES


# group the checks for platform tests
class PlatformTests(TestCase):
    # prepare fictional records so each check starts from a known situation
    @classmethod
    def setUpTestData(cls):
        # keep separate accounts for each role so permission checks use different users
        load_demo_catalogue(date(2026, 10, 27))
        cls.movie = Package.objects.get(title="Movie Night Kit")
        cls.draft = Package.objects.get(title="Draft Garden Kit")
        cls.light = cls.movie.addons.get(name="Ambient light set")
        User = get_user_model()
        cls.customer = User.objects.create_user(username="platform-test-customer")
        cls.employee = User.objects.create_user(username="platform-test-employee")
        cls.staff = User.objects.create_user(username="platform-test-staff", is_staff=True)
        cls.applicant = User.objects.create_user(username="platform-test-applicant")
        group, _ = Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)
        cls.employee.groups.add(group)
        group, _ = Group.objects.get_or_create(name=PARTNER_APPLICANTS)
        cls.applicant.groups.add(group)

    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        # start each test with a known session or clock so results are repeatable
        clock = patch("django.utils.timezone.localdate", return_value=date(2026, 10, 27))
        clock.start()
        self.addCleanup(clock.stop)
        now = patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-04T12:00:00+08:00"))
        now.start()
        self.addCleanup(now.stop)
        self.client.force_login(self.employee)

    # prepare a signed quote review for the fictional rental
    def review(self):
        # prepare a real checkout review so the test uses a valid signed token
        return prepare_review(self.customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])

    # confirm a fictional purchase through the normal booking service
    def purchase(self):
        # confirm through the shared service so the booking includes its payment and units
        return confirm_booking(self.customer, self.movie.pk, self.review()["review_token"], accept_terms=True)

    # record a fictional employee decision to hide this kit
    def hide(self, package=None, key=None):
        # hide through the service so the test also gets the recorded employee action
        package = package or self.movie
        return moderate_listing(self.employee, package.pk, "Hide", "Incorrect listing details", key or uuid4())

    # build the employee listing address for the selected kit
    def listing_url(self, package=None):
        # builds the employee listing url for the given package
        return reverse("employee_listing_detail", args=[(package or self.movie).pk])

    # check: hide blocks discovery direct detail checkout and availability
    def test_hide_blocks_discovery_direct_detail_checkout_and_availability(self):
        # checks that hiding blocks browsing, direct links, checkout and availability
        self.hide()
        self.movie.refresh_from_db()
        self.assertNotContains(self.client.get(reverse("home")), "Movie Night Kit")
        self.assertEqual(self.client.get(reverse("package_detail", args=[self.movie.pk])).status_code, 404)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("checkout", args=[self.movie.pk])).status_code, 404)
        result = check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7), [self.light])
        self.assertFalse(result["available"])
        with self.assertRaises(BookingError):
            self.review()
        event = ListingModeration.objects.get()
        self.assertEqual((event.employee, event.action), (self.employee, "Hide"))
        self.assertIsNotNone(event.created_at)

    # check: old quote cannot confirm after hide
    def test_old_quote_cannot_confirm_after_hide(self):
        # checks that a quote accepted before hiding cannot create a new booking
        token = self.review()["review_token"]
        before = (Booking.objects.count(), Payment.objects.count(), UnitAllocation.objects.count())
        self.hide()
        with self.assertRaises(BookingError):
            confirm_booking(self.customer, self.movie.pk, token, accept_terms=True)
        self.assertEqual((Booking.objects.count(), Payment.objects.count(), UnitAllocation.objects.count()), before)

    # check: hide preserves owned purchase history and cancellation
    def test_hide_preserves_owned_purchase_history_and_cancellation(self):
        # checks that hiding preserves existing booking access and permitted cancellation
        booking = self.purchase()
        before = (booking.lines.count(), booking.allocations.count())
        self.hide()
        self.client.force_login(self.customer)
        self.assertContains(self.client.get(reverse("booking_detail", args=[booking.reference])), booking.reference)
        cancelled = cancel_booking(self.customer, booking.reference, confirm_cancellation=True)
        self.assertEqual(cancelled.status, "Cancelled")
        self.assertEqual((booking.lines.count(), booking.allocations.count()), before)
        self.assertEqual(Refund.objects.get().amount, Decimal("150.00"))

    # check: restore recovers visibility without publishing a draft
    def test_restore_recovers_visibility_without_publishing_a_draft(self):
        # checks that restoring visibility does not publish an owner's draft
        self.hide()
        moderate_listing(self.employee, self.movie.pk, "Restore", "Details checked", uuid4())
        self.assertContains(self.client.get(reverse("home")), "Movie Night Kit")
        self.hide(self.draft)
        moderate_listing(self.employee, self.draft.pk, "Restore", "Draft checked", uuid4())
        self.draft.refresh_from_db()
        self.assertFalse(self.draft.is_hidden or self.draft.is_published)
        self.assertEqual(self.client.get(reverse("package_detail", args=[self.draft.pk])).status_code, 404)

    # check: duplicate request is idempotent even after later restore
    def test_duplicate_request_is_idempotent_even_after_later_restore(self):
        # checks that retrying an earlier hide returns its original history record
        key = uuid4()
        first = self.hide(key=key)
        self.assertEqual(self.hide(key=key).pk, first.pk)
        moderate_listing(self.employee, self.movie.pk, "Restore", "Checked", uuid4())
        self.assertEqual(self.hide(key=key).pk, first.pk)
        self.movie.refresh_from_db()
        self.assertFalse(self.movie.is_hidden)
        self.assertEqual(ListingModeration.objects.count(), 2)

    # check: mismatched request key cannot be reused
    def test_mismatched_request_key_cannot_be_reused(self):
        # checks that an action key cannot be reused for different submitted details
        key = uuid4()
        self.hide(key=key)
        with self.assertRaises(PermissionDenied):
            moderate_listing(self.employee, self.draft.pk, "Hide", "Incorrect listing details", key)
        self.assertEqual(ListingModeration.objects.count(), 1)

    # check: repeating same visibility with new key has no duplicate history
    def test_repeating_same_visibility_with_new_key_has_no_duplicate_history(self):
        # checks that an unnecessary visibility change adds no history
        self.hide()
        with self.assertRaises(ValidationError):
            self.hide()
        self.assertEqual(ListingModeration.objects.count(), 1)

    # check: bad reason action and key change nothing
    def test_bad_reason_action_and_key_change_nothing(self):
        # checks that invalid moderation input changes neither visibility nor history
        for action, reason, key in [("Delete", "Invalid", uuid4()), ("Hide", " ", uuid4()),
                                     ("Hide", "x" * 1001, uuid4()), ("Hide", "Checked", "bad-key")]:
            with self.assertRaises(ValidationError):
                moderate_listing(self.employee, self.movie.pk, action, reason, key)
        self.movie.refresh_from_db()
        self.assertFalse(self.movie.is_hidden)
        self.assertFalse(ListingModeration.objects.exists())

    # check: audit failure rolls back visibility
    def test_audit_failure_rolls_back_visibility(self):
        # checks that a failed history save also undoes the visibility change
        with patch("inventory.moderation.ListingModeration.objects.create", side_effect=RuntimeError("audit failed")):
            with self.assertRaises(RuntimeError):
                self.hide()
        self.movie.refresh_from_db()
        self.assertFalse(self.movie.is_hidden)
        self.assertFalse(ListingModeration.objects.exists())

    # check: owner publication cannot override platform hide
    def test_owner_publication_cannot_override_platform_hide(self):
        # checks that owner publication leaves the employee hide setting intact
        self.hide()
        self.client.force_login(self.movie.shop.owner)
        self.client.post(reverse("inventory:package_publication", args=[self.movie.pk]), {"action": "unpublish"})
        self.client.post(reverse("inventory:package_publication", args=[self.movie.pk]), {"action": "publish", "is_hidden": ""})
        self.movie.refresh_from_db()
        self.assertTrue(self.movie.is_hidden)
        self.assertEqual(self.client.get(reverse("package_detail", args=[self.movie.pk])).status_code, 404)

    # check: all employee routes deny business roles and staff without group
    def test_all_employee_routes_deny_business_roles_and_staff_without_group(self):
        # checks that every employee page rejects accounts without the employee group
        booking = self.purchase()
        routes = [reverse("employee_listing_list"), self.listing_url(), reverse("employee_booking_list"),
                  reverse("employee_booking_detail", args=[booking.reference]), reverse("employee_finance")]
        for user in [self.customer, self.applicant, self.movie.shop.owner, self.staff]:
            self.client.force_login(user)
            for url in routes:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(self.listing_url(), {
                "action": "Hide", "reason": "Forged", "request_key": uuid4(),
            }).status_code, 403)
        self.client.logout()
        for url in routes:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertFalse(ListingModeration.objects.exists())

    # check: service independently checks employee membership
    def test_service_independently_checks_employee_membership(self):
        # checks that calling moderation directly still requires employee membership
        with self.assertRaises(PermissionDenied):
            moderate_listing(self.customer, self.movie.pk, "Hide", "Forged", uuid4())
        self.employee.groups.clear()
        self.assertEqual(self.client.get(self.listing_url()).status_code, 403)

    # check: csrf get safety and valid post
    def test_csrf_get_safety_and_valid_post(self):
        # checks that opening a listing cannot moderate it and that submissions need csrf
        self.client.get(self.listing_url(), {"action": "Hide", "reason": "GET", "request_key": uuid4()})
        self.assertFalse(ListingModeration.objects.exists())
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.employee)
        data = {"action": "Hide", "reason": "Business details checked", "request_key": str(uuid4())}
        self.assertEqual(client.post(self.listing_url(), data).status_code, 403)
        client.get(self.listing_url())
        data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        self.assertRedirects(client.post(self.listing_url(), data), self.listing_url())
        self.assertEqual(ListingModeration.objects.count(), 1)

    # check: listing filters invalid input and missing detail
    def test_listing_filters_invalid_input_and_missing_detail(self):
        # checks listing filters, invalid choices and missing listing pages
        self.hide()
        response = self.client.get(reverse("employee_listing_list"), {"visibility": "hidden", "search": "movie"})
        self.assertContains(response, "Movie Night Kit")
        self.assertNotContains(response, "Presentation Kit")
        response = self.client.get(reverse("employee_listing_list"), {"visibility": "invalid"})
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(len(response.context["page"]), 0)
        self.assertEqual(self.client.get(reverse("employee_listing_detail", args=[999999])).status_code, 404)

    # check: moderation reason is escaped
    def test_moderation_reason_is_escaped(self):
        # checks that submitted markup in a reason is displayed as text
        moderate_listing(self.employee, self.movie.pk, "Hide", '<script>alert("x")</script>', uuid4())
        response = self.client.get(self.listing_url())
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, '<script>alert("x")</script>')

    # check: booking filters overlap shop status and invalid dates
    def test_booking_filters_overlap_shop_status_and_invalid_dates(self):
        # checks booking filters for overlapping dates, shop, status and invalid periods
        booking = self.purchase()
        url = reverse("employee_booking_list")
        response = self.client.get(url, {"shop": booking.shop_id, "status": "Confirmed",
                                         "start": "2026-11-07", "end": "2026-11-07"})
        self.assertContains(response, booking.reference)
        self.assertNotContains(self.client.get(url, {"start": "2026-11-08"}), booking.reference)
        response = self.client.get(url, {"start": "2026-11-10", "end": "2026-11-01"})
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(len(response.context["page"]), 0)

    # check: time flags use singapore cutoffs without changing state
    def test_time_flags_use_singapore_cutoffs_without_changing_state(self):
        # checks the singapore collection and return cutoffs without changing booking state
        booking = self.purchase()
        money = booking_money(booking)
        for instant, uncollected in [("2026-11-05T08:59:59+08:00", False), ("2026-11-05T09:00:00+08:00", True)]:
            flags = booking_attention(booking, money, datetime.fromisoformat(instant))
            self.assertEqual(flags["uncollected"], uncollected)
        booking.status = "Collected"
        for instant, overdue in [("2026-11-07T18:00:00+08:00", False), ("2026-11-07T18:00:01+08:00", True)]:
            with timezone.override("UTC"):
                flags = booking_attention(booking, money, datetime.fromisoformat(instant))
            self.assertEqual(flags["overdue"], overdue)
        for status in ["Completed", "Cancelled"]:
            booking.status = status
            self.assertFalse(booking_attention(booking, money, datetime.fromisoformat("2026-11-20T20:00:00+08:00"))["overdue"])
        booking.refresh_from_db()
        self.assertEqual(booking.status, "Confirmed")

    # check: nonactive allocated unit is flagged
    def test_nonactive_allocated_unit_is_flagged(self):
        # checks that unavailable allocated equipment appears as an attention reason
        booking = self.purchase()
        allocation = booking.allocations.first()
        EquipmentUnit.objects.filter(pk=allocation.unit_id).update(state="Maintenance")
        response = self.client.get(reverse("employee_booking_list"), {"attention": "needs_attention"})
        self.assertContains(response, booking.reference)
        self.assertContains(response, "maintenance or retired")

    # check: employee detail contains accepted lines units history and money
    def test_employee_detail_contains_accepted_lines_units_history_and_money(self):
        # checks that the employee detail includes accepted items, units, events and money
        booking = self.purchase()
        response = self.client.get(reverse("employee_booking_detail", args=[booking.reference]))
        for text in [booking.reference, "Movie Night Kit", "Ambient light set", "150.00", "Confirmed"]:
            self.assertContains(response, text)
        self.assertEqual(self.client.get(reverse("employee_booking_detail", args=["missing"])).status_code, 404)

    # check: finance reconciles payment then full refund without double counting
    def test_finance_reconciles_payment_then_full_refund_without_double_counting(self):
        # checks totals before and after a full refund without counting records twice
        booking = self.purchase()
        url = reverse("employee_finance")
        response = self.client.get(url)
        self.assertEqual(response.context["summary"], {"paid": Decimal("150.00"), "refunded": Decimal("0.00"),
                                                      "net": Decimal("150.00"), "needs_attention": 0})
        cancel_booking(self.customer, booking.reference, confirm_cancellation=True)
        cancel_booking(self.customer, booking.reference, confirm_cancellation=True)
        response = self.client.get(url)
        self.assertEqual(response.context["summary"], {"paid": Decimal("150.00"), "refunded": Decimal("150.00"),
                                                      "net": Decimal("0.00"), "needs_attention": 0})
        self.assertEqual(len(response.context["payments"]), 1)
        self.assertEqual(len(response.context["refunds"]), 1)
        self.assertNotContains(response, "KITLAB-DEMO-001")
        self.assertEqual(booking.allocations.count(), 7)

    # check: finance flags inconsistency and is read only
    def test_finance_flags_inconsistency_and_is_read_only(self):
        # checks that inconsistent money records are flagged rather than changed
        booking = self.purchase()
        # simulate an inconsistent imported ledger to prove it is flagged, not repaired.
        Payment.objects.filter(booking=booking).update(amount=Decimal("140.00"))
        before = (Booking.objects.count(), Payment.objects.count(), Refund.objects.count(), BookingEvent.objects.count())
        response = self.client.get(reverse("employee_finance"), {"attention": "needs_attention"})
        self.assertEqual(response.context["summary"]["needs_attention"], 1)
        self.assertContains(response, "does not match the accepted booking")
        self.assertEqual((Booking.objects.count(), Payment.objects.count(), Refund.objects.count(), BookingEvent.objects.count()), before)
        self.assertEqual(self.client.post(reverse("employee_finance"), {"amount": "999"}).status_code, 405)
        self.assertEqual(Payment.objects.get(booking=booking).amount, Decimal("140.00"))

    # check: financial filters exclude unmatched purchases
    def test_financial_filters_exclude_unmatched_purchases(self):
        # checks that finance totals include only purchases matching the filters
        booking = self.purchase()
        response = self.client.get(reverse("employee_finance"), {"status": "Cancelled"})
        self.assertEqual(response.context["summary"]["paid"], Decimal("0.00"))
        response = self.client.get(reverse("employee_finance"), {"shop": Shop.objects.exclude(pk=booking.shop_id).first().pk})
        self.assertEqual(response.context["summary"]["paid"], Decimal("0.00"))
        response = self.client.get(reverse("employee_finance"), {"start": "bad"})
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(response.context["summary"]["paid"], Decimal("0.00"))

    # check: cancelled purchase without refund is flagged
    def test_cancelled_purchase_without_refund_is_flagged(self):
        # checks that a cancelled purchase without its refund needs attention
        booking = self.purchase()
        Booking.objects.filter(pk=booking.pk).update(status="Cancelled", cancelled_at=timezone.now())
        response = self.client.get(reverse("employee_finance"))
        self.assertEqual(response.context["summary"]["needs_attention"], 1)
        self.assertContains(response, "does not have one matching full refund")
        self.assertFalse(Refund.objects.exists())

    # check: posting to readonly oversight pages does not change records
    def test_posting_to_readonly_oversight_pages_does_not_change_records(self):
        # checks that posting to overview pages cannot change saved records
        booking = self.purchase()
        for url in [reverse("employee_booking_list"), reverse("employee_booking_detail", args=[booking.reference])]:
            self.assertEqual(self.client.post(url, {"status": "Cancelled"}).status_code, 405)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "Confirmed")
        self.assertFalse(Refund.objects.exists())

    # check: stale owner edit cannot overwrite new hide
    def test_stale_owner_edit_cannot_overwrite_new_hide(self):
        # checks that saving an old owner form cannot undo a newer employee hide
        from inventory.forms import PackageForm
        from inventory.views import _save_catalogue_form
        form = PackageForm({"title": "Updated draft title", "category": self.draft.category,
                            "description": self.draft.description, "price": self.draft.price},
                           instance=self.draft, shop=self.draft.shop)
        self.assertTrue(form.is_valid())
        self.hide(self.draft)
        self.assertTrue(_save_catalogue_form(form))
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.is_hidden)
        self.assertEqual(self.draft.title, "Updated draft title")

    # check: stale owner publication cannot overwrite new hide
    def test_stale_owner_publication_cannot_overwrite_new_hide(self):
        # checks that an old publication action cannot undo a newer employee hide
        original_save = Package.save

        # simulate an employee hiding the kit while its owner is saving a form
        def hide_before_owner_save(package, *args, **kwargs):
            # simulates a platform hide between loading and saving the owner form
            self.hide()
            return original_save(package, *args, **kwargs)

        self.client.force_login(self.movie.shop.owner)
        with patch.object(Package, "save", hide_before_owner_save):
            response = self.client.post(reverse("inventory:package_publication", args=[self.movie.pk]),
                                        {"action": "unpublish"})
        self.assertEqual(response.status_code, 302)
        self.movie.refresh_from_db()
        self.assertTrue(self.movie.is_hidden)
        self.assertFalse(self.movie.is_published)

    # check: finance checks accepted line prices against saved total
    def test_finance_checks_accepted_line_prices_against_saved_total(self):
        # checks that finance catches a mismatch between accepted items and the total
        from storefront.models import BookingLine
        booking = self.purchase()
        BookingLine.objects.filter(booking=booking, kind="Base").update(daily_price=Decimal("30.00"))
        response = self.client.get(reverse("employee_finance"))
        self.assertEqual(response.context["summary"]["needs_attention"], 1)
        self.assertContains(response, "Accepted item prices do not reconcile")
        self.assertEqual(Payment.objects.get(booking=booking).amount, Decimal("150.00"))
