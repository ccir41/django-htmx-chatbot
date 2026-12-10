from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from django.views.generic import FormView

from .forms import LoginForm, ProfilePictureForm, RegisterForm

# login() needs to know which backend checked the password; we only have one.
AUTH_BACKEND = 'user.backends.EmailOrUsernameBackend'

# These are class-based views: Django's built-in views do the common work
# (show the form, validate it, redirect), and we only override what differs.


class LoginView(auth_views.LoginView):
    """Django's own login view, with our template and email-based form."""

    template_name = 'user/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True  # already logged in? skip the form


class RegisterView(auth_views.RedirectURLMixin, FormView):
    """Sign-up page. RedirectURLMixin adds safe handling of the `?next=` parameter."""

    template_name = 'user/register.html'
    form_class = RegisterForm
    next_page = settings.LOGIN_REDIRECT_URL

    # dispatch() runs first for every request (GET or POST), so it's the place for checks.
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(self.get_success_url())
        return super().dispatch(request, *args, **kwargs)

    # FormView calls form_valid() only after form.is_valid() passed.
    def form_valid(self, form):
        try:
            user = form.save()
        except IntegrityError:
            # Two sign-ups with the same email racing each other.
            form.add_error('email', 'An account with this email already exists.')
            return self.form_invalid(form)
        login(self.request, user, backend=AUTH_BACKEND)  # sign them in straight away
        # messages.success(self.request, 'Your account has been created.')
        return redirect(self.get_success_url())

    def get_context_data(self, **kwargs):
        # Pass `next` to the template so it survives switching between log in / sign up.
        context = super().get_context_data(**kwargs)
        context['next'] = self.get_redirect_url()
        return context


class LogoutView(auth_views.LogoutView):
    """POST-only (Django default). Redirects to LOGOUT_REDIRECT_URL.

    Why POST? A GET link could be triggered by any other site (e.g. an <img> tag),
    logging people out without asking. A POST form needs our CSRF token.
    """


@login_required
@require_http_methods(['GET', 'POST'])
def profile_picture(request):
    """The profile-picture modal's content (an htmx fragment, not a full page).

    GET:  the form. The modal loads it each time it opens (hx-trigger="show.bs.modal"),
          so it always starts fresh.
    POST: save or remove the picture. On success the response also carries the
          updated account menu (out-of-band swap) and an `HX-Trigger: close-modal`
          header that app.js turns into "close this modal".
    """
    if request.method == 'POST':
        # Uploaded files arrive in request.FILES, everything else in request.POST.
        form = ProfilePictureForm(request.POST, request.FILES)
        if form.is_valid():
            form.save(request.user)
            response = render(request, 'user/partials/profile_picture_form.html', {
                'form': ProfilePictureForm(), 'saved': True,
            })
            response['HX-Trigger'] = 'close-modal'
            return response
    else:
        form = ProfilePictureForm()
    return render(request, 'user/partials/profile_picture_form.html', {'form': form})
