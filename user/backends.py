from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class EmailOrUsernameBackend(ModelBackend):
    """Authenticate with an email address or a username (case-insensitive).

    Regular users sign up with their email; accounts created with
    `createsuperuser` can still log in with their username.
    """

    # Django calls authenticate() on every backend listed in settings.AUTHENTICATION_BACKENDS.
    # Return the user if the credentials are right, or None to say "not me".
    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        if username is None:
            username = kwargs.get(User.USERNAME_FIELD)
        if username is None or password is None:
            return None

        # Q objects combine conditions with | (OR); __iexact = case-insensitive match.
        candidates = (
            User._default_manager
            .filter(Q(username__iexact=username) | Q(email__iexact=username))
            .filter(is_deleted=False)
            .order_by('pk')
        )
        for user in candidates:
            if user.check_password(password) and self.user_can_authenticate(user):
                return user

        # Run the hasher once so a missing user takes as long as a wrong password.
        # Otherwise an attacker could time responses to find out which emails exist.
        if not candidates:
            User().set_password(password)
        return None
