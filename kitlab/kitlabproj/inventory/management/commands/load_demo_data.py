from datetime import date

from django.core.management.base import BaseCommand, CommandError

from inventory.demo_data import load_demo_catalogue


class Command(BaseCommand):
    help = "Add fictional shops, catalogue, units and a dated stock reservation without resetting existing data."

    def add_arguments(self, parser):
        parser.add_argument("--anchor-date", type=date.fromisoformat, help="Optional YYYY-MM-DD date for a repeatable demo.")

    def handle(self, *args, **options):
        try:
            packages, booking = load_demo_catalogue(options["anchor_date"])
        except ValueError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Demo catalogue ready: {len(packages)} kits across 3 shops."))
        self.stdout.write(f"Stock reservation: {booking.start_date} to {booking.end_date} ({booking.status}).")
        self.stdout.write("Movie Night Kit and Presentation Kit share the reserved projector.")
        self.stdout.write("Existing demo records are retained. No usable passwords or payments were created.")
