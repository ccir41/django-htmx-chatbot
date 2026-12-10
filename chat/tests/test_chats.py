"""The sidebar's "⋯" menu: pin, rename, delete (chat/views/chats.py)."""
from django.urls import reverse

from chat.models import ChatSession

from .helpers import ChatTestCase


class ChatMenuTestCase(ChatTestCase):
    def setUp(self):
        super().setUp()
        self.chat = self.make_session('Learning htmx', 'Sure!')

    def on_page(self, session):
        """The header htmx adds to every request: the address of the page it came from."""
        return {'HX-Current-URL': 'http://testserver' + reverse('chat:session', args=[session.uuid])}


class PinTests(ChatMenuTestCase):
    def test_pin_and_unpin(self):
        updated_at = self.chat.updated_at
        response = self.client.post(reverse('chat:pin', args=[self.chat.uuid]))
        self.chat.refresh_from_db()
        self.assertTrue(self.chat.pinned)
        self.assertEqual(self.chat.updated_at, updated_at)  # keeps its place in the list
        self.assertContains(response, 'id="sidebar-chats"')
        self.assertContains(response, 'Pinned')
        self.assertContains(response, 'Unpin')

        self.client.post(reverse('chat:pin', args=[self.chat.uuid]))
        self.chat.refresh_from_db()
        self.assertFalse(self.chat.pinned)

    def test_open_chat_stays_highlighted(self):
        response = self.client.post(reverse('chat:pin', args=[self.chat.uuid]), headers=self.on_page(self.chat))
        self.assertContains(response, 'sidebar-link d-block px-2 py-2 active')


class RenameTests(ChatMenuTestCase):
    def url(self):
        return reverse('chat:rename', args=[self.chat.uuid])

    def test_get_returns_the_inline_form(self):
        response = self.client.get(self.url())
        self.assertContains(response, 'name="session_title" value="Learning htmx"')
        self.assertContains(response, "keyup[key=='Escape']")

    def test_save_returns_the_normal_entry(self):
        response = self.client.post(self.url(), {'session_title': '  htmx   notes '})
        self.chat.refresh_from_db()
        self.assertEqual(self.chat.session_title, 'htmx notes')
        self.assertContains(response, f'id="chat-title-{self.chat.uuid}"')
        self.assertNotContains(response, '<title>')  # not the chat on screen

    def test_renaming_the_open_chat_updates_the_tab_title(self):
        response = self.client.post(self.url(), {'session_title': 'New name'}, headers=self.on_page(self.chat))
        self.assertContains(response, '<title>New name · ')

    def test_blank_title_shows_the_form_again_with_an_error(self):
        response = self.client.post(self.url(), {'session_title': '   '})
        self.assertContains(response, 'A chat needs a title.')
        self.chat.refresh_from_db()
        self.assertEqual(self.chat.session_title, 'Learning htmx')

    def test_cancel_returns_the_entry(self):
        response = self.client.get(reverse('chat:chat_item', args=[self.chat.uuid]))
        self.assertContains(response, 'Learning htmx')
        self.assertContains(response, 'chat-actions')


class DeleteTests(ChatMenuTestCase):
    def url(self):
        return reverse('chat:delete', args=[self.chat.uuid])

    def test_delete_hides_the_chat_everywhere(self):
        response = self.client.delete(self.url())
        self.assertNotContains(response, 'Learning htmx')
        self.assertFalse(ChatSession.objects.for_user(self.user).exists())
        self.assertTrue(ChatSession.objects.filter(pk=self.chat.pk, is_deleted=True).exists())  # soft delete
        self.assertEqual(self.client.get(reverse('chat:session', args=[self.chat.uuid])).status_code, 404)

    def test_deleting_the_open_chat_goes_home(self):
        response = self.client.delete(self.url(), headers=self.on_page(self.chat))
        self.assertEqual(response['HX-Location'], reverse('chat:home'))

    def test_delete_needs_the_delete_method(self):
        self.assertEqual(self.client.post(self.url()).status_code, 405)


class OwnershipTests(ChatMenuTestCase):
    def test_cannot_touch_someone_elses_chat(self):
        self.client.force_login(self.other_user())
        uuid = self.chat.uuid
        self.assertEqual(self.client.post(reverse('chat:pin', args=[uuid])).status_code, 404)
        self.assertEqual(self.client.post(reverse('chat:rename', args=[uuid]), {'session_title': 'x'}).status_code, 404)
        self.assertEqual(self.client.delete(reverse('chat:delete', args=[uuid])).status_code, 404)
        self.chat.refresh_from_db()
        self.assertEqual((self.chat.pinned, self.chat.session_title, self.chat.is_deleted), (False, 'Learning htmx', False))
