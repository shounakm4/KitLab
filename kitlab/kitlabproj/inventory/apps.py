from django.apps import AppConfig


# register the inventory app with django
class InventoryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "inventory"
