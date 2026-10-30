# register this django application and its default record id type
from django.apps import AppConfig


# register this application with django
class StorefrontConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "storefront"
