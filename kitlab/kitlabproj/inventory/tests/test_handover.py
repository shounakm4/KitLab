# check handover with fictional records and isolated test data
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connections
from django.http import Http404
from django.test import Client, TransactionTestCase
from django.urls import reverse

from storefront.booking_service import BookingError, confirm_booking, prepare_review
from storefront.extension_service import confirm_extension, prepare_extension_review, extension_options
from storefront.models import Booking, BookingEvent, Payment
from storefront.oversight import booking_attention, booking_money
from storefront.tests.base import CatalogueTestCase
from ..demo_data import load_demo_catalogue
from ..handover import collect_booking, collection_options, return_kit
from ..models import KitReturn, Package, UnitInspection
from ..preparation import check_extension_availability, packing_details
from ..rental_status import units_with_rental_status
from ..services import allocation_is_overdue, check_availability


class HandoverTests(CatalogueTestCase):
    # make one real purchase and sign in as its shop owner
    def setUp(self):
        super().setUp()
        self.booking = confirm_booking(self.reservation.customer, self.movie.pk,
            prepare_review(self.reservation.customer, self.movie.pk, '2026-11-05', '2026-11-07', [self.light.pk])['review_token'],
            accept_terms=True)
        self.owner = self.movie.shop.owner
        self.client.force_login(self.owner)
        self.collect_url = reverse('inventory:partner_collect', args=[self.booking.reference])
        self.return_url = reverse('inventory:partner_return', args=[self.booking.reference])
        self.packing_url = reverse('inventory:partner_packing', args=[self.booking.reference])
        self.clock = patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-05T10:00:00+08:00'))
        self.clock.start()
        self.addCleanup(self.clock.stop)

    # collect the test kit and reload its saved state
    def collect(self):
        result = collect_booking(self.owner, self.booking.reference, confirmed=True)
        self.booking.refresh_from_db()
        return result

    # prepare a good inspection for every allocated item
    def inspections(self):
        return {a.pk: {'condition': 'Good', 'notes': ''} for a in self.booking.allocations.all()}

    # submit one whole-kit return through the business service
    def return_all(self, data=None):
        return return_kit(self.owner, self.booking.reference, self.inspections() if data is None else data, confirmed=True)

    # build the same fields that the return page submits
    def post_data(self, inspections=None):
        data = {'confirm_return': 'on'}
        for pk, result in (self.inspections() if inspections is None else inspections).items():
            data[f'condition_{pk}'] = result['condition']
            data[f'notes_{pk}'] = result['notes']
        return data

    # check that repeat handover does not duplicate history or change money
    def test_collect_records_owner_time_once_and_does_not_change_allocations_or_money(self):
        before = list(self.booking.allocations.values_list('pk', 'unit_id', 'start_date', 'end_date'))
        self.collect()
        self.collect()
        self.assertEqual(self.booking.status, 'Collected')
        event = self.booking.events.get(action='Collected')
        self.assertEqual(event.performed_by, self.owner)
        self.assertEqual(event.timestamp, datetime.fromisoformat('2026-11-05T10:00:00+08:00'))
        self.assertEqual(before, list(self.booking.allocations.values_list('pk', 'unit_id', 'start_date', 'end_date')))
        self.assertEqual(self.booking.payments.count(), 1)

    # check both time boundaries using singapore and utc times
    def test_collection_window_boundaries_and_timezone(self):
        for moment, allowed in [('2026-11-05T08:59:59+08:00', False), ('2026-11-05T01:00:00+00:00', True),
                ('2026-11-07T18:00:00+08:00', True), ('2026-11-07T18:00:01+08:00', False)]:
            self.assertEqual(collection_options(self.booking, datetime.fromisoformat(moment))['allowed'], allowed)

    # reject invalid states and missing handover confirmation
    def test_wrong_state_and_missing_consent_cannot_collect(self):
        with self.assertRaises(BookingError):
            collect_booking(self.owner, self.booking.reference)
        for state in ['Cancelled', 'Completed', 'Collected']:
            Booking.objects.filter(pk=self.booking.pk).update(status=state)
            with self.assertRaises(BookingError):
                collect_booking(self.owner, self.booking.reference, confirmed=True)
        self.assertFalse(self.booking.events.filter(action='Collected').exists())

    # block equipment that is unusable, missing or still physically out
    def test_collection_blocks_maintenance_missing_allocations_and_outstanding_units(self):
        unit = self.booking.allocations.first().unit
        unit.state = 'Maintenance'
        unit.save()
        with self.assertRaises(BookingError): self.collect()
        unit.state = 'Active'
        unit.save()
        # no date overlap or overdue hold yet, but physically it is still with another customer
        old = self.book_unit(unit, date(2026, 11, 1), date(2026, 11, 4), 'OUT', 'Collected')
        with self.assertRaises(BookingError): self.collect()
        old.booking.status = 'Completed'
        old.booking.save()
        self.booking.allocations.first().delete()
        with self.assertRaises(BookingError): self.collect()
        self.assertFalse(self.booking.events.filter(action='Collected').exists())

    # keep each inspection and leave financial completion for day 8
    def test_whole_return_records_each_unit_owner_and_time_without_completing_or_repricing(self):
        self.collect()
        before = (self.booking.total, self.booking.end_date)
        record = self.return_all()
        self.booking.refresh_from_db()
        self.assertEqual(record.inspections.count(), self.booking.allocations.count())
        self.assertEqual(record.performed_by, self.owner)
        self.assertEqual(self.booking.status, 'Collected')
        self.assertEqual((self.booking.total, self.booking.end_date), before)
        self.assertEqual(self.booking.payments.count(), 1)
        self.assertContains(self.client.get(self.packing_url), 'Returned — awaiting completion')
        self.assertEqual(self.booking.events.filter(action='Returned').count(), 1)

    # reject an incomplete kit return without saving any inspection
    def test_missing_unit_or_consent_or_invalid_state_saves_nothing(self):
        with self.assertRaises(BookingError): self.return_all()
        self.collect()
        with self.assertRaises(BookingError):
            return_kit(self.owner, self.booking.reference, self.inspections())
        data = self.inspections()
        data.pop(next(iter(data)))
        with self.assertRaises(BookingError): self.return_all(data)
        self.assertEqual(KitReturn.objects.count(), 0)
        self.assertEqual(UnitInspection.objects.count(), 0)

    # deleting a reservation row must not turn a physically incomplete kit into a full return
    def test_missing_allocation_after_collection_blocks_whole_return(self):
        self.collect()
        self.booking.allocations.first().delete()
        with self.assertRaisesMessage(BookingError, "accepted equipment requirements"):
            self.return_all()
        self.assertFalse(KitReturn.objects.exists())
        self.assertFalse(UnitInspection.objects.exists())
        self.assertFalse(self.booking.events.filter(action="Returned").exists())

    # reject changed reservation dates without saving any inspection or damage
    def test_changed_allocation_dates_after_collection_block_return(self):
        self.collect()
        self.booking.allocations.update(end_date=date(2026, 11, 8))
        with self.assertRaisesMessage(BookingError, "Allocation dates"):
            self.return_all()
        self.assertFalse(KitReturn.objects.exists())
        self.assertFalse(UnitInspection.objects.exists())

    # record damage safely and warn future bookings without removing them
    def test_damage_requires_notes_and_sets_maintenance_preserving_future_booking(self):
        self.collect()
        data = self.inspections()
        pk = next(iter(data))
        data[pk] = {'condition': 'Damaged', 'notes': ''}
        with self.assertRaises(BookingError): self.return_all(data)
        self.assertFalse(KitReturn.objects.exists())
        allocation = self.booking.allocations.get(pk=pk)
        future = self.book_unit(allocation.unit, date(2026, 11, 8), date(2026, 11, 9), 'FUTURE').booking
        data[pk]['notes'] = '<script>broken casing</script>'
        self.return_all(data)
        allocation.unit.refresh_from_db()
        self.assertEqual(allocation.unit.state, 'Maintenance')
        self.assertTrue(any('Maintenance' in reason for reason in packing_details(future)['issues']))
        self.assertTrue(future.allocations.exists())
        self.assertContains(self.client.get(self.packing_url), '&lt;script&gt;broken casing&lt;/script&gt;')
        self.assertNotContains(self.client.get(self.packing_url), 'Needs attention')

    # allow safe retries while protecting the original inspection
    def test_identical_retry_is_safe_but_different_inspection_cannot_overwrite(self):
        self.collect()
        record = self.return_all()
        self.assertEqual(self.return_all().pk, record.pk)
        data = self.inspections()
        data[next(iter(data))]['notes'] = 'Changed'
        with self.assertRaises(BookingError): self.return_all(data)
        self.assertEqual(KitReturn.objects.count(), 1)
        self.assertEqual(self.booking.events.filter(action='Returned').count(), 1)

    # undo collection if its history cannot be saved
    def test_collection_event_failure_rolls_back_state(self):
        with patch('inventory.handover.BookingEvent.objects.create', side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError): self.collect()
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'Confirmed')

    # undo all return records and damage changes on failure
    def test_return_event_failure_rolls_back_inspections_and_damage(self):
        self.collect()
        data = self.inspections()
        pk = next(iter(data))
        data[pk] = {'condition': 'Damaged', 'notes': 'Cracked'}
        with patch('inventory.handover.BookingEvent.objects.create', side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError): self.return_all(data)
        self.assertFalse(KitReturn.objects.exists())
        self.assertFalse(UnitInspection.objects.exists())
        self.assertEqual(self.booking.allocations.get(pk=pk).unit.state, 'Active')

    # keep booked days reserved but stop overdue holds after a return
    def test_early_return_retains_interval_and_late_return_releases_overdue_hold(self):
        self.collect()
        self.return_all()
        self.assertFalse(check_availability(self.movie, date(2026, 11, 7), date(2026, 11, 7))['available'])
        self.assertTrue(check_availability(self.movie, date(2026, 11, 10), date(2026, 11, 11))['available'])
        self.booking.refresh_from_db()
        with patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-20T12:00:00+08:00')):
            self.assertFalse(allocation_is_overdue(self.booking.allocations.first()))
            self.assertTrue(check_availability(self.movie, date(2026, 11, 21), date(2026, 11, 22))['available'])

    # reject extension reviews after the equipment has come back
    def test_returned_booking_cannot_extend_even_with_previously_reviewed_token(self):
        self.collect()
        Booking.objects.filter(pk=self.reservation.pk).update(status='Cancelled')
        token = prepare_extension_review(self.booking.customer, self.booking.reference, '2026-11-08')['review_token']
        self.return_all()
        self.booking.refresh_from_db()
        self.assertFalse(extension_options(self.booking)['allowed'])
        self.assertFalse(check_extension_availability(self.booking, date(2026, 11, 8))['available'])
        with self.assertRaises(BookingError):
            confirm_extension(self.booking.customer, self.booking.reference, token, accept_charge=True)
        self.assertEqual(self.booking.payments.count(), 1)

    # keep extensions, returned status and employee attention consistent
    def test_extended_kit_return_preserves_latest_dates_and_employee_completion_warning(self):
        self.collect()
        Booking.objects.filter(pk=self.reservation.pk).update(status='Cancelled')
        token = prepare_extension_review(self.booking.customer, self.booking.reference, '2026-11-09')['review_token']
        confirm_extension(self.booking.customer, self.booking.reference, token, accept_charge=True)
        self.booking.refresh_from_db()
        self.return_all()
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.end_date, date(2026, 11, 9))
        self.assertEqual(self.booking.total, self.booking.daily_charge * 5)
        self.assertEqual(set(self.booking.allocations.values_list('end_date', flat=True)), {date(2026, 11, 9)})
        flags = booking_attention(self.booking, booking_money(self.booking), datetime.fromisoformat('2026-11-20T18:00:00+08:00'))
        self.assertFalse(flags['overdue'])
        self.assertIn('Whole kit returned; completion and earnings are pending.', flags['reasons'])
        self.client.force_login(self.booking.customer)
        response = self.client.get(reverse('booking_detail', args=[self.booking.reference]))
        self.assertContains(response, 'Returned — awaiting completion')
        self.assertNotContains(response, 'Extend rental</a>')

    # reject foreign owners, unsafe posts and invalid request methods
    def test_ownership_and_csrf_and_method_enforcement(self):
        self.assertEqual(self.client.get(self.collect_url).status_code, 405)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(self.collect_url, {'confirm_handover': 'on'}).status_code, 403)
        self.assertEqual(csrf.post(self.return_url, self.post_data()).status_code, 403)
        for user in [self.party.shop.owner, self.booking.customer]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.return_url).status_code, 404)
            self.assertEqual(self.client.post(self.collect_url, {'confirm_handover': 'on'}).status_code, 404)
            with self.assertRaises(Http404): collect_booking(user, self.booking.reference, confirmed=True)
        self.client.logout()
        self.assertEqual(self.client.get(self.return_url).status_code, 302)

    # exercise the real views and reject missing inspection fields
    def test_http_flow_validates_all_fields_and_ignores_browser_status_actor_price(self):
        self.assertEqual(self.client.get(self.return_url).status_code, 400)
        self.assertEqual(self.client.post(self.collect_url).status_code, 400)
        self.assertEqual(self.client.post(self.collect_url, {'confirm_handover': 'on', 'status': 'Completed'}).status_code, 302)
        self.assertEqual(self.client.get(self.return_url).status_code, 200)
        data = self.post_data()
        data.pop(next(k for k in data if k.startswith('condition_')))
        self.assertEqual(self.client.post(self.return_url, data).status_code, 400)
        data = self.post_data()
        data.update(status='Completed', performed_by=self.booking.customer.pk, total='0')
        self.assertEqual(self.client.post(self.return_url, data).status_code, 302)
        self.assertEqual(self.client.post(self.return_url, data).status_code, 302)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.return_record.performed_by, self.owner)
        self.assertEqual(self.booking.status, 'Collected')

    # trace each calculated label through the rental lifecycle
    def test_derived_status_tracks_future_reservation_rental_return_and_overdue(self):
        # read calculated activity labels for only this bookings allocated units
        def assigned(moment):
            units = units_with_rental_status(self.movie.shop, datetime.fromisoformat(moment))
            ids = set(self.booking.allocations.values_list('unit_id', flat=True))
            return [unit for unit in units if unit.pk in ids]
        self.assertEqual({u.rental_status for u in assigned('2026-11-01T10:00:00+08:00')}, {'Reserved'})
        self.collect()
        self.assertEqual({u.rental_status for u in assigned('2026-11-05T10:00:00+08:00')}, {'Rented'})
        self.assertTrue(all(u.rental_overdue for u in assigned('2026-11-07T18:00:01+08:00')))
        self.assertFalse(any(u.rental_overdue for u in assigned('2026-11-07T18:00:00+08:00')))
        self.return_all()
        self.assertEqual({u.rental_status for u in assigned('2026-11-06T10:00:00+08:00')}, {'Reserved'})
        self.assertEqual({u.rental_status for u in assigned('2026-11-20T10:00:00+08:00')}, {'Available'})

    # keep condition separate and ignore cancelled reservations
    def test_condition_and_rental_status_are_separate_and_cancelled_reservations_ignored(self):
        Booking.objects.filter(pk=self.booking.pk).update(status='Cancelled')
        unit = self.booking.allocations.first().unit
        unit.state = 'Maintenance'
        unit.save()
        units = {u.pk: u for u in units_with_rental_status(self.movie.shop)}
        self.assertEqual(units[unit.pk].rental_status, 'Unavailable')
        self.assertEqual(units[unit.pk].state, 'Maintenance')
        self.assertContains(self.client.get(reverse('inventory:dashboard')), 'Rental activity')


class HandoverRaceTests(TransactionTestCase):
    # race separate database connections and keep one result per action
    def test_independent_connections_cannot_duplicate_collection_or_return(self):
        load_demo_catalogue(date(2026, 10, 27))
        movie = Package.objects.get(title='Movie Night Kit')
        customer = get_user_model().objects.create_user(username='handover-race')
        with patch('django.utils.timezone.localdate', return_value=date(2026, 10, 26)):
            booking = confirm_booking(customer, movie.pk, prepare_review(customer, movie.pk,
                '2026-11-05', '2026-11-07', [])['review_token'], accept_terms=True)
        owner = movie.shop.owner
        data = {a.pk: {'condition': 'Good', 'notes': ''} for a in booking.allocations.all()}
        for returning in [False, True]:
            barrier = Barrier(2)
            # run one competing request with its own database connection
            def attempt(_):
                close_old_connections()
                try:
                    barrier.wait(timeout=10)
                    if returning:
                        return return_kit(owner, booking.reference, data, confirmed=True).pk
                    return collect_booking(owner, booking.reference, confirmed=True).pk
                finally:
                    connections.close_all()
            with patch('django.utils.timezone.now', return_value=datetime.fromisoformat('2026-11-05T10:00:00+08:00')):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(attempt, [0, 1]))
            self.assertEqual(results[0], results[1])
        self.assertEqual(booking.events.filter(action='Collected').count(), 1)
        self.assertEqual(booking.events.filter(action='Returned').count(), 1)
        self.assertEqual(KitReturn.objects.count(), 1)
        self.assertEqual(UnitInspection.objects.count(), booking.allocations.count())
        self.assertEqual(Payment.objects.count(), 1)
