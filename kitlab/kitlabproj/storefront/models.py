from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Booking(models.Model):
    # this is the reservation header needed by availability, confirmation comes later
    STATES = [(state, state) for state in ["Confirmed", "Collected", "Completed", "Cancelled"]]
    reference = models.CharField(max_length=40, unique=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="bookings")
    shop = models.ForeignKey("inventory.Shop", on_delete=models.RESTRICT, related_name="bookings")
    package = models.ForeignKey("inventory.Package", on_delete=models.RESTRICT, related_name="bookings")
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATES, default="Confirmed")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="storefront_booking_date_order")]

    def clean(self):
        if self.package_id and self.shop_id and self.package.shop_id != self.shop_id:
            raise ValidationError("The booking and kit must belong to the same shop.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.reference
