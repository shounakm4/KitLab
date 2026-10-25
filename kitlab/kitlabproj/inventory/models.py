from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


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

    def __str__(self):
        return self.name


class EquipmentType(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="equipment_types")
    name = models.CharField(max_length=120)
    description = models.TextField(max_length=1000, blank=True)

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self):
        return self.name


class EquipmentUnit(models.Model):
    STATES = [("Active", "Active"), ("Maintenance", "Maintenance"), ("Retired", "Retired")]

    shop = models.ForeignKey(Shop, on_delete=models.RESTRICT, related_name="units")
    equipment_type = models.ForeignKey(
        EquipmentType, on_delete=models.RESTRICT, related_name="units"
    )
    code = models.CharField(max_length=40, help_text="Unique within your shop, e.g. PROJ-001")
    state = models.CharField(max_length=11, choices=STATES, default="Active")
    notes = models.TextField(max_length=1000, blank=True)

    class Meta:
        ordering = ["code", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["shop", "code"], name="inventory_unique_shop_unit_code")
        ]

    def clean(self):
        super().clean()
        if self.equipment_type_id and self.shop_id:
            if self.equipment_type.shop_id != self.shop_id:
                raise ValidationError({"equipment_type": "Choose an equipment type from your shop."})

    def __str__(self):
        return self.code
