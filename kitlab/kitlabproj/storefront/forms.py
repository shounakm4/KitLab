from datetime import timedelta

from django import forms
from django.utils import timezone


class QuoteForm(forms.Form):
    # date fields turn the typed text into dates and reject missing or invalid values
    start = forms.DateField(
        label="Start date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date", "id": "start"}, format="%Y-%m-%d"),
    )
    end = forms.DateField(
        label="End date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date", "id": "end"}, format="%Y-%m-%d"),
    )
    addon = forms.MultipleChoiceField(
        required=False,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"invalid_choice": "Choose only the add-ons listed for this kit."},
    )

    def __init__(self, *args, package, **kwargs):
        super().__init__(*args, **kwargs)
        # only this kit's active add-ons are allowed, even if someone changes the url
        self.fields["addon"].choices = [
            (str(addon["id"]), f'{addon["name"]} (${addon["price"]}/day)')
            for addon in package["addons"] if addon["is_active"]
        ]
        # use singapore's date so the server and the date boxes follow the same rule
        self.earliest_start = timezone.localdate() + timedelta(days=1)
        self.fields["start"].widget.attrs["min"] = self.earliest_start.isoformat()
        self.fields["end"].widget.attrs["min"] = self.earliest_start.isoformat()

    def clean_addon(self):
        addon_ids = self.cleaned_data["addon"]
        # each checkbox means one extra, repeated ids must not add it twice
        if len(addon_ids) != len(set(addon_ids)):
            raise forms.ValidationError("Choose each add-on only once.")
        return addon_ids

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("start")
        end = cleaned_data.get("end")
        # the browser helps with dates, but someone can send a request without using it
        if start and start < self.earliest_start:
            self.add_error("start", "Choose tomorrow or a later date.")
        if start and end and end < start:
            self.add_error("end", "The end date cannot be before the start date.")
        return cleaned_data
