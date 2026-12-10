"""Shared test helpers: a base test case and stand-ins for the AI and the network."""
import io
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from PIL import Image

from chat.models import ChatSession

User = get_user_model()

# mock.patch targets: patch a name where it is *looked up*, i.e. in the module that uses it.
STREAM_REPLY = 'chat.llm.reply.stream_assistant_reply'
CHAT_MODEL = 'chat.llm.client.get_chat_model'


@override_settings(ANTHROPIC_API_KEY='test-key')
class ChatTestCase(TestCase):
    """Logs in a user and can build chats with a given history."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('a@example.com', 'a@example.com', 'S3cure-pass-91')
        self.client.force_login(self.user)

    def make_session(self, *texts, user=None):
        """A chat whose history alternates user / assistant messages."""
        user = user or self.user
        session = ChatSession.objects.create_for(user, texts[0] if texts else 'Hi')
        messages = [
            HumanMessage(content=t) if i % 2 == 0 else AIMessage(content=t)
            for i, t in enumerate(texts)
        ]
        if messages:
            session.add_messages(messages, user)
        return session

    def other_user(self):
        return User.objects.create_user('b@example.com', 'b@example.com', 'S3cure-pass-91')


def fake_reply(text='Hello **there**', tool=None):
    """A stand-in for llm.reply.stream_assistant_reply that yields events and saves the answer."""
    def generator(session, user, think=False, should_stop=lambda: False):
        if think:
            yield 'thinking', {'text': 'Let me *think*.'}
        if tool:
            yield 'tool', {'id': 't1', 'name': tool, 'status': 'running'}
            yield 'tool', {'id': 't1', 'name': tool, 'status': 'success'}
        yield 'token', {'text': text}
        session.add_messages([AIMessage(content=text)], user)
    return generator


def read_stream(response):
    """A streaming response has no .content; join its pieces into one string."""
    return b''.join(response.streaming_content).decode()


class FakeStreamingModel:
    """Pretends to be ChatAnthropic: streams one word per chunk."""

    def __init__(self, words):
        self.words = words

    def bind_tools(self, tools):
        return self

    def stream(self, messages, **settings):
        self.settings = settings  # remember what the app asked for (effort, thinking...)
        for word in self.words:
            yield AIMessageChunk(content=word + ' ')


class ThinkingModel(FakeStreamingModel):
    """Streams like Claude in Think mode: thinking blocks first, then the answer."""

    def stream(self, messages, **settings):
        self.settings = settings
        yield AIMessageChunk(content=[{'type': 'thinking', 'thinking': 'Step one. ', 'index': 0}])
        yield AIMessageChunk(content=[{'type': 'thinking', 'thinking': 'Step two.', 'index': 0}])
        yield AIMessageChunk(content=[{'type': 'thinking', 'signature': 'sig', 'index': 0}])
        yield AIMessageChunk(content=[{'type': 'text', 'text': 'The answer.', 'index': 1}])


class ToolRoundModel(FakeStreamingModel):
    """Round 1: only a tool call (no text). Round 2: the answer."""

    def __init__(self):
        self.round = 0

    def stream(self, messages, **settings):
        self.round += 1
        if self.round == 1:
            yield AIMessageChunk(content=[], tool_call_chunks=[
                {'name': 'calculate', 'args': '{"expression": "2+2"}', 'id': 'c1', 'index': 0}])
        else:
            yield AIMessageChunk(content='It is 4.')


def png_file(name='cat.png'):
    """A real (tiny) PNG made with Pillow, wrapped as an uploaded file."""
    buffer = io.BytesIO()
    Image.new('RGB', (2, 2), 'red').save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


def fake_response(status=200, results=()):
    """A stand-in for the `requests` response object."""
    response = mock.Mock(status_code=status, ok=status < 400)
    response.json.return_value = {'results': list(results)}
    return response
