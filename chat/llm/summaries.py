"""The `/summarize` command and AI-written chat titles."""
import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage

from . import client, history
from .prompts import PREVIOUS_SUMMARY_BLOCK, SUMMARY_PROMPT, SUMMARY_SYSTEM, TITLE_PROMPT

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 60


# ----------------------------------------------------------------------- /summarize
def summarize_session(session, user):
    """Summarize the conversation so far. Returns the summary, or None if nothing is new.

    The new summary is built from the previous summary (if any) plus the messages after
    the latest checkpoint, so it always covers the entire conversation. The checkpoint
    flag is set on the last message that was summarized.
    """
    previous, rows = session.summary_state()
    rows = list(rows)
    if not rows:
        return None

    previous_block = PREVIOUS_SUMMARY_BLOCK.format(previous=previous) if previous else ''
    prompt = SUMMARY_PROMPT.format(
        previous_block=previous_block,
        transcript=history.format_transcript(rows),
    )
    # `invoke` (unlike `stream`) waits for the whole answer and returns it at once.
    result = client.get_chat_model().invoke([SystemMessage(content=SUMMARY_SYSTEM), HumanMessage(content=prompt)])
    summary = str(result.text).strip()
    if not summary:
        raise ValueError('The model returned an empty summary.')

    session.apply_summary(summary, rows[-1], user)
    return summary


# ------------------------------------------------------------------------- titles
def title_from_text(text: str) -> str:
    """Placeholder title from the user's first message (used until the AI title is ready)."""
    line = ' '.join((text or '').split())  # split() + join() squashes all whitespace to single spaces
    if not line:
        return 'New chat'
    return line if len(line) <= 50 else line[:49].rstrip() + '…'


def clean_title(raw: str) -> str:
    """Normalise whatever the model returned into a short single-line title."""
    lines = [ln for ln in (raw or '').strip().splitlines() if ln.strip()]
    title = lines[0] if lines else ''
    title = re.sub(r'^(title|chat title)\s*:\s*', '', title.strip(), flags=re.IGNORECASE)
    title = title.strip(' "\'`*#“”‘’').rstrip('.!?:;,')
    title = ' '.join(title.split())
    if len(title) > TITLE_MAX_LENGTH:
        title = title[:TITLE_MAX_LENGTH - 1].rstrip() + '…'
    return title


def generate_title(session) -> str:
    """Short title from the first user message and the assistant's answer to it."""
    user_text, assistant_text = history.first_exchange(session)
    prompt = TITLE_PROMPT.format(user=user_text[:1500], assistant=assistant_text[:1500])
    try:
        result = client.get_chat_model(light=True).invoke([HumanMessage(content=prompt)])
        title = clean_title(str(result.text))
    except Exception:
        # A missing title is not worth an error message; fall back to the first words.
        logger.exception('Title generation failed for session %s', session.pk)
        title = ''
    return title or title_from_text(user_text)
