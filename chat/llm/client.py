"""The Claude client, the settings for Think mode, and friendly API error messages."""
from functools import lru_cache

import anthropic
from django.conf import settings
from langchain_anthropic import ChatAnthropic

# The composer's "Think" toggle. Claude Sonnet 5.5 always uses *adaptive* thinking:
# it decides by itself whether and how long to think. We steer it with `effort`:
# - Think off: low effort. Quick answers; the model skips thinking on simple questions.
# - Think on:  high effort, and `display: "summarized"` so the API sends a readable
#              summary of the thinking (by default it sends the thinking blocks empty).
# These settings are for Claude Sonnet 5.5 / Opus 5.5 class models; older models
# (e.g. Haiku 4.5) don't accept them.
#
# block_binding / betas: every thinking block is tied to the exact conversation it
# came from (system prompt, tools list, earlier messages). If any of that changes -
# say you add a new tool to TOOLS - newer Anthropic accounts reject old thinking
# blocks with an error. "drop_block" tells the API to quietly drop those old blocks
# instead (the model just loses that old reasoning). It needs this beta flag.
THINKING_BETAS = ['thinking-binding-controls-2026-08-01']
BLOCK_BINDING = {'prefix_mismatch_behavior': 'drop_block'}

NORMAL_MODE = {
    'betas': THINKING_BETAS,
    'thinking': {'type': 'adaptive', 'block_binding': BLOCK_BINDING},
    'output_config': {'effort': 'low'},
}
THINK_MODE = {
    'betas': THINKING_BETAS,
    'thinking': {'type': 'adaptive', 'display': 'summarized', 'block_binding': BLOCK_BINDING},
    'output_config': {'effort': 'high'},
}


# `lru_cache` remembers the return value for each argument, so the client object
# is created once and then reused, instead of on every message.
@lru_cache
def get_chat_model(light: bool = False) -> ChatAnthropic:
    """The Claude model. `light=True` gives the cheaper, faster model used for titles."""
    return ChatAnthropic(
        model=settings.ANTHROPIC_LIGHT_MODEL if light else settings.ANTHROPIC_MODEL,
        max_tokens=settings.ANTHROPIC_MAX_TOKENS,
    )


def describe_error(exc) -> str:
    """A friendly message for the most common API errors, to show in the chat."""
    if isinstance(exc, anthropic.AuthenticationError):
        return 'The Anthropic API key was rejected. Check ANTHROPIC_API_KEY.'
    if isinstance(exc, anthropic.RateLimitError):
        return 'Rate limit reached. Please wait a moment and try again.'
    if isinstance(exc, anthropic.NotFoundError):
        return 'The configured model was not found. Check ANTHROPIC_MODEL.'
    if isinstance(exc, anthropic.APIConnectionError):
        return 'Could not reach the Anthropic API. Check your connection and try again.'
    detail = f' ({exc})' if settings.DEBUG else ''
    return f'Something went wrong while generating a response.{detail}'
