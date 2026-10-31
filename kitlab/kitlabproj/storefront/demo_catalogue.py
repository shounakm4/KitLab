from decimal import Decimal

from inventory.models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn
from .ml_ranker import equipment_code


# use the saved models existing vocabulary so demo expansion needs no retraining
EXTRAS = {
    'projector': ('Full HD projector', 'Extra projector', '24.00'),
    'screen': ('Projector screen', 'Projection screen', '12.00'),
    'speaker': ('Powered speaker', 'Extra speaker', '15.00'),
    'cable': ('Extension cable', 'Power extension cable', '3.00'),
    'light': ('Ambient light', 'Ambient lighting', '6.00'),
    'microphone': ('Wireless microphone', 'Wireless microphone', '8.00'),
    'table': ('Folding table', 'Extra folding table', '9.00'),
    'chair': ('Folding chair', 'Extra folding chair', '2.00'),
    'canopy': ('Portable canopy', 'Portable canopy', '20.00'),
    'fan': ('Portable fan', 'Portable fan', '7.00'),
    'disco': ('Disco light', 'Disco lighting', '8.00'),
    'bubble': ('Bubble machine', 'Bubble machine', '10.00'),
}
POOLS = {
    'Movie night': ['light', 'microphone', 'chair', 'fan', 'table', 'disco', 'bubble', 'canopy'],
    'Presentation': ['microphone', 'screen', 'cable', 'light', 'disco', 'table', 'chair', 'fan', 'canopy'],
    'Karaoke': ['light', 'disco', 'bubble', 'table', 'chair', 'fan', 'screen', 'cable'],
    'Birthday': ['light', 'microphone', 'chair', 'fan', 'bubble', 'canopy', 'screen', 'cable'],
    'Outdoor': ['chair', 'canopy', 'fan', 'light', 'speaker', 'microphone', 'cable', 'bubble'],
}


def expand_demo_extras():
    # add records only for the three named demo owners, preserving existing prices and equipment
    packages = list(Package.objects.filter(shop__owner__username__in=[
        'kitlab_demo_owner_bright', 'kitlab_demo_owner_party', 'kitlab_demo_owner_sound'
    ], is_published=True).select_related('shop').order_by('pk'))
    addons_by_shop = {}
    for package in packages:
        shop = package.shop
        if shop.pk not in addons_by_shop:
            addons_by_shop[shop.pk] = shop_demo_addons(shop)
        included = {equipment_code(item.equipment_type.name) for item in package.components.select_related('equipment_type')}
        codes = [code for code in POOLS.get(package.category, EXTRAS) if code not in included]
        for code in codes[:8]:
            PackageAddOn.objects.get_or_create(package=package, addon=addons_by_shop[shop.pk][code])
    return addons_by_shop


def shop_demo_addons(shop):
    # reuse each shops extras and add only missing fictional equipment, prices and stock
    types = {equipment_code(item.name): item for item in shop.equipment_types.all()}
    addons = {}
    for code, (type_name, addon_name, price) in EXTRAS.items():
        equipment_type = types.get(code)
        if equipment_type is None:
            equipment_type, _ = EquipmentType.objects.get_or_create(shop=shop, name=type_name)
        addon = AddOn.objects.filter(shop=shop, equipment_type=equipment_type, is_active=True).order_by('pk').first()
        if addon is None:
            addon, _ = AddOn.objects.get_or_create(shop=shop, name=addon_name, defaults={
                'equipment_type': equipment_type, 'quantity': 1, 'price': Decimal(price),
                'description': 'Fictional demo extra for an event kit.', 'is_active': True})
        addons[code] = addon
        # dedicated fictional stock makes the combined suggestion set bookable
        for number in range(1, 5):
            EquipmentUnit.objects.get_or_create(shop=shop, code=f'ML01-{code}-{number}', defaults={
                'equipment_type': equipment_type, 'state': 'Active', 'notes': 'Fictional recommendation demo stock.'})
    return addons
