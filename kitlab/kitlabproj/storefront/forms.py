# turn customer input into checked dates, extras and explicit confirmations
from datetime import date, timedelta

from django import forms
from django.utils import timezone
from inventory.models import AddOn


class RentalDatesForm(forms.Form):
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
    # set the earliest permitted rental date using singapore time
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # use singapore's date so the server and the date boxes follow the same rule
        self.earliest_start = timezone.localdate() + timedelta(days=1)
        self.fields["start"].widget.attrs["min"] = self.earliest_start.isoformat()
        self.fields["end"].widget.attrs["min"] = self.earliest_start.isoformat()

    # reject a past start date or an end date before the start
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


# show each extra with the daily price stored in the database
class AddOnChoices(forms.ModelMultipleChoiceField):
    # build the checkbox label from the extras real name and price
    def label_from_instance(self, addon):
        return f"{addon.name} (${addon.price}/day)"


# check the requested dates and only allow extras linked to this kit
class QuoteForm(RentalDatesForm):
    addon = AddOnChoices(
        label="Optional add-ons", queryset=AddOn.objects.none(), required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"aria-describedby": "addon-errors"}),
        error_messages={
            "invalid_choice": "Choose only the add-ons listed for this kit.",
            "invalid_pk_value": "Choose only the add-ons listed for this kit.",
        },
    )

    # limit extra choices to active, valid items belonging to this kits shop
    def __init__(self, *args, package, **kwargs):
        super().__init__(*args, **kwargs)
        # the database relationship decides which active extras this kit permits
        self.fields["addon"].queryset = package.addons.filter(
            is_active=True, shop=package.shop, equipment_type__shop=package.shop,
            price__gt=0, quantity__gt=0,
        )

    # reject repeated extra ids and return the validated allowed choices
    def clean_addon(self):
        raw = self.data.getlist("addon") if hasattr(self.data, "getlist") else self.data.get("addon", [])
        if isinstance(raw, str):
            raw = [raw]
        if len(raw) != len(set(raw)):
            raise forms.ValidationError("Choose each add-on only once.")
        return list(self.cleaned_data["addon"])


# allow optional search filters while requiring complete valid date ranges
class CatalogueFilterForm(RentalDatesForm):
    category = forms.CharField(required=False, max_length=80, widget=forms.TextInput(attrs={"id": "category"}))
    shop = forms.CharField(required=False, max_length=120, widget=forms.TextInput(attrs={"id": "shop"}))
    max_price = forms.DecimalField(
        required=False, max_digits=8, decimal_places=2, min_value=0,
        widget=forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
    )

    # allow browsing without dates until the customer supplies a date filter
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # browsing without dates is fine, but supplying only one would be misleading
        self.fields["start"].required = False
        self.fields["end"].required = False

    # require both ends of the date range when either date is supplied
    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("start")
        end = cleaned_data.get("end")
        if start and not end and "end" not in self.errors:
            self.add_error("end", "Choose an end date as well.")
        if end and not start and "start" not in self.errors:
            self.add_error("start", "Choose a start date as well.")
        return cleaned_data


class ConfirmationForm(forms.Form):
    # a hidden field can be edited too, the service must still verify its signature
    review_token = forms.CharField(max_length=30000, widget=forms.HiddenInput)
    accept_terms = forms.BooleanField(error_messages={"required": "Accept the collection and cancellation terms before confirming."})


class CancellationForm(forms.Form):
    # a separate confirmation avoids cancelling a booking just by opening its link
    confirm_cancellation = forms.BooleanField(error_messages={"required": "Confirm that you want to cancel this booking."})


class SupportForm(forms.Form):
    # the same form key makes a double click or retry reuse the original case
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    subject = forms.CharField(max_length=120)
    description = forms.CharField(max_length=4000, widget=forms.Textarea(attrs={"rows": 6}),
        help_text="Describe the booking issue. Do not include passwords or payment details.")


class ExtensionForm(forms.Form):
    # the view supplies the current end date so this picker starts on the following day
    new_end = forms.DateField(label="New return date", input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    # start the return-date picker on the day after the current rental ends
    def __init__(self, *args, booking, **kwargs):
        super().__init__(*args, **kwargs)
        self.booking = booking
        first_day = booking.end_date + timedelta(days=1) if booking.end_date < date.max else date.max
        self.fields["new_end"].widget.attrs["min"] = first_day.isoformat()

    # reject a return date that does not extend the current rental
    def clean_new_end(self):
        value = self.cleaned_data["new_end"]
        if value <= self.booking.end_date:
            raise forms.ValidationError("Choose a return date later than the current return date.")
        return value


# require the signed extension review and explicit acceptance of its charge
class ExtensionConfirmationForm(forms.Form):
    review_token = forms.CharField(max_length=20000, widget=forms.HiddenInput)
    accept_charge = forms.BooleanField(error_messages={"required": "Accept the extra charge before confirming this extension."})


class CompletionForm(forms.Form):
    # recording completion needs an explicit confirmation, not a page visit
    confirm_completion = forms.BooleanField(label="All returned units are inspected; record completion and simulated earnings.")
