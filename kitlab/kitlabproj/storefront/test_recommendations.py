# these tests check the choices a customer can actually see, add and pay for
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.test import override_settings

from inventory.models import AddOn, EquipmentUnit, PackageAddOn
from .booking_service import confirm_booking, prepare_review
from .models import Booking, Payment
from .recommendations import recommend_addons
from .tests import CatalogueDataTests


# return a predictable fake ranking so the adapter can be tested without a model
def ranked_extras(**kwargs):
    return list(reversed(kwargs["candidate_ids"]))


# group the checks for recommendation tests
class RecommendationTests(CatalogueDataTests):
    # ask for eligible extras using the fixed fictional rental dates
    def suggestions(self, selected=None, user=None):
        return recommend_addons(self.movie, date(2026, 11, 5), date(2026, 11, 7),
            selected or [], user or AnonymousUser())

    # read the suggested extra ids so their order can be compared
    def ids(self, result):
        return [item["addon"].pk for item in result["items"]]

    # check: new customer gets optional extras with exact period price
    def test_new_customer_gets_optional_extras_with_exact_period_price(self):
        result = self.suggestions()
        self.assertEqual(set(self.ids(result)), {self.light.pk, self.mic.pk})
        self.assertEqual(result["source"], "fallback")
        for item in result["items"]:
            self.assertEqual(item["extra_total"], item["addon"].price * 3)

    # check: selected extra is not suggested again
    def test_selected_extra_is_not_suggested_again(self):
        self.assertEqual(self.ids(self.suggestions([self.light])), [self.mic.pk])

    # check: inactive foreign and unlinked extras are excluded
    def test_inactive_foreign_and_unlinked_extras_are_excluded(self):
        self.light.is_active = False
        self.light.save()
        # bypass validation only to simulate a broken old relationship
        PackageAddOn.objects.bulk_create([PackageAddOn(package=self.movie, addon=self.bubble)])
        AddOn.objects.create(shop=self.movie.shop, equipment_type=self.mic.equipment_type,
            name="Not permitted", price=Decimal("1.00"), quantity=1)
        self.assertEqual(self.ids(self.suggestions()), [self.mic.pk])

    # check: maintenance and shared type shortages exclude candidate
    def test_maintenance_and_shared_type_shortages_exclude_candidate(self):
        EquipmentUnit.objects.filter(equipment_type=self.light.equipment_type).update(state="Maintenance")
        # one projector is enough for the kit, but not for this extra projector too
        extra = AddOn.objects.create(shop=self.movie.shop,
            equipment_type=self.movie.components.get(equipment_type__name="Full HD projector").equipment_type,
            name="Second projector", price=Decimal("5.00"), quantity=1)
        PackageAddOn.objects.create(package=self.movie, addon=extra)
        self.assertEqual(self.ids(self.suggestions()), [self.mic.pk])

    # check: candidates must fit alongside selected extras
    def test_candidates_must_fit_alongside_selected_extras(self):
        extra = AddOn.objects.create(shop=self.movie.shop, equipment_type=self.light.equipment_type,
            name="More lights", price=Decimal("2.00"), quantity=1)
        PackageAddOn.objects.create(package=self.movie, addon=extra)
        self.assertIn(extra.pk, self.ids(self.suggestions()))
        self.assertNotIn(extra.pk, self.ids(self.suggestions([self.light])))

    # spare stock does not make an already included type a useful recommendation
    def test_base_equipment_type_is_excluded_even_with_spare_units(self):
        kind = self.movie.components.get(equipment_type__name="Full HD projector").equipment_type
        EquipmentUnit.objects.create(shop=self.movie.shop, equipment_type=kind, code="SPARE-PROJECTOR")
        extra = AddOn.objects.create(shop=self.movie.shop, equipment_type=kind,
            name="Extra projector", price=Decimal("1.00"), quantity=1)
        PackageAddOn.objects.create(package=self.movie, addon=extra)
        self.assertNotIn(extra.pk, self.ids(self.suggestions()))

    # exclude another extra of an already selected type even when both would fit
    def test_selected_equipment_type_is_excluded_even_with_spare_units(self):
        EquipmentUnit.objects.create(shop=self.movie.shop, equipment_type=self.light.equipment_type, code="SPARE-LIGHT")
        extra = AddOn.objects.create(shop=self.movie.shop, equipment_type=self.light.equipment_type,
            name="One more light", price=Decimal("1.00"), quantity=1)
        PackageAddOn.objects.create(package=self.movie, addon=extra)
        self.assertNotIn(extra.pk, self.ids(self.suggestions([self.light])))

    # an empty recommendation panel must not stop the ordinary quote flow
    def test_no_eligible_extras_hides_panel_but_keeps_quote(self):
        self.movie.addons.update(is_active=False)
        response = self.client.get(self.detail_url, {"start": "2026-11-05", "end": "2026-11-07"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["recommendations"]["items"], [])
        self.assertEqual(response.context["quote"]["total"], Decimal("120.00"))
        self.assertNotContains(response, "Recommended add-ons")

    # check: booked range and unavailable base have no suggestions
    def test_booked_range_and_unavailable_base_have_no_suggestions(self):
        result = recommend_addons(self.movie, date(2026, 11, 8), date(2026, 11, 9), [])
        self.assertEqual(result["items"], [])
        for unit in EquipmentUnit.objects.filter(equipment_type=self.mic.equipment_type):
            self.book_unit(unit, date(2026, 11, 5), date(2026, 11, 7), f"MIC-BOOKED-{unit.pk}")
        self.assertNotIn(self.mic.pk, self.ids(self.suggestions()))

    # check: configured ranker receives only eligible ids
    @override_settings(KITLAB_ADDON_RANKER="storefront.test_recommendations.ranked_extras")
    def test_configured_ranker_receives_only_eligible_ids(self):
        with patch("storefront.test_recommendations.ranked_extras", return_value=[self.mic.pk, self.light.pk]) as rank:
            result = self.suggestions([self.light], self.reservation.customer)
        self.assertEqual(self.ids(result), [self.mic.pk])
        self.assertEqual(result["source"], "ranker")
        self.assertEqual(rank.call_args.kwargs["candidate_ids"], [self.mic.pk])
        self.assertEqual(rank.call_args.kwargs["customer_id"], self.reservation.customer_id)

    # check: foreign duplicate and malformed rankings cannot add extras
    @override_settings(KITLAB_ADDON_RANKER="storefront.test_recommendations.ranked_extras")
    def test_foreign_duplicate_and_malformed_rankings_cannot_add_extras(self):
        for output in [[self.bubble.pk, self.mic.pk, self.mic.pk, self.light.pk], None, ["bad", {}, True]]:
            with self.subTest(output=output), patch("storefront.test_recommendations.ranked_extras", return_value=output):
                result = self.suggestions()
                self.assertEqual(set(self.ids(result)), {self.light.pk, self.mic.pk})
                self.assertEqual(len(result["items"]), 2)

    # check: missing model falls back without breaking quotes
    @override_settings(KITLAB_ADDON_RANKER="missing_artifact.rank")
    def test_missing_model_falls_back_without_breaking_quotes(self):
        with self.assertLogs("storefront.recommendations", level="WARNING"):
            self.assertEqual(self.suggestions()["source"], "fallback")

    # check: returning customer history and cold start popularity
    @patch("django.utils.timezone.now", return_value=datetime.fromisoformat("2026-10-26T12:00:00+08:00"))
    def test_returning_customer_history_and_cold_start_popularity(self, clock):
        customer = self.reservation.customer
        token = prepare_review(customer, self.movie.pk, "2026-11-05", "2026-11-07", [self.light.pk])["review_token"]
        booking = confirm_booking(customer, self.movie.pk, token, accept_terms=True)
        # fixture completion represents a finished past order, without changing live bookings
        Booking.objects.filter(pk=booking.pk).update(status="Completed")
        # request later dates so completed past purchases can be used as history
        def future_suggestions(user=None):
            return recommend_addons(self.movie, date(2026, 11, 22), date(2026, 11, 24), [], user)
        with patch("django.utils.timezone.localdate", return_value=date(2026, 11, 20)), patch(
            "django.utils.timezone.now", return_value=datetime.fromisoformat("2026-11-20T12:00:00+08:00")
        ):
            self.assertEqual(self.ids(future_suggestions(customer))[0], self.light.pk)
            self.assertEqual(self.ids(future_suggestions())[0], self.light.pk)
            for status in ["Confirmed", "Cancelled"]:
                Booking.objects.filter(pk=booking.pk).update(status=status)
                self.assertEqual(self.ids(future_suggestions())[0], self.mic.pk)
            # an overdue collected kit still holds its units, so no extras can be offered
            Booking.objects.filter(pk=booking.pk).update(status="Collected")
            self.assertEqual(future_suggestions()["items"], [])
            Booking.objects.filter(pk=booking.pk).update(status="Completed")
        # the same purchase is not history when its return date is still in the future
        self.assertEqual(self.ids(future_suggestions())[0], self.mic.pk)

    # check: failed inference keeps full quote working
    @override_settings(KITLAB_ADDON_RANKER="storefront.test_recommendations.ranked_extras")
    def test_failed_inference_keeps_full_quote_working(self):
        with patch("storefront.test_recommendations.ranked_extras", side_effect=OSError("artifact missing")):
            with self.assertLogs("storefront.recommendations", level="WARNING"):
                response = self.client.get(self.detail_url, self.choices)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["quote"]["total"], Decimal("150.00"))
        self.assertEqual(response.context["recommendations"]["source"], "fallback")

    # check: page requires valid dates and add button preserves selection
    def test_page_requires_valid_dates_and_add_button_preserves_selection(self):
        self.assertIsNone(self.client.get(self.detail_url).context["recommendations"])
        response = self.client.get(self.detail_url, {**self.choices, "suggested_addon": self.mic.pk})
        self.assertEqual(response.context["quote"]["total"], Decimal("174.00"))
        self.assertEqual({addon.pk for addon in response.context["form"].cleaned_data["addon"]},
            {self.light.pk, self.mic.pk})
        self.assertEqual(Payment.objects.count(), 0)
        self.assertNotContains(response, "Add to booking</button>")

    # check: suggestions render external form button and visible prices
    def test_suggestions_render_external_form_button_and_visible_prices(self):
        response = self.client.get(self.detail_url, self.choices)
        self.assertContains(response, 'form="rental-quote-form"')
        self.assertContains(response, "adds $24.00 for your 3 days")
        self.assertContains(response, 'name="suggested_addon"')
        self.assertNotContains(response, "AI recommended")

    # check: repeat add is safe and forged add uses normal validation
    def test_repeat_add_is_safe_and_forged_add_uses_normal_validation(self):
        response = self.client.get(self.detail_url, {**self.choices, "suggested_addon": self.light.pk})
        self.assertEqual(response.context["quote"]["total"], Decimal("150.00"))
        for value in [self.bubble.pk, "bad", "99999"]:
            response = self.client.get(self.detail_url, {**self.choices, "suggested_addon": value})
            self.assertIn("addon", response.context["form"].errors)
            self.assertIsNone(response.context["recommendations"])

    # check: added suggestion uses existing signed confirmation and duplicate protection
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
