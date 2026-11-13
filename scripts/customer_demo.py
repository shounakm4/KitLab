# prepare and check a disposable customer rehearsal without touching the working database
import argparse
from datetime import datetime, time, timedelta
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from uuid import uuid4


PROJECT = Path(__file__).resolve().parents[1] / "kitlab" / "kitlabproj"


# select the new temporary database before django opens any connection
def configure(database):
    import os
    from django.conf import settings
    if settings.configured or Path(database).exists():
        raise RuntimeError("Run this demo as a standalone script with a new temporary database.")
    sys.path.insert(0, str(PROJECT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "kitlabproj.settings"
    settings.DATABASES["default"]["NAME"] = database
    import django
    django.setup()


# build fictional examples through the existing services, including one earlier collection
# the changed clock is used only while creating historical rehearsal data
def build_demo(password=None):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.core.management import call_command
    from django.urls import reverse
    from django.utils import timezone
    from accounts.access import PLATFORM_EMPLOYEES
    from inventory.demo_data import load_demo_catalogue
    from inventory.handover import collect_booking
    from inventory.models import Package
    from storefront.booking_service import confirm_booking, prepare_review
    from storefront.oversight import booking_money
    from storefront.support_service import open_case, resolve_case

    call_command("migrate", verbosity=0)
    today = timezone.localdate()
    load_demo_catalogue(today)
    users = get_user_model()
    customer = users.objects.get(username="customer_demo1")
    employee = users.objects.create_user("employee_demo1", password=password)
    employee.groups.add(Group.objects.get_or_create(name=PLATFORM_EMPLOYEES)[0])
    if password:
        customer.set_password(password)
        customer.save(update_fields=["password"])
    movie = Package.objects.get(title="Movie Night Kit")
    party = Package.objects.get(title="Birthday Party Kit")
    light = movie.addons.get(name="Ambient light set")
    owners = [movie.shop.owner, party.shop.owner]
    for owner in owners:
        if password:
            owner.set_password(password)
            owner.save(update_fields=["password"])

    # a future purchase supplies the stock-conflict, cancellation and support examples
    conflict_start, conflict_end = today + timedelta(days=20), today + timedelta(days=22)
    confirmed = confirm_booking(customer, movie.pk,
        prepare_review(customer, movie.pk, conflict_start.isoformat(), conflict_end.isoformat(), [light.pk])["review_token"],
        accept_terms=True)

    # keep the collected fixture on a different shops equipment so browsing still works
    collected_start, collected_end = today - timedelta(days=1), today + timedelta(days=1)
    created_at = timezone.make_aware(datetime.combine(today - timedelta(days=2), time(12)))
    with patch("django.utils.timezone.now", return_value=created_at):
        collected = confirm_booking(customer, party.pk,
            prepare_review(customer, party.pk, collected_start.isoformat(), collected_end.isoformat(), [])["review_token"],
            accept_terms=True)
    handover_at = timezone.make_aware(datetime.combine(collected_start, time(10)))
    with patch("django.utils.timezone.now", return_value=handover_at):
        collect_booking(party.shop.owner, collected.reference, confirmed=True)

    case = open_case(customer, confirmed.reference, {"request_key": str(uuid4()),
        "subject": "Collection instructions", "description": "Where should we collect our kit?"})
    resolve_case(owners[0], case.pk, "Collect from the shop address on your booking, from 09:00 on the start day.")
    assert not booking_money(confirmed)["issues"]
    collected.refresh_from_db()
    assert not booking_money(collected)["issues"]

    quote_start, quote_end = today + timedelta(days=30), today + timedelta(days=32)
    choices = {"start": quote_start.isoformat(), "end": quote_end.isoformat(), "addon": [str(light.pk)]}
    return {
        "prepared_on": today.isoformat(),
        "accounts": {"customer": customer.username, "employee": employee.username,
            "movie_partner": owners[0].username, "party_partner": owners[1].username},
        "login_enabled": bool(password),
        "movie_id": movie.pk, "light_id": light.pk,
        "quote_choices": choices, "conflict_dates": {"start": conflict_start.isoformat(), "end": conflict_end.isoformat()},
        "confirmed_reference": confirmed.reference, "collected_reference": collected.reference,
        "extension_end": (today + timedelta(days=2)).isoformat(),
        "expected_quote": "150.00", "expected_extension": "85.00",
        "routes": {"catalogue": reverse("home"), "kit": reverse("package_detail", args=[movie.pk]),
            "checkout": reverse("checkout", args=[movie.pk]), "bookings": reverse("booking_list"),
            "confirmed": reverse("booking_detail", args=[confirmed.reference]),
            "collected": reverse("booking_detail", args=[collected.reference]),
            "support_reply": reverse("support_detail", args=[confirmed.reference, case.pk])},
    }


# exercise the actual page requests and roll back every rehearsal action afterward
def verify_demo(manifest):
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from django.test import Client, override_settings
    from django.test.utils import setup_test_environment, teardown_test_environment
    from django.urls import reverse
    from inventory.models import EquipmentUnit, KitReturn, UnitAllocation, UnitInspection
    from storefront.models import Booking, BookingEvent, Payment, Refund, RentalExtension, SupportCase

    records = [Booking, BookingEvent, Payment, Refund, RentalExtension, SupportCase,
        KitReturn, UnitAllocation, UnitInspection, EquipmentUnit]

    # compare full saved values so the smoke check cannot leave changed starting examples
    def snapshot():
        return {model.__name__: list(model.objects.order_by("pk").values()) for model in records}
    before = snapshot()
    users = get_user_model()
    customer = users.objects.get(username=manifest["accounts"]["customer"])
    employee = users.objects.get(username=manifest["accounts"]["employee"])
    owner = users.objects.get(username=manifest["accounts"]["party_partner"])
    checks = []

    # use real csrf validation for every submitted page action
    def post(client, url, fields):
        fields = {**fields, "csrfmiddlewaretoken": client.cookies["csrftoken"].value}
        return client.post(url, fields)

    setup_test_environment()
    try:
        with override_settings(ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"]), transaction.atomic():
            browser = Client(enforce_csrf_checks=True)
            browser.force_login(customer)
            routes = manifest["routes"]
            assert browser.get(routes["catalogue"]).status_code == 200
            quote = browser.get(routes["kit"], manifest["quote_choices"])
            assert quote.context["quote"]["available"]
            assert str(quote.context["quote"]["total"]) == manifest["expected_quote"]
            assert b"Recommended add-ons" in quote.content
            calendar = browser.get(routes["kit"], {**manifest["quote_choices"],
                "calendar_month": manifest["quote_choices"]["start"][:7], "browse_calendar": "1"})
            assert calendar.context["form"]["start"].value() == manifest["quote_choices"]["start"]
            assert calendar.context["form"]["addon"].value() == [str(manifest["light_id"])]
            checks.append("catalogue, dated quote, optional extras and calendar choices")

            # a real purchase holds the shared projector, even through another package
            conflict = browser.get(routes["kit"], manifest["conflict_dates"])
            assert not conflict.context["quote"]["available"]
            checks.append("existing purchase blocks overlapping shared stock")

            review = browser.get(routes["checkout"], manifest["quote_choices"])
            fields = {"review_token": review.context["review_token"], "accept_terms": "on"}
            result = post(browser, routes["checkout"], fields)
            assert result.status_code == 302
            purchase = Booking.objects.exclude(reference__in=[manifest["confirmed_reference"], manifest["collected_reference"]]).get(confirmation_key__isnull=False)
            assert post(browser, routes["checkout"], fields).status_code == 302
            assert purchase.payments.count() == 1
            assert browser.get(result.url).status_code == 200
            checks.append("checkout, accepted purchase, owned detail and repeat confirmation")

            cancel_url = reverse("booking_cancel", args=[manifest["confirmed_reference"]])
            assert browser.get(cancel_url).context["cancellation"]["allowed"]
            assert post(browser, cancel_url, {"confirm_cancellation": "on"}).status_code == 302
            assert post(browser, cancel_url, {"confirm_cancellation": "on"}).status_code == 302
            assert Refund.objects.count() == 0
            refund_owner = Client(enforce_csrf_checks=True)
            refund_owner.force_login(Booking.objects.get(reference=manifest["confirmed_reference"]).shop.owner)
            refund_url = reverse("inventory:partner_booking_cancel", args=[manifest["confirmed_reference"]])
            assert refund_owner.get(refund_url).status_code == 200
            assert post(refund_owner, refund_url, {"confirm_cancellation": "on", "reason": "Customer requested full refund"}).status_code == 302
            assert Refund.objects.count() == 1
            assert browser.get(routes["kit"], manifest["conflict_dates"]).context["quote"]["available"]
            checks.append("cancellation, exactly one full refund and released stock")

            rental = Booking.objects.get(reference=manifest["collected_reference"])
            units = list(rental.allocations.values_list("unit_id", flat=True))
            extend_url = reverse("booking_extend", args=[rental.reference])
            extension = browser.get(extend_url, {"new_end": manifest["extension_end"]})
            assert extension.context["extension_quote"]["charge"] == manifest["expected_extension"]
            fields = {"review_token": extension.context["review_token"], "accept_charge": "on"}
            assert post(browser, extend_url, fields).status_code == 302
            assert post(browser, extend_url, fields).status_code == 302
            rental.refresh_from_db()
            assert rental.end_date.isoformat() == manifest["extension_end"]
            assert list(rental.allocations.values_list("unit_id", flat=True)) == units
            assert rental.payments.count() == 2
            checks.append("same-unit extension, original daily rate and one extra payment")

            partner = Client(enforce_csrf_checks=True)
            partner.force_login(owner)
            return_url = reverse("inventory:partner_return", args=[rental.reference])
            assert partner.get(return_url).status_code == 200
            fields = {"confirm_return": "on"}
            for allocation in rental.allocations.all():
                fields.update({f"condition_{allocation.pk}": "Good", f"notes_{allocation.pk}": ""})
            assert post(partner, return_url, fields).status_code == 302
            assert b"Returned" in browser.get(routes["collected"]).content
            checks.append("partner whole-kit return and customer awaiting-completion label")

            support_url = reverse("booking_support", args=[purchase.reference])
            assert browser.get(support_url).status_code == 200
            assert post(browser, support_url, {"request_key": str(uuid4()), "subject": "Rehearsal issue",
                "description": "Please confirm the collection instructions."}).status_code == 302
            case = SupportCase.objects.get(booking=purchase)
            staff = Client(enforce_csrf_checks=True)
            staff.force_login(purchase.shop.owner)
            response_url = reverse("inventory:partner_support_detail", args=[case.pk])
            assert staff.get(response_url).status_code == 200
            assert post(staff, response_url, {"response": "Your collection instructions are on the booking."}).status_code == 302
            reply = browser.get(reverse("support_detail", args=[purchase.reference, case.pk]))
            assert b"Your collection instructions" in reply.content and b"Resolved" in reply.content
            other = users.objects.create_user("rehearsal-other-customer")
            browser.force_login(other)
            assert browser.get(routes["confirmed"]).status_code == 404
            checks.append("private support submission, partner reply and customer ownership")
            transaction.set_rollback(True)
    finally:
        teardown_test_environment()
    assert snapshot() == before, "rehearsal checks changed the prepared examples"
    checks.append("all rehearsal writes rolled back; starting examples preserved")
    return checks


# running the script always creates a new disposable rehearsal; it never opens the working database
def main():
    parser = argparse.ArgumentParser(description="Prepare an isolated KitLab customer demo with fresh dates.")
    parser.add_argument("--prepare-only", action="store_true", help="Build/check examples without passwords or a server.")
    parser.add_argument("--port", type=int, default=8012, help="Local preview port (default: 8012).")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("choose a port from 1024 to 65535")
    # these disposable fictional logins use the shared testing password
    password = None if args.prepare_only else "password"
    folder = Path(tempfile.mkdtemp(prefix="kitlab-customer-demo-"))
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
