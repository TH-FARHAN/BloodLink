from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User, KERALA_DISTRICTS, BLOOD_GROUPS, USER_ROLES


class BloodLinkLoginForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control bl-input',
            'placeholder': 'Username or Email',
            'autocomplete': 'username',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control bl-input',
            'placeholder': 'Password',
            'autocomplete': 'current-password',
        })
    )


class BloodLinkRegisterForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control bl-input', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control bl-input', 'placeholder': 'Last Name'})
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control bl-input', 'placeholder': 'Email Address'})
    )
    phone = forms.CharField(
        max_length=15,
        widget=forms.TextInput(attrs={'class': 'form-control bl-input', 'placeholder': 'Phone Number'})
    )
    role = forms.ChoiceField(
        choices=[r for r in USER_ROLES if r[0] != 'admin'],
        widget=forms.Select(attrs={'class': 'form-select bl-input'})
    )
    district = forms.ChoiceField(
        choices=[('', 'Select District')] + list(KERALA_DISTRICTS),
        widget=forms.Select(attrs={'class': 'form-select bl-input'})
    )
    blood_group = forms.ChoiceField(
        choices=[('', 'Select Blood Group')] + list(BLOOD_GROUPS),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select bl-input'})
    )
    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control bl-input', 'placeholder': 'Password'})
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control bl-input', 'placeholder': 'Confirm Password'})
    )

    class Meta:           # ← 4 spaces indent, INSIDE the class
        model = User
        fields = ['first_name', 'last_name', 'username', 'email', 'phone',
                  'role', 'district', 'blood_group', 'password1', 'password2']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control bl-input', 'placeholder': 'Username'}),
        }

    def clean_email(self):    # ← 4 spaces indent, INSIDE the class
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email.lower()