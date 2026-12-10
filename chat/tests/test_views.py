"""The htmx endpoints and pages."""
from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from langchain_core.messages import AIMessage, ToolMessage

from chat.models import ChatSession

from .helpers import ChatTestCase


class SendTests(ChatTestCase):
    url = reverse('chat:send')

    def test_anonymous_gets_login_alert(self):
        self.client.logout()
        response = self.client.post(self.url, {'message': 'Hi'})
        self.assertEqual(response['HX-Reswap'], 'none')  # nothing is added to the thread
        self.assertContains(response, 'hx-swap-oob="true"')
        self.assertContains(response, reverse('user:login'))

    def test_empty_message_rejected(self):
        response = self.client.post(self.url, {'message': '   '})
        self.assertContains(response, 'Type a message first.')
        self.assertFalse(ChatSession.objects.exists())

    def test_first_message_creates_chat(self):
        response = self.client.post(self.url, {'message': 'Hello <b>bot</b>'})
        session = ChatSession.objects.get()
        # The user's text is escaped, and an assistant bubble opens the SSE stream.
        self.assertContains(response, 'Hello &lt;b&gt;bot&lt;/b&gt;')
        self.assertContains(response, f'sse-connect="{reverse("chat:stream", args=[session.uuid])}"')
        # The sidebar and the hidden session field are updated out of band.
        self.assertContains(response, 'id="sidebar-chats"')
        self.assertContains(response, f'value="{session.uuid}"')
        self.assertEqual(response['HX-Trigger'], 'message-sent')
        self.assertEqual(response['HX-Replace-Url'], reverse('chat:session', args=[session.uuid]))
        self.assertTrue(session.awaiting_reply)

    def test_message_in_existing_chat(self):
        session = self.make_session('Hi', 'Hello!')
        response = self.client.post(self.url, {'message': 'More', 'session_uuid': session.uuid})
        self.assertNotIn('HX-Replace-Url', response)
        self.assertEqual(ChatSession.objects.count(), 1)
        self.assertEqual(session.user_message_count(), 2)

    def test_cannot_post_to_someone_elses_chat(self):
        session = self.make_session('Hi', user=self.other_user())
        response = self.client.post(self.url, {'message': 'Hi', 'session_uuid': session.uuid})
        self.assertContains(response, 'Chat not found.')

    @override_settings(ANTHROPIC_API_KEY='')
    def test_missing_api_key(self):
        self.assertContains(self.client.post(self.url, {'message': 'Hi'}), 'ANTHROPIC_API_KEY is not set')

    def test_think_toggle_is_remembered_and_passed_to_the_stream(self):
        response = self.client.post(self.url, {'message': 'Hi', 'think': 'on'})
        self.assertContains(response, '/stream/?think=1')
        self.assertTrue(self.client.session['think'])
        page = self.client.get(reverse('chat:home'))
        self.assertContains(page, 'name="think" class="visually-hidden" checked')


class SummarizeTests(ChatTestCase):
    url = reverse('chat:send')

    def test_nothing_to_summarize(self):
        response = self.client.post(self.url, {'message': '/summarize'})
        self.assertContains(response, 'There is nothing to summarize yet.')
        self.assertFalse(ChatSession.objects.exists())

    @mock.patch('chat.llm.summaries.summarize_session', return_value='They said **hi**.')
    def test_summary_is_shown(self, summarize):
        session = self.make_session('Hi', 'Hello!')
        response = self.client.post(self.url, {'message': '/summarize', 'session_uuid': session.uuid})
        self.assertContains(response, 'Conversation summarized')
        self.assertContains(response, '<strong>hi</strong>')
        summarize.assert_called_once()


class StopAndTitleTests(ChatTestCase):
    def test_stop_sets_flag(self):
        session = self.make_session('Hi')
        response = self.client.post(reverse('chat:stop'), {'session_uuid': session.uuid})
        self.assertEqual(response.status_code, 204)
        self.assertTrue(cache.get(f'chat:stop:{session.pk}'))

    @mock.patch('chat.llm.summaries.generate_title', return_value='Friendly greeting')
    def test_title_updates_sidebar_out_of_band(self, _):
        session = self.make_session('Hi', 'Hello!')
        response = self.client.post(reverse('chat:title', args=[session.uuid]))
        session.refresh_from_db()
        self.assertEqual(session.session_title, 'Friendly greeting')
        self.assertContains(response, f'id="chat-title-{session.uuid}"')
        self.assertContains(response, 'hx-swap-oob="true"')
        self.assertContains(response, '<title>Friendly greeting')


class PageTests(ChatTestCase):
    def test_chat_page_renders_history_as_html(self):
        session = self.make_session('Hi', 'A **bold** answer')
        response = self.client.get(reverse('chat:session', args=[session.uuid]))
        self.assertContains(response, '<strong>bold</strong>')
        self.assertContains(response, f'value="{session.uuid}"')
        # The page itself must not contain out-of-band markers (htmx would pull those elements out).
        self.assertNotContains(response, 'hx-swap-oob')

    def test_other_users_chat_is_404(self):
        session = self.make_session('Hi', user=self.other_user())
        self.assertEqual(self.client.get(reverse('chat:session', args=[session.uuid])).status_code, 404)

    def test_page_shows_collapsed_tool_list(self):
        session = self.make_session('What time is it in Kathmandu, and what is 2+2?')
        calls = [
            {'name': 'get_current_datetime', 'args': {'timezone_name': 'Asia/Kathmandu'}, 'id': 'c1', 'type': 'tool_call'},
            {'name': 'calculate', 'args': {'expression': '2+2'}, 'id': 'c2', 'type': 'tool_call'},
        ]
        session.add_messages([
            AIMessage(content='', tool_calls=calls),
            ToolMessage(content='Thursday', tool_call_id='c1', name='get_current_datetime'),
            ToolMessage(content='4', tool_call_id='c2', name='calculate'),
            AIMessage(content='It is Thursday, and 2+2 is 4.'),
        ], self.user)
        response = self.client.get(reverse('chat:session', args=[session.uuid]))
        self.assertContains(response, 'Used 2 tools')
        self.assertContains(response, 'Checked the date and time')
        self.assertNotContains(response, 'get_current_datetime')  # no raw function names

    def test_web_search_sources_are_shown_as_links(self):
        session = self.make_session('Search htmx')
        call = {'name': 'web_search', 'args': {'query': 'htmx'}, 'id': 'w1', 'type': 'tool_call'}
        session.add_messages([
            AIMessage(content='', tool_calls=[call]),
            ToolMessage(content='[1] htmx docs\nhttps://htmx.org/docs/\nsnippet', tool_call_id='w1', name='web_search'),
            AIMessage(content='htmx is great [1].'),
        ], self.user)
        response = self.client.get(reverse('chat:session', args=[session.uuid]))
        self.assertContains(response, 'Searched the web')
        self.assertContains(
            response, '<a href="https://htmx.org/docs/" target="_blank" rel="noopener noreferrer">htmx docs</a>', html=True,
        )


class CommandSuggestionTests(ChatTestCase):
    url = reverse('chat:commands')

    def test_partial_command_is_suggested(self):
        response = self.client.get(self.url, {'message': '/summ'})
        self.assertContains(response, 'data-command="/summarize"')

    def test_no_suggestions_for_normal_text_or_full_command(self):
        for text in ['hello', '/summarize', '/nope', '']:
            self.assertNotContains(self.client.get(self.url, {'message': text}), 'command-option')
