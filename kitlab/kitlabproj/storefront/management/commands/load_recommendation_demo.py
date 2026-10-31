from datetime import datetime, time, timedelta
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from inventory.handover import collect_booking, return_kit
from inventory.models import AddOn, Package
from storefront.booking_service import BookingError, confirm_booking, prepare_review, require_customer
from storefront.completion import complete_rental
from storefront.demo_catalogue import expand_demo_extras
from storefront.models import Booking, BookingEvent
from storefront.recommendations import recommend_addons


MARKER = '[fictional ML01 demo history v2]'
CUSTOMERS = {
    'kitlab_demo_customer': ['light', 'disco'],
    'kitlab_demo_customer_1': ['microphone', 'screen', 'cable'],
}


class Command(BaseCommand):
    help = 'Expand six demo kits and add eight labelled fictional profile rentals for two shared demo customers; never reset existing bookings or passwords.'

    def handle(self, *args, **options):
        # keep setup all-or-nothing and stop rather than silently accepting model fallback
        today = timezone.localdate(timezone=ZoneInfo('Asia/Singapore'))
        try:
            with transaction.atomic():
                package = Package.objects.get(title='Presentation Kit', shop__owner__username='kitlab_demo_owner_bright')
                users = {name: require_customer(get_user_model().objects.get(username=name)) for name in CUSTOMERS}
                addons = expand_demo_extras()[package.shop_id]
                created = reused = 0
                for person, (name, choices) in enumerate(CUSTOMERS.items()):
                    for number in range(4):
                        selected = [addons[code] for code in choices]
                        reference = f'DEMO-ML01-V2-{person + 1}-{number + 1}'
                        key = uuid5(NAMESPACE_URL, 'kitlab.demo/ml01/v2/' + reference)
                        existing = Booking.objects.filter(confirmation_key=key).first()
                        if existing:
                            # an existing fixture must still be this customers inspected completed rental
                            self.check_existing(existing, users[name], package, selected, reference, today)
                            reused += 1
                            continue
                        if Booking.objects.filter(reference=reference).exists():
                            raise CommandError('A demo reference already belongs to another record: ' + reference)
                        start = today - timedelta(days=120 - (person * 4 + number) * 4)
                        end = start + timedelta(days=1)
                        booking = self.create_history(users[name], package, selected, key, reference, start, end)
                        self.check_existing(booking, users[name], package, selected, reference, today)
                        created += 1
                # score a normal future quote through the real storefront adapter before committing
                preview = []
                movie = Package.objects.get(title='Movie Night Kit', shop=package.shop)
                for target in [movie, package]:
                    subsets = []
                    for name, user in users.items():
                        start, result = self.find_model_quote(target, user, today)
                        subsets.append({item['addon'].pk for item in result['items']})
                        preview.append((target, name, start, result))
                    if subsets[0] == subsets[1]:
                        raise CommandError('The real model returned the same subset. Inspect its inputs; new demo changes rolled back.')
        except (get_user_model().DoesNotExist, Package.DoesNotExist, AddOn.DoesNotExist, BookingError) as error:
            raise CommandError('Run normal catalogue/account setup first and check available demo stock: ' + str(error)) from error
        self.stdout.write(self.style.SUCCESS(f'Fictional demo history: {created} created, {reused} retained. No passwords changed.'))
        for target, name, start, result in preview:
            titles = ', '.join(item['addon'].name for item in result['items'])
            self.stdout.write(f'{name} / {target.title}: source={result["source"]}; {titles}')
            self.stdout.write(f'/kits/{target.pk}/?start={start.isoformat()}&end={(start + timedelta(days=2)).isoformat()}')
        self.stdout.write('kitlab_demo_customer_2 stays untouched for cold-start testing. Fictional payments/earnings appear in demo finance.')

    def create_history(self, customer, package, addons, key, reference, start, end):
        # the changed clock is confined to this explicit offline fixture command, never a web request
        def instant(day, hour):
            return datetime.combine(day, time(hour), ZoneInfo('Asia/Singapore'))
        with patch('django.utils.timezone.now', return_value=instant(start - timedelta(days=2), 12)):
            review = prepare_review(customer, package.pk, start.isoformat(), end.isoformat(), [addon.pk for addon in addons], confirmation_key=key)
            booking = confirm_booking(customer, package.pk, review['review_token'], accept_terms=True)
            booking.reference = reference
            booking.save(update_fields=['reference'])
        with patch('django.utils.timezone.now', return_value=instant(start, 10)):
            collect_booking(package.shop.owner, reference, confirmed=True)
        with patch('django.utils.timezone.now', return_value=instant(end, 17)):
            inspections = {item.pk: {'condition': 'Good', 'notes': MARKER} for item in booking.allocations.all()}
            return_kit(package.shop.owner, reference, inspections, confirmed=True)
            complete_rental(package.shop.owner, reference, confirmed=True)
        # label every event so the rehearsal cannot be mistaken for real customer activity
        for event in booking.events.all():
            event.note = MARKER + ' ' + event.note
            event.save(update_fields=['note'])
        booking.refresh_from_db()
        return booking

    def check_existing(self, booking, customer, package, addons, reference, today):
        # retries preserve old fixtures instead of moving dates or repairing someone elses edits
        selected = set(booking.lines.filter(kind='AddOn').values_list('addon_id', flat=True))
        event = BookingEvent.objects.filter(booking=booking, action='Completed', note__startswith=MARKER).first()
        if (booking.reference != reference or booking.customer_id != customer.pk or booking.package_id != package.pk
                or booking.status != 'Completed' or booking.end_date >= today or selected != {addon.pk for addon in addons}
                or event is None or event.timestamp >= timezone.now()
                or not hasattr(booking, 'return_record') or not hasattr(booking, 'earning')
                or booking.return_record.inspections.count() != booking.allocations.count()):
            raise CommandError('Demo history differs; inspect it without overwriting: ' + reference)

    def find_model_quote(self, package, user, today):
        # skip occupied future dates while keeping normal stock checks and the actual saved model
        for offset in range(1, 46):
            start = today + timedelta(days=offset)
            result = recommend_addons(package, start, start + timedelta(days=2), [], user)
            if result['items']:
                if result['source'] != 'ranker':
                    raise CommandError('Only fallback is available. Check the trusted model/dependencies; all new demo history rolled back.')
                return start, result
        raise CommandError('No trained-model demo quote available in the next 45 days. Check stock, model dependencies and artifact; all new history rolled back.')
