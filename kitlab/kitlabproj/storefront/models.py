from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal
from uuid import uuid4
from datetime import datetime, time
from django.utils import timezone

from inventory.models import CheckedModel


def payment_reference():
    # make a readable payment reference without using customer information
    return "PAY-" + uuid4().hex[:16].upper()


def refund_reference():
    # give the simulated refund its own reference without replacing the original payment
    return "REF-" + uuid4().hex[:16].upper()


class Booking(models.Model):
    # the accepted deal stays here even if the shop edits its catalogue later
    STATES = [(state, state) for state in ["Confirmed", "Collected", "Completed", "Cancelled"]]
    reference = models.CharField(max_length=40, unique=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="bookings")
    shop = models.ForeignKey("inventory.Shop", on_delete=models.RESTRICT, related_name="bookings")
    package = models.ForeignKey("inventory.Package", on_delete=models.RESTRICT, related_name="bookings")
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATES, default="Confirmed")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    # the unique key identifies one confirmation attempt, even when it is submitted twice
    confirmation_key = models.UUIDField(null=True, blank=True, unique=True)
    # these are copied details, not labels read from the live catalogue later
    package_title = models.CharField(max_length=120, blank=True)
    package_category = models.CharField(max_length=80, blank=True)
    shop_name = models.CharField(max_length=120, blank=True)
    collection_address = models.CharField(max_length=255, blank=True)
    collection_area = models.CharField(max_length=80, blank=True)
    rental_terms = models.TextField(blank=True)
    # keep the accepted charge and original fee rate for later refunds and earnings
    daily_charge = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    total = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.1000"),
        validators=[MinValueValidator(0), MaxValueValidator(1)])

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="storefront_booking_date_order"),
            models.CheckConstraint(condition=models.Q(total__isnull=True) | models.Q(total__gt=0), name="storefront_booking_positive_total"),
            models.CheckConstraint(condition=models.Q(commission_rate__gte=0, commission_rate__lte=1), name="storefront_booking_commission_range"),
        ]

    @property
    def rental_days(self):
        return (self.end_date - self.start_date).days + 1

    @property
    def cancellation_cutoff(self):
        # the rental policy follows the project's singapore timezone, not the browser clock
        return timezone.make_aware(datetime.combine(self.start_date, time(9)), timezone.get_default_timezone())

    def clean(self):
        if self.package_id and self.shop_id and self.package.shop_id != self.shop_id:
            raise ValidationError("The booking and kit must belong to the same shop.")
        # older demo stock reservations have no purchase key or payment snapshots
        if self.confirmation_key:
            if not all([self.package_title, self.shop_name, self.collection_address]):
                raise ValidationError("A purchase must preserve its kit and collection details.")
            if self.daily_charge is None or self.total is None or self.daily_charge <= 0:
                raise ValidationError("A purchase must have a positive accepted charge.")
            if self.start_date and self.end_date and self.total != self.daily_charge * self.rental_days:
                raise ValidationError("The accepted total must match the daily charge and rental days.")

    def save(self, *args, **kwargs):
        # run the model checks even when saving through a service or shell
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.reference


class BookingLine(CheckedModel):
    # one line is the base kit or one selected extra, with its accepted daily price
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="lines")
    kind = models.CharField(max_length=5, choices=[("Base", "Base"), ("AddOn", "AddOn")])
    package = models.ForeignKey("inventory.Package", on_delete=models.RESTRICT, null=True, blank=True)
    addon = models.ForeignKey("inventory.AddOn", on_delete=models.RESTRICT, null=True, blank=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    daily_price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])

    class Meta:
        ordering = ["pk"]
        constraints = [
            # each line must point to exactly one kind of source
            models.CheckConstraint(condition=(models.Q(kind="Base", package__isnull=False, addon__isnull=True) |
                models.Q(kind="AddOn", addon__isnull=False, package__isnull=True)), name="storefront_line_source"),
            models.UniqueConstraint(fields=["booking"], condition=models.Q(kind="Base"), name="storefront_one_base_line"),
            models.UniqueConstraint(fields=["booking", "addon"], name="storefront_unique_booking_addon"),
            models.CheckConstraint(condition=models.Q(daily_price__gt=0), name="storefront_line_positive_price"),
        ]

    def clean(self):
        source = self.package if self.package_id else self.addon if self.addon_id else None
        if source and self.booking_id and source.shop_id != self.booking.shop_id:
            raise ValidationError("Booking choices must belong to the booking's shop.")


class BookingRequirement(CheckedModel):
    # names and quantities are copied now, later catalogue edits do not rewrite them
    line = models.ForeignKey(BookingLine, on_delete=models.RESTRICT, related_name="requirements")
    equipment_type = models.ForeignKey("inventory.EquipmentType", on_delete=models.RESTRICT)
    equipment_name = models.CharField(max_length=120)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["line", "equipment_type"], name="storefront_unique_line_requirement"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="storefront_requirement_positive_quantity"),
        ]

    def clean(self):
        if self.line_id and self.equipment_type_id and self.line.booking.shop_id != self.equipment_type.shop_id:
            raise ValidationError("Required equipment must belong to the booking's shop.")


class Payment(CheckedModel):
    # this is a simulated ledger entry, no card, bank or real payment is involved
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="payments")
    reference = models.CharField(max_length=24, unique=True, default=payment_reference)
    request_key = models.UUIDField(unique=True)
    kind = models.CharField(max_length=10, choices=[("Initial", "Initial")], default="Initial")
    amount = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking"], condition=models.Q(kind="Initial"), name="storefront_one_initial_payment"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="storefront_payment_positive_amount"),
        ]

    def clean(self):
        if self.booking_id and (self.amount != self.booking.total or self.request_key != self.booking.confirmation_key):
            raise ValidationError("The initial payment must match the accepted booking and request key.")


class BookingEvent(CheckedModel):
    # keep who performed a booking action and when it happened
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="events")
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    action = models.CharField(max_length=20, default="Confirmed")
    note = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp", "-pk"]


class Refund(CheckedModel):
    # keep the payment as history and record its full reversal separately
    # one-to-one allows only one refund to be attached to the same payment
    payment = models.OneToOneField(Payment, on_delete=models.RESTRICT, related_name="refund")
    reference = models.CharField(max_length=24, unique=True, default=refund_reference)
    amount = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    reason = models.CharField(max_length=255, default="Customer cancellation before collection cutoff")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="storefront_refund_positive_amount")]

    def clean(self):
        if self.payment_id:
            booking = self.payment.booking
            if self.payment.kind != "Initial" or self.amount != self.payment.amount or self.amount != booking.total:
                raise ValidationError("Cancellation must refund the full original simulated payment.")
            if booking.status != "Cancelled":
                raise ValidationError("A cancellation refund needs a cancelled booking.")
            if self.performed_by_id != booking.customer_id:
                raise ValidationError("Only the owning customer can request this cancellation refund.")
