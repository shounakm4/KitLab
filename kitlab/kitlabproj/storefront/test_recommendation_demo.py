from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from inventory.demo_data import load_demo_catalogue
from inventory.models import Package
from .ml_ranker import completed_history
from .models import Booking, BookingEvent, Earning, Payment
from .recommendations import recommend_addons


class RecommendationDemoTests(TestCase):
    def setUp(self):
        # use the usual shared catalogue and fictional logins without any real passwords
        load_demo_catalogue()
        User = get_user_model()
        self.customer = User.objects.get(username='kitlab_demo_customer')
        self.other = User.objects.create_user('kitlab_demo_customer_1')
        self.cold = User.objects.create_user('kitlab_demo_customer_2')
        self.package = Package.objects.get(title='Movie Night Kit')

    def load(self):
        # exercise the real command while keeping its example links out of test output
        call_command('load_recommendation_demo', stdout=StringIO())

    def test_seed_repeat_and_real_model_page_preserve_history_and_cold_start(self):
        # real model recommendations reach the page without replaying purchases on a second setup
        self.load()
        self.assertEqual(Booking.objects.filter(reference__startswith='DEMO-ML01-').count(), 8)
        self.assertEqual((Payment.objects.count(), Earning.objects.count()), (8, 8))
        for user in [self.customer, self.other]:
            self.assertEqual(completed_history(user, timezone.now())['rentals'], 4)
        self.assertEqual(completed_history(self.customer, timezone.now())['added']['light'], 4)
        self.assertEqual(completed_history(self.other, timezone.now())['added']['microphone'], 4)
        before = list(Booking.objects.values_list('reference', 'start_date', 'end_date', 'created_at'))
        events = list(BookingEvent.objects.values_list('pk', 'note', 'timestamp'))
        self.load()
        self.assertEqual(before, list(Booking.objects.values_list('reference', 'start_date', 'end_date', 'created_at')))
        self.assertEqual(events, list(BookingEvent.objects.values_list('pk', 'note', 'timestamp')))
        self.assertEqual((Payment.objects.count(), Earning.objects.count()), (8, 8))
        start = timezone.localdate() + timedelta(days=1)
        end = start + timedelta(days=2)
        self.client.force_login(self.customer)
        response = self.client.get(reverse('package_detail', args=[self.package.pk]), {'start': start, 'end': end})
        self.assertEqual(response.context['recommendations']['source'], 'ranker')
        self.assertContains(response, 'Suggestions based on your earlier completed rentals.')
        first = {item['addon'].pk for item in response.context['recommendations']['items']}
        other = recommend_addons(self.package, start, end, [], self.other)
        second = {item['addon'].pk for item in other['items']}
        self.assertEqual(other['source'], 'ranker')
        self.assertEqual((len(first), len(second)), (3, 3))
        self.assertNotEqual(first, second)
        from .ml_ranker import equipment_code
        for package in Package.objects.filter(is_published=True):
            included = {equipment_code(item.equipment_type.name) for item in package.components.select_related('equipment_type')}
            eligible = [addon for addon in package.addons.select_related('equipment_type')
                        if equipment_code(addon.equipment_type.name) not in included]
            self.assertEqual(len(eligible), 8)
        self.assertEqual(completed_history(self.cold, timezone.now())['rentals'], 0)
        self.assertEqual(recommend_addons(self.package, start, end, [], self.cold)['source'], 'fallback')

    @override_settings(ML01_ARTIFACT_DIR='/tmp/kitlab-intentionally-missing-model')
    def test_missing_model_does_not_commit_fake_success_or_partial_history(self):
        # a failed trained path leaves the database exactly as it was before the demo command
        before = Booking.objects.count()
        with self.assertRaises(CommandError): self.load()
        self.assertEqual(Booking.objects.count(), before)
        self.assertFalse(Payment.objects.exists())
        self.assertFalse(Earning.objects.exists())

    def test_modified_fixture_is_not_silently_repaired(self):
        # a repeat command stops on someone elses changed record instead of rewriting history
        self.load()
        booking = Booking.objects.get(reference='DEMO-ML01-V2-1-1')
        Booking.objects.filter(pk=booking.pk).update(reference='EDITED-DEMO-HISTORY')
        with self.assertRaises(CommandError): self.load()
        booking.refresh_from_db()
        self.assertEqual(booking.reference, 'EDITED-DEMO-HISTORY')
        self.assertEqual(Payment.objects.count(), 8)
