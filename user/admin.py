from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

# UserAdmin is Django's ready-made admin page for users (password hashing, permissions...).
admin.site.register(User, UserAdmin)
