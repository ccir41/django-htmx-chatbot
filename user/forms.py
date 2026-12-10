import io
import uuid

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.validators import FileExtensionValidator
from django.db.models import Q
from PIL import Image, ImageOps

# get_user_model() returns whatever settings.AUTH_USER_MODEL points to (user.User).
User = get_user_model()


class LoginForm(AuthenticationForm):
    """Email + password login. `username` holds the email address."""

    username = forms.CharField(
        label='Email address',
        widget=forms.EmailInput(attrs={
            'autocomplete': 'email',
            'autofocus': True,
            'placeholder': 'you@example.com',
        }),
    )
    password = forms.CharField(
        label='Password',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'autocomplete': 'current-password',
            'placeholder': 'Enter your password',
        }),
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        'invalid_login': 'Incorrect email or password.',
    }


class RegisterForm(forms.Form):
    """Sign-up form. The email address is also stored as the username."""

    email = forms.EmailField(
        label='Email address',
        max_length=150,  # stored as the username, which allows 150 characters
        widget=forms.EmailInput(attrs={
            'autocomplete': 'email',
            'autofocus': True,
            'placeholder': 'you@example.com',
        }),
    )
    password = forms.CharField(
        label='Password',
        strip=False,  # spaces at the ends of a password are part of the password
        widget=forms.PasswordInput(attrs={
            'autocomplete': 'new-password',
            'placeholder': 'Create a password',
        }),
    )

    # Django calls clean_<fieldname>() for each field; raising ValidationError shows
    # the message next to that field. Whatever it returns becomes cleaned_data['email'].
    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        exists = User._default_manager.filter(
            Q(email__iexact=email) | Q(username__iexact=email)
        ).exists()
        if exists:
            raise ValidationError('An account with this email already exists.')
        return email

    # clean() runs after the per-field checks; use it for checks needing several fields.
    def clean(self):
        cleaned = super().clean()
        email = cleaned.get('email')
        password = cleaned.get('password')
        if email and password:
            try:
                # Runs the AUTH_PASSWORD_VALIDATORS from settings (length, too common, ...).
                validate_password(password, user=User(username=email, email=email))
            except ValidationError as error:
                self.add_error('password', error)
        return cleaned

    def save(self):
        email = self.cleaned_data['email']
        # create_user() hashes the password; never store it as plain text.
        return User._default_manager.create_user(
            username=email,
            email=email,
            password=self.cleaned_data['password'],
        )


# ---------------------------------------------------------------- profile picture
PICTURE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
PICTURE_SIZE = 256                   # pixels; pictures are stored as 256x256 squares


def square_jpeg(uploaded, size=PICTURE_SIZE) -> bytes:
    """Turn any uploaded photo into a small square JPEG, with Pillow.

    Storing a 256px square instead of a 12-megapixel phone photo keeps pages fast
    and the media folder small.
    """
    with Image.open(uploaded) as image:
        # Phones save photos sideways and store "rotate me" in the EXIF data; apply it.
        image = ImageOps.exif_transpose(image)
        if image.mode in ('RGBA', 'LA', 'P'):
            # JPEG has no transparency: put transparent PNGs on a white background.
            image = image.convert('RGBA')
            background = Image.new('RGB', image.size, 'white')
            background.paste(image, mask=image.getchannel('A'))
            image = background
        # fit() scales the photo down and crops the middle to exactly size x size.
        image = ImageOps.fit(image.convert('RGB'), (size, size))
        buffer = io.BytesIO()  # an in-memory "file" to save into
        image.save(buffer, format='JPEG', quality=88)
        return buffer.getvalue()


class ProfilePictureForm(forms.Form):
    """Upload or remove the profile picture (the modal from the account menu)."""

    # forms.ImageField uses Pillow to check the file really is an image, not just
    # that its name ends in .png. The extension validator narrows the formats.
    picture = forms.ImageField(
        required=False,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )
    # Which submit button was pressed: <button name="action" value="save|remove">.
    action = forms.ChoiceField(choices=[('save', 'Save'), ('remove', 'Remove')])

    def clean_picture(self):
        picture = self.cleaned_data.get('picture')
        if picture and picture.size > PICTURE_MAX_BYTES:
            raise ValidationError('The photo is larger than 5 MB.')
        return picture

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('action') == 'save' and not cleaned.get('picture') and 'picture' not in self.errors:
            raise ValidationError('Choose a photo first.')
        return cleaned

    def save(self, user):
        """Store the new picture (or remove it) and delete the old file from disk."""
        old_name = user.profile_picture.name or None
        if self.cleaned_data['action'] == 'remove':
            user.profile_picture = None
        else:
            # A random file name: nothing personal in the URL, and a new URL means
            # browsers can't show an old cached picture.
            data = square_jpeg(self.cleaned_data['picture'])
            user.profile_picture.save(f'{uuid.uuid4().hex}.jpg', ContentFile(data), save=False)
        user.save(update_fields=['profile_picture'])
        if old_name:
            default_storage.delete(old_name)
