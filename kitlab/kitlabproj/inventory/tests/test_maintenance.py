from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connections
from django.http import Http404
from django.test import Client, TransactionTestCase
from django.urls import reverse

from storefront.booking_service import BookingError, confirm_booking, prepare_review
from storefront.models import Booking, BookingEvent, Payment
from storefront.tests.base import CatalogueTestCase
from ..demo_data import load_demo_catalogue
from ..forms import EquipmentUnitForm
from ..handover import collect_booking, return_kit
from ..maintenance import change_condition, unit_bookings
from ..models import EquipmentUnit, Package, UnitConditionEvent
from ..preparation import partner_attention
from ..services import check_availability


class MaintenanceTests(CatalogueTestCase):
    # reserve a real kit so tests cover condition, money and allocation integration
    def setUp(self):
        super().setUp()
        self.booking = confirm_booking(self.reservation.customer, self.movie.pk,
            prepare_review(self.reservation.customer, self.movie.pk, "2026-11-05", "2026-11-07", [])["review_token"],
            accept_terms=True)
        self.unit = self.booking.allocations.select_related("unit").get(unit__equipment_type__name="Full HD projector").unit
        self.owner = self.movie.shop.owner
        self.client.force_login(self.owner)
        self.url = reverse("inventory:unit_maintenance", args=[self.unit.pk])
        self.packing_url = reverse("inventory:partner_packing", args=[self.booking.reference])
        self.clock = patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-05T10:00:00+08:00"))
        self.clock.start()
        self.addCleanup(self.clock.stop)

    # default to a fresh action key, as the maintenance page does
    def change(self, action="Maintenance", reason="Casing needs inspection", **kwargs):
        self.unit.refresh_from_db()
        return change_condition(self.owner, self.unit.pk, action, reason,
            kwargs.get("expected_state", self.unit.state), kwargs.get("request_key", uuid4()))

    # keep exact reservations and money while blocking new allocation and handover
    def test_maintenance_audit_blocks_stock_and_collection_without_changing_deal(self):
        before = list(self.booking.allocations.values_list("pk", "unit_id", "start_date", "end_date"))
        event = self.change()
        self.assertEqual((event.previous_state, event.new_state, event.performed_by), ("Active", "Maintenance", self.owner))
        self.assertEqual(event.created_at, datetime.fromisoformat("2026-11-05T10:00:00+08:00"))
        self.assertFalse(check_availability(self.movie, date(2026, 11, 10), date(2026, 11, 11))["available"])
        with self.assertRaises(BookingError):
            collect_booking(self.owner, self.booking.reference, confirmed=True)
        self.assertContains(self.client.get(self.packing_url), self.unit.code + ": Maintenance")
        self.assertEqual(before, list(self.booking.allocations.values_list("pk", "unit_id", "start_date", "end_date")))
        self.assertEqual((Payment.objects.count(), BookingEvent.objects.count()), (1, 1))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "Confirmed")

    # repairs restore condition while still respecting the accepted reserved interval
    def test_repair_retains_reservations_and_history(self):
        self.change()
        self.change("Repair", "Replaced casing and tested operation")
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Active")
        self.assertFalse(check_availability(self.movie, date(2026, 11, 5), date(2026, 11, 7))["available"])
        self.assertTrue(check_availability(self.movie, date(2026, 11, 10), date(2026, 11, 11))["available"])
        self.assertFalse(partner_attention(self.booking)["needs_attention"])
        self.assertEqual(UnitConditionEvent.objects.count(), 2)

    # retirement is terminal and cannot be disguised as a repair
    def test_retirement_from_active_or_maintenance_cannot_restore(self):
        self.change("Retire", "Beyond economical repair")
        for action in ["Repair", "Maintenance", "Retire"]:
            with self.assertRaises(ValidationError):
                self.change(action)
        self.assertEqual(UnitConditionEvent.objects.count(), 1)
        other = self.movie.shop.units.exclude(pk=self.unit.pk).first()
        change_condition(self.owner, other.pk, "Maintenance", "Fault found", "Active", uuid4())
        change_condition(self.owner, other.pk, "Retire", "Cannot repair", "Maintenance", uuid4())
        other.refresh_from_db()
        self.assertEqual(other.state, "Retired")

    # reject stale forms and invalid input without saving an event
    def test_invalid_or_stale_actions_save_nothing(self):
        for action, reason, state, key in [("Active", "Test", "Active", uuid4()),
                ("Repair", "Test", "Active", uuid4()), ("Maintenance", " ", "Active", uuid4()),
                ("Maintenance", "X" * 1001, "Active", uuid4()), ("Maintenance", "Test", "Retired", uuid4()),
                ("Maintenance", "Test", "Active", "bad-key")]:
            with self.assertRaises(ValidationError):
                change_condition(self.owner, self.unit.pk, action, reason, state, key)
        self.assertFalse(UnitConditionEvent.objects.exists())
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Active")

    # retries must identify the original payload, including after a later repair
    def test_retries_and_reused_action_keys(self):
        key = uuid4()
        event = self.change(request_key=key)
        self.change("Repair", "Repair done")
        same = self.change(request_key=key, expected_state="Active")
        self.assertEqual(event.pk, same.pk)
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Active")
        with self.assertRaises(PermissionDenied):
            self.change(reason="Different reason", request_key=key, expected_state="Active")
        self.assertEqual(UnitConditionEvent.objects.count(), 2)

    # an audit failure and a condition-save failure must both roll back everything
    def test_failures_roll_back_condition_and_event(self):
        with patch.object(UnitConditionEvent.objects, "create", side_effect=ValidationError("Audit failed")):
            with self.assertRaises(ValidationError):
                self.change()
        with patch.object(EquipmentUnit, "save", side_effect=ValidationError("Save failed")):
            with self.assertRaises(ValidationError):
                self.change()
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Active")
        self.assertFalse(UnitConditionEvent.objects.exists())

    # no owner can inspect or change another shop's unit by manipulating its id
    def test_ownership_csrf_methods_and_get_are_safe(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertFalse(UnitConditionEvent.objects.exists())
        self.assertEqual(self.client.put(self.url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        self.assertEqual(csrf_client.post(self.url, {}).status_code, 403)
        self.client.force_login(self.party.shop.owner)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, {}).status_code, 404)
        with self.assertRaises(Http404):
            change_condition(self.party.shop.owner, self.unit.pk, "Maintenance", "Reason", "Active", uuid4())
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    # the ordinary editor cannot change condition or restore an old form's state
    def test_unit_editor_cannot_bypass_or_overwrite_condition_action(self):
        self.change()
        url = reverse("inventory:unit_edit", args=[self.unit.pk])
        self.client.post(url, {"code": self.unit.code, "state": "Active", "notes": "Updated note"})
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Maintenance")
        self.change("Repair", "Repair done")
        original = EquipmentUnitForm.is_valid
        # simulate maintenance committing after an ordinary editor loaded its item
        def compete(form):
            valid = original(form)
            if valid:
                self.change()
            return valid
        with patch.object(EquipmentUnitForm, "is_valid", compete):
            self.client.post(url, {"code": self.unit.code, "notes": "Stale form"})
        self.unit.refresh_from_db()
        self.assertEqual(self.unit.state, "Maintenance")

    # posted owner, target state and shop values cannot change the trusted action
    def test_http_action_records_escaped_reason_and_validates_missing_fields(self):
        self.assertEqual(self.client.post(self.url, {}).status_code, 400)
        self.assertFalse(UnitConditionEvent.objects.exists())
        response = self.client.post(self.url, {"action": "Maintenance", "reason": "<script>fault</script>",
            "request_key": uuid4(), "expected_state": "Active", "state": "Active", "performed_by": self.party.shop.owner_id})
        self.assertRedirects(response, self.url)
        response = self.client.get(self.url)
        self.assertContains(response, "&lt;script&gt;fault&lt;/script&gt;")
        self.assertNotContains(response, "<script>fault</script>")
        self.assertContains(response, self.booking.reference)

    # exclude completed, cancelled, returned and stock-only records from open bookings
    def test_open_unit_bookings_keep_only_unresolved_purchases(self):
        self.assertEqual([a.booking_id for a in unit_bookings(self.unit)], [self.booking.pk])
        self.booking.status = "Cancelled"
        self.booking.save()
        self.assertFalse(unit_bookings(self.unit).exists())

    # a physically outstanding unit must return before a repair can be recorded
    def test_repair_blocks_outstanding_unit_and_allows_after_whole_return(self):
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        self.change()
        with self.assertRaisesMessage(ValidationError, "whole-kit return"):
            self.change("Repair", "Claimed fixed")
        inspections = {a.pk: {"condition": "Good", "notes": ""} for a in self.booking.allocations.all()}
        return_kit(self.owner, self.booking.reference, inspections, confirmed=True)
        self.change("Repair", "Returned and tested")
        self.assertFalse(unit_bookings(self.unit).exists())

    # keep the exact 18:00 boundary and stop overdue flags after a recorded return
    def test_overdue_flags_filters_and_return_clearance(self):
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        self.booking.refresh_from_db()
        at_due = datetime.fromisoformat("2026-11-07T18:00:00+08:00")
        self.assertFalse(partner_attention(self.booking, now=at_due)["overdue"])
        after_due = datetime.fromisoformat("2026-11-07T18:00:01+08:00")
        self.assertTrue(partner_attention(self.booking, now=after_due)["overdue"])
        url = reverse("inventory:partner_bookings")
        with patch("django.utils.timezone.now", return_value=after_due):
            self.assertContains(self.client.get(url, {"attention": "overdue"}), self.booking.reference)
            self.assertContains(self.client.get(self.packing_url), "Overdue return")
            return_kit(self.owner, self.booking.reference,
                {a.pk: {"condition": "Good", "notes": ""} for a in self.booking.allocations.all()}, confirmed=True)
            self.assertNotContains(self.client.get(url, {"attention": "overdue"}), self.booking.reference)

    # make missed pickup and maintenance discoverable through the attention filter
    def test_attention_filters_and_uncollected_deadline(self):
        url = reverse("inventory:partner_bookings")
        self.assertNotContains(self.client.get(url, {"attention": "needs_attention"}), self.booking.reference)
        self.change()
        self.assertContains(self.client.get(url, {"attention": "needs_attention"}), self.booking.reference)
        self.assertNotContains(self.client.get(url, {"attention": "overdue"}), self.booking.reference)
        self.change("Repair", "Repair done")
        for moment, expected in [("2026-11-07T18:00:00+08:00", False), ("2026-11-07T18:00:01+08:00", True)]:
            self.assertEqual(partner_attention(self.booking, now=datetime.fromisoformat(moment))["uncollected"], expected)
        response = self.client.get(url, {"attention": "unknown"})
        self.assertTrue(response.context["form"].errors)

    # show a physical hold before overdue, then keep just its stronger overdue warning
    def test_physical_hold_attention_does_not_duplicate_overdue_reason(self):
        self.book_unit(self.unit, date(2026, 11, 1), date(2026, 11, 4), "PRIOR-OUT", "Collected")
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-04T17:00:00+08:00")):
            flags = partner_attention(self.booking)
            self.assertTrue(any("still physically out" in reason for reason in flags["reasons"]))
        flags = partner_attention(self.booking)
        self.assertTrue(any("earlier overdue rental" in reason for reason in flags["reasons"]))
        self.assertFalse(any("still physically out" in reason for reason in flags["reasons"]))


class MaintenanceRaceTests(TransactionTestCase):
    # independent sqlite connections must not save the same condition action twice
    def test_two_connections_retry_one_action_once(self):
        load_demo_catalogue(date(2026, 10, 27))
        unit = EquipmentUnit.objects.filter(state="Active").select_related("shop__owner").first()
        key = uuid4()
        barrier = Barrier(2)
        def attempt(_):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return change_condition(unit.shop.owner, unit.pk, "Maintenance", "Fault found", "Active", key).pk
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, [0, 1]))
        self.assertEqual(results[0], results[1])
        self.assertEqual(UnitConditionEvent.objects.count(), 1)

    # a competing confirmation must either reserve first and be flagged, or be refused
    def test_maintenance_competes_with_last_unit_confirmation(self):
        load_demo_catalogue(date(2026, 10, 27))
        package = Package.objects.get(title="Movie Night Kit")
        customer = Booking.objects.get(reference="KITLAB-DEMO-001").customer
        unit = package.shop.units.get(equipment_type__name="Full HD projector")
        barrier = Barrier(2)
        with patch("django.utils.timezone.localdate", return_value=date(2026, 10, 26)):
            token = prepare_review(customer, package.pk, "2026-11-05", "2026-11-07", [])["review_token"]
            def attempt(action):
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    if action == "maintenance":
                        return change_condition(package.shop.owner, unit.pk, "Maintenance", "Fault found", "Active", uuid4()).pk
                    try:
                        return confirm_booking(customer, package.pk, token, accept_terms=True).pk
                    except BookingError:
                        return None
                finally:
                    connections.close_all()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(attempt, ["maintenance", "booking"]))
        unit.refresh_from_db()
        self.assertEqual(unit.state, "Maintenance")
        self.assertEqual(UnitConditionEvent.objects.count(), 1)
        if results[1] is not None:
            booking = Booking.objects.get(pk=results[1])
            self.assertTrue(partner_attention(booking)["needs_attention"])
            self.assertEqual(Payment.objects.count(), 1)
        else:
            self.assertEqual(Payment.objects.count(), 0)
            self.assertFalse(Booking.objects.filter(confirmation_key__isnull=False).exists())
