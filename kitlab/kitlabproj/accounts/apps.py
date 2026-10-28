from django.apps import AppConfig


# registers accounts as an app beside inventory and storefront
class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
