from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


# Require signup fields and validate passwords
class SignUpForm(UserCreationForm):
    first_name = forms.CharField(label="First name", max_length=70)
    last_name = forms.CharField(label="Last name", max_length=70)
    email = forms.EmailField(label="Email address")

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "password1", "password2")
        labels = {"username": "Username"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        labels = {"password1": "Password", "password2": "Password confirmation"}
        for name, field in self.fields.items():
            field.widget.attrs["class"] = "form-control"
            if name in labels:
                field.label = labels[name]

    # Normalize email before checking for duplicates
    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email
