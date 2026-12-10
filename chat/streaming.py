"""Streaming an answer to the browser as Server-Sent Events (SSE).

The SSE endpoint (views/stream.py) returns `reply_events(...)`, a generator of
text chunks in the SSE format. The htmx SSE extension on the page swaps each
event's HTML into the element whose `sse-swap` attribute matches the event name
(see templates/components/message_streaming.html).

The stream and the Stop button run as two separate requests, so they talk through
Django's cache. With no CACHES setting, Django uses an in-memory cache, which is
shared by all requests of one `runserver` process. (With several server processes
you'd configure a shared cache such as Redis.)
"""
import logging
import time

from django.core.cache import cache
from django.template.loader import render_to_string

from .llm import client
from .llm import reply as llm_reply
from .llm.tools.labels import label_for
from .markdown import render_markdown

logger = logging.getLogger(__name__)

# While streaming, re-render the Markdown at most this often (seconds). Sending
# HTML for every tiny token would be wasteful; 20 updates a second looks smooth.
STREAM_PAINT_INTERVAL = 0.05

# After a tool call, the API doesn't stream the answer: it sends all of it at once
# when it's finished (the same happens with the raw `anthropic` SDK, so it isn't
# our code). To keep the streaming feel we then reveal that burst gradually,
# a few words per paint, taking at most REVEAL_SECONDS. Normal streaming arrives
# slowly enough that this never kicks in.
REVEAL_SECONDS = 1.0
REVEAL_MIN_STEP = 12  # characters; smaller gaps are painted in one go


# --------------------------------------------------------------- stop & lock keys
def _lock_key(session):
    return f'chat:generating:{session.pk}'


def _stop_key(session):
    return f'chat:stop:{session.pk}'


def request_stop(session):
    """Ask the running stream for this chat to end (the Stop button)."""
    cache.set(_stop_key(session), True, timeout=60)


# -------------------------------------------------------------------- SSE output
def sse_event(event, html):
    """Format one Server-Sent Event.

    SSE is a plain-text format: an `event:` line, one `data:` line per line of
    content, then a blank line.
    """
    data = '\n'.join(f'data: {line}' for line in html.splitlines() or [''])
    return f'event: {event}\n{data}\n\n'


def reveal_steps(shown, full):
    """The texts to paint so that `full` appears gradually after `shown`.

    Usually that's just [full]. For a big burst it's several growing prefixes,
    each cut at a space so words aren't split: "The answer", "The answer is 42", ...
    """
    gap = len(full) - len(shown)
    if not full.startswith(shown) or gap <= REVEAL_MIN_STEP * 4:
        return [full]
    steps = min(int(REVEAL_SECONDS / STREAM_PAINT_INTERVAL), gap // REVEAL_MIN_STEP)
    texts = []
    for step in range(1, steps):
        end = len(shown) + gap * step // steps
        space = full.rfind(' ', len(shown), end)
        texts.append(full[:space if space > len(shown) else end])
    return texts + [full]


def _paint(event, shown, full):
    """SSE events that bring an area from `shown` to `full` (a generator).

    Pauses between steps of a burst; time.sleep is fine here because each stream
    runs in its own thread under `runserver`.
    """
    texts = reveal_steps(shown, full)
    for number, text in enumerate(texts, start=1):
        yield sse_event(event, render_markdown(text))
        if number < len(texts):
            time.sleep(STREAM_PAINT_INTERVAL)


# ------------------------------------------------------------------ the answer
def reply_events(request, session, think=False):
    """Generate the SSE events for one assistant answer (this is a generator).

    Events and where they go (see components/message_streaming.html):
        thinking -> the thinking so far       (swapped into the "Thinking" box)
        message  -> the text so far, as HTML  (swapped into the bubble's text area)
        tools    -> the tool running right now (swapped into the bubble's status line)
        done     -> the finished message      (replaces the whole streaming bubble)
    """
    user = request.user
    error = None
    generated = False

    # `cache.add` only succeeds if the key doesn't exist yet, so it works as a simple
    # lock: if the browser reconnects while an answer is still being written, we
    # don't start a second, duplicate answer.
    if session.awaiting_reply:
        if cache.add(_lock_key(session), True, timeout=300):
            generated = True
            cache.delete(_stop_key(session))  # forget an old Stop click
            reply = llm_reply.stream_assistant_reply(
                session, user, think=think, should_stop=lambda: cache.get(_stop_key(session), False)
            )
            text, thinking, tools, last_paint = '', '', {}, 0.0
            painted_text, painted_thinking = '', ''  # what the browser shows right now
            try:
                for event, data in reply:
                    if event in ('token', 'thinking'):
                        if event == 'token':
                            text += data['text']
                        else:
                            thinking += data['text']
                        now = time.monotonic()
                        if now - last_paint >= STREAM_PAINT_INTERVAL:
                            last_paint = now
                            # Repaint whatever changed since last time, so the end of
                            # the thinking is shown even when the answer starts right after.
                            if thinking != painted_thinking:
                                yield from _paint('thinking', painted_thinking, thinking)
                                painted_thinking = thinking
                            if text != painted_text:
                                yield from _paint('message', painted_text, text)
                                painted_text = text
                    elif event == 'tool':
                        tools[data['id']] = data  # same id again = status update
                        # Like ChatGPT: only the tools running *now* are shown, as a
                        # status line. When they finish the line is empty and disappears;
                        # the full list appears in the finished message ("Used 2 tools").
                        running = [label_for(t['name']) for t in tools.values() if t['status'] == 'running']
                        yield sse_event('tools', render_to_string('components/tool_status.html', {'running': running}))
                    elif event == 'error':
                        error = data['message']
                # Paint what the throttle skipped at the very end, which is the whole
                # answer when it arrived in one burst after a tool call.
                if thinking != painted_thinking:
                    yield from _paint('thinking', painted_thinking, thinking)
                if text != painted_text:
                    yield from _paint('message', painted_text, text)
            except Exception as exc:
                logger.exception('Streaming failed for session %s', session.pk)
                error = client.describe_error(exc)
            finally:
                # close() makes the AI generator run its own `finally` right now
                # (saving a partial answer) before we release the lock.
                reply.close()
                cache.delete(_lock_key(session))
        else:
            error = 'Another answer is still being written for this chat. Reload in a moment.'

    # Whatever happened above, show what is now saved in the database.
    yield sse_event('done', render_to_string('components/message_assistant.html', {
        'item': session.latest_reply(),
        'error': error,
        'chat_session': session,
        # First answer in a new chat -> also ask for an AI-written title.
        'load_title': generated and session.user_message_count() == 1,
    }, request=request))


def not_found_events():
    """A one-event stream for a chat that doesn't exist (or isn't the user's).

    Always answer with a valid event stream: on a normal error page the browser's
    EventSource would keep reconnecting forever.
    """
    html = render_to_string('components/message_assistant.html', {'error': 'Chat not found.'})
    yield sse_event('done', html)
