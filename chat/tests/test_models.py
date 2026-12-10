"""Model methods and managers: the chat logic that used to live in services.py."""
from langchain_core.messages import AIMessage, ToolMessage

from chat.models import ChatSession

from .helpers import ChatTestCase


class ChatSessionQueryTests(ChatTestCase):
    def test_for_user_only_returns_own_active_chats(self):
        mine = self.make_session('Hi')
        deleted = self.make_session('Old')
        deleted.is_deleted = True
        deleted.save()
        self.make_session('Theirs', user=self.other_user())
        self.assertEqual(list(ChatSession.objects.for_user(self.user)), [mine])

    def test_get_for_user_handles_bad_uuids(self):
        self.assertIsNone(ChatSession.objects.get_for_user(self.user, 'not-a-uuid'))

    def test_create_for_titles_the_chat_after_the_first_message(self):
        session = ChatSession.objects.create_for(self.user, '  What   is htmx?  ')
        self.assertEqual(session.session_title, 'What is htmx?')
        self.assertEqual(ChatSession.objects.create_for(self.user, '').session_title, 'New chat')

    def test_sidebar_splits_pinned_and_recent(self):
        pinned = self.make_session('Pinned')
        pinned.pinned = True
        pinned.save()
        recent = self.make_session('Recent')
        self.assertEqual(ChatSession.objects.sidebar(self.user), ([pinned], [recent]))


class ChatSessionMethodTests(ChatTestCase):
    def test_awaiting_reply(self):
        self.assertTrue(self.make_session('Hi').awaiting_reply)
        self.assertFalse(self.make_session('Hi', 'Hello!').awaiting_reply)

    def test_display_items_merge_a_tool_turn_into_one_bubble(self):
        session = self.make_session('What is 2+2?')
        call = {'name': 'calculate', 'args': {'expression': '2+2'}, 'id': 'c1', 'type': 'tool_call'}
        session.add_messages([
            AIMessage(content='', tool_calls=[call]),
            ToolMessage(content='4', tool_call_id='c1', name='calculate'),
            AIMessage(content='It is 4.'),
        ], self.user)
        items = session.display_items()
        self.assertEqual([item['kind'] for item in items], ['user', 'assistant'])
        self.assertEqual(items[1]['text'], 'It is 4.')
        self.assertEqual(items[1]['tools'][0]['result'], '4')

    def test_apply_summary_sets_the_checkpoint(self):
        session = self.make_session('Hi', 'Hello!')
        last = session.active_messages().last()
        session.apply_summary('They said hi.', last, self.user)
        previous, rows = session.summary_state()
        self.assertEqual(previous, 'They said hi.')
        self.assertFalse(rows.exists())  # everything so far is covered by the summary
