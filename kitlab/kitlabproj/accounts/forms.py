# check registration details before creating a customer or partner applicant
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


class RegistrationForm(UserCreationForm):
    # django supplies the username, password confirmation and password checks.
    email = forms.EmailField(required=True)
    account_type = forms.ChoiceField(
        choices=[
            ("customer", "Customer"),
            ("partner", "Partner applicant"),
        ],
        help_text="Partner applications require separate platform approval.",
    )

    # choose the model and fields shown by this form
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "email", "account_type", "password1", "password2"]

    # normalize the email address and reject one that is already registered
    def clean_email(self):
        # trim and lowercase the email so different casing does not create another account
        email = self.cleaned_data["email"].strip().lower()
        User = get_user_model()
        email_taken = User.objects.filter(email__iexact=email).exists()

        if email_taken:
            raise forms.ValidationError("An account already uses this email address.")

        return email
