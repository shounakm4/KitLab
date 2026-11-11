from datetime import datetime
from unittest.mock import patch
from uuid import uuid4

from django.urls import reverse

from storefront.booking_service import confirm_booking, prepare_review
from storefront.completion import complete_rental
from storefront.models import Payment, Refund
from storefront.tests.base import CatalogueTestCase
from ..handover import collect_booking, return_kit
from ..models import KitReturn, UnitConditionEvent, UnitInspection


class PartnerWorkflowTests(CatalogueTestCase):
    # exercise customer changes through the partner's view of the same purchase
    def setUp(self):
        super().setUp()
        self.customer = self.reservation.customer
        self.owner = self.movie.shop.owner
        clock = patch("django.utils.timezone.now",
            return_value=datetime.fromisoformat("2026-11-05T10:00:00+08:00"))
        clock.start()
        self.addCleanup(clock.stop)
        self.booking = self.purchase()
        self.client.force_login(self.owner)
        self.packing_url = reverse("inventory:partner_packing", args=[self.booking.reference])

    # keep a real accepted extra in the packing and return requirements
    def purchase(self):
        review = prepare_review(self.customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.mic.pk])
        return confirm_booking(self.customer, self.movie.pk, review["review_token"], accept_terms=True)

    # a cancelled purchase releases exact stock while its partner history remains intact
    def test_customer_cancellation_then_rebooking_preserves_both_packing_histories(self):
        original = list(self.booking.allocations.order_by("unit_id").values_list("unit_id", flat=True))
        self.client.force_login(self.customer)
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-04T10:00:00+08:00")):
            response = self.client.post(reverse("booking_cancel", args=[self.booking.reference]),
                {"confirm_cancellation": "on"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(Refund.objects.count(), 0)
            self.client.force_login(self.owner)
            approval = self.client.post(reverse("inventory:partner_booking_cancel", args=[self.booking.reference]),
                {"confirm_cancellation": "on", "reason": "Customer requested cancellation"})
            self.assertEqual(approval.status_code, 302)
            replacement = self.purchase()
        self.assertEqual(list(replacement.allocations.order_by("unit_id").values_list("unit_id", flat=True)), original)
        self.assertEqual(list(self.booking.allocations.order_by("unit_id").values_list("unit_id", flat=True)), original)
        self.assertEqual((Payment.objects.count(), Refund.objects.count()), (2, 1))
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.packing_url), "no longer reserved")
        response = self.client.get(reverse("inventory:partner_packing", args=[replacement.reference]))
        self.assertContains(response, "Wireless microphone")
        self.assertNotContains(response, "Needs attention")

    # real completion preserves return history and removes pending-completion labels
    def test_completed_return_history_does_not_claim_completion_is_pending(self):
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        inspections = {a.pk: {"condition": "Good", "notes": ""} for a in self.booking.allocations.all()}
        return_kit(self.owner, self.booking.reference, inspections, confirmed=True)
        self.assertContains(self.client.get(self.packing_url), "Returned — awaiting completion")
        complete_rental(self.owner, self.booking.reference, confirmed=True)
        response = self.client.get(self.packing_url)
        self.assertContains(response, '<span class="badge">Completed</span>', html=True)
        self.assertNotContains(response, "awaiting completion")
        self.assertNotContains(response, "completion is pending")
        self.assertContains(response, "retained as history")
        response = self.client.get(reverse("inventory:partner_bookings"), {"status": "Completed"})
        self.assertContains(response, '<span class="badge">Completed</span>', html=True)
        self.assertNotContains(response, "awaiting completion")
        self.assertEqual((KitReturn.objects.count(), UnitInspection.objects.count()), (1, 6))

    # link a missing damage explanation to its field and keep other inspection answers
    def test_invalid_return_links_to_damage_notes_without_saving_any_inspection(self):
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        allocations = list(self.booking.allocations.order_by("pk"))
        data = {"confirm_return": "on"}
        for allocation in allocations:
            data[f"condition_{allocation.pk}"] = "Good"
            data[f"notes_{allocation.pk}"] = "Checked casing"
        damaged = allocations[0]
        data[f"condition_{damaged.pk}"] = "Damaged"
        data[f"notes_{damaged.pk}"] = ""
        response = self.client.post(reverse("inventory:partner_return", args=[self.booking.reference]), data)
        self.assertContains(response, f'href="#id_notes_{damaged.pk}"', status_code=400)
        self.assertContains(response, "Checked casing", status_code=400)
        self.assertEqual(response.context["form"][f"condition_{damaged.pk}"].value(), "Damaged")
        self.assertFalse(KitReturn.objects.exists())
        self.assertFalse(UnitInspection.objects.exists())
        self.assertFalse(self.booking.events.filter(action="Returned").exists())
        self.assertFalse(self.booking.allocations.exclude(unit__state="Active").exists())

    # required maintenance reasons and invalid booking filters share the linked summary
    def test_invalid_maintenance_and_booking_filters_have_error_targets(self):
        unit = self.booking.allocations.first().unit
        response = self.client.post(reverse("inventory:unit_maintenance", args=[unit.pk]),
            {"action": "Maintenance", "reason": "", "expected_state": "Active", "request_key": uuid4()})
        self.assertContains(response, 'href="#id_reason"', status_code=400)
        self.assertEqual(response.context["form"]["action"].value(), "Maintenance")
        self.assertFalse(UnitConditionEvent.objects.exists())
        unit.refresh_from_db()
        self.assertEqual(unit.state, "Active")
        response = self.client.get(reverse("inventory:partner_bookings"), {"start": "invalid"})
        self.assertContains(response, 'href="#id_start"')
        self.assertEqual(response.context["rows"], [])
