from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase, override_settings
from django.urls import reverse

from inventory.demo_data import load_demo_catalogue
from inventory.models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn
from ..models import Booking, BookingEvent, BookingLine, BookingRequirement, Payment
from ..recommendation_model import load_pipeline
from ..ml_ranker import completed_history
from ..recommendations import recommend_addons as shared_recommendations

def recommend_addons(user, package, start, end, selected=None):
    # call the shared storefront interface with this test customer
    return shared_recommendations(package, start, end, selected or [], user)



class RecommendationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # use the small app catalogue rather than importing the offline training records
        load_demo_catalogue(date(2026, 10, 28))
        cls.package = Package.objects.get(title="Movie Night Kit")
        cls.light = cls.package.addons.get(name="Ambient light set")
        cls.mic = cls.package.addons.get(name="Wireless microphone")
        User = get_user_model()
        cls.customer = User.objects.create_user(username="recommendation-customer")
        cls.other = User.objects.create_user(username="recommendation-other")

    def setUp(self):
        # fixed dates keep history strictly earlier than the new quote in these tests
        self.now = datetime.fromisoformat("2026-10-28T12:00:00+08:00")
        clock = patch("django.utils.timezone.now", return_value=self.now)
        clock.start()
        self.addCleanup(clock.stop)
        today = patch("django.utils.timezone.localdate", return_value=date(2026, 10, 28))
        today.start()
        self.addCleanup(today.stop)
        load_pipeline.cache_clear()
        self.start, self.end = date(2026, 11, 5), date(2026, 11, 7)
        self.url = reverse("package_detail", args=[self.package.pk])
        self.choices = {"start": self.start.isoformat(), "end": self.end.isoformat()}
        self.client.force_login(self.customer)

    def earlier_rental(self, customer=None, addon=None, completed_at=None, with_event=True):
        # this isolated history fixture is not a production collection or return operation
        customer = customer or self.customer
        addon = addon or self.light
        daily = self.package.price + addon.price
        booking = Booking.objects.create(
            reference="ML-HISTORY-" + uuid4().hex[:10], customer=customer, shop=self.package.shop, package=self.package,
            start_date=date(2026, 10, 18), end_date=date(2026, 10, 19), status="Completed", confirmation_key=uuid4(),
            package_title=self.package.title, package_category=self.package.category, shop_name=self.package.shop.name,
            collection_address=self.package.shop.collection_address, daily_charge=daily, total=daily * 2,
            initial_total=daily * 2, initial_end_date=date(2026, 10, 19),
        )
        Booking.objects.filter(pk=booking.pk).update(created_at=self.now - timedelta(days=15))
        BookingLine.objects.create(booking=booking, kind="Base", package=self.package,
                                   name=self.package.title, daily_price=self.package.price)
        line = BookingLine.objects.create(booking=booking, kind="AddOn", addon=addon, name=addon.name, daily_price=addon.price)
        BookingRequirement.objects.create(line=line, equipment_type=addon.equipment_type,
                                           equipment_name=addon.equipment_type.name, quantity=addon.quantity)
        Payment.objects.create(booking=booking, request_key=booking.confirmation_key, amount=daily * 2)
        if with_event:
            event = BookingEvent.objects.create(booking=booking, performed_by=self.package.shop.owner,
                                                action="Completed", note="Isolated recommendation history fixture")
            BookingEvent.objects.filter(pk=event.pk).update(timestamp=completed_at or self.now - timedelta(days=8))
        return booking

    def test_real_pipeline_ranks_history_and_explicit_add_requotes_without_purchase(self):
        # actual trained scores reach the page, and clicking an extra only updates the quote
        self.earlier_rental()
        counts = (Booking.objects.count(), Payment.objects.count(), BookingEvent.objects.count())
        response = self.client.get(self.url, self.choices)
        result = response.context["recommendations"]
        self.assertEqual(result["source"], "ranker")
        self.assertEqual(len(result["items"]), 2)
        self.assertContains(response, "Suggestions based on your earlier completed rentals.")
        self.assertContains(response, "Add to booking")
        item = result["items"][0]
        added = self.client.get(self.url, {**self.choices, "suggested_addon": item["addon"].pk})
        self.assertEqual([addon.pk for addon in added.context["form"].cleaned_data["addon"]], [item["addon"].pk])
        self.assertEqual(added.context["quote"]["total"], (self.package.price + item["addon"].price) * 3)
        self.assertEqual(counts, (Booking.objects.count(), Payment.objects.count(), BookingEvent.objects.count()))

    def test_model_order_directly_changes_the_displayed_recommendations(self):
        # the page order follows predicted scores rather than a hard-coded list
        self.earlier_rental()
        with patch("storefront.ml_ranker.score_candidates", return_value=[0.1, 0.9]):
            first = self.client.get(self.url, self.choices).context["recommendations"]["items"]
        with patch("storefront.ml_ranker.score_candidates", return_value=[0.9, 0.1]):
            second = self.client.get(self.url, self.choices).context["recommendations"]["items"]
        self.assertEqual([row["addon"].pk for row in first], [self.mic.pk, self.light.pk])
        self.assertEqual([row["addon"].pk for row in second], [self.light.pk, self.mic.pk])

    def test_cold_start_and_guest_use_popularity_without_loading_a_model(self):
        # another customer's completed choices can inform popularity without exposing their records
        self.earlier_rental(customer=self.other, addon=self.mic)
        with patch("storefront.ml_ranker.score_candidates") as score:
            for user in [self.customer, AnonymousUser()]:
                result = recommend_addons(user, self.package, self.start, self.end)
                self.assertEqual(result["source"], "fallback")
                self.assertEqual(result["items"][0]["addon"].pk, self.mic.pk)
            score.assert_not_called()

    def test_history_requires_a_past_completion_event_and_uses_accepted_names(self):
        # missing, future and repeated completion events must not fabricate earlier history
        self.earlier_rental(with_event=False)
        self.earlier_rental(completed_at=self.now)
        self.earlier_rental(completed_at=self.now + timedelta(hours=1))
        self.assertEqual(completed_history(self.customer, self.now)["rentals"], 0)
        booking = self.earlier_rental()
        EquipmentType.objects.filter(pk=self.light.equipment_type_id).update(name="Renamed catalogue type")
        self.assertEqual(completed_history(self.customer, self.now)["added"]["light"], 1)
        event = BookingEvent.objects.create(booking=booking, performed_by=self.package.shop.owner,
                                            action="Completed", note="Duplicate fixture event")
        BookingEvent.objects.filter(pk=event.pk).update(timestamp=self.now - timedelta(days=7))
        self.assertEqual(completed_history(self.customer, self.now)["rentals"], 1)
        Booking.objects.filter(pk=booking.pk).update(status="Cancelled")
        self.assertEqual(completed_history(self.customer, self.now)["rentals"], 0)

    def test_personal_history_belongs_only_to_the_current_customer(self):
        # other customers affect aggregate popularity, never this customer's personal features
        self.earlier_rental(customer=self.other, addon=self.mic)
        self.earlier_rental(addon=self.light)
        history = completed_history(self.customer, self.now)
        self.assertEqual(history["rentals"], 1)
        self.assertEqual(history["added"]["light"], 1)
        self.assertEqual(history["added"]["microphone"], 0)

    def test_selected_and_included_equipment_types_are_excluded(self):
        # alternate extras of an already selected or included type are not new recommendations
        alternative = AddOn.objects.create(shop=self.package.shop, equipment_type=self.light.equipment_type,
                                            name="Other light extra", quantity=1, price="5.00")
        projector = self.package.components.get(equipment_type__name="Full HD projector").equipment_type
        included = AddOn.objects.create(shop=self.package.shop, equipment_type=projector, name="Included projector", quantity=1, price="5.00")
        for addon in [alternative, included]:
            PackageAddOn.objects.create(package=self.package, addon=addon)
        result = recommend_addons(self.customer, self.package, self.start, self.end, [self.light])
        self.assertEqual([row["addon"].pk for row in result["items"]], [self.mic.pk])

    def test_suggested_extras_fit_together_and_existing_choices_are_preserved(self):
        # two individually available microphone extras cannot both consume the same final units
        self.mic.quantity = 2
        self.mic.save()
        alternative = AddOn.objects.create(shop=self.package.shop, equipment_type=self.mic.equipment_type,
                                            name="Second microphone pair", quantity=2, price="12.00")
        PackageAddOn.objects.create(package=self.package, addon=alternative)
        result = recommend_addons(self.customer, self.package, self.start, self.end, [self.light])
        self.assertEqual(len(result["items"]), 1)
        response = self.client.get(self.url, {**self.choices, "addon": [str(self.light.pk)]})
        follow = self.client.get(self.url, {**self.choices, "addon": [self.light.pk], "suggested_addon": self.mic.pk})
        self.assertEqual({addon.pk for addon in follow.context["form"].cleaned_data["addon"]}, {self.light.pk, self.mic.pk})

    def test_no_eligible_extras_hides_panel_and_never_changes_search(self):
        # deactivated or unavailable extras do not leave a placeholder panel
        AddOn.objects.filter(pk=self.mic.pk).update(is_active=False)
        EquipmentUnit.objects.filter(equipment_type=self.light.equipment_type).update(state="Maintenance")
        response = self.client.get(self.url, self.choices)
        self.assertTrue(response.context["quote"]["available"])
        self.assertNotContains(response, "Recommended add-ons")
        with patch("storefront.views.recommend_addons") as recommend:
            self.client.get(reverse("home"))
            self.client.get(self.url, {"start": "invalid", "end": "invalid"})
            recommend.assert_not_called()

    def test_foreign_extra_and_hidden_kit_cannot_be_recommended(self):
        # normal quote validation still rejects browser-supplied extras from another shop
        foreign = AddOn.objects.exclude(shop=self.package.shop).first()
        response = self.client.get(self.url, {**self.choices, "addon": [foreign.pk]})
        self.assertTrue(response.context["form"].errors)
        self.assertNotContains(response, "Recommended add-ons")
        Package.objects.filter(pk=self.package.pk).update(is_hidden=True)
        self.assertEqual(self.client.get(self.url, self.choices).status_code, 404)

    def test_missing_model_and_inference_error_preserve_quote_with_fallback(self):
        # optional prediction failure must not disable the normal rental flow
        self.earlier_rental()
        with TemporaryDirectory() as folder, override_settings(ML01_ARTIFACT_DIR=Path(folder)):
            with self.assertLogs("storefront.recommendations", level="WARNING"):
                response = self.client.get(self.url, self.choices)
            self.assertEqual(response.context["recommendations"]["source"], "fallback")
            self.assertTrue(response.context["quote"]["available"])
        for failure in [ImportError("missing dependency"), ValueError("bad prediction")]:
            with patch("storefront.ml_ranker.score_candidates", side_effect=failure), self.assertLogs("storefront.recommendations"):
                response = self.client.get(self.url, self.choices)
            self.assertEqual(response.context["recommendations"]["source"], "fallback")

    def test_changed_artifact_and_unknown_vocabulary_use_fallback(self):
        # a changed model or unsupported category is not presented as a trained prediction
        self.earlier_rental()
        load_pipeline.cache_clear()
        with override_settings(ML01_MODEL_SHA256="0" * 64), self.assertLogs("storefront.recommendations"):
            response = self.client.get(self.url, self.choices)
        self.assertEqual(response.context["recommendations"]["source"], "fallback")
        Package.objects.filter(pk=self.package.pk).update(category="Untrained category")
        with self.assertLogs("storefront.recommendations"):
            response = self.client.get(self.url, self.choices)
        self.assertEqual(response.context["recommendations"]["source"], "fallback")

    def test_stock_is_revalidated_after_clicking_a_suggestion(self):
        # a suggestion is not a reservation, so stock taken before the click can invalidate it
        response = self.client.get(self.url, self.choices)
        item = response.context["recommendations"]["items"][0]
        addon = item["addon"]
        EquipmentUnit.objects.filter(equipment_type=addon.equipment_type).update(state="Maintenance")
        follow = self.client.get(self.url, {**self.choices, "suggested_addon": item["addon"].pk})
        self.assertFalse(follow.context["quote"]["available"])
        self.assertNotContains(follow, "Review quote")

    def test_at_most_three_suggestions_are_returned(self):
        # a larger allowed catalogue still produces only three suggestions
        for code in range(3):
            kind = EquipmentType.objects.create(shop=self.package.shop, name=f"Unknown extra type {code}")
            EquipmentUnit.objects.create(shop=self.package.shop, equipment_type=kind, code=f"ML-EXTRA-{code}")
            addon = AddOn.objects.create(shop=self.package.shop, equipment_type=kind, name=f"Optional fixture {code}", quantity=1, price="5.00")
            PackageAddOn.objects.create(package=self.package, addon=addon)
        result = recommend_addons(self.customer, self.package, self.start, self.end)
        self.assertEqual(len(result["items"]), 3)
