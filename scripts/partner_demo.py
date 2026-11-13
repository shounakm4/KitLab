"""Prepare a disposable partner rehearsal using real rental services."""
import argparse
from datetime import datetime, time, timedelta
from decimal import Decimal
import json
import logging
from pathlib import Path
import tempfile
from unittest.mock import patch
from uuid import uuid4

from customer_demo import configure


def build_demo(password=None, employee=None):
    # every run starts with a new database; historical clocks only create fictional examples
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.core.management import call_command
    from django.urls import reverse
    from django.utils import timezone
    from accounts.access import PLATFORM_EMPLOYEES
    from inventory.demo_data import load_demo_catalogue
    from inventory.handover import collect_booking, return_kit
    from inventory.models import Package
    from storefront.booking_service import confirm_booking, prepare_review
    from storefront.completion import complete_rental
    from storefront.support_service import open_case, resolve_case

    call_command("migrate", verbosity=0)
    today = timezone.localdate()
    load_demo_catalogue(today)
    movie = Package.objects.get(title="Movie Night Kit")
    mic = movie.addons.get(name="Wireless microphone")
    owner = movie.shop.owner
    other_owner = Package.objects.get(title="Birthday Party Kit").shop.owner
    users = get_user_model()
    customer = users.objects.get(username="customer_demo1")
    if employee is None:
        employee = users.objects.create_user("employee_demo1", password=password)
    employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
    if password:
        customer.set_password(password)
        customer.save(update_fields=["password"])
    if password:
        for user in [owner, other_owner]:
            user.set_password(password)
            user.save(update_fields=["password"])

    def moment(day, hour=10):
        return timezone.make_aware(datetime.combine(day, time(hour)))

    def purchase(start, end, placed):
        with patch("django.utils.timezone.now", return_value=moment(placed)):
            review = prepare_review(customer, movie.pk, start.isoformat(), end.isoformat(), [mic.pk])
            return confirm_booking(customer, movie.pk, review["review_token"], accept_terms=True)

    # real historical completion gives this fictional customer past-only recommendation history
    history = purchase(today - timedelta(days=10), today - timedelta(days=8), today - timedelta(days=12))
    with patch("django.utils.timezone.now", return_value=moment(history.start_date)):
        collect_booking(owner, history.reference, confirmed=True)
    with patch("django.utils.timezone.now", return_value=moment(history.end_date, 16)):
        return_kit(owner, history.reference,
            {a.pk: {"condition": "Good", "notes": ""} for a in history.allocations.all()}, confirmed=True)
        complete_rental(owner, history.reference, confirmed=True)

    rental = purchase(today - timedelta(days=1), today + timedelta(days=1), today - timedelta(days=2))
    with patch("django.utils.timezone.now", return_value=moment(rental.start_date)):
        collect_booking(owner, rental.reference, confirmed=True)
    future = purchase(today + timedelta(days=4), today + timedelta(days=5), today)
    case = open_case(customer, rental.reference, {"request_key": str(uuid4()),
        "subject": "Partner rehearsal collection", "description": "Please confirm collection instructions."})
    resolve_case(owner, case.pk, "The accepted collection address and 09:00 pickup time are on your booking.")
    microphone = rental.allocations.get(unit__equipment_type=mic.equipment_type)
    return {
        "prepared_on": today.isoformat(), "login_enabled": bool(password),
        "accounts": {"owner": owner.username, "other_owner": other_owner.username,
            "customer": customer.username, "employee": employee.username},
        "rental_reference": rental.reference, "future_reference": future.reference,
        "history_reference": history.reference, "microphone_unit": microphone.unit_id,
        "microphone_code": microphone.unit.code, "package_id": movie.pk, "addon_id": mic.pk,
        "extension_end": (today + timedelta(days=3)).isoformat(),
        "conflicting_extension_end": future.start_date.isoformat(),
        "conflict_choices": {"start": future.start_date.isoformat(), "end": future.end_date.isoformat()},
        "routes": {"login": reverse("accounts:login"), "packing": reverse("inventory:partner_packing", args=[rental.reference]),
            "future_packing": reverse("inventory:partner_packing", args=[future.reference]),
            "return": reverse("inventory:partner_return", args=[rental.reference]),
            "complete": reverse("inventory:partner_complete", args=[rental.reference]),
            "extension": reverse("booking_extend", args=[rental.reference]),
            "earnings": reverse("inventory:partner_earnings"), "bookings": reverse("inventory:partner_bookings"),
            "maintenance": reverse("inventory:unit_maintenance", args=[microphone.unit_id]),
            "kit": reverse("package_detail", args=[movie.pk]),
            "customer_detail": reverse("booking_detail", args=[rental.reference]),
            "support": reverse("support_detail", args=[rental.reference, case.pk]), "finance": reverse("employee_finance")},
        "expected": {"original": "144.00", "extension": "96.00", "gross": "240.00",
            "commission": "24.00", "partner_amount": "216.00"},
    }


def verify_demo(manifest, expanded_stock=False):
    # submit real csrf-protected pages, then roll back to the starting rehearsal state
    from django.apps import apps
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from django.test import Client, override_settings
    from django.test.utils import setup_test_environment, teardown_test_environment
    from inventory.demo_data import load_demo_catalogue
    from inventory.models import EquipmentUnit, KitReturn, UnitConditionEvent
    from inventory.preparation import partner_attention
    from inventory.services import check_availability
    from storefront.models import Booking, Earning

    def snapshot():
        return {model._meta.label: list(model.objects.order_by("pk").values()) for model in apps.get_models()}

    before = snapshot()
    # rerunning the ordinary catalogue loader must preserve business records and dated examples
    load_demo_catalogue()
    assert snapshot() == before, "catalogue setup changed existing records"
    checks = ["repeatable catalogue setup preserves all prepared records"]
    routes = manifest["routes"]
    users = get_user_model()
    rental = Booking.objects.get(reference=manifest["rental_reference"])
    future = Booking.objects.get(reference=manifest["future_reference"])
    ids = list(rental.allocations.order_by("pk").values_list("unit_id", flat=True))
    future_ids = list(future.allocations.order_by("pk").values_list("unit_id", flat=True))
    assert manifest["microphone_unit"] in future_ids

    def browser(role):
        client = Client(enforce_csrf_checks=True)
        client.force_login(users.objects.get(username=manifest["accounts"][role]))
        assert client.get(routes["login"]).status_code in [200, 302]
        return client

    def post(client, route, fields):
        return client.post(route, {**fields, "csrfmiddlewaretoken": client.cookies["csrftoken"].value})

    setup_test_environment()
    try:
        # expected rejection checks should not print frightening django error tracebacks
        with (override_settings(ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"]),
                patch.object(logging.getLogger("django.request"), "disabled", True),
                patch.object(logging.getLogger("django.security.csrf"), "disabled", True), transaction.atomic()):
            owner, customer, employee = browser("owner"), browser("customer"), browser("employee")
            assert owner.get(routes["packing"]).status_code == 200
            assert b"Resolved" in customer.get(routes["support"]).content
            quote = customer.get(routes["kit"], manifest["conflict_choices"])
            if not expanded_stock:
                assert not quote.context["quote"]["available"]
            assert post(owner, routes["complete"], {"confirm_completion": "on"}).status_code == 400
            assert not Earning.objects.filter(booking=rental).exists()
            checks.append("three roles, resolved support, stock quote and completion blocked before return")

            rejected = customer.get(routes["extension"], {"new_end": manifest["conflicting_extension_end"]})
            assert rejected.context["extension_error"] and "review_token" not in rejected.context
            review = customer.get(routes["extension"], {"new_end": manifest["extension_end"]})
            assert review.context["extension_quote"]["charge"] == manifest["expected"]["extension"]
            fields = {"review_token": review.context["review_token"], "accept_charge": "on"}
            assert post(customer, routes["extension"], fields).status_code == 302
            assert post(customer, routes["extension"], fields).status_code == 302
            rental.refresh_from_db()
            assert rental.total == Decimal(manifest["expected"]["gross"])
            assert rental.payments.count() == 2 and rental.extensions.count() == 1
            assert list(rental.allocations.order_by("pk").values_list("unit_id", flat=True)) == ids
            checks.append("conflicting extension rejected; valid extension keeps exact units and charges once")

            assert owner.get(routes["return"]).status_code == 200
            fields = {"confirm_return": "on"}
            for allocation in rental.allocations.all():
                fields[f"condition_{allocation.pk}"] = "Good"
                fields[f"notes_{allocation.pk}"] = ""
            damaged = rental.allocations.get(unit_id=manifest["microphone_unit"])
            fields[f"condition_{damaged.pk}"] = "Damaged"
            assert post(owner, routes["return"], fields).status_code == 400
            missing = dict(fields)
            missing.pop(f"condition_{damaged.pk}")
            assert post(owner, routes["return"], missing).status_code == 400
            assert not KitReturn.objects.filter(booking=rental).exists()
            assert not rental.events.filter(action="Returned").exists()
            checks.append("missing inspection and missing damage reason reject the whole return")

            fields[f"notes_{damaged.pk}"] = "Microphone casing cracked in fictional rehearsal"
            assert post(owner, routes["return"], fields).status_code == 302
            assert post(owner, routes["return"], fields).status_code == 302
            assert rental.return_record.inspections.count() == len(ids)
            assert rental.events.filter(action="Returned").count() == 1
            assert partner_attention(future)["needs_attention"]
            assert owner.post(routes["complete"], {"confirm_completion": "on"}).status_code == 403
            assert post(owner, routes["complete"], {"confirm_completion": "on"}).status_code == 302
            assert post(owner, routes["complete"], {"confirm_completion": "on"}).status_code == 302
            rental.refresh_from_db()
            earning = Earning.objects.get(booking=rental)
            assert rental.status == "Completed" and rental.events.filter(action="Completed").count() == 1
            assert (earning.gross, earning.commission, earning.partner_amount) == tuple(
                Decimal(manifest["expected"][key]) for key in ["gross", "commission", "partner_amount"])
            assert EquipmentUnit.objects.get(pk=damaged.unit_id).state == "Maintenance"
            assert rental.payments.count() == 2
            assert b"216.00" in owner.get(routes["earnings"]).content
            assert b"Completed" in customer.get(routes["customer_detail"]).content
            assert rental.reference.encode() in employee.get(routes["finance"]).content
            # an early completed return must not release its accepted reserved interval
            if not expanded_stock:
                assert not check_availability(rental.package, rental.start_date, rental.end_date)["available"]
            else:
                assert list(rental.allocations.order_by("pk").values_list("unit_id", flat=True)) == ids
            checks.append("whole-kit damage, csrf, completion retry, exact earnings and retained reservations")

            foreign = browser("other_owner")
            assert foreign.get(routes["packing"]).status_code == 404
            assert foreign.get(routes["maintenance"]).status_code == 404
            assert post(foreign, routes["complete"], {"confirm_completion": "on"}).status_code == 404
            assert rental.reference.encode() not in foreign.get(routes["earnings"]).content
            assert customer.get(routes["earnings"]).status_code == 403
            checks.append("foreign-shop packing, maintenance, completion and earnings are protected")

            assert owner.get(routes["maintenance"]).status_code == 200
            fields = {"action": "Repair", "reason": "Casing replaced and tested in fictional rehearsal",
                "expected_state": "Maintenance", "request_key": str(uuid4())}
            assert post(owner, routes["maintenance"], fields).status_code == 302
            assert post(owner, routes["maintenance"], fields).status_code == 302
            assert UnitConditionEvent.objects.filter(unit_id=damaged.unit_id, action="Repair").count() == 1
            assert not partner_attention(future)["needs_attention"]
            assert list(future.allocations.order_by("pk").values_list("unit_id", flat=True)) == future_ids
            if not expanded_stock:
                assert not check_availability(future.package, future.start_date, future.end_date)["available"]
            checks.append("recorded repair clears attention once while preserving future allocations")
            transaction.set_rollback(True)
    finally:
        teardown_test_environment()
    assert snapshot() == before, "rehearsal checks changed the prepared examples"
    checks.append("all page-action checks rolled back to the original demo state")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true", help="Build and check without passwords or a server.")
    parser.add_argument("--port", type=int, default=8015, help="Local preview port (default: 8015).")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("choose a port from 1024 to 65535")
    # these disposable fictional logins use the shared testing password
    password = None if args.prepare_only else "password"
    folder = Path(tempfile.mkdtemp(prefix="kitlab-partner-demo-"))
    configure(folder / "demo.sqlite3")
    manifest = build_demo(password)
    manifest["checks"] = verify_demo(manifest)
    manifest["folder"] = str(folder)
    manifest["base_url"] = f"http://127.0.0.1:{args.port}"
    (folder / "demo-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2), flush=True)
    if not args.prepare_only:
        from django.core.management import call_command
        call_command("runserver", f"127.0.0.1:{args.port}", use_reloader=False)


if __name__ == "__main__":
    main()
