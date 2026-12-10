from django.contrib.auth.models import AbstractUser
from django.db import models

from base.models import TimeStampModel


class User(AbstractUser, TimeStampModel):
    """Our user model: Django's standard user (AbstractUser) plus our common fields.

    Starting a project with a custom User model (settings.AUTH_USER_MODEL) is
    recommended by Django even if you add nothing to it: changing the user model
    later, once there is data, is very hard.
    """

    profile_picture = models.ImageField(  # ImageField needs the Pillow package
        upload_to='profile_pictures/',
        null=True,
        blank=True
    )

    @property
    def initials(self):
        """Two letters for the avatar when there's no profile picture."""
        return (self.get_full_name() or self.email or self.username)[:2].upper()
