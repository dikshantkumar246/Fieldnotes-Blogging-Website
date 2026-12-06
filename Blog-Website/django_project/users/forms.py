from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from .models import Profile


MAX_PROFILE_IMAGE_SIZE = 5 * 1024 * 1024


def validate_profile_image_size(image):
    if image.size > MAX_PROFILE_IMAGE_SIZE:
        raise ValidationError('Profile images must be 5 MB or smaller.')


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField()
    specialization = forms.CharField(
        max_length=80,
        required=False,
        label='Professional title or specialization',
        help_text='Optional. For example, doctor, teacher, scientist, engineer, or student.',
    )
    organization = forms.CharField(
        max_length=120,
        required=False,
        label='Organization or affiliation',
        help_text='Optional and self-reported; this affiliation is not independently verified.',
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def _save_m2m(self):
        super()._save_m2m()
        profile, _ = Profile.objects.get_or_create(user=self.instance)
        profile.specialization = self.cleaned_data['specialization']
        profile.organization = self.cleaned_data['organization']
        profile.save(update_fields=['specialization', 'organization'])


class UserUpdateForm(forms.ModelForm):
    email = forms.EmailField()
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email']

class ProfileUpdateForm(forms.ModelForm):
    image = forms.ImageField(
        required=False,
        validators=[
            FileExtensionValidator(
                allowed_extensions=['jpg', 'jpeg', 'png', 'gif', 'webp']
            ),
            validate_profile_image_size,
        ]
    )

    class Meta:
        model = Profile
        fields = ['image', 'bio', 'specialization', 'organization', 'website']