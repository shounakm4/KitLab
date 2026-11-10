import json
from pathlib import Path

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.access import PLATFORM_EMPLOYEES
from accounts.demo_accounts import DEMO_PASSWORD, DEMO_ROLES, rename_legacy_accounts
from inventory.models import Shop


class Command(BaseCommand):
    help = "Set up eight fictional demo logins with password 'password', or verify custom private credentials."

    def add_arguments(self, parser):
        # credentials stay outside source control rather than appearing in command arguments
        parser.add_argument("--credentials", type=Path, help="Optional custom passwords; mismatches are not overwritten.")

    def handle(self, *args, **options):
        # every account succeeds together or all changes are rolled back
        try:
            credentials = options.get("credentials")
            preset = credentials is None
            rows = ([{"username": name, "role": role, "password": DEMO_PASSWORD} for name, role in DEMO_ROLES.items()]
                    if preset else json.loads(credentials.read_text())["accounts"])
            supplied_roles = {row["username"]: row["role"] for row in rows}
            if len(rows) != len(DEMO_ROLES) or supplied_roles != DEMO_ROLES:
                raise ValueError("Provide exactly the eight agreed demo usernames and roles.")
            with transaction.atomic():
                rename_legacy_accounts()
                for row in rows:
                    username, password, role = row["username"], row["password"], row["role"]
                    user, created = get_user_model().objects.get_or_create(username=username,
                        defaults={"email": username + "@example.test"})
                    if not user.is_active or user.is_staff or user.is_superuser:
                        raise ValueError(username + ": unexpected privileges")
                    if role == "employee" and created:
                        group, _ = Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)
                        user.groups.add(group)
                    expected_groups = {PLATFORM_EMPLOYEES} if role == "employee" else set()
                    groups = set(user.groups.values_list("name", flat=True))
                    owns_shop = Shop.objects.filter(owner=user).exists()
                    if groups != expected_groups or owns_shop != (role == "owner"):
                        raise ValueError(username + ": role differs; check seed setup")
                    if created or not user.has_usable_password() or (preset and not user.check_password(password)):
                        # only these named fictional accounts allow the requested simple demo password
                        if not preset and password != DEMO_PASSWORD:
                            validate_password(password, user=user)
                        user.set_password(password)
                        user.save(update_fields=["password"])
                    if authenticate(username=username, password=password) is None:
                        raise ValueError(username + ": existing password differs; no accounts changed")
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        except (ValueError, KeyError, TypeError, OSError) as error:
            raise CommandError(str(error)) from error
        message = "All eight fictional demo accounts ready; password: password." if preset else "All eight demo accounts verified; existing matching passwords retained."
        self.stdout.write(self.style.SUCCESS(message))
