"""The SSE endpoint and chat/streaming.py."""
from unittest import mock

from django.core.cache import cache
from django.urls import reverse

from chat.streaming import reveal_steps

from .helpers import STREAM_REPLY, ChatTestCase, fake_reply, read_stream


class StreamTests(ChatTestCase):
    def stream(self, session, **params):
        return read_stream(self.client.get(reverse('chat:stream', args=[session.uuid]), params))

    @mock.patch(STREAM_REPLY, new=fake_reply(tool='calculate'))
    def test_streams_answer_then_done(self):
        session = self.make_session('Hi')
        body = self.stream(session)
        self.assertIn('event: tools', body)
        self.assertIn('Calculating…', body)  # the friendly running label, not the function name
        self.assertIn('event: message', body)
        self.assertIn('event: done', body)
        self.assertIn('<strong>there</strong>', body)
        # First answer of a new chat: the finished message asks for a title.
        self.assertIn(reverse('chat:title', args=[session.uuid]), body)
        self.assertFalse(session.awaiting_reply)
        self.assertIsNone(cache.get(f'chat:generating:{session.pk}'))  # lock released

    @mock.patch(STREAM_REPLY)
    def test_reconnect_does_not_generate_twice(self, stream_reply):
        session = self.make_session('Hi', 'Hello!')
        body = self.stream(session)
        stream_reply.assert_not_called()
        self.assertIn('event: done', body)
        self.assertIn('Hello!', body)

    def test_unknown_chat_still_returns_an_event_stream(self):
        session = self.make_session('Hi')
        self.client.logout()
        response = self.client.get(reverse('chat:stream', args=[session.uuid]))
        self.assertEqual(response['Content-Type'], 'text/event-stream')
        self.assertIn('Chat not found.', read_stream(response))

    def test_api_error_is_shown_in_the_bubble(self):
        def failing(session, user, **kwargs):
            raise RuntimeError('boom')
            yield  # makes this function a generator

        session = self.make_session('Hi')
        with mock.patch(STREAM_REPLY, new=failing), self.assertLogs('chat.streaming', 'ERROR'):
            body = self.stream(session)
        self.assertIn('msg-error', body)

    @mock.patch(STREAM_REPLY, new=fake_reply())
    def test_thinking_events_in_think_mode(self):
        body = self.stream(self.make_session('Hi'), think='1')
        self.assertIn('event: thinking', body)
        self.assertIn('<em>think</em>', body)

    @mock.patch(STREAM_REPLY, new=fake_reply(tool='calculate'))
    def test_status_line_empties_when_the_tool_finishes(self):
        body = self.stream(self.make_session('Hi'))
        tool_events = [block for block in body.split('\n\n') if block.startswith('event: tools')]
        self.assertIn('Calculating…', tool_events[0])       # running: shown
        self.assertNotIn('Calculating', tool_events[-1])   # finished: empty again


class RevealTests(ChatTestCase):
    """The answer after a tool call arrives in one burst; it's revealed gradually."""

    def test_small_gap_is_painted_at_once(self):
        self.assertEqual(reveal_steps('Hello', 'Hello there'), ['Hello there'])

    def test_burst_is_revealed_in_growing_word_steps(self):
        full = ' '.join(f'word{i}' for i in range(100))
        steps = reveal_steps('', full)
        self.assertGreater(len(steps), 10)
        self.assertEqual(steps[-1], full)
        self.assertTrue(all(b.startswith(a) for a, b in zip(steps, steps[1:])))  # only ever grows
        self.assertTrue(all(step.endswith(tuple('0123456789')) for step in steps))  # cut between words

    @mock.patch('chat.streaming.time.sleep')  # don't actually wait in tests
    def test_burst_after_tool_call_becomes_several_message_events(self, _sleep):
        burst = ' '.join(['Tokyo glows at night.'] * 20)
        session = self.make_session('Hi')
        with mock.patch(STREAM_REPLY, new=fake_reply(text=burst, tool='calculate')):
            body = read_stream(self.client.get(reverse('chat:stream', args=[session.uuid])))
        self.assertGreater(body.count('event: message'), 5)
