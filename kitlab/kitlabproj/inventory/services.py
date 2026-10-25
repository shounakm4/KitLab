from .models import EquipmentUnit


def active_units_for_shop(shop):
    """State filter only. Date conflicts/overdue checks belong to future availability."""
    return EquipmentUnit.objects.filter(
        shop=shop, equipment_type__shop=shop, state="Active"
    ).order_by("pk")
