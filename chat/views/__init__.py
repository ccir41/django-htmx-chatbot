"""Chat views. Every response here is HTML; htmx puts it into the page.

One module per feature, so each file stays short:

    pages.py        full pages: the new-chat screen and a chat
    messages.py     the composer: send (+ /summarize), stop, title, command menu
    stream.py       the Server-Sent Events endpoint that streams an answer
    attachments.py  uploading, viewing and deleting attached files
    chats.py        the sidebar's "⋯" menu: pin, rename, delete a chat
    common.py       small helpers they share

The whole flow of one message (see README.md for a diagram):

1. The composer <form> has `hx-post` -> `send()` saves the message and returns
   HTML for the user's bubble plus an empty assistant bubble.
2. That assistant bubble has `sse-connect` -> the browser opens `stream()`,
   which sends the answer back piece by piece as Server-Sent Events (SSE).
3. The final `done` event replaces the bubble with the finished message.
4. For a brand-new chat, the finished message contains a tiny element with
   `hx-trigger="load"` that calls `title()` to name the chat in the sidebar.

Importing the views here means urls.py can keep writing `views.home`, `views.send`...
"""
from .attachments import attachment, upload_attachments
from .chats import chat_item, delete, pin, rename
from .messages import command_suggestions, send, stop, title
from .pages import home, session_detail
from .stream import stream

# __all__ lists what this package offers; it also tells linters the imports above are used.
__all__ = [
    'attachment', 'chat_item', 'command_suggestions', 'delete', 'home', 'pin', 'rename', 'send',
    'session_detail', 'stop', 'stream', 'title', 'upload_attachments',
]
