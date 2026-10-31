# define shops, equipment, kits, reservations and partner action history
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal


# store one owner's shop and collection details
class Shop(models.Model):
    APPROVAL_STATES = [
        ("Pending", "Pending"),
        ("Approved", "Approved"),
        ("Rejected", "Rejected"),
    ]

    # One owner manages one shop. Registration/approval workflows belong to C.
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="shop"
    )
    name = models.CharField(max_length=120)
    contact = models.CharField(max_length=120, help_text="Business phone or email")
    description = models.TextField(max_length=2000)
    collection_address = models.CharField(max_length=255)
    collection_area = models.CharField(max_length=80)
    approval_status = models.CharField(
        max_length=8, choices=APPROVAL_STATES, default="Pending"
    )

    # changes the version when business details change so an old review is rejected
    review_revision = models.PositiveIntegerField(default=1)

    # use the shop name when displaying this record
    def __str__(self):
        return self.name


# describe a kind of equipment, such as a projector
class EquipmentType(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="equipment_types")
    name = models.CharField(max_length=120)
    description = models.TextField(max_length=1000, blank=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["name", "pk"]

    # use the equipment name when displaying this record
    def __str__(self):
        return self.name


# store one physical item and its current condition
class EquipmentUnit(models.Model):
    STATES = [("Active", "Active"), ("Maintenance", "Maintenance"), ("Retired", "Retired")]

    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="units")
    equipment_type = models.ForeignKey(
        EquipmentType, on_delete=models.RESTRICT, related_name="units"
    )
    code = models.CharField(max_length=40, help_text="Unique within your shop, e.g. PROJ-001")
    state = models.CharField(max_length=11, choices=STATES, default="Active")
    notes = models.TextField(max_length=1000, blank=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["code", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["shop", "code"], name="inventory_unique_shop_unit_code")
        ]

    # check that the item and its type belong to the same shop
    def clean(self):
        super().clean()
        if self.equipment_type_id and self.shop_id:
            if self.equipment_type.shop_id != self.shop_id:
                raise ValidationError({"equipment_type": "Choose an equipment type from your shop."})

    # use the unit code to identify this physical item
    def __str__(self):
        return self.code


class CheckedModel(models.Model):
    # these new shared records are checked when saved from a form, command or shell
    class Meta:
        abstract = True

    # run the model checks before writing this record to the database
    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


# store the base kit that a shop can publish after its contents pass checks
class Package(CheckedModel):
    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="packages")
    title = models.CharField(max_length=120)
    category = models.CharField(max_length=80)
    description = models.TextField(max_length=2000)
    price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    is_published = models.BooleanField(default=False)
    # keeps employee hiding separate from the owner's publication choice
    is_hidden = models.BooleanField(default=False)  # Only platform moderation changes this.
    addons = models.ManyToManyField("AddOn", through="PackageAddOn", related_name="packages")

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["title", "pk"]
        constraints = [models.CheckConstraint(condition=models.Q(price__gt=0), name="inventory_package_positive_price")]

    # require usable pricing and valid contents before a kit can be published
    def clean(self):
        if self.is_published:
            if not self.shop_id or self.shop.approval_status != "Approved":
                raise ValidationError("Only an approved shop can publish a kit.")
            if not self.pk or not self.components.exists():
                raise ValidationError("Add at least one component before publishing.")
            if self.components.exclude(equipment_type__shop_id=self.shop_id).exists():
                raise ValidationError("Every component must belong to the kit's shop.")

    # show a readable label when this record is displayed
    def __str__(self):
        return self.title


# record how many items of one equipment type a kit needs
class PackageComponent(CheckedModel):
    package = models.ForeignKey(Package, on_delete=models.RESTRICT, related_name="components")
    equipment_type = models.ForeignKey(EquipmentType, on_delete=models.RESTRICT, related_name="package_components")
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["package", "equipment_type"], name="inventory_unique_package_type"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="inventory_component_positive_quantity"),
        ]

    # keep required equipment inside the kits own shop
    def clean(self):
        if self.package_id and self.equipment_type_id:
            if self.package.shop_id != self.equipment_type.shop_id:
                raise ValidationError("Choose equipment from the kit's shop.")


# store one optional extra with its own daily price and equipment quantity
class AddOn(CheckedModel):
    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="addons")
    equipment_type = models.ForeignKey(EquipmentType, on_delete=models.RESTRICT, related_name="addons")
    name = models.CharField(max_length=120)
    description = models.TextField(max_length=1000, blank=True)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    is_active = models.BooleanField(default=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["name", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="inventory_addon_positive_quantity"),
            models.CheckConstraint(condition=models.Q(price__gt=0), name="inventory_addon_positive_price"),
        ]

    # keep the extras equipment inside its own shop
    def clean(self):
        if self.shop_id and self.equipment_type_id and self.shop_id != self.equipment_type.shop_id:
            raise ValidationError("Choose equipment from the add-on's shop.")

    # show a readable label when this record is displayed
    def __str__(self):
        return self.name


# link a kit to the extras that its shop explicitly allows
class PackageAddOn(CheckedModel):
    package = models.ForeignKey(Package, on_delete=models.RESTRICT, related_name="addon_links")
    addon = models.ForeignKey(AddOn, on_delete=models.RESTRICT, related_name="package_links")

    # tell django how this model is stored, ordered and checked
    class Meta:
        constraints = [models.UniqueConstraint(fields=["package", "addon"], name="inventory_unique_package_addon")]

    # link only a kit and extra belonging to the same shop
    def clean(self):
        if self.package_id and self.addon_id and self.package.shop_id != self.addon.shop_id:
            raise ValidationError("Choose an add-on from the kit's shop.")


class UnitAllocation(CheckedModel):
    # a dated reservation names the exact physical unit, even when kits share a type
    booking = models.ForeignKey("storefront.Booking", on_delete=models.RESTRICT, related_name="allocations")
    unit = models.ForeignKey(EquipmentUnit, on_delete=models.RESTRICT, related_name="allocations")
    start_date = models.DateField()
    end_date = models.DateField()

    # tell django how this model is stored, ordered and checked
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking", "unit"], name="inventory_unique_booking_unit"),
            models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="inventory_allocation_date_order"),
        ]

    # match the exact units shop and reservation dates to its booking
    def clean(self):
        if self.booking_id and self.unit_id:
            if self.booking.shop_id != self.unit.shop_id or self.unit.shop_id != self.unit.equipment_type.shop_id:
                raise ValidationError("Allocated units must belong to the booking's shop.")
            if self.start_date != self.booking.start_date or self.end_date != self.booking.end_date:
                raise ValidationError("Allocation dates must match the booking dates.")


# keep the employee, reason and shop details from an application review
class ApprovalDecision(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="approval_decisions")
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    outcome = models.CharField(max_length=8, choices=[("Approved", "Approved"), ("Rejected", "Rejected")])
    reason = models.TextField(max_length=1000)
    reviewed_revision = models.PositiveIntegerField()
    details = models.JSONField()  # preserves the business details that were reviewed
    created_at = models.DateTimeField(auto_now_add=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["shop", "reviewed_revision"], name="unique_shop_review_revision")
        ]


# keep each hide or restore decision as a separate history record
class ListingModeration(CheckedModel):
    package = models.ForeignKey(Package, on_delete=models.RESTRICT, related_name="moderation_history")
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    action = models.CharField(max_length=7, choices=[("Hide", "Hide"), ("Restore", "Restore")])
    reason = models.TextField(max_length=1000)
    request_key = models.UUIDField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["-created_at", "-pk"]


class KitReturn(CheckedModel):
    # one return confirms that every assigned item, including extras, came back
    booking = models.OneToOneField("storefront.Booking", on_delete=models.RESTRICT, related_name="return_record")
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    created_at = models.DateTimeField(auto_now_add=True)

    # check that the parent booking and acting shop owner match this record
    def clean(self):
        if self.booking_id and self.performed_by_id:
            if self.booking.shop.owner_id != self.performed_by_id:
                raise ValidationError("Only the shop owner can record this return.")
            if self._state.adding and self.booking.status != "Collected":
                raise ValidationError("Only collected rentals can be returned.")


class UnitInspection(CheckedModel):
    # each physical item keeps its own condition and notes within the whole-kit return
    kit_return = models.ForeignKey(KitReturn, on_delete=models.RESTRICT, related_name="inspections")
    allocation = models.OneToOneField(UnitAllocation, on_delete=models.RESTRICT, related_name="inspection")
    condition = models.CharField(max_length=7, choices=[("Good", "Good"), ("Damaged", "Damaged")])
    notes = models.CharField(max_length=1000, blank=True)

    # tell django how this model is stored, ordered and checked
    class Meta:
        ordering = ["allocation_id"]

    # match the returned allocation to its parent return and require damage notes
    def clean(self):
        if self.kit_return_id and self.allocation_id:
            if self.allocation.booking_id != self.kit_return.booking_id:
                raise ValidationError("Inspect only units allocated to this returned kit.")
        if self.condition == "Damaged" and not self.notes.strip():
            raise ValidationError({"notes": "Describe the damage."})


class UnitConditionEvent(CheckedModel):
    # keep the reason and owner for each deliberate condition change
    ACTIONS = [("Maintenance", "Mark maintenance"), ("Retire", "Retire unit"), ("Repair", "Complete repair")]
    unit = models.ForeignKey(EquipmentUnit, on_delete=models.RESTRICT, related_name="condition_events")
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT)
    action = models.CharField(max_length=11, choices=ACTIONS)
    previous_state = models.CharField(max_length=11, choices=EquipmentUnit.STATES)
    new_state = models.CharField(max_length=11, choices=EquipmentUnit.STATES)
    reason = models.CharField(max_length=1000)
    request_key = models.UUIDField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    # reject foreign ownership and transitions outside the maintenance rules
    def clean(self):
        if self.unit_id and self.performed_by_id and self.unit.shop.owner_id != self.performed_by_id:
            raise ValidationError("Only the unit's shop owner can change its condition.")
        allowed = {"Maintenance": {("Active", "Maintenance")},
            "Retire": {("Active", "Retired"), ("Maintenance", "Retired")},
            "Repair": {("Maintenance", "Active")}}
        if (self.previous_state, self.new_state) not in allowed.get(self.action, set()):
            raise ValidationError("This condition change is not allowed.")
        if not self.reason.strip():
            raise ValidationError({"reason": "Explain the maintenance, retirement or completed repair."})
