from django import forms

from .models import EquipmentType, EquipmentUnit, Shop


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
