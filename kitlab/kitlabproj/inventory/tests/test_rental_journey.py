from datetime import datetime
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.urls import reverse

from storefront.booking_service import BookingError, confirm_booking
from storefront.extension_service import confirm_extension, prepare_extension_review
from storefront.models import Booking, Earning, Payment
from storefront.tests.base import CatalogueTestCase
from ..handover import collection_options
from ..maintenance import change_condition
from ..models import KitReturn, UnitInspection
from ..preparation import partner_attention


class PartnerJourneyTests(CatalogueTestCase):
    # use one customer purchase with an optional suggested extra and exact reserved units
    def setUp(self):
        super().setUp()
        self.owner = self.movie.shop.owner
        self.customer = self.reservation.customer
        self.clock = patch("django.utils.timezone.now",
            return_value=datetime.fromisoformat("2026-11-05T10:00:00+08:00"))
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.client.force_login(self.customer)
        response = self.client.get(self.checkout_url, {"start": "2026-11-05", "end": "2026-11-07",
            "suggested_addon": self.mic.pk})
        self.booking = confirm_booking(self.customer, self.movie.pk, response.context["review_token"], accept_terms=True)
        self.packing = reverse("inventory:partner_packing", args=[self.booking.reference])
        self.collect = reverse("inventory:partner_collect", args=[self.booking.reference])
        self.return_url = reverse("inventory:partner_return", args=[self.booking.reference])

    # build a complete form from trusted allocation rows rather than mutable catalogue data
    def inspection_form(self):
        data = {"confirm_return": "on"}
        for allocation in self.booking.allocations.all():
            data[f"condition_{allocation.pk}"] = "Good"
            data[f"notes_{allocation.pk}"] = ""
        return data

    # trace suggested equipment through packing, extension, damage, attention and repair
    def test_suggested_extra_rental_journey_preserves_units_prices_and_history(self):
        self.assertEqual(self.booking.total, Decimal("144.00"))
        self.assertEqual(self.booking.allocations.count(), 6)
        original_ids = set(self.booking.allocations.values_list("unit_id", flat=True))
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.packing), "Wireless microphone")
        self.assertFalse(partner_attention(self.booking)["needs_attention"])

        # a maintenance action blocks handover, and recorded repair preserves the booking
        projector = self.booking.allocations.get(unit__equipment_type__name="Full HD projector").unit
        change_condition(self.owner, projector.pk, "Maintenance", "Inspect casing", "Active", uuid4())
        self.assertEqual(self.client.post(self.collect, {"confirm_handover": "on"}).status_code, 400)
        self.assertTrue(partner_attention(self.booking)["needs_attention"])
        change_condition(self.owner, projector.pk, "Repair", "Casing checked", "Maintenance", uuid4())
        self.assertEqual(self.client.post(self.collect, {"confirm_handover": "on"}).status_code, 302)

        # the seeded later reservation blocks extension until that fixture is cancelled
        with self.assertRaises(BookingError):
            prepare_extension_review(self.customer, self.booking.reference, "2026-11-09")
        Booking.objects.filter(pk=self.reservation.pk).update(status="Cancelled")
        review = prepare_extension_review(self.customer, self.booking.reference, "2026-11-09")
        confirm_extension(self.customer, self.booking.reference, review["review_token"], accept_charge=True)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.total, Decimal("240.00"))
        self.assertEqual(set(self.booking.allocations.values_list("unit_id", flat=True)), original_ids)
        self.assertEqual(self.booking.payments.count(), 2)

        # reserve the same equipment for a later customer before the damage is discovered
        from storefront.booking_service import prepare_review
        future = confirm_booking(self.customer, self.movie.pk,
            prepare_review(self.customer, self.movie.pk, "2026-11-10", "2026-11-11", [self.mic.pk])["review_token"],
            accept_terms=True)
        future_ids = set(future.allocations.values_list("unit_id", flat=True))
        microphone = self.booking.allocations.get(unit__equipment_type=self.mic.equipment_type)
        self.assertIn(microphone.unit_id, future_ids)

        data = self.inspection_form()
        data[f"condition_{microphone.pk}"] = "Damaged"
        data[f"notes_{microphone.pk}"] = "Microphone casing cracked"
        self.assertEqual(self.client.post(self.return_url, data).status_code, 302)
        self.assertEqual(self.client.post(self.return_url, data).status_code, 302)
        self.assertEqual(KitReturn.objects.count(), 1)
        self.assertEqual(UnitInspection.objects.count(), 6)
        self.assertEqual(self.booking.events.filter(action="Returned").count(), 1)
        self.booking.refresh_from_db()
        # inspection and explicit financial completion are separate partner actions
        self.assertEqual(self.booking.status, "Collected")
        self.assertEqual(self.booking.total, Decimal("240.00"))
        self.assertEqual(Payment.objects.count(), 3)
        self.assertTrue(partner_attention(future)["needs_attention"])

        # finish through the real partner endpoint, including accepted extra and extension charges
        complete = reverse("inventory:partner_complete", args=[self.booking.reference])
        self.assertEqual(self.client.post(complete, {"confirm_completion": "on"}).status_code, 302)
        self.assertEqual(self.client.post(complete, {"confirm_completion": "on"}).status_code, 302)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "Completed")
        earning = Earning.objects.get(booking=self.booking)
        self.assertEqual((earning.gross, earning.commission, earning.partner_amount),
            (Decimal("240.00"), Decimal("24.00"), Decimal("216.00")))
        self.assertEqual(self.booking.events.filter(action="Completed").count(), 1)
        self.assertEqual(Payment.objects.count(), 3)
        microphone.unit.refresh_from_db()
        self.assertEqual(microphone.unit.state, "Maintenance")
        self.assertTrue(partner_attention(future)["needs_attention"])
        self.assertContains(self.client.get(reverse("inventory:partner_earnings")), "216.00")
        self.assertContains(self.client.get(self.packing), '<span class="badge">Completed</span>', html=True)

        # another shop cannot complete this purchase or see its earning
        self.client.force_login(self.party.shop.owner)
        self.assertEqual(self.client.post(complete, {"confirm_completion": "on"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("inventory:partner_earnings")), self.booking.reference)

        # repair clears the future warning but does not erase either rental's reservations
        with patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-10T10:00:00+08:00")):
            self.assertFalse(collection_options(future)["allowed"])
            self.assertFalse(partner_attention(self.booking)["overdue"])
            change_condition(self.owner, microphone.unit_id, "Repair", "Casing replaced and tested", "Maintenance", uuid4())
            self.assertTrue(collection_options(future)["allowed"])
            self.assertFalse(partner_attention(future)["needs_attention"])
        self.assertEqual(set(future.allocations.values_list("unit_id", flat=True)), future_ids)
        self.assertEqual(set(self.booking.allocations.values_list("unit_id", flat=True)), original_ids)

    # an omitted extra inspection must leave every unit and event untouched
    def test_missing_extra_inspection_rejects_the_entire_whole_kit_return(self):
        self.client.force_login(self.owner)
        self.client.post(self.collect, {"confirm_handover": "on"})
        microphone = self.booking.allocations.get(unit__equipment_type=self.mic.equipment_type)
        data = self.inspection_form()
        data.pop(f"condition_{microphone.pk}")
        self.assertEqual(self.client.post(self.return_url, data).status_code, 400)
        self.assertFalse(KitReturn.objects.exists())
        self.assertFalse(UnitInspection.objects.exists())
        self.assertFalse(self.booking.events.filter(action="Returned").exists())
        self.assertEqual(self.booking.allocations.count(), 6)
        complete = reverse("inventory:partner_complete", args=[self.booking.reference])
        self.assertEqual(self.client.post(complete, {"confirm_completion": "on"}).status_code, 400)
        self.assertFalse(Earning.objects.exists())
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, "Collected")
