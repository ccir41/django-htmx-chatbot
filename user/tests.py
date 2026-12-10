import io
import os
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

User = get_user_model()


class HomePageTests(TestCase):
    def test_anonymous_sees_login_and_signup(self):
        response = self.client.get(reverse('chat:home'))
        self.assertContains(response, 'Where should we begin?')
        self.assertContains(response, 'Sign up for free')

    def test_authenticated_sees_profile_and_logout(self):
        User.objects.create_user('a@example.com', 'a@example.com', 'S3cure-pass-91')
        self.client.login(username='a@example.com', password='S3cure-pass-91')
        response = self.client.get(reverse('chat:home'))
        self.assertContains(response, "What's on your mind today?")
        self.assertContains(response, 'a@example.com')
        self.assertContains(response, reverse('user:logout'))
        self.assertNotContains(response, 'Sign up for free')


class RegisterTests(TestCase):
    url = property(lambda self: reverse('user:register'))

    def test_page_renders(self):
        self.assertContains(self.client.get(self.url), 'Create your account')

    def test_register_creates_user_and_logs_in(self):
        response = self.client.post(self.url, {'email': 'New@Example.com', 'password': 'S3cure-pass-91'})
        self.assertRedirects(response, reverse('chat:home'))
        user = User.objects.get(email='new@example.com')
        self.assertEqual(user.username, 'new@example.com')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_duplicate_email_rejected_case_insensitively(self):
        User.objects.create_user('a@example.com', 'a@example.com', 'S3cure-pass-91')
        response = self.client.post(self.url, {'email': 'A@example.com', 'password': 'S3cure-pass-91'})
        self.assertContains(response, 'already exists')
        self.assertEqual(User.objects.count(), 1)

    def test_weak_password_rejected(self):
        response = self.client.post(self.url, {'email': 'a@example.com', 'password': '12345678'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors['password'])
        self.assertFalse(User.objects.exists())

    def test_authenticated_user_redirected_away(self):
        User.objects.create_user('a@example.com', 'a@example.com', 'S3cure-pass-91')
        self.client.login(username='a@example.com', password='S3cure-pass-91')
        self.assertRedirects(self.client.get(self.url), reverse('chat:home'))

    def test_next_is_respected_and_unsafe_next_ignored(self):
        ok = self.client.post(self.url, {'email': 'a@example.com', 'password': 'S3cure-pass-91', 'next': '/admin/'})
        self.assertRedirects(ok, '/admin/', fetch_redirect_response=False)
        self.client.logout()
        bad = self.client.post(self.url, {'email': 'b@example.com', 'password': 'S3cure-pass-91', 'next': 'https://evil.test/'})
        self.assertRedirects(bad, reverse('chat:home'))


class LoginLogoutTests(TestCase):
    url = property(lambda self: reverse('user:login'))

    def setUp(self):
        self.user = User.objects.create_user('a@example.com', 'a@example.com', 'S3cure-pass-91')

    def test_login_with_email_case_insensitive(self):
        response = self.client.post(self.url, {'username': 'A@Example.com', 'password': 'S3cure-pass-91'})
        self.assertRedirects(response, reverse('chat:home'))

    def test_login_with_username_for_createsuperuser_accounts(self):
        User.objects.create_superuser('admin', 'root@example.com', 'S3cure-pass-91')
        response = self.client.post(self.url, {'username': 'admin', 'password': 'S3cure-pass-91'})
        self.assertRedirects(response, reverse('chat:home'))

    def test_wrong_password_shows_generic_error(self):
        response = self.client.post(self.url, {'username': 'a@example.com', 'password': 'nope'})
        self.assertContains(response, 'Incorrect email or password.')

    def test_soft_deleted_user_cannot_log_in(self):
        self.user.is_deleted = True
        self.user.save()
        response = self.client.post(self.url, {'username': 'a@example.com', 'password': 'S3cure-pass-91'})
        self.assertContains(response, 'Incorrect email or password.')

    def test_logout_requires_post_and_redirects_home(self):
        self.client.login(username='a@example.com', password='S3cure-pass-91')
        self.assertEqual(self.client.get(reverse('user:logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('user:logout')), reverse('chat:home'))
        self.assertNotIn('_auth_user_id', self.client.session)


def image_upload(name='me.png', size=(600, 400), color='orange', fmt='PNG'):
    """A real image file made with Pillow, wrapped as an upload."""
    buffer = io.BytesIO()
    Image.new('RGB', size, color).save(buffer, format=fmt)
    return SimpleUploadedFile(name, buffer.getvalue())


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())  # don't write test files into the real media/
class ProfilePictureTests(TestCase):
    url = property(lambda self: reverse('user:profile_picture'))

    def setUp(self):
        self.user = User.objects.create_user('a@example.com', 'a@example.com', 'S3cure-pass-91')
        self.client.force_login(self.user)

    def upload(self, file, action='save'):
        return self.client.post(self.url, {'picture': file, 'action': action})

    def test_sidebar_shows_the_avatar_button_not_the_email(self):
        response = self.client.get(reverse('chat:home'))
        self.assertContains(response, 'data-bs-toggle="dropdown"')
        self.assertContains(response, 'Change profile picture')
        self.assertContains(response, 'id="profile-picture-modal"')

    def test_get_returns_the_form(self):
        self.assertContains(self.client.get(self.url), 'name="picture"')

    def test_upload_is_cropped_to_a_square_jpeg(self):
        response = self.upload(image_upload())
        self.user.refresh_from_db()
        with Image.open(self.user.profile_picture.path) as saved:
            self.assertEqual((saved.format, saved.size), ('JPEG', (256, 256)))
        self.assertEqual(response['HX-Trigger'], 'close-modal')
        self.assertContains(response, 'id="sidebar-account"')  # the avatar is updated out of band
        self.assertContains(response, self.user.profile_picture.url)

    def test_new_picture_replaces_and_deletes_the_old_file(self):
        self.upload(image_upload())
        self.user.refresh_from_db()
        old_path = self.user.profile_picture.path
        self.upload(image_upload(color='blue'))
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.profile_picture.path, old_path)
        self.assertFalse(os.path.exists(old_path))

    def test_remove(self):
        self.upload(image_upload())
        self.user.refresh_from_db()
        path = self.user.profile_picture.path
        self.client.post(self.url, {'action': 'remove'})
        self.user.refresh_from_db()
        self.assertFalse(self.user.profile_picture)
        self.assertFalse(os.path.exists(path))

    def test_not_an_image_is_rejected(self):
        response = self.upload(SimpleUploadedFile('me.png', b'not really a picture'))
        self.assertContains(response, 'Upload a valid image')
        self.assertNotIn('HX-Trigger', response)

    def test_save_without_a_file(self):
        self.assertContains(self.client.post(self.url, {'action': 'save'}), 'Choose a photo first.')

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
