# create repeatable fictional catalogue and stock examples without resetting real records
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from accounts.demo_accounts import DEMO_OWNERS, rename_legacy_accounts

from storefront.models import Booking
from .models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn, PackageComponent, Shop, UnitAllocation
from .services import check_availability


@transaction.atomic
def load_demo_catalogue(anchor_date=None):
    # use dedicated demo names and leave existing data untouched when run again
    anchor_date = anchor_date or timezone.localdate()
    rename_legacy_accounts()
    definitions = [
        {
            "key": "bright", "name": "Bright Events", "area": "Queenstown",
            "address": "18 Commonwealth Avenue, #02-14, Singapore 149734",
            "types": {"Full HD projector": 1, "Projector screen": 1, "Powered speaker": 2,
                      "Extension cable": 4, "Ambient light": 2, "Wireless microphone": 2},
            "addons": [("Ambient light set", "Ambient light", 2, "10.00"),
                       ("Wireless microphone", "Wireless microphone", 1, "8.00")],
            "kits": [
                ("Movie Night Kit", "Movie night", "40.00", {"Full HD projector": 1, "Projector screen": 1, "Powered speaker": 1, "Extension cable": 2}),
                ("Karaoke Night Kit", "Karaoke", "95.00", {"Powered speaker": 1, "Wireless microphone": 2}),
                ("Presentation Kit", "Presentation", "55.00", {"Full HD projector": 1, "Powered speaker": 1}),
            ],
        },
        {
            "key": "party", "name": "Party Pals", "area": "Bishan",
            "address": "5 Bishan Street 14, #01-02, Singapore 579783",
            "types": {"Party speaker": 3, "Disco light": 2, "Folding table": 4, "Bubble machine": 1},
            "addons": [("Bubble machine", "Bubble machine", 1, "12.00")],
            "kits": [
                ("Birthday Party Kit", "Birthday", "85.00", {"Party speaker": 2, "Disco light": 1, "Folding table": 3}),
                ("Garden Party Kit", "Outdoor", "60.00", {"Folding table": 2, "Disco light": 1}),
            ],
        },
        {
            "key": "sound", "name": "SoundSpace", "area": "Tampines",
            "address": "10 Tampines Central 1, #02-08, Singapore 529536",
            "types": {"PA speaker": 4, "Stage microphone": 4},
            "addons": [("Extra microphone", "Stage microphone", 1, "9.00")],
            "kits": [("Community Event Kit", "Presentation", "70.00", {"PA speaker": 2, "Stage microphone": 2})],
        },
    ]
    packages = []
    for definition in definitions:
        owner, created = get_user_model().objects.get_or_create(username=DEMO_OWNERS[definition["key"]])
        if created:
            # demo browsing needs no password, these accounts cannot sign in until one is set
            owner.set_unusable_password()
            owner.save()
        shop, _ = Shop.objects.get_or_create(owner=owner, defaults={
            "name": definition["name"], "contact": definition["key"] + "@example.test",
            "description": "Fictional local equipment rental shop.",
            "collection_area": definition["area"], "collection_address": definition["address"],
            "approval_status": "Approved",
        })
        types = {}
        for index, (name, stock) in enumerate(definition["types"].items(), start=1):
            equipment_type, _ = EquipmentType.objects.get_or_create(shop=shop, name=name)
            types[name] = equipment_type
            for number in range(1, stock + 1):
                EquipmentUnit.objects.get_or_create(shop=shop, code=f"DEMO-{index:02}-{number:03}", defaults={
                    "equipment_type": equipment_type, "state": "Active",
                })
        addons = []
        for name, type_name, quantity, price in definition["addons"]:
            addon, _ = AddOn.objects.get_or_create(shop=shop, name=name, defaults={
                "equipment_type": types[type_name], "quantity": quantity,
                "price": Decimal(price), "description": "Optional extra for your event.",
            })
            addons.append(addon)
        for title, category, price, contents in definition["kits"]:
            package, created = Package.objects.get_or_create(shop=shop, title=title, defaults={
                "category": category, "price": Decimal(price),
                "description": "A ready-made equipment kit for a small event.",
            })
            if created:
                for type_name, quantity in contents.items():
                    PackageComponent.objects.create(package=package, equipment_type=types[type_name], quantity=quantity)
                for addon in addons:
                    PackageAddOn.objects.create(package=package, addon=addon)
                package.is_published = True
                package.save()
            packages.append(package)

    # an unpublished draft makes it easy to check that guessed urls cannot expose it
    Package.objects.get_or_create(shop=packages[0].shop, title="Draft Garden Kit", defaults={
        "category": "Outdoor", "price": Decimal("60.00"), "description": "Not ready to publish.",
    })
    customer, created = get_user_model().objects.get_or_create(username="customer_demo1")
    if created:
        customer.set_unusable_password()
        customer.save()
    booking = Booking.objects.filter(reference="KITLAB-DEMO-001").first()
    if booking is None:
        package = packages[0]
        start, end = anchor_date + timedelta(days=12), anchor_date + timedelta(days=13)
        availability = check_availability(package, start, end)
        if not availability["available"]:
            raise ValueError("Demo reservation could not be seeded: " + availability["reason"])
        booking = Booking.objects.create(reference="KITLAB-DEMO-001", customer=customer,
            package=package, shop=package.shop, start_date=start, end_date=end)
        for unit_ids in availability["unit_ids_by_type"].values():
            for unit_id in unit_ids:
                UnitAllocation.objects.create(booking=booking, unit_id=unit_id, start_date=start, end_date=end)
    return packages, booking
