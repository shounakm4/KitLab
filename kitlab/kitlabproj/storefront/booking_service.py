# freeze accepted terms and save one booking, payment and set of unit reservations
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, connection, transaction

from inventory.models import Package
from inventory.services import allocate_units
# reuses the same account roles as the registration and employee pages
from accounts.access import account_access
from .forms import QuoteForm
from .models import Booking, BookingEvent, BookingLine, BookingRequirement
from .payments import record_initial_payment
from .quote import get_quote


# label these signatures so a token from another feature cannot be used as a review
REVIEW_SALT = "storefront.booking-review"
REVIEW_SECONDS = 20 * 60
COMMISSION_RATE = Decimal("0.1000")
RENTAL_TERMS = ("Collect from 09:00 on the start day and return by 18:00 on the end day. "
    "Pre-collection cancellation is eligible for a full simulated refund before 09:00 on the start day.")


class BookingError(Exception):
    # the view can show a useful message without exposing database details
    pass


def require_customer(user):
    # reload the account in case its role or active status changed since the review
    if not user.is_authenticated:
        raise PermissionDenied("Sign in as a customer to book.")
    customer = get_user_model().objects.filter(pk=user.pk, is_active=True).first()
    if customer is None:
        raise PermissionDenied("An active customer account is required.")
    access = account_access(customer)
    if access["employee"] or access["shop"] or access["partner_applicant"]:
        raise PermissionDenied("Use a customer account for customer bookings.")
    return customer


def _current_choices(package_id, start, end, addon_ids):
    # reload current records and use the form rules instead of trusting browser values
    package = Package.objects.select_related("shop").filter(pk=package_id).first()
    if package is None:
        raise BookingError("This kit is no longer available. Please choose another kit.")
    form = QuoteForm({"start": start, "end": end, "addon": addon_ids}, package=package)
    if not form.is_valid():
        messages = [message for errors in form.errors.values() for message in errors]
        raise BookingError(" ".join(messages))
    start, end, addons = form.cleaned_data["start"], form.cleaned_data["end"], form.cleaned_data["addon"]
    quote = get_quote(package, start, end, addons)
    if not quote["available"]:
        raise BookingError(quote["reason"])
    if quote["total"] > Decimal("999999.99") or quote["daily_charge"] > Decimal("999999.99"):
        raise BookingError("This rental exceeds the supported amount. Choose fewer extras or a shorter period.")
    return package, start, end, addons, quote


def _accepted_terms(package, start, end, addons, quote):
    # copy the deal into plain values so catalogue edits can be detected and frozen
    # money becomes text in the signed data so cents stay exact
    base_requirements = [{"type_id": item.equipment_type_id, "name": item.equipment_type.name,
        "quantity": item.quantity} for item in package.components.select_related("equipment_type").order_by("equipment_type_id")]
    lines = [{"kind": "Base", "source_id": package.pk, "name": package.title,
        "description": package.description, "daily_price": str(package.price), "requirements": base_requirements}]
    # a fixed order stops the same choices looking different just because their order changed
    for addon in sorted(addons, key=lambda item: item.pk):
        lines.append({"kind": "AddOn", "source_id": addon.pk, "name": addon.name,
            "description": addon.description, "daily_price": str(addon.price),
            "requirements": [{"type_id": addon.equipment_type_id, "name": addon.equipment_type.name, "quantity": addon.quantity}]})
    return {
        "package_id": package.pk, "shop_id": package.shop_id, "package_title": package.title,
        "package_category": package.category, "shop_name": package.shop.name,
        "collection_address": package.shop.collection_address, "collection_area": package.shop.collection_area,
        "start": start.isoformat(), "end": end.isoformat(), "addon_ids": sorted(addon.pk for addon in addons),
        "daily_charge": str(quote["daily_charge"]), "total": str(quote["total"]),
        "commission_rate": str(COMMISSION_RATE), "lines": lines,
        "rental_terms": RENTAL_TERMS,
    }


def prepare_review(user, package_id, start, end, addon_ids, confirmation_key=None):
    # preparing a review only reads and signs the deal, it does not reserve equipment
    customer = require_customer(user)
    package, start, end, addons, quote = _current_choices(package_id, start, end, addon_ids)
    terms = _accepted_terms(package, start, end, addons, quote)
    # keeps the same request key after a failed attempt so old tabs cannot charge again
    payload = {"version": 1, "customer_id": customer.pk, "key": str(confirmation_key or uuid4()), "terms": terms}
    return {"package": package, "quote": quote, "start_date": start, "end_date": end,
        "rental_terms": RENTAL_TERMS,
        "review_token": signing.dumps(payload, salt=REVIEW_SALT, compress=True)}


# check the signed review and its customer before reading the accepted choices
def read_review(token, user, package_id, max_age=None):
    try:
        # the signature fails if someone changes the hidden review data
        payload = signing.loads(token, salt=REVIEW_SALT, max_age=max_age)
        if payload["version"] != 1:
            raise ValueError("Unknown review version")
        UUID(payload["key"])
        terms = payload["terms"]
        date.fromisoformat(terms["start"])
        date.fromisoformat(terms["end"])
    except signing.SignatureExpired as error:
        raise BookingError("Your quote review expired. Please review the current quote again.") from error
    except (signing.BadSignature, KeyError, TypeError, ValueError) as error:
        raise BookingError("This quote review is invalid. Please check your dates and review again.") from error
    # a genuine token still cannot be reused for a different customer or kit
    if payload["customer_id"] != user.pk or terms["package_id"] != package_id:
        raise PermissionDenied("This quote review does not belong to this customer and kit.")
    return payload


# recheck the signed terms and stock before saving one atomic customer purchase
def confirm_booking(user, package_id, token, accept_terms=False):
    if accept_terms is not True:
        raise BookingError("Accept the collection and cancellation terms before confirming.")
    payload = read_review(token, user, package_id)
    key = UUID(payload["key"])
    try:
        # immediate mode obtains the sqlite write lock before checking the final unit
        with transaction.atomic():
            if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
                raise RuntimeError("Booking confirmation requires SQLite immediate transactions.")
            customer = require_customer(user)
            existing = Booking.objects.filter(confirmation_key=key).first()
            if existing:
                if existing.customer_id != customer.pk or existing.package_id != package_id:
                    raise PermissionDenied("This confirmation belongs to another booking.")
                # retrying the same accepted request returns its booking, never another payment
                return existing
            read_review(token, customer, package_id, max_age=REVIEW_SECONDS)
            accepted = payload["terms"]
            package, start, end, addons, quote = _current_choices(package_id,
                accepted["start"], accepted["end"], accepted["addon_ids"])
            # do not silently charge a different deal from the one the customer reviewed
            if _accepted_terms(package, start, end, addons, quote) != accepted:
                raise BookingError("The price or rental details changed. Review the updated quote before confirming.")

            # save the booking header first, then copy each accepted item and its equipment needs
            booking = Booking.objects.create(reference="KL-" + uuid4().hex[:16].upper(),
                customer=customer, package=package, shop=package.shop, start_date=start, end_date=end,
                confirmation_key=key, package_title=accepted["package_title"], package_category=accepted["package_category"],
                shop_name=accepted["shop_name"], collection_address=accepted["collection_address"],
                collection_area=accepted["collection_area"], daily_charge=Decimal(accepted["daily_charge"]),
                total=Decimal(accepted["total"]), commission_rate=Decimal(accepted["commission_rate"]),
                rental_terms=accepted["rental_terms"], initial_end_date=end,
                initial_total=Decimal(accepted["total"]))
            for accepted_line in accepted["lines"]:
                source = {"package_id": accepted_line["source_id"]} if accepted_line["kind"] == "Base" else {"addon_id": accepted_line["source_id"]}
                line = BookingLine.objects.create(booking=booking, kind=accepted_line["kind"],
                    name=accepted_line["name"], description=accepted_line["description"],
                    daily_price=Decimal(accepted_line["daily_price"]), **source)
                for requirement in accepted_line["requirements"]:
                    BookingRequirement.objects.create(line=line, equipment_type_id=requirement["type_id"],
                        equipment_name=requirement["name"], quantity=requirement["quantity"])
            # all three saves share this transaction, a failure undoes the whole purchase
            allocate_units(booking, addons)
            payment = record_initial_payment(booking)
            BookingEvent.objects.create(booking=booking, performed_by=customer, action="Confirmed",
                note=f"Simulated payment {payment.reference} recorded for ${payment.amount}.")
            return booking
    except OperationalError as error:
        # another writer may hold sqlite briefly, retrying the same request is safe
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("The booking service is busy. Please retry confirmation; you will not be charged twice.") from error
        raise
    except (ValidationError, IntegrityError) as error:
        raise BookingError("The booking could not be saved. Nothing was charged. Please review and try again.") from error
