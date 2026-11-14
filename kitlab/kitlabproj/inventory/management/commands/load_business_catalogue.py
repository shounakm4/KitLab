# import the fictional training catalogue as bookable website records, not rental history
import csv
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.demo_accounts import DEMO_PASSWORD
from inventory.models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn, PackageComponent, Shop


# reviewed copy of the fictional catalogue tables, kept inside the Django project
DATA_DIR = Path(__file__).resolve().parents[3] / "demo_data" / "catalogue"
TABLES = ["businesses", "equipment_types", "packages", "package_components", "addons", "package_addons"]
NAMES_FILE = DATA_DIR / "business_names.csv"
KIT_NAMES = {
    "Outdoor": "Outdoor Gathering Kit", "Movie night": "Backyard Cinema Kit",
    "Birthday": "Birthday Celebration Kit", "Presentation": "Presentation Essential Kit",
    "Karaoke": "Sing Along Party Kit", "Workshop": "Workshop Starter Kit",
}


def read_catalogue():
    # verify the bundled catalogue before creating any accounts or stock
    manifest = json.loads((DATA_DIR / "manifest.json").read_text())
    if manifest.get("fictional") is not True or manifest.get("dataset_version") != "ml01-raw-v1":
        raise ValueError("Expected the bundled fictional ML01 dataset.")
    tables = {}
    for name in TABLES:
        content = (DATA_DIR / f"{name}.csv").read_bytes()
        expected = manifest["tables"][name]
        if hashlib.sha256(content).hexdigest() != expected["sha256"]:
            raise ValueError(f"{name}.csv differs from its manifest. Restore the reviewed source file.")
        tables[name] = list(csv.DictReader(io.StringIO(content.decode("utf-8"))))
        if len(tables[name]) != expected["rows"]:
            raise ValueError(f"Unexpected row count in {name}.csv.")
    if len(tables["businesses"]) != 30:
        raise ValueError("Expected exactly 30 fictional businesses.")
    return tables


class Command(BaseCommand):
    help = "Import 30 fictional businesses, 120 kits, 300 extras and physical stock; retain existing businesses on retry."

    def add_arguments(self, parser):
        # changing display labels on an existing catalogue requires an explicit request
        parser.add_argument("--refresh-names", action="store_true", help="Update imported shop names, addresses and known kit titles; preserve accepted booking snapshots.")

    def handle(self, *args, **options):
        # all new shops succeed together; a bad row or name collision leaves no partial import
        try:
            tables = read_catalogue()
            with NAMES_FILE.open() as stream:
                names = {row["business_id"]: row for row in csv.DictReader(stream)}
            if set(names) != {row["business_id"] for row in tables["businesses"]}:
                raise ValueError("Display names must cover the 30 source businesses exactly.")
            with transaction.atomic():
                counts = self.import_catalogue(tables, names, options.get("refresh_names", False))
        except (OSError, ValueError, KeyError, ValidationError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(
            f"Business catalogue ready: {counts['created']} created, {counts['retained']} retained; "
            f"{counts['kits']} kits, {counts['extras']} extras and {counts['units']} units added."))
        self.stdout.write("New owners: business_demo01 to business_demo30; password: password.")
        if options.get("refresh_names"):
            self.stdout.write("Requested display-name refresh completed; accepted booking names and addresses retained.")
        else:
            self.stdout.write("Existing imported shops are skipped, preserving edits, passwords, stock states and bookings.")
        self.stdout.write("Training customers/bookings/payments were not imported. No model training occurred.")

    def import_catalogue(self, tables, names, refresh_names=False):
        # source ids stay in local dictionaries; django assigns its own database primary keys
        users = get_user_model()
        counts = {"created": 0, "retained": 0, "kits": 0, "extras": 0, "units": 0}
        for business in tables["businesses"]:
            business_id = business["business_id"]
            display = names[business_id]
            number = int(business_id.removeprefix("B"))
            if not 1 <= number <= 30 or business_id != f"B{number:03}":
                raise ValueError("Unexpected business identity: " + business_id)
            username = f"business_demo{number:02}"
            email = f"ml01-{business_id.lower()}@example.test"
            owner = users.objects.filter(username=username).first()
            if owner:
                # never attach the catalogue to an unrelated existing account or reset an imported shop
                if (owner.email != email or not owner.is_active or owner.is_staff or owner.is_superuser
                        or owner.groups.exists() or not Shop.objects.filter(owner=owner).exists()):
                    raise ValueError(f"{username} already exists outside this imported catalogue. No records changed.")
                counts["retained"] += 1
                if refresh_names:
                    self.refresh_names(owner.shop, business_id, display, tables)
                continue
            owner = users.objects.create(username=username, email=email, password=make_password(DEMO_PASSWORD))
            shop = Shop(owner=owner, name=display["name"], contact=email,
                description="Fictional equipment rental business for coursework demonstrations.",
                collection_address=display["collection_address"],
                collection_area=business["collection_area"], approval_status=business["approval_status"])
            shop.full_clean()
            shop.save()
            types = {}
            for row in tables["equipment_types"]:
                if row["business_id"] != business_id:
                    continue
                equipment = EquipmentType.objects.create(shop=shop, name=row["name"],
                    description="Fictional rental equipment.")
                types[row["equipment_type_id"]] = equipment
                quantity = int(row["stock_quantity"])
                if quantity < 1:
                    raise ValueError("Physical stock must be positive.")
                for unit in range(1, quantity + 1):
                    EquipmentUnit.objects.create(shop=shop, equipment_type=equipment,
                        code=f"{row['equipment_type_id']}-{unit:03}", state="Active",
                        notes="Fictional CSV catalogue stock.")
                counts["units"] += quantity
            packages = {}
            for row in tables["packages"]:
                if row["business_id"] == business_id:
                    packages[row["package_id"]] = Package.objects.create(shop=shop, title=KIT_NAMES[row["category"]],
                        category=row["category"], price=Decimal(row["daily_price"]),
                        description="A fictional ready-made equipment kit with optional same-shop extras.")
            for row in tables["package_components"]:
                if row["package_id"] in packages:
                    PackageComponent.objects.create(package=packages[row["package_id"]],
                        equipment_type=types[row["equipment_type_id"]], quantity=int(row["quantity"]))
            extras = {}
            for row in tables["addons"]:
                if row["business_id"] == business_id:
                    extras[row["addon_id"]] = AddOn.objects.create(shop=shop,
                        equipment_type=types[row["equipment_type_id"]], name=row["name"],
                        quantity=int(row["quantity"]), price=Decimal(row["daily_price"]),
                        is_active=row["is_active"] == "1", description="Optional fictional rental extra.")
            for row in tables["package_addons"]:
                if row["package_id"] in packages:
                    PackageAddOn.objects.create(package=packages[row["package_id"]], addon=extras[row["addon_id"]])
            # publish only after components and same-shop extras have passed model validation
            for row in tables["packages"]:
                if row["package_id"] in packages:
                    package = packages[row["package_id"]]
                    package.is_published = row["is_published"] == "1"
                    package.save(update_fields=["is_published"])
            counts["created"] += 1
            counts["kits"] += len(packages)
            counts["extras"] += len(extras)
        return counts

    def refresh_names(self, shop, business_id, display, tables):
        # update live display fields only; accepted booking snapshots and all linked ids remain intact
        shop.name = display["name"]
        shop.collection_address = display["collection_address"]
        shop.full_clean()
        shop.save(update_fields=["name", "collection_address"])
        for row in tables["packages"]:
            if row["business_id"] != business_id:
                continue
            title = KIT_NAMES[row["category"]]
            previous = "Presentation Essentials Kit" if row["category"] == "Presentation" else title
            matches = shop.packages.filter(title__in=[row["title"], title,
                f"{display['brand']} {title}", f"{display['brand']} {previous}"])
            if matches.count() > 1:
                raise ValueError(f"Ambiguous kit titles in {shop.name}; no names changed.")
            # custom titles are left alone because there is no reliable source-id mapping for them
            matches.update(title=title)
