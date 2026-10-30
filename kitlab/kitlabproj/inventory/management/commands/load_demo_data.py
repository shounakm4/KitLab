# provide the terminal command that loads the fictional demo catalogue
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from inventory.demo_data import load_demo_catalogue


# register the demo loader as a django management command
class Command(BaseCommand):
    help = "Add fictional shops, catalogue, units and a dated stock reservation without resetting existing data."

    # allow a fixed reference date so demo records can be reproduced
    def add_arguments(self, parser):
        parser.add_argument("--anchor-date", type=date.fromisoformat, help="Optional YYYY-MM-DD date for a repeatable demo.")

    # load the fictional examples and print a short summary of what was prepared
    def handle(self, *args, **options):
        try:
            packages, booking = load_demo_catalogue(options["anchor_date"])
        except ValueError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Demo catalogue ready: {len(packages)} kits across 3 shops."))
        self.stdout.write(f"Stock reservation: {booking.start_date} to {booking.end_date} ({booking.status}).")
        self.stdout.write("Movie Night Kit and Presentation Kit share the reserved projector.")
        self.stdout.write("Existing demo records are retained. No usable passwords or payments were created.")
