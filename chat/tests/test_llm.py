"""chat/llm/reply.py, run for real with only the network part (the Claude client) faked."""
from unittest import mock

from chat.llm import history, reply

from .helpers import CHAT_MODEL, ChatTestCase, FakeStreamingModel, ThinkingModel, ToolRoundModel


class StopDuringStreamTests(ChatTestCase):
    def run_reply(self, session, stop_after=None):
        words = [f'w{i}' for i in range(10)]
        received = []
        with mock.patch(CHAT_MODEL, return_value=FakeStreamingModel(words)):
            for event, data in reply.stream_assistant_reply(
                session, self.user, should_stop=lambda: stop_after is not None and len(received) >= stop_after,
            ):
                received.append(data['text'])
        return received

    def test_full_answer_is_saved(self):
        session = self.make_session('Hi')
        self.assertEqual(len(self.run_reply(session)), 10)
        self.assertEqual(session.latest_reply()['text'], ' '.join(f'w{i}' for i in range(10)))

    def test_stop_keeps_partial_answer(self):
        session = self.make_session('Hi')
        received = self.run_reply(session, stop_after=3)
        self.assertEqual(received, ['w0 ', 'w1 ', 'w2 '])  # nothing streamed after Stop
        self.assertEqual(session.latest_reply()['text'], 'w0 w1 w2')  # partial saved
        self.assertFalse(session.awaiting_reply)

    def test_stop_before_first_word_saves_nothing(self):
        session = self.make_session('Hi')
        self.assertEqual(self.run_reply(session, stop_after=0), [])
        self.assertIsNone(session.latest_reply())
        # The question stays unanswered; the next message is simply added after it.
        self.assertTrue(session.awaiting_reply)


class ThinkModeTests(ChatTestCase):
    def run_reply(self, session, model, think):
        with mock.patch(CHAT_MODEL, return_value=model):
            return list(reply.stream_assistant_reply(session, self.user, think=think))

    def test_think_mode_settings(self):
        model = FakeStreamingModel(['hi'])
        self.run_reply(self.make_session('Hi'), model, think=True)
        self.assertEqual(model.settings['output_config'], {'effort': 'high'})
        self.assertEqual(model.settings['thinking']['display'], 'summarized')
        self.run_reply(self.make_session('Hi'), model, think=False)
        self.assertEqual(model.settings['output_config'], {'effort': 'low'})
        self.assertNotIn('display', model.settings['thinking'])

    def test_old_thinking_blocks_are_dropped_not_rejected(self):
        model = FakeStreamingModel(['hi'])
        for think in (True, False):
            self.run_reply(self.make_session('Hi'), model, think=think)
            self.assertEqual(model.settings['thinking']['block_binding'], {'prefix_mismatch_behavior': 'drop_block'})
            self.assertEqual(model.settings['betas'], ['thinking-binding-controls-2026-08-01'])

    def test_thinking_is_streamed_and_saved_with_its_signature(self):
        session = self.make_session('Hi')
        events = self.run_reply(session, ThinkingModel([]), think=True)
        self.assertEqual([e for e, _ in events], ['thinking', 'thinking', 'token'])

        saved = history.build_context(session)[-1]  # what the model gets next time
        thinking_block = saved.content[0]
        self.assertEqual(thinking_block['type'], 'thinking')
        self.assertEqual(thinking_block['signature'], 'sig')  # sent back unchanged
        latest = session.latest_reply()
        self.assertEqual(latest['thinking'], 'Step one. Step two.')
        self.assertEqual(latest['text'], 'The answer.')


class SeparatorTests(ChatTestCase):
    def test_no_blank_line_when_tools_came_before_any_text(self):
        session = self.make_session('What is 2+2?')
        with mock.patch(CHAT_MODEL, return_value=ToolRoundModel()):
            tokens = [d['text'] for e, d in reply.stream_assistant_reply(session, self.user) if e == 'token']
        self.assertEqual(tokens, ['It is 4.'])
