# check partner forms and limit their choices to the owned shop or booking
from django import forms

from .models import AddOn, EquipmentType, EquipmentUnit, Package, PackageComponent, Shop


HISTORY_PROTECTION = (
    "This kit has booking history. Keep its existing terms by creating a new draft "
    "for any changes. You can still unpublish it."
)


# choose which shop details the owner can edit
class ShopForm(forms.ModelForm):
    # choose the model and fields shown by this form
    class Meta:
        model = Shop
        # Owner and approval are intentionally never accepted from a browser.
        fields = ["name", "contact", "description", "collection_address", "collection_area"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


# collect the name and description of an equipment type
class EquipmentTypeForm(forms.ModelForm):
    # choose the model and fields shown by this form
    class Meta:
        model = EquipmentType
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


# collect details for one physical item
class EquipmentUnitForm(forms.ModelForm):
    # choose the model and fields shown by this form
    class Meta:
        model = EquipmentUnit
        fields = ["equipment_type", "code", "state", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    # only offer equipment types from the owner's shop
    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        # The view obtains shop from request.user, never from a submitted shop ID.
        self.instance.shop = shop
        self.fields["equipment_type"].queryset = EquipmentType.objects.filter(shop=shop)
        if self.instance.pk:
            # Keep physical identity stable; retire/recreate a misclassified unit.
            self.fields["equipment_type"].disabled = True
        # condition changes use a separate audited action; new items start active
        self.fields["state"].disabled = True
        self.fields["state"].help_text = "Use Maintenance and repair to change condition with a recorded reason."

    # remove extra spaces and reject a repeated unit code
    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        duplicates = EquipmentUnit.objects.filter(shop=self.instance.shop, code=code)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("This unit code is already used by your shop.")
        return code


# collect a kit's details and daily price
class PackageForm(forms.ModelForm):
    # choose the model and fields shown by this form
    class Meta:
        model = Package
        # Publication is a separate POST action after components have been saved.
        fields = ["title", "category", "description", "price"]
        labels = {"price": "Daily price (SGD)"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    # link the kit to the shop supplied by the view
    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.shop = shop

    # keep booked kit details unchanged
    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.bookings.exists() and self.changed_data:
            raise forms.ValidationError(HISTORY_PROTECTION)
        return cleaned


# collect the equipment type and quantity needed by a kit
class PackageComponentForm(forms.ModelForm):
    # choose the model and fields shown by this form
    class Meta:
        model = PackageComponent
        fields = ["equipment_type", "quantity"]
        help_texts = {"quantity": "Physical units of this type required by one kit."}

    # only offer equipment types from the kit's shop
    def __init__(self, *args, package, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.package = package
        self.fields["equipment_type"].queryset = EquipmentType.objects.filter(shop=package.shop)

    # protect equipment requirements used by earlier bookings
    def clean(self):
        cleaned = super().clean()
        if self.instance.package.bookings.exists():
            raise forms.ValidationError(HISTORY_PROTECTION)
        return cleaned


# collect an extra's equipment, quantity and daily price
class AddOnForm(forms.ModelForm):
    # choose the model and fields shown by this form
    class Meta:
        model = AddOn
        fields = ["name", "description", "equipment_type", "quantity", "price", "is_active"]
        labels = {"price": "Daily price (SGD)", "is_active": "Available for new quotes"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        help_texts = {"quantity": "Physical units supplied when this extra is selected once."}

    # keep the extra and its equipment in this shop
    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.shop = shop
        self.fields["equipment_type"].queryset = EquipmentType.objects.filter(shop=shop)

    # protect booked extras while still allowing deactivation
    def clean(self):
        cleaned = super().clean()
        # keep this existing guard for extras linked to booked kits
        if (self.instance.pk and self.instance.packages.filter(bookings__isnull=False).exists()
                and any(name != "is_active" for name in self.changed_data)):
            raise forms.ValidationError(
                "This extra is linked to a kit with booking history. Its details are protected; "
                "you can still switch off availability for new quotes."
            )
        return cleaned


# let the owner choose the extras allowed with a kit
class PackageAddOnsForm(forms.Form):
    addons = forms.ModelMultipleChoiceField(
        queryset=AddOn.objects.none(), required=False, widget=forms.CheckboxSelectMultiple,
        label="Allowed add-ons",
        help_text="Only these extras will be offered with this kit. Each extra is selected once.",
    )

    # show this shop's extras and the current selections
    def __init__(self, *args, package, **kwargs):
        super().__init__(*args, **kwargs)
        self.package = package
        self.fields["addons"].queryset = AddOn.objects.filter(
            shop=package.shop, equipment_type__shop=package.shop,
        )
        self.initial["addons"] = package.addons.all()

    # keep allowed extras unchanged when the kit has bookings
    def clean(self):
        cleaned = super().clean()
        if self.package.bookings.exists() and self.changed_data:
            raise forms.ValidationError(HISTORY_PROTECTION)
        return cleaned


# carry the version number used to reject a stale application form
class ApplicationRevisionForm(forms.Form):
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)


# require a review outcome, reason and matching application version
class ApprovalDecisionForm(ApplicationRevisionForm):
    outcome = forms.ChoiceField(choices=[("Approved", "Approve"), ("Rejected", "Reject")])
    reason = forms.CharField(max_length=1000, widget=forms.Textarea(attrs={"rows": 4}))


# check the status and shop search used in the application queue
class PartnerReviewFilterForm(forms.Form):
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] + Shop.APPROVAL_STATES)
    shop = forms.CharField(required=False, max_length=120, label="Shop name")


# collect collection or return dates and a booking status
class PartnerBookingFilterForm(forms.Form):
    date_kind = forms.ChoiceField(label="Date to filter", required=False,
        choices=[("collection", "Collection date"), ("return", "Return date")])
    start = forms.DateField(label="From", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(label="To", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    status = forms.ChoiceField(required=False, choices=[("", "All statuses")] +
        [(state, state) for state in ["Confirmed", "Collected", "Completed", "Cancelled"]])

    attention = forms.ChoiceField(required=False, choices=[("", "All bookings"),
        ("needs_attention", "Needs attention"), ("overdue", "Overdue return")])

    # check that the date range runs forwards
    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["end"] < data["start"]:
            raise forms.ValidationError("The To date cannot be before the From date.")
        return data


# require the owner to confirm that every reserved item is being handed over
class CollectionForm(forms.Form):
    confirm_handover = forms.BooleanField(label="All allocated kit and add-on units are available and being handed over")


class KitReturnForm(forms.Form):
    # field names contain allocation IDs, but the allowed set comes from the owned booking
    confirm_return = forms.BooleanField(label="The entire kit and every add-on have been returned")

    # make one condition and notes field for every unit allocated to this booking
    def __init__(self, *args, booking, **kwargs):
        super().__init__(*args, **kwargs)
        self.allocations = list(booking.allocations.select_related("unit").order_by("unit__code"))
        for allocation in self.allocations:
            self.fields[f"condition_{allocation.pk}"] = forms.ChoiceField(
                label=f"{allocation.unit.code} condition", choices=[("", "Choose inspection result"), ("Good", "Good"), ("Damaged", "Damaged")])
            self.fields[f"notes_{allocation.pk}"] = forms.CharField(label=f"{allocation.unit.code} inspection notes",
                max_length=1000, required=False, widget=forms.Textarea(attrs={"rows": 2}))

    # require an explanation whenever an inspected unit is marked damaged
    def clean(self):
        data = super().clean()
        for allocation in self.allocations:
            if data.get(f"condition_{allocation.pk}") == "Damaged" and not data.get(f"notes_{allocation.pk}"):
                self.add_error(f"notes_{allocation.pk}", "Describe the damage.")
        # stale pages cannot silently omit units added to the allocation set
        return data

    # group the checked condition and notes under each allocated unit id
    def inspection_data(self):
        return {a.pk: {"condition": self.cleaned_data[f"condition_{a.pk}"],
            "notes": self.cleaned_data[f"notes_{a.pk}"]} for a in self.allocations}


class UnitConditionForm(forms.Form):
    # the service rechecks these hidden values; the browser cannot grant permission
    action = forms.ChoiceField(choices=[("Maintenance", "Mark maintenance"),
        ("Retire", "Retire unit"), ("Repair", "Complete repair")])
    reason = forms.CharField(max_length=1000, widget=forms.Textarea(attrs={"rows": 3}),
        label="Reason or repair work completed")
    expected_state = forms.ChoiceField(choices=EquipmentUnit.STATES, widget=forms.HiddenInput)
    request_key = forms.UUIDField(widget=forms.HiddenInput)


class PartnerCancellationForm(forms.Form):
    # the partner supplies a reason and consent, never a refund amount or customer id
    reason = forms.CharField(max_length=200, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Explain the no-show or fulfilment issue. The reason is retained in refund history.")
    confirm_cancellation = forms.BooleanField(label="Cancel this uncollected booking and record a full refund.")
