from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connections
from django.test import Client, TransactionTestCase
from django.urls import reverse

from inventory.demo_data import load_demo_catalogue
from inventory.handover import collect_booking
from inventory.models import Package
from inventory.services import check_availability
from storefront.booking_service import BookingError, confirm_booking, prepare_review
from storefront.cancellation_service import cancel_booking, cancellation_options
from storefront.models import Booking, BookingEvent, Earning, Refund, SupportCase
from storefront.support_service import open_case, resolve_case
from storefront.tests.base import CatalogueTestCase
from ..access import PLATFORM_EMPLOYEES


class PartnerCancellationTests(CatalogueTestCase):
    def setUp(self):
        # start with a paid future purchase and its shop partner at the customer cutoff
        super().setUp()
        self.customer = self.reservation.customer
        self.booking = confirm_booking(self.customer, self.movie.pk,
            prepare_review(self.customer, self.movie.pk, '2026-11-05', '2026-11-07', [self.light.pk])['review_token'], accept_terms=True)
        self.partner = self.movie.shop.owner
        self.url = reverse('inventory:partner_booking_cancel', args=[self.booking.reference])
        clock = patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-05T10:00:00+08:00'))
        clock.start()
        self.addCleanup(clock.stop)
        self.client.force_login(self.partner)

    def cancel(self, **kwargs):
        # use the shared cancellation operation with an explicit partner business reason
        return cancel_booking(self.partner, self.booking.reference, confirm_cancellation=True,
                              partner_reason=kwargs.get('reason', 'Customer did not arrive for collection.'))

    def test_after_cutoff_full_refund_records_actor_reason_and_releases_stock(self):
        # partner permission changes the cutoff policy, never the accepted refund amount
        self.assertFalse(cancellation_options(self.booking)['allowed'])
        self.assertTrue(cancellation_options(self.booking, partner=True)['allowed'])
        units = list(self.booking.allocations.values_list('unit_id', flat=True))
        self.cancel()
        refund = Refund.objects.get()
        self.assertEqual((refund.amount, refund.performed_by_id), (Decimal('150.00'), self.partner.pk))
        self.assertEqual(refund.reason, 'Customer did not arrive for collection.')
        self.assertEqual(self.booking.events.get(action='Cancelled').performed_by, self.partner)
        self.assertTrue(check_availability(self.movie, self.booking.start_date, self.booking.end_date, [self.light])['available'])
        self.assertEqual(list(self.booking.allocations.values_list('unit_id', flat=True)), units)
        self.assertFalse(Earning.objects.exists())

    def test_repeat_keeps_one_refund_and_original_reason(self):
        # another click returns the completed cancellation without rewriting its evidence
        self.cancel()
        self.cancel(reason='A later retry must not replace the recorded reason.')
        self.assertEqual(Refund.objects.count(), 1)
        self.assertEqual(self.booking.events.filter(action='Cancelled').count(), 1)
        self.assertEqual(Refund.objects.get().reason, 'Customer did not arrive for collection.')

    def test_customer_owner_and_inactive_employee_cannot_use_employee_policy(self):
        # the service rechecks authority even when called without the employee view
        employee = get_user_model().objects.create_user("blocked-refund-employee")
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        for user in [self.customer, employee]:
            with self.assertRaises(PermissionDenied):
                cancel_booking(user, self.booking.reference, True, partner_reason='Forged reason')
        self.partner.is_active = False
        self.partner.save()
        with self.assertRaises(PermissionDenied):
            self.cancel()
        self.assertFalse(Refund.objects.exists())

    def test_consent_reason_and_uncollected_state_are_required(self):
        # missing fields and collected/completed states cannot cause a refund
        with self.assertRaises(BookingError):
            cancel_booking(self.partner, self.booking.reference, partner_reason='No-show')
        for reason in ['', '   ', 'x' * 201]:
            with self.assertRaises(BookingError):
                self.cancel(reason=reason)
        for state in ['Collected', 'Completed']:
            Booking.objects.filter(pk=self.booking.pk).update(status=state)
            with self.assertRaises(BookingError):
                self.cancel()
        self.assertFalse(Refund.objects.exists())

    def test_broken_payment_and_failed_event_leave_no_partial_cancellation(self):
        # failures keep the confirmed rental and its reservations without a refund
        payment = self.booking.payments.get()
        type(payment).objects.filter(pk=payment.pk).update(amount=Decimal('1.00'))
        with self.assertRaises(BookingError):
            self.cancel()
        type(payment).objects.filter(pk=payment.pk).update(amount=payment.amount)
        with patch('storefront.cancellation_service.BookingEvent.objects.create', side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError):
                self.cancel()
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'Confirmed')
        self.assertIsNone(self.booking.cancelled_at)
        self.assertFalse(Refund.objects.exists())

    def test_review_and_forged_amount_use_saved_terms(self):
        # get is read-only and posted amount/customer fields cannot redirect the refund
        self.assertContains(self.client.get(self.url), '150.00')
        self.assertFalse(Refund.objects.exists())
        response = self.client.post(self.url, {'reason': 'Shop cannot fulfil the rental.', 'confirm_cancellation': 'on',
                                             'amount': '0.01', 'customer': self.partner.pk})
        self.assertRedirects(response, reverse('inventory:partner_packing', args=[self.booking.reference]))
        self.assertEqual(Refund.objects.get().amount, Decimal('150.00'))

    def test_employee_and_foreign_shop_cannot_approve_refunds(self):
        from django.http import Http404
        from inventory.models import Shop
        employee = get_user_model().objects.create_user('refund-readonly-employee')
        employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
        self.client.force_login(employee)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        legacy = reverse('employee_booking_cancel', args=[self.booking.reference])
        self.assertEqual(self.client.post(legacy, {'reason': 'Forged', 'confirm_cancellation': 'on'}).status_code, 403)
        with self.assertRaises(PermissionDenied):
            cancel_booking(employee, self.booking.reference, True, partner_reason='Forged')
        foreign = Shop.objects.exclude(owner=self.partner).first().owner
        self.client.force_login(foreign)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, {'reason': 'Forged', 'confirm_cancellation': 'on'}).status_code, 404)
        with self.assertRaises(Http404):
            cancel_booking(foreign, self.booking.reference, True, partner_reason='Forged')
        self.assertFalse(Refund.objects.exists())

    def test_pages_require_employee_and_csrf(self):
        # direct urls and a forged browser submission still need the trusted role and csrf token
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {}).status_code, 403)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.partner)
        self.assertEqual(client.post(self.url, {'reason': 'No-show', 'confirm_cancellation': 'on'}).status_code, 403)
        self.assertFalse(Refund.objects.exists())

    def test_support_resolution_and_cancellation_are_separate_operations(self):
        # resolving support changes no money; cancellation does not silently close another case
        from uuid import uuid4
        case = open_case(self.customer, self.booking.reference, {'request_key': uuid4(), 'subject': 'Pickup issue', 'description': 'Please help.'})
        resolve_case(self.booking.shop.owner, case.pk, 'Collection instructions explained.')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'Confirmed')
        self.assertFalse(Refund.objects.exists())
        second = open_case(self.customer, self.booking.reference, {'request_key': uuid4(), 'subject': 'No collection', 'description': 'Please cancel.'})
        self.cancel()
        second.refresh_from_db()
        self.assertEqual(second.status, 'Open')
        self.client.force_login(self.booking.shop.owner)
        detail = self.client.get(reverse('inventory:partner_support_detail', args=[second.pk]))
        self.assertContains(detail, 'No collection', status_code=200)
        self.assertNotContains(detail, 'Collected or completed rentals receive')
        self.client.force_login(self.customer)
        response = self.client.get(reverse('support_detail', args=[self.booking.reference, case.pk]))
        self.assertContains(response, 'Collection instructions explained.')

    def test_employee_refund_model_needs_reason_and_rejects_partial_amount(self):
        # the model rejects a default customer reason for an employee reversal
        Booking.objects.filter(pk=self.booking.pk).update(status='Cancelled')
        self.booking.refresh_from_db()
        payment = self.booking.payments.get()
        with self.assertRaises(ValidationError):
            Refund.objects.create(payment=payment, amount=payment.amount, performed_by=self.partner)
        with self.assertRaises(ValidationError):
            Refund.objects.create(payment=payment, amount=Decimal('1.00'), performed_by=self.partner, reason='No-show')
        self.assertFalse(Refund.objects.exists())


class PartnerCancellationRaceTests(TransactionTestCase):
    def run_race(self, collection=False):
        # separate connections compete for the same confirmed booking under sqlite immediate locking
        load_demo_catalogue()
        package = Package.objects.get(title='Movie Night Kit')
        customer = get_user_model().objects.create_user('employee-race-customer')
        employee = package.shop.owner
        with patch('django.utils.timezone.localdate', return_value=date(2026, 10, 26)):
            booking = confirm_booking(customer, package.pk,
                prepare_review(customer, package.pk, '2026-11-05', '2026-11-07', [])['review_token'], accept_terms=True)
        start = Barrier(2)
        def act(index):
            # read state only after both requests reach their independent write transactions
            close_old_connections()
            try:
                start.wait(timeout=10)
                if collection and index == 1:
                    collect_booking(package.shop.owner, booking.reference, confirmed=True)
                else:
                    cancel_booking(employee, booking.reference, True, partner_reason='Fulfilment issue')
                return True
            except BookingError:
                return False
            finally:
                connections.close_all()
        with patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-05T10:00:00+08:00')):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(act, [0, 1]))
        self.assertTrue(any(results))
        booking.refresh_from_db()
        self.assertEqual(Refund.objects.count(), 1 if booking.status == 'Cancelled' else 0)
        self.assertEqual(BookingEvent.objects.filter(action='Cancelled').count(), 1 if booking.status == 'Cancelled' else 0)
        self.assertEqual(booking.events.filter(action='Collected').count(), 1 if booking.status == 'Collected' else 0)
        self.assertFalse(Earning.objects.exists())
        return booking

    def test_two_employees_record_one_refund(self):
        # duplicate employee cancellations share one refund and one cancellation event
        self.assertEqual(self.run_race().status, 'Cancelled')

    def test_collection_and_cancellation_cannot_both_succeed(self):
        # a collected rental is never refunded and a cancelled rental is never handed over
        self.assertIn(self.run_race(collection=True).status, ['Collected', 'Cancelled'])
