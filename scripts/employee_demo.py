# prepare employee actions and real model recommendations in a new disposable database
import argparse
from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
import tempfile
from uuid import uuid4

from customer_demo import configure


def build_demo(folder, credentials=None):
    # reuse existing account, catalogue and rental services instead of writing demo-only records
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.core.management import call_command
    from django.urls import reverse
    from django.utils import timezone
    from accounts.access import PARTNER_APPLICANTS
    from inventory.demo_data import load_demo_catalogue
    from inventory.models import Package
    from inventory.partner_review import submit_application
    from inventory.services import check_availability
    from storefront.booking_service import confirm_booking, prepare_review
    from storefront.management.commands.load_recommendation_demo import Command, CUSTOMERS

    call_command("migrate", verbosity=0)
    load_demo_catalogue(timezone.localdate())
    call_command("setup_demo_accounts", credentials=credentials, stdout=StringIO())
    call_command("load_recommendation_demo", stdout=StringIO())
    users = get_user_model()
    applicant = users.objects.create_user("employee-demo-applicant")
    applicant.groups.add(Group.objects.get_or_create(name=PARTNER_APPLICANTS)[0])
    shop = submit_application(applicant, {"name": "Demo Lens Rentals", "contact": "demo.lens@example.com",
        "description": "Fictional pending application for the employee rehearsal.",
        "collection_address": "10 Demo Lane, Singapore", "collection_area": "Central"})
    movie = Package.objects.get(title="Movie Night Kit")
    customer = users.objects.get(username="customer_demo3")
    # keep the cancellation example away from the near-term recommendation dates
    for offset in range(15, 46):
        start = timezone.localdate() + timedelta(days=offset)
        end = start + timedelta(days=2)
        if check_availability(movie, start, end, addons=[])["available"]:
            review = prepare_review(customer, movie.pk, start.isoformat(), end.isoformat(), [])
            booking = confirm_booking(customer, movie.pk, review["review_token"], accept_terms=True)
            break
    else:
        raise RuntimeError("No stock for the employee cancellation example.")
    package = Package.objects.get(title="Presentation Kit")
    profiles = {name: users.objects.get(username=name) for name in CUSTOMERS}
    previews = Command().preview_quotes(profiles, package, timezone.localdate())
    examples = [{"customer": name, "source": result["source"],
        "items": [item["addon"].name for item in result["items"]],
        "route": reverse("package_detail", args=[target.pk]) + f"?start={start}&end={start + timedelta(days=2)}"}
        for target, name, start, result in previews if target.pk == package.pk]
    spare = Package.objects.get(title="Birthday Party Kit")
    return {"prepared_on": timezone.localdate().isoformat(), "scenario": "employee / ML01",
        "login_enabled": True,
        "accounts": {"employee": "employee_demo1", "lighting": "customer_demo1",
            "audio": "customer_demo2", "cold_start": customer.username},
        "applicant": {"username": applicant.username, "login_enabled": False, "shop": shop.name},
        "cancellation_reference": booking.reference, "refund_amount": str(booking.total),
        "spare_listing": spare.title, "recommendations": examples,
        "routes": {"login": reverse("accounts:login"), "workspace": reverse("employee_workspace"),
            "application": reverse("partner_review_detail", args=[shop.pk]),
            "listing": reverse("employee_listing_detail", args=[spare.pk]),
            "bookings": reverse("employee_booking_list"),
            "cancellation": reverse("inventory:partner_booking_cancel", args=[booking.reference]),
            "finance": reverse("employee_finance")}}


def verify_demo(manifest):
    # exercise the real employee pages and roll back to the prepared recording state
    from django.apps import apps
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from django.test import Client, override_settings
    from inventory.models import Shop
    from storefront.models import Booking, Earning

    def snapshot():
        return {model._meta.label: list(model.objects.order_by("pk").values()) for model in apps.get_models()}

    def post(browser, route, data):
        assert browser.get(route).status_code == 200
        return browser.post(route, {**data, "csrfmiddlewaretoken": browser.cookies["csrftoken"].value})

    before = snapshot()
    routes = manifest["routes"]
    with override_settings(ALLOWED_HOSTS=["testserver"]), transaction.atomic():
        employee = Client(enforce_csrf_checks=True)
        employee.force_login(get_user_model().objects.get(username=manifest["accounts"]["employee"]))
        for name, route in routes.items():
            if name != "cancellation":
                assert employee.get(route).status_code == 200
        shop = Shop.objects.get(name=manifest["applicant"]["shop"])
        assert post(employee, routes["application"], {"outcome": "Approved", "reason": "Rehearsal review",
            "revision": shop.review_revision}).status_code == 302
        shop.refresh_from_db()
        assert shop.approval_status == "Approved" and shop.approval_decisions.count() == 1
        for action in ["Hide", "Restore"]:
            assert post(employee, routes["listing"], {"action": action, "reason": "Rehearsal visibility",
                "request_key": str(uuid4())}).status_code == 302
        partner = Client(enforce_csrf_checks=True)
        partner.force_login(Booking.objects.get(reference=manifest["cancellation_reference"]).shop.owner)
        assert employee.get(routes["cancellation"]).status_code == 403
        assert post(partner, routes["cancellation"], {"reason": "Shop cannot fulfil this rental",
            "confirm_cancellation": "on"}).status_code == 302
        booking = Booking.objects.get(reference=manifest["cancellation_reference"])
        assert booking.status == "Cancelled" and booking.payments.get().refund.amount == booking.total
        assert not Earning.objects.filter(booking=booking).exists()
        for example in manifest["recommendations"]:
            customer = Client()
            customer.force_login(get_user_model().objects.get(username=example["customer"]))
            response = customer.get(example["route"])
            assert response.status_code == 200 and b"Suggestions based on your earlier completed rentals" in response.content
            assert all(item.encode() in response.content for item in example["items"])
        cold = Client()
        cold.force_login(get_user_model().objects.get(username=manifest["accounts"]["cold_start"]))
        response = cold.get(manifest["recommendations"][0]["route"])
        assert response.status_code == 200 and b"These extras fit your dates" in response.content
        assert b"Suggestions based on your earlier completed rentals" not in response.content
        transaction.set_rollback(True)
    assert snapshot() == before, "employee rehearsal checks changed the prepared examples"
    return ["employee pages and reasoned approval", "listing hide and restore", "full cancellation refund",
        "two real-model subsets and cold-start fallback", "all check writes rolled back"]


def main():
    parser = argparse.ArgumentParser(description="Prepare a disposable employee and trained-model demo.")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--port", type=int, default=8018)
    parser.add_argument("--credentials", type=Path, help="Optional private shared-account JSON; never copied into the manifest.")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("choose a port from 1024 to 65535")
    folder = Path(tempfile.mkdtemp(prefix="kitlab-employee-demo-"))
    configure(folder / "demo.sqlite3")
    manifest = build_demo(folder, args.credentials)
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
