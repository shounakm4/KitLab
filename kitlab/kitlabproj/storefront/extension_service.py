# review and charge extra rental days while keeping the same units and original rate
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from inventory.preparation import check_extension_availability
from .booking_service import BookingError, REVIEW_SECONDS, require_customer
from .forms import ExtensionForm
from .models import Booking, BookingEvent, RentalExtension
from .oversight import booking_money
from .payments import record_extension_payment


EXTENSION_SALT = "storefront.extension-review"
MAX_AMOUNT = Decimal("999999.99")


def owned_rental(user, reference):
    # keep ownership in the lookup so a guessed reference cannot expose another rental
    customer = require_customer(user)
    return get_object_or_404(Booking.objects.select_related("shop", "package"),
        customer=customer, reference=reference, confirmation_key__isnull=False)


def extension_options(booking):
    # availability for a particular new end date is checked when the customer asks for a quote
    options = {"allowed": False, "reason": "", "cutoff": booking.extension_cutoff}
    if booking.status != "Collected":
        options["reason"] = "Extensions become available only after your rental has been collected."
    elif getattr(booking, "return_record", None) is not None:
        options["reason"] = "A returned kit cannot be extended."
    elif timezone.now() >= options["cutoff"]:
        options["reason"] = "Extensions close at 17:00 on the current return day, Singapore time."
    elif booking_money(booking)["issues"]:
        options["reason"] = "The rental's payment records need checking before an extension."
    else:
        options["allowed"] = True
    return options


# check the extra interval and calculate its charge from the original accepted rate
def _extension_quote(booking, new_end):
    options = extension_options(booking)
    if not options["allowed"]:
        raise BookingError(options["reason"])
    form = ExtensionForm({"new_end": new_end}, booking=booking)
    if not form.is_valid():
        raise BookingError(" ".join(form.errors["new_end"]))
    new_end = form.cleaned_data["new_end"]
    result = check_extension_availability(booking, new_end)
    if not result["available"]:
        raise BookingError(result["reason"])
    # the old return day is already paid for, so count only the newly added days
    extra_days = (new_end - booking.end_date).days
    charge = booking.daily_charge * extra_days
    new_total = booking.total + charge
    if charge > MAX_AMOUNT or new_total > MAX_AMOUNT:
        raise BookingError("This extension exceeds the supported amount. Choose a nearer return date.")
    return {
        "previous_end": booking.end_date.isoformat(), "new_end": new_end.isoformat(),
        "extra_days": extra_days, "daily_charge": str(booking.daily_charge),
        "commission_rate": str(booking.commission_rate), "charge": str(charge),
        "previous_total": str(booking.total), "new_total": str(new_total),
        "cutoff": booking.extension_cutoff.isoformat(),
        "unit_ids": sorted(unit_id for ids in result["unit_ids_by_type"].values() for unit_id in ids),
    }


def prepare_extension_review(user, reference, new_end, request_key=None):
    # a review checks the already assigned units but does not change dates or money
    booking = owned_rental(user, reference)
    terms = _extension_quote(booking, new_end)
    payload = {"version": 1, "customer_id": user.pk, "reference": reference,
        "key": str(request_key or uuid4()), "terms": terms}
    return {"booking": booking, "extension_quote": terms,
        "extension_previous_end": date.fromisoformat(terms["previous_end"]),
        "extension_new_end": date.fromisoformat(terms["new_end"]),
        "review_token": signing.dumps(payload, salt=EXTENSION_SALT, compress=True)}


# check the signed extension review, its owner and its optional expiry limit
def read_extension_review(token, user, reference, max_age=None):
    try:
        # a hidden field is editable, so verify the signature before using its dates or price
        payload = signing.loads(token, salt=EXTENSION_SALT, max_age=max_age)
        if payload["version"] != 1:
            raise ValueError("Unknown review version")
        UUID(payload["key"])
        date.fromisoformat(payload["terms"]["new_end"])
        date.fromisoformat(payload["terms"]["previous_end"])
    except signing.SignatureExpired as error:
        raise BookingError("Your extension review expired. Please check it again.") from error
    except (signing.BadSignature, ValueError, KeyError, TypeError) as error:
        raise BookingError("This extension review is invalid. Please request another quote.") from error
    if payload["customer_id"] != user.pk or payload["reference"] != reference:
        raise PermissionDenied("This extension review belongs to another customer or booking.")
    return payload


# recheck the quote and extend the same units with one extra payment and event
def confirm_extension(user, reference, token, accept_charge=False):
    if accept_charge is not True:
        raise BookingError("Accept the extra charge before confirming this extension.")
    payload = read_extension_review(token, user, reference)
    terms = payload["terms"]
    try:
        # lock before reading dates and stock, just like the original booking confirmation
        with transaction.atomic():
            if connection.vendor != "sqlite" or connection.transaction_mode != "IMMEDIATE":
                raise RuntimeError("Extension confirmation requires SQLite immediate transactions.")
            booking = owned_rental(user, reference)
            existing = RentalExtension.objects.filter(request_key=UUID(payload["key"])).first()
            if existing is None:
                # two review tabs aiming for the same return day must not charge twice
                existing = booking.extensions.filter(new_end_date=terms["new_end"]).first()
            if existing:
                if (existing.booking_id != booking.pk or existing.previous_end_date.isoformat() != terms["previous_end"] or
                    existing.new_end_date.isoformat() != terms["new_end"] or str(existing.charge) != terms["charge"]):
                    raise BookingError("This extension request does not match the recorded extension.")
                return existing
            read_extension_review(token, user, reference, max_age=REVIEW_SECONDS)
            if _extension_quote(booking, terms["new_end"]) != terms:
                raise BookingError("The rental dates or details changed. Review the extension again before paying.")

            extension = RentalExtension.objects.create(booking=booking, request_key=UUID(payload["key"]),
                previous_end_date=booking.end_date, new_end_date=date.fromisoformat(terms["new_end"]),
                extra_days=terms["extra_days"], daily_charge=Decimal(terms["daily_charge"]),
                charge=Decimal(terms["charge"]), commission_rate=booking.commission_rate,
                cutoff_at=booking.extension_cutoff, performed_by=booking.customer)
            booking.end_date = extension.new_end_date
            booking.total = Decimal(terms["new_total"])
            booking.save(update_fields=["end_date", "total"])
            # extend these same allocation rows, never replace the physical units
            for allocation in booking.allocations.all():
                allocation.booking = booking
                allocation.end_date = extension.new_end_date
                allocation.save(update_fields=["end_date"])
            payment = record_extension_payment(extension)
            BookingEvent.objects.create(booking=booking, performed_by=booking.customer, action="Extended",
                note=f"Return moved from {extension.previous_end_date} to {extension.new_end_date}. Simulated payment {payment.reference}: ${payment.amount}.")
            return extension
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise BookingError("The booking service is busy. Retry the same extension confirmation; it will not charge twice.") from error
        raise
    except (ValidationError, IntegrityError) as error:
        raise BookingError("The extension could not be saved. No extension changes were charged or saved. Please review again.") from error
