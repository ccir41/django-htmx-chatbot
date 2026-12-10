"""Slash commands the user can type in the composer, like `/summarize`.

This list is the single source of truth: the suggestion menu (views.command_suggestions)
and the code that runs commands (views.send) both read it. To add a command, add
it here, then handle it in views.send.
"""
from dataclasses import dataclass


# @dataclass writes __init__ and friends for us; frozen=True makes instances read-only.
@dataclass(frozen=True)
class Command:
    name: str
    description: str


SUMMARIZE = Command('/summarize', 'Condense this chat into a summary, so long chats stay fast')

COMMANDS = [SUMMARIZE]


def find(text: str):
    """The command the user typed exactly (ignoring case and spaces), or None."""
    text = text.strip().lower()
    return next((c for c in COMMANDS if c.name == text), None)


def suggest(text: str):
    """Commands that start with what the user typed so far: '/su' -> [/summarize].

    Nothing is suggested for normal text, or once a command is typed out in full.
    """
    text = text.strip().lower()
    if not text.startswith('/') or ' ' in text:
        return []
    return [c for c in COMMANDS if c.name.startswith(text) and c.name != text]
