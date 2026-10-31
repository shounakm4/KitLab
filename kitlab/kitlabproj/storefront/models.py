# keep accepted rentals, simulated money, extensions, support and action history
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
    # keep the first agreed period and charge when extensions increase the current total
    initial_end_date = models.DateField(null=True, blank=True)
    initial_total = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.1000"),
        validators=[MinValueValidator(0), MaxValueValidator(1)])

    # tell django how this model is stored, ordered and checked
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="storefront_booking_date_order"),
            models.CheckConstraint(condition=models.Q(total__isnull=True) | models.Q(total__gt=0), name="storefront_booking_positive_total"),
            models.CheckConstraint(condition=models.Q(commission_rate__gte=0, commission_rate__lte=1), name="storefront_booking_commission_range"),
        ]

    # count both the start date and the return date as paid rental days
    @property
    def rental_days(self):
        return (self.end_date - self.start_date).days + 1

    @property
    def display_status(self):
        # a return awaits completion only while the rental is still collected
        if self.status == "Collected" and getattr(self, "return_record", None) is not None:
            return "Returned — awaiting completion"
        return self.status

    @property
    def cancellation_cutoff(self):
        # the rental policy follows the project's singapore timezone, not the browser clock
        return timezone.make_aware(datetime.combine(self.start_date, time(9)), timezone.get_default_timezone())

    @property
    def extension_cutoff(self):
        # requests close one hour before the 18:00 return deadline
        return timezone.make_aware(datetime.combine(self.end_date, time(17)), timezone.get_default_timezone())

    # check the shop, accepted totals and original rental period before saving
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
            if not self.initial_end_date or self.initial_total is None:
                raise ValidationError("A purchase must keep its original period and amount.")
            if not self.start_date <= self.initial_end_date <= self.end_date:
                raise ValidationError("The original rental period must stay inside the current period.")
            if self.initial_total != self.daily_charge * ((self.initial_end_date - self.start_date).days + 1):
                raise ValidationError("The original charge must match the original rental period.")

    def save(self, *args, **kwargs):
        # run the model checks even when saving through a service or shell
        self.full_clean()
        return super().save(*args, **kwargs)

    # show a readable label when this record is displayed
    def __str__(self):
        return self.reference


class SupportCase(CheckedModel):
    # a case belongs to a purchase; resolving it never changes that purchase
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="support_cases")
    request_key = models.UUIDField(default=uuid4)
    subject = models.CharField(max_length=120)
    description = models.TextField(max_length=4000)
    status = models.CharField(max_length=8, choices=[("Open", "Open"), ("Resolved", "Resolved")], default="Open")
    response = models.TextField(max_length=4000, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["booking", "request_key"], name="storefront_unique_support_request"),
            models.CheckConstraint(condition=(
                models.Q(status="Open", response="", resolved_by__isnull=True, resolved_at__isnull=True) |
                (models.Q(status="Resolved", resolved_by__isnull=False, resolved_at__isnull=False) & ~models.Q(response=""))
            ), name="storefront_support_resolution"),
        ]

    # require a real purchase, a written issue and a reply for resolved cases
    def clean(self):
        if self.booking_id and not self.booking.confirmation_key:
            raise ValidationError("Support is available only for customer purchases.")
        if not self.subject.strip() or not self.description.strip():
            raise ValidationError("Enter a subject and description.")
        if self.status == "Resolved" and not self.response.strip():
            raise ValidationError("Enter a response before resolving this case.")


class BookingLine(CheckedModel):
    # one line is the base kit or one selected extra, with its accepted daily price
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="lines")
    kind = models.CharField(max_length=5, choices=[("Base", "Base"), ("AddOn", "AddOn")])
    package = models.ForeignKey("inventory.Package", on_delete=models.RESTRICT, null=True, blank=True)
    addon = models.ForeignKey("inventory.AddOn", on_delete=models.RESTRICT, null=True, blank=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    daily_price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])

    # tell django how this model is stored, ordered and checked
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

    # keep each accepted kit or extra inside the bookings shop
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

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["line", "equipment_type"], name="storefront_unique_line_requirement"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="storefront_requirement_positive_quantity"),
        ]

    # keep accepted equipment requirements inside the bookings shop
    def clean(self):
        if self.line_id and self.equipment_type_id and self.line.booking.shop_id != self.equipment_type.shop_id:
            raise ValidationError("Required equipment must belong to the booking's shop.")


class Payment(CheckedModel):
    # this is a simulated ledger entry, no card, bank or real payment is involved
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="payments")
    reference = models.CharField(max_length=24, unique=True, default=payment_reference)
    request_key = models.UUIDField(unique=True)
    kind = models.CharField(max_length=10, choices=[("Initial", "Initial"), ("Extension", "Extension")], default="Initial")
    extension = models.OneToOneField("RentalExtension", on_delete=models.RESTRICT, null=True, blank=True, related_name="payment")
    amount = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    created_at = models.DateTimeField(auto_now_add=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking"], condition=models.Q(kind="Initial"), name="storefront_one_initial_payment"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="storefront_payment_positive_amount"),
            models.CheckConstraint(condition=models.Q(kind="Initial", extension__isnull=True) |
                models.Q(kind="Extension", extension__isnull=False), name="storefront_payment_source"),
        ]

    # match the simulated charge and retry key to its original purchase or extension
    def clean(self):
        if self.booking_id and self.kind == "Initial":
            if self.amount != self.booking.initial_total or self.request_key != self.booking.confirmation_key:
                raise ValidationError("The initial payment must match the original accepted charge and request key.")
        if self.extension_id and self.kind == "Extension":
            if self.extension.booking_id != self.booking_id or self.amount != self.extension.charge or self.request_key != self.extension.request_key:
                raise ValidationError("The extension payment must match its booking, charge and request key.")


class BookingEvent(CheckedModel):
    # keep who performed a booking action and when it happened
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="events")
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    action = models.CharField(max_length=20, default="Confirmed")
    note = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)

    # tell django how this model is stored, ordered and checked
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

    # tell django how this model is stored, ordered and checked
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="storefront_refund_positive_amount")]

    # allow only the owning customers full original-payment refund on a cancelled booking
    def clean(self):
        if self.payment_id:
            booking = self.payment.booking
            if self.payment.kind != "Initial" or self.amount != self.payment.amount or self.amount != booking.total:
                raise ValidationError("Cancellation must refund the full original simulated payment.")
            if booking.status != "Cancelled":
                raise ValidationError("A cancellation refund needs a cancelled booking.")
            if self.performed_by_id != booking.customer_id:
                # an employee refund needs an active trusted actor and a recorded business reason
                actor = self.performed_by
                if (not actor.is_active or not actor.groups.filter(name="Platform employees").exists()
                        or not self.reason.strip() or self.reason == "Customer cancellation before collection cutoff"):
                    raise ValidationError("Only the owning customer or a reasoned employee cancellation can refund.")


class RentalExtension(CheckedModel):
    # each accepted extension keeps its own dates, original rate and extra charge
    booking = models.ForeignKey(Booking, on_delete=models.RESTRICT, related_name="extensions")
    request_key = models.UUIDField(unique=True)
    previous_end_date = models.DateField()
    new_end_date = models.DateField()
    extra_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    daily_charge = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    charge = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    commission_rate = models.DecimalField(max_digits=5, decimal_places=4, validators=[MinValueValidator(0), MaxValueValidator(1)])
    cutoff_at = models.DateTimeField()
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["booking", "new_end_date"], name="storefront_unique_extension_end"),
            models.CheckConstraint(condition=models.Q(new_end_date__gt=models.F("previous_end_date")), name="storefront_extension_date_order"),
            models.CheckConstraint(condition=models.Q(charge__gt=0, extra_days__gt=0), name="storefront_extension_positive_charge"),
        ]

    # check the extra days, original rate, ownership and collected rental period
    def clean(self):
        if self.previous_end_date and self.new_end_date:
            if self.extra_days != (self.new_end_date - self.previous_end_date).days:
                raise ValidationError("Extra days must match the extension interval.")
        if self.daily_charge is not None and self.charge != self.daily_charge * self.extra_days:
            raise ValidationError("The charge must use the accepted daily rate and extra days.")
        if self.booking_id:
            if self.daily_charge != self.booking.daily_charge or self.commission_rate != self.booking.commission_rate:
                raise ValidationError("Extensions must preserve the original daily rate and commission.")
            if self.performed_by_id != self.booking.customer_id:
                raise ValidationError("Only the owning customer can extend this rental.")
            if self._state.adding and (self.booking.status != "Collected" or self.previous_end_date != self.booking.end_date):
                raise ValidationError("An extension must start from the current collected rental's end date.")


class Earning(CheckedModel):
    # one completed rental keeps its accepted gross, commission and partner share
    booking = models.OneToOneField(Booking, on_delete=models.RESTRICT, related_name="earning")
    gross = models.DecimalField(max_digits=8, decimal_places=2)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=4)
    commission = models.DecimalField(max_digits=8, decimal_places=2)
    partner_amount = models.DecimalField(max_digits=8, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(gross__gt=0, commission__gte=0, partner_amount__gte=0), name="earning_nonnegative_parts"),
            models.CheckConstraint(condition=models.Q(gross=models.F("commission") + models.F("partner_amount")), name="earning_parts_match_gross"),
        ]

    @property
    def commission_percent(self):
        # convert the preserved rate for display only
        return self.commission_rate * 100

    def clean(self):
        # validate preserved booking amounts instead of reading editable catalogue prices
        from decimal import ROUND_HALF_UP
        if self.booking_id:
            expected = (self.gross * self.commission_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if (self.booking.status != "Completed" or self.gross != self.booking.total
                    or self.commission_rate != self.booking.commission_rate or self.commission != expected
                    or self.partner_amount != self.gross - self.commission):
                raise ValidationError("Earnings must match the completed rental and accepted commission.")

