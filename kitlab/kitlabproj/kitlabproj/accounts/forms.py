from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    account_type = forms.ChoiceField(choices=[
        ("customer", "Customer"),
        ("partner", "Partner applicant"),
    ], help_text="Partner applications require separate platform approval.")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "email", "account_type", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account already uses this email address.")
        return email
