from django import forms

from .models import AddOn, EquipmentType, EquipmentUnit, Package, PackageComponent, Shop


HISTORY_PROTECTION = (
    "This kit has booking history. Keep its existing terms by creating a new draft "
    "for any changes. You can still unpublish it."
)


class ShopForm(forms.ModelForm):
    class Meta:
        model = Shop
        # Owner and approval are intentionally never accepted from a browser.
        fields = ["name", "contact", "description", "collection_address", "collection_area"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class EquipmentTypeForm(forms.ModelForm):
    class Meta:
        model = EquipmentType
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class EquipmentUnitForm(forms.ModelForm):
    class Meta:
        model = EquipmentUnit
        fields = ["equipment_type", "code", "state", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        # The view obtains shop from request.user, never from a submitted shop ID.
        self.instance.shop = shop
        self.fields["equipment_type"].queryset = EquipmentType.objects.filter(shop=shop)
        if self.instance.pk:
            # Keep physical identity stable; retire/recreate a misclassified unit.
            self.fields["equipment_type"].disabled = True
        self.fields["state"].help_text = "Only Active units can be considered for new allocations."

    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        duplicates = EquipmentUnit.objects.filter(shop=self.instance.shop, code=code)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("This unit code is already used by your shop.")
        return code


class PackageForm(forms.ModelForm):
    class Meta:
        model = Package
        # Publication is a separate POST action after components have been saved.
        fields = ["title", "category", "description", "price"]
        labels = {"price": "Daily price (SGD)"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.shop = shop

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.bookings.exists() and self.changed_data:
            raise forms.ValidationError(HISTORY_PROTECTION)
        return cleaned


class PackageComponentForm(forms.ModelForm):
    class Meta:
        model = PackageComponent
        fields = ["equipment_type", "quantity"]
        help_texts = {"quantity": "Physical units of this type required by one kit."}

    def __init__(self, *args, package, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.package = package
        self.fields["equipment_type"].queryset = EquipmentType.objects.filter(shop=package.shop)

    def clean(self):
        cleaned = super().clean()
        if self.instance.package.bookings.exists():
            raise forms.ValidationError(HISTORY_PROTECTION)
        return cleaned


class AddOnForm(forms.ModelForm):
    class Meta:
        model = AddOn
        fields = ["name", "description", "equipment_type", "quantity", "price", "is_active"]
        labels = {"price": "Daily price (SGD)", "is_active": "Available for new quotes"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"quantity": "Physical units supplied when this extra is selected once."}

    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.shop = shop
        self.fields["equipment_type"].queryset = EquipmentType.objects.filter(shop=shop)

    def clean(self):
        cleaned = super().clean()
        # No accepted extra lines exist yet, so conservatively protect every extra
        # linked to a booked kit. Deactivation remains safe and retains the record.
        if (self.instance.pk and self.instance.packages.filter(bookings__isnull=False).exists()
                and any(name != "is_active" for name in self.changed_data)):
            raise forms.ValidationError(
                "This extra is linked to a kit with booking history. Its details are protected; "
                "you can still switch off availability for new quotes."
            )
        return cleaned


class PackageAddOnsForm(forms.Form):
    addons = forms.ModelMultipleChoiceField(
        queryset=AddOn.objects.none(), required=False, widget=forms.CheckboxSelectMultiple,
        label="Allowed add-ons",
        help_text="Only these extras will be offered with this kit. Each extra is selected once.",
    )

    def __init__(self, *args, package, **kwargs):
        super().__init__(*args, **kwargs)
        self.package = package
        self.fields["addons"].queryset = AddOn.objects.filter(
            shop=package.shop, equipment_type__shop=package.shop,
        )
        self.initial["addons"] = package.addons.all()

    def clean(self):
        cleaned = super().clean()
        if self.package.bookings.exists() and self.changed_data:
            raise forms.ValidationError(HISTORY_PROTECTION)
        return cleaned


class ApplicationRevisionForm(forms.Form):
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)


class ApprovalDecisionForm(ApplicationRevisionForm):
    outcome = forms.ChoiceField(choices=[("Approved", "Approve"), ("Rejected", "Reject")])
    reason = forms.CharField(max_length=1000, widget=forms.Textarea(attrs={"rows": 4}))


class PartnerReviewFilterForm(forms.Form):
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] + Shop.APPROVAL_STATES)
    shop = forms.CharField(required=False, max_length=120, label="Shop name")


class PartnerBookingFilterForm(forms.Form):
    date_kind = forms.ChoiceField(label="Date to filter", required=False,
        choices=[("collection", "Collection date"), ("return", "Return date")])
    start = forms.DateField(label="From", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(label="To", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] +
        [(state, state) for state in ["Confirmed", "Collected", "Completed", "Cancelled"]])

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["end"] < data["start"]:
            raise forms.ValidationError("The To date cannot be before the From date.")
        return data
