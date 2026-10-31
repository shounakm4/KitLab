from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.db import close_old_connections, connections
from django.test import TransactionTestCase
from django.contrib.auth import get_user_model
from inventory.demo_data import load_demo_catalogue
from inventory.models import Package

from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.urls import reverse

from inventory.handover import collect_booking, return_kit
from .booking_service import BookingError, confirm_booking, prepare_review
from .completion import complete_rental
from .extension_service import prepare_extension_review, confirm_extension
from .ml_ranker import completed_history
from .models import Booking, BookingEvent, Earning, Payment, SupportCase
from .support_service import open_case as submit_case


def open_case(user, reference, subject, description, request_key):
    # pass support fixtures through the single shared validated service
    return submit_case(user, reference, {"subject": subject, "description": description, "request_key": request_key})
from .tests import CatalogueDataTests


class SupportCompletionTests(CatalogueDataTests):
    def setUp(self):
        # exercise accepted booking snapshots, actual handover and return before completion
        super().setUp()
        self.customer = self.reservation.customer
        self.booking = confirm_booking(self.customer, self.movie.pk,
            prepare_review(self.customer, self.movie.pk, '2026-11-05', '2026-11-07', [self.light.pk])['review_token'], accept_terms=True)
        self.owner = self.movie.shop.owner
        self.now = datetime.fromisoformat('2026-11-05T10:00:00+08:00')
        clock = patch('django.utils.timezone.now', return_value=self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.client.force_login(self.customer)

    def returned(self):
        # inspect every real allocated unit together using the existing partner service
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        data = {a.pk: {'condition': 'Good', 'notes': ''} for a in self.booking.allocations.all()}
        record = return_kit(self.owner, self.booking.reference, data, confirmed=True)
        self.booking.refresh_from_db()
        return record

    def test_completion_records_once_and_exposes_real_history(self):
        # repeating completion must return the same earning and keep one completed event
        self.returned()
        before = Payment.objects.count()
        earning = complete_rental(self.owner, self.booking.reference, confirmed=True)
        self.assertEqual(earning.pk, complete_rental(self.owner, self.booking.reference, confirmed=True).pk)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'Completed')
        self.assertEqual((earning.gross, earning.commission, earning.partner_amount), (Decimal('150.00'), Decimal('15.00'), Decimal('135.00')))
        self.assertEqual(self.booking.events.filter(action='Completed').count(), 1)
        self.assertEqual(Payment.objects.count(), before)
        self.assertEqual(completed_history(self.customer, self.now + timedelta(seconds=1))['rentals'], 1)

    def test_completion_requires_owner_consent_and_inspection(self):
        # customer access, missing consent and missing inspections cannot create earnings
        with self.assertRaises(BookingError):
            complete_rental(self.owner, self.booking.reference, confirmed=True)
        self.returned()
        with self.assertRaises(Http404):
            complete_rental(self.customer, self.booking.reference, confirmed=True)
        with self.assertRaises(BookingError):
            complete_rental(self.owner, self.booking.reference)
        self.booking.return_record.inspections.first().delete()
        with self.assertRaises(BookingError):
            complete_rental(self.owner, self.booking.reference, confirmed=True)
        self.assertFalse(Earning.objects.exists())

    def test_completion_uses_original_prices_extensions_and_commission(self):
        # extensions add accepted charges while later catalogue edits do not reprice earnings
        Booking.objects.filter(pk=self.reservation.pk).update(status='Cancelled')
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        review = prepare_extension_review(self.customer, self.booking.reference, '2026-11-09')
        confirm_extension(self.customer, self.booking.reference, review['review_token'], accept_charge=True)
        self.booking.refresh_from_db()
        return_kit(self.owner, self.booking.reference,
                   {a.pk: {'condition': 'Good', 'notes': ''} for a in self.booking.allocations.all()}, confirmed=True)
        self.movie.price = Decimal('999.00')
        self.movie.save()
        earning = complete_rental(self.owner, self.booking.reference, confirmed=True)
        self.assertEqual((earning.gross, earning.commission, earning.partner_amount), (Decimal('250.00'), Decimal('25.00'), Decimal('225.00')))

    def test_damage_does_not_add_charges_or_clear_maintenance(self):
        # an inspected damaged unit stays in maintenance without a core damage fee
        collect_booking(self.owner, self.booking.reference, confirmed=True)
        allocations = list(self.booking.allocations.select_related("unit"))
        data = {a.pk: {"condition": "Good", "notes": ""} for a in allocations}
        data[allocations[0].pk] = {"condition": "Damaged", "notes": "Inspection fixture damage"}
        return_kit(self.owner, self.booking.reference, data, confirmed=True)
        earning = complete_rental(self.owner, self.booking.reference, confirmed=True)
        allocations[0].unit.refresh_from_db()
        self.assertEqual(allocations[0].unit.state, "Maintenance")
        self.assertEqual(earning.gross, Decimal("150.00"))
        self.assertEqual(self.booking.allocations.count(), len(allocations))

    def test_failed_event_rolls_back_state_and_earning(self):
        # failure after saving the earning must leave the rental awaiting completion
        self.returned()
        with patch('storefront.completion.BookingEvent.objects.create', side_effect=RuntimeError('unavailable')):
            with self.assertRaises(RuntimeError):
                complete_rental(self.owner, self.booking.reference, confirmed=True)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'Collected')
        self.assertFalse(Earning.objects.exists())
        self.assertTrue(hasattr(self.booking, 'return_record'))

    def test_rounding_and_financial_discrepancy_checks(self):
        # half-cent commission rounds once, and inconsistent payment records block completion
        self.returned()
        self.booking.commission_rate = Decimal('0.1001')
        self.booking.save()
        payment = self.booking.payments.get()
        Payment.objects.filter(pk=payment.pk).update(amount=Decimal('1.00'))
        with self.assertRaises(BookingError):
            complete_rental(self.owner, self.booking.reference, confirmed=True)
        Payment.objects.filter(pk=payment.pk).update(amount=self.booking.total)
        earning = complete_rental(self.owner, self.booking.reference, confirmed=True)
        self.assertEqual(earning.commission, Decimal('15.02'))
        self.assertEqual(earning.partner_amount, Decimal('134.98'))

    def test_owner_post_and_earnings_page_are_scoped(self):
        # completion is a posted action and earnings belong only to the linked shop
        self.returned()
        url = reverse('inventory:partner_complete', args=[self.booking.reference])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url, {}).status_code, 400)
        self.assertEqual(self.client.post(url, {'confirm_completion': 'on'}).status_code, 302)
        self.assertContains(self.client.get(reverse('inventory:partner_earnings')), '135.00')
        self.client.force_login(self.party.shop.owner)
        self.assertNotContains(self.client.get(reverse('inventory:partner_earnings')), self.booking.reference)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('inventory:partner_earnings')).status_code, 403)

    def test_support_is_owned_idempotent_and_changes_no_money(self):
        # a case is an issue record rather than a cancellation or refund instruction
        counts = (Payment.objects.count(), BookingEvent.objects.count(), self.booking.allocations.count())
        key = uuid4()
        case = open_case(self.customer, self.booking.reference, 'Collection question', 'Please clarify the pickup instructions.', key)
        self.assertEqual(case.pk, open_case(self.customer, self.booking.reference, case.subject, case.description, key).pk)
        with self.assertRaises(BookingError):
            open_case(self.customer, self.booking.reference, 'Changed', case.description, key)
        with self.assertRaises((Http404, PermissionDenied)):
            open_case(self.owner, self.booking.reference, 'Foreign', 'Must not see this', uuid4())
        self.assertEqual(counts, (Payment.objects.count(), BookingEvent.objects.count(), self.booking.allocations.count()))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'Confirmed')
        self.assertEqual(SupportCase.objects.count(), 1)

    def test_support_form_ignores_forged_customer_status_and_response(self):
        # only the case subject and description come from the submitted form
        url = reverse('booking_support', args=[self.booking.reference])
        self.assertEqual(self.client.post(url, {'subject': '', 'description': ''}).status_code, 200)
        self.assertFalse(SupportCase.objects.exists())
        data = {'subject': 'Question', 'description': 'Help with pickup', 'request_key': uuid4(),
                'customer': self.owner.pk, 'status': 'Resolved', 'response': 'Forged'}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.client.post(url, data).status_code, 302)
        case = SupportCase.objects.get()
        self.assertEqual((case.booking.customer_id, case.status, case.response), (self.customer.pk, 'Open', ''))
        self.assertContains(self.client.get(url), 'Question')

    def test_support_queue_requires_employee_role_and_is_read_only(self):
        # customers cannot read other cases and the queue has no financial write action
        from django.contrib.auth.models import Group
        from django.contrib.auth import get_user_model
        case = open_case(self.customer, self.booking.reference, 'Pickup issue', 'Please help', uuid4())
        url = reverse('employee_support_list')
        self.assertEqual(self.client.get(url).status_code, 403)
        employee = get_user_model().objects.create_user(username='case-reviewer')
        employee.groups.add(Group.objects.get_or_create(name='Platform employees')[0])
        self.client.force_login(employee)
        self.assertContains(self.client.get(url), case.subject)
        self.assertEqual(self.client.post(url, {'status': 'Resolved'}).status_code, 405)
        case.refresh_from_db()
        self.assertEqual(case.status, 'Open')



class CompletionRaceTests(TransactionTestCase):
    def test_two_connections_create_one_earning_and_completed_event(self):
        # the file-backed database serializes two completion clicks before either reads state
        load_demo_catalogue()
        package = Package.objects.get(title='Movie Night Kit')
        customer = get_user_model().objects.create_user(username='completion-race')
        with patch('django.utils.timezone.localdate', return_value=date(2026, 10, 26)):
            booking = confirm_booking(customer, package.pk, prepare_review(customer, package.pk, '2026-11-05', '2026-11-07', [])['review_token'], accept_terms=True)
        with patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-05T10:00:00+08:00')):
            collect_booking(package.shop.owner, booking.reference, confirmed=True)
            return_kit(package.shop.owner, booking.reference, {a.pk: {'condition': 'Good', 'notes': ''} for a in booking.allocations.all()}, confirmed=True)
        barrier = Barrier(2)
        def attempt(_):
            # each worker gets a genuinely independent database connection
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return complete_rental(package.shop.owner, booking.reference, confirmed=True).pk
            finally:
                connections.close_all()
        with patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-05T10:00:01+08:00')):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(attempt, [0, 1]))
        self.assertEqual(results[0], results[1])
        self.assertEqual(Earning.objects.filter(booking=booking).count(), 1)
        self.assertEqual(BookingEvent.objects.filter(booking=booking, action='Completed').count(), 1)
