# these tests check the choices a customer can actually see, add and pay for
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.test import override_settings

from inventory.models import AddOn, EquipmentUnit, PackageAddOn
from .booking_service import confirm_booking, prepare_review
from .models import Booking, BookingEvent, Payment
from .recommendations import recommend_addons
from .tests import CatalogueDataTests


def ranked_extras(**kwargs):
    return list(reversed(kwargs["candidate_ids"]))


class RecommendationTests(CatalogueDataTests):
    def suggestions(self, selected=None, user=None):
        return recommend_addons(self.movie, date(2026, 11, 5), date(2026, 11, 7),
            selected or [], user or AnonymousUser())

    def ids(self, result):
        return [item["addon"].pk for item in result["items"]]

    def test_new_customer_gets_optional_extras_with_exact_period_price(self):
        result = self.suggestions()
        self.assertEqual(set(self.ids(result)), {self.light.pk, self.mic.pk})
        self.assertEqual(result["source"], "fallback")
        for item in result["items"]:
            self.assertEqual(item["extra_total"], item["addon"].price * 3)

    def test_selected_extra_is_not_suggested_again(self):
        self.assertEqual(self.ids(self.suggestions([self.light])), [self.mic.pk])

    def test_inactive_foreign_and_unlinked_extras_are_excluded(self):
        self.light.is_active = False
        self.light.save()
        # bypass validation only to simulate a broken old relationship
        PackageAddOn.objects.bulk_create([PackageAddOn(package=self.movie, addon=self.bubble)])
        AddOn.objects.create(shop=self.movie.shop, equipment_type=self.mic.equipment_type,
            name="Not permitted", price=Decimal("1.00"), quantity=1)
        self.assertEqual(self.ids(self.suggestions()), [self.mic.pk])

    def test_maintenance_and_shared_type_shortages_exclude_candidate(self):
        EquipmentUnit.objects.filter(equipment_type=self.light.equipment_type).update(state="Maintenance")
        # one projector is enough for the kit, but not for this extra projector too
        extra = AddOn.objects.create(shop=self.movie.shop,
            equipment_type=self.movie.components.get(equipment_type__name="Full HD projector").equipment_type,
            name="Second projector", price=Decimal("5.00"), quantity=1)
        PackageAddOn.objects.create(package=self.movie, addon=extra)
        self.assertEqual(self.ids(self.suggestions()), [self.mic.pk])

    def test_candidates_must_fit_alongside_selected_extras(self):
        extra = AddOn.objects.create(shop=self.movie.shop, equipment_type=self.light.equipment_type,
            name="More lights", price=Decimal("2.00"), quantity=1)
        PackageAddOn.objects.create(package=self.movie, addon=extra)
        self.assertIn(extra.pk, self.ids(self.suggestions()))
        self.assertNotIn(extra.pk, self.ids(self.suggestions([self.light])))

    def test_booked_range_and_unavailable_base_have_no_suggestions(self):
        result = recommend_addons(self.movie, date(2026, 11, 8), date(2026, 11, 9), [])
        self.assertEqual(result["items"], [])
        for unit in EquipmentUnit.objects.filter(equipment_type=self.mic.equipment_type):
            self.book_unit(unit, date(2026, 11, 5), date(2026, 11, 7), f"MIC-BOOKED-{unit.pk}")
        self.assertNotIn(self.mic.pk, self.ids(self.suggestions()))

    @override_settings(KITLAB_ADDON_RANKER="storefront.test_recommendations.ranked_extras")
    def test_configured_ranker_receives_only_eligible_ids(self):
        with patch("storefront.test_recommendations.ranked_extras", return_value=[self.mic.pk, self.light.pk]) as rank:
            result = self.suggestions([self.light], self.reservation.customer)
        self.assertEqual(self.ids(result), [self.mic.pk])
        self.assertEqual(result["source"], "ranker")
        self.assertEqual(rank.call_args.kwargs["candidate_ids"], [self.mic.pk])
        self.assertEqual(rank.call_args.kwargs["customer_id"], self.reservation.customer_id)

    @override_settings(KITLAB_ADDON_RANKER="storefront.test_recommendations.ranked_extras")
    def test_foreign_duplicate_and_malformed_rankings_cannot_add_extras(self):
        for output in [[self.bubble.pk, self.mic.pk, self.mic.pk, self.light.pk], None, ["bad", {}, True]]:
            with self.subTest(output=output), patch("storefront.test_recommendations.ranked_extras", return_value=output):
                result = self.suggestions()
                self.assertEqual(set(self.ids(result)), {self.light.pk, self.mic.pk})
                self.assertEqual(len(result["items"]), 2)

    @override_settings(KITLAB_ADDON_RANKER="missing_artifact.rank")
    def test_missing_model_falls_back_without_breaking_quotes(self):
        with self.assertLogs("storefront.recommendations", level="WARNING"):
            self.assertEqual(self.suggestions()["source"], "fallback")

    def test_returning_customer_history_and_cold_start_popularity(self):
        customer = self.reservation.customer
        token = prepare_review(customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])["review_token"]
        booking = confirm_booking(customer, self.movie.pk, token, accept_terms=True)
        # fixture completion represents a finished past order, without changing live bookings
        Booking.objects.filter(pk=booking.pk).update(status="Completed")
        from datetime import datetime
        event = BookingEvent.objects.create(booking=booking, performed_by=self.movie.shop.owner, action="Completed", note="Historical test fixture")
        BookingEvent.objects.filter(pk=event.pk).update(timestamp=datetime.fromisoformat("2026-11-08T18:30:00+08:00"))
        def future_suggestions(user=None):
            return recommend_addons(self.movie, date(2026, 11, 22), date(2026, 11, 24), [], user)
        with patch("django.utils.timezone.localdate", return_value=date(2026, 11, 20)), patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-20T12:00:00+08:00")):
            self.assertEqual(self.ids(future_suggestions(customer))[0], self.light.pk)
            self.assertEqual(self.ids(future_suggestions())[0], self.light.pk)
            for status in ["Confirmed", "Collected", "Cancelled"]:
                Booking.objects.filter(pk=booking.pk).update(status=status)
                if status == "Collected":
                    self.assertEqual(self.ids(future_suggestions()), [])
                else:
                    self.assertEqual(self.ids(future_suggestions())[0], self.mic.pk)
            Booking.objects.filter(pk=booking.pk).update(status="Completed")
        # the same purchase is not history when its return date is still in the future
        self.assertEqual(self.ids(future_suggestions())[0], self.mic.pk)

    @override_settings(KITLAB_ADDON_RANKER="storefront.test_recommendations.ranked_extras")
    def test_failed_inference_keeps_full_quote_working(self):
        with patch("storefront.test_recommendations.ranked_extras", side_effect=OSError("artifact missing")):
            with self.assertLogs("storefront.recommendations", level="WARNING"):
                response = self.client.get(self.detail_url, self.choices)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["quote"]["total"], Decimal("150.00"))
        self.assertEqual(response.context["recommendations"]["source"], "fallback")

    def test_page_requires_valid_dates_and_add_button_preserves_selection(self):
        self.assertIsNone(self.client.get(self.detail_url).context["recommendations"])
        response = self.client.get(self.detail_url, {**self.choices, "suggested_addon": self.mic.pk})
        self.assertEqual(response.context["quote"]["total"], Decimal("174.00"))
        self.assertEqual({addon.pk for addon in response.context["form"].cleaned_data["addon"]},
            {self.light.pk, self.mic.pk})
        self.assertEqual(Payment.objects.count(), 0)
        self.assertNotContains(response, "Add to booking</button>")

    def test_suggestions_render_external_form_button_and_visible_prices(self):
        response = self.client.get(self.detail_url, self.choices)
        self.assertContains(response, 'form="rental-quote-form"')
        self.assertContains(response, "adds $24.00 for your 3 days")
        self.assertContains(response, 'name="suggested_addon"')
        self.assertNotContains(response, "AI recommended")

    def test_repeat_add_is_safe_and_forged_add_uses_normal_validation(self):
        response = self.client.get(self.detail_url, {**self.choices, "suggested_addon": self.light.pk})
        self.assertEqual(response.context["quote"]["total"], Decimal("150.00"))
        for value in [self.bubble.pk, "bad", "99999"]:
            response = self.client.get(self.detail_url, {**self.choices, "suggested_addon": value})
            self.assertIn("addon", response.context["form"].errors)
            self.assertIsNone(response.context["recommendations"])

    def test_added_suggestion_uses_existing_signed_confirmation_and_duplicate_protection(self):
        customer = self.reservation.customer
        self.client.force_login(customer)
        response = self.client.get(self.checkout_url, {**self.choices, "suggested_addon": self.mic.pk})
        token = response.context["review_token"]
        first = confirm_booking(customer, self.movie.pk, token, accept_terms=True)
        second = confirm_booking(customer, self.movie.pk, token, accept_terms=True)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(first.total, Decimal("174.00"))
        self.assertEqual(first.lines.filter(kind="AddOn").count(), 2)
        self.assertEqual(first.payments.count(), 1)
