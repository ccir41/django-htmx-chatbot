from django.http import QueryDict

from chat.forms import MessageForm

from .helpers import ChatTestCase


class MessageFormTests(ChatTestCase):
    def form(self, query):
        return MessageForm(QueryDict(query), user=self.user)

    def test_valid_message(self):
        form = self.form('message=+Hello+&think=on')
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['message'], 'Hello')  # spaces stripped
        self.assertTrue(form.cleaned_data['think'])
        self.assertIsNone(form.cleaned_data['session'])  # new chat

    def test_empty_message(self):
        form = self.form('message=+++')
        self.assertFalse(form.is_valid())
        self.assertEqual(form.first_error(), 'Type a message first.')

    def test_unknown_or_malformed_chat(self):
        for value in ['00000000-0000-0000-0000-000000000000', 'nope']:
            form = self.form(f'message=Hi&session_uuid={value}')
            self.assertFalse(form.is_valid())
            self.assertEqual(form.first_error(), 'Chat not found.')
