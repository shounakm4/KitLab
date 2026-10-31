# check employee search filters and listing moderation forms
from django import forms

from inventory.models import Shop
from storefront.models import Booking


# check employee listing filters without changing the catalogue
class ListingFilterForm(forms.Form):
    shop = forms.ModelChoiceField(queryset=Shop.objects.order_by("name", "pk"), required=False)
    search = forms.CharField(required=False, max_length=120, label="Kit title")
    visibility = forms.ChoiceField(required=False, choices=[
        ("", "All platform visibility"), ("visible", "Not hidden"), ("hidden", "Hidden"),
    ])


# require an action, reason and retry key for a visibility decision
class ModerationForm(forms.Form):
    action = forms.ChoiceField(choices=[("Hide", "Hide"), ("Restore", "Restore")])
    reason = forms.CharField(max_length=1000, widget=forms.Textarea(attrs={"rows": 4}))
    request_key = forms.UUIDField(widget=forms.HiddenInput)


# check rental dates and attention filters for employee booking pages
class BookingFilterForm(forms.Form):
    shop = forms.ModelChoiceField(queryset=Shop.objects.order_by("name", "pk"), required=False)
    status = forms.ChoiceField(required=False, choices=[("", "All booking states")] + Booking.STATES)
    start = forms.DateField(required=False, label="Rental period from", widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(required=False, label="Rental period to", widget=forms.DateInput(attrs={"type": "date"}))
    attention = forms.ChoiceField(required=False, choices=[
        ("", "All bookings"), ("needs_attention", "Needs attention"),
        ("overdue", "Overdue return"), ("uncollected", "Awaiting collection"),
    ])

    # reject an employee rental-period filter whose end is before its start
    def clean(self):
        # the end of a filter period cannot come before its start
        cleaned = super().clean()
        start = cleaned.get("start")
        end = cleaned.get("end")
        if start and end and end < start:
            raise forms.ValidationError("The period end cannot be before its start.")
        return cleaned
