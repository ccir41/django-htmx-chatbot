"""The chat's database tables, and the behaviour that belongs to them.

Django's "fat models, thin views" idea: logic about a chat (what's in it, adding
messages, what to show) lives here on the model, so every view, the LLM code and
the tests use the same methods. Views stay short: read the request, call a model
method, render a template.

How messages are stored: each `ChatMessage.content` holds a LangChain message
turned into a dict with `message_to_dict()`; `as_langchain()` turns it back.
This way user / AI (including tool calls and thinking) / tool messages round-trip exactly.
"""
import uuid
from pathlib import Path

from django.db import models, transaction
from langchain_core.messages import HumanMessage, message_to_dict, messages_from_dict

from base.models import TimeStampModel

from .llm.history import thinking_of
from .llm.tools.labels import describe_call, extract_sources
from .managers import ChatAttachmentQuerySet, ChatMessageQuerySet, ChatSessionQuerySet


# TextChoices: a fixed list of allowed values. The first string is stored in the
# database, the second is the human-readable label (shown in the admin).
class ChatRole(models.TextChoices):
    SYSTEM = 'system', 'System'
    TOOL = 'tool', 'Tool'
    USER = 'user', 'User'
    ASSISTANT = 'assistant', 'Assistant'


class ChatAttachmentType(models.TextChoices):
    INPUT = 'input', 'Input'
    OUTPUT = 'output', 'Output'


# LangChain calls the roles 'human' / 'ai'; our database uses 'user' / 'assistant'.
ROLE_BY_TYPE = {
    'human': ChatRole.USER,
    'ai': ChatRole.ASSISTANT,
    'tool': ChatRole.TOOL,
    'system': ChatRole.SYSTEM,
}


class ChatSession(TimeStampModel):
    """One conversation, listed in the sidebar."""

    # URLs use this random uuid instead of the numeric id, so chat addresses
    # (/c/<uuid>/) can't be guessed by counting 1, 2, 3...
    uuid = models.UUIDField(db_index=True, unique=True, editable=False, default=uuid.uuid4)
    pinned = models.BooleanField(default=False)  # pinned chats show in their own sidebar section
    session_title = models.CharField(max_length=255)
    session_summary = models.TextField(blank=True, null=True)  # written by /summarize
    # CASCADE: deleting a user deletes their chats too.
    # related_name: lets you write `user.chat_sessions.all()`.
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='chat_sessions')

    # Our own QuerySet methods: ChatSession.objects.for_user(user), .sidebar(user) ...
    objects = ChatSessionQuerySet.as_manager()

    def __str__(self):
        return self.session_title

    # ------------------------------------------------------------ reading the chat
    def active_messages(self):
        return self.messages.active()

    @property
    def awaiting_reply(self) -> bool:
        """True when the newest message is from the user, so the assistant still owes an answer."""
        last = self.active_messages().last()
        return last is not None and last.role == ChatRole.USER

    def user_message_count(self) -> int:
        return self.active_messages().filter(role=ChatRole.USER).count()

    def latest_checkpoint_id(self):
        """The id of the last message /summarize covered, or None."""
        return (
            self.active_messages()
            .filter(is_summarized_checkpoint=True)
            .order_by('-id')
            .values_list('id', flat=True)
            .first()
        )

    def summary_state(self):
        """Return (previous_summary, rows_to_use).

        If the chat was summarized, only the latest checkpoint counts: the stored summary
        stands in for everything up to and including the checkpoint message, and only the
        messages after it are returned. Older checkpoints are ignored because every summary is
        built on top of the previous one.
        """
        rows = self.active_messages()
        checkpoint_id = self.latest_checkpoint_id()
        if checkpoint_id and self.session_summary:
            return self.session_summary, rows.filter(id__gt=checkpoint_id)
        return '', rows

    # ----------------------------------------------------------- changing the chat
    def add_messages(self, messages, user):
        """Save LangChain messages to this chat.

        `transaction.atomic()` makes this all-or-nothing: if saving any message fails,
        none are saved. That keeps a tool call and its result together.
        """
        with transaction.atomic():
            rows = [
                self.messages.create(
                    role=ROLE_BY_TYPE[m.type],
                    content=message_to_dict(m),
                    created_by=user,
                    updated_by=user,
                )
                for m in messages
            ]
            # Touching `updated_at` moves this chat to the top of the sidebar.
            self.save(update_fields=['updated_at'])
        return rows

    def add_user_message(self, text, attachments, user):
        """Save the user's message and link its attachments to it, all-or-nothing."""
        with transaction.atomic():
            [row] = self.add_messages([HumanMessage(content=text)], user)
            ChatAttachment.objects.filter(pk__in=[a.pk for a in attachments]).update(chat_message=row)
        return row

    def apply_summary(self, summary, last_message, user):
        """Store a /summarize summary and flag the last summarized message as the checkpoint."""
        with transaction.atomic():
            last_message.is_summarized_checkpoint = True
            last_message.save(update_fields=['is_summarized_checkpoint', 'updated_at'])
            self.session_summary = summary
            self.updated_by = user
            self.save(update_fields=['session_summary', 'updated_by', 'updated_at'])

    # -------------------------------------------------------- what templates show
    def display_items(self):
        """The conversation as simple dicts the templates can loop over.

            {'kind': 'user',      'text': '...', 'attachments': [ChatAttachment, ...]}
            {'kind': 'assistant', 'text': '...', 'thinking': '...', 'tools': [describe_call(...), ...]}
            {'kind': 'summary',   'text': '...'}

        An assistant turn that used tools is stored as several messages (AI, tool, AI ...);
        they are merged into a single assistant bubble. Tool messages aren't shown as
        messages; their results are added to the matching entry in the 'tools' list.
        """
        items = []
        checkpoint_id = self.latest_checkpoint_id()
        for row in self.active_messages():
            message = row.as_langchain()
            text = str(message.text).strip()
            if message.type == 'human':
                items.append({'kind': 'user', 'text': str(message.text), 'attachments': list(row.attachments.all())})
            elif message.type == 'ai':
                if not items or items[-1]['kind'] != 'assistant':
                    items.append({'kind': 'assistant', 'text': '', 'thinking': '', 'tools': []})
                current = items[-1]
                if text:
                    current['text'] = f"{current['text']}\n\n{text}" if current['text'] else text
                thinking = thinking_of(message)
                if thinking:
                    current['thinking'] = f"{current['thinking']}\n\n{thinking}" if current['thinking'] else thinking
                current['tools'].extend(
                    {'id': call['id'], **describe_call(call['name'], call['args'], status='success')}
                    for call in message.tool_calls
                )
            elif message.type == 'tool' and items and items[-1]['kind'] == 'assistant':
                # A tool's result: find the call it answers (same id) and attach it.
                for entry in items[-1]['tools']:
                    if entry['id'] == message.tool_call_id:
                        entry['result'] = str(message.text)
                        entry['status'] = message.status or 'success'
                        entry['sources'] = extract_sources(entry['result'])
            if row.is_summarized_checkpoint:
                items.append({
                    'kind': 'summary',
                    'text': self.session_summary if row.id == checkpoint_id else '',
                })
        return items

    def latest_reply(self):
        """The display item for the assistant's answer to the newest user message, or None."""
        for item in reversed(self.display_items()):
            if item['kind'] == 'assistant':
                return item
            if item['kind'] == 'user':  # newest user message has no answer (yet)
                return None
        return None


class ChatMessage(TimeStampModel):
    """One message in a conversation (user, assistant or tool result)."""

    role = models.CharField(max_length=9, choices=ChatRole.choices)
    chat_session = models.ForeignKey('chat.ChatSession', on_delete=models.CASCADE, related_name='messages')
    # JSONField stores a Python dict/list. We keep the whole LangChain message
    # here, including tool calls and thinking blocks.
    content = models.JSONField()
    # True on the last message a /summarize covered: older messages are replaced
    # by the summary when talking to the model.
    is_summarized_checkpoint = models.BooleanField(default=False)

    objects = ChatMessageQuerySet.as_manager()

    def __str__(self):
        return f'{self.role}'

    def as_langchain(self):
        """This row as a LangChain message (HumanMessage, AIMessage or ToolMessage)."""
        return messages_from_dict([self.content])[0]


def attachment_path(instance, filename):
    """Where an upload is stored, under MEDIA_ROOT.

    We don't keep the user's file name on disk: a random name can't clash with
    another file and can't be used for tricks like '../../settings.py'. The
    original name is kept in the database (`original_name`) for display.
    """
    extension = Path(filename).suffix.lower()
    return f'chat_attachments/{uuid.uuid4().hex}{extension}'


class ChatAttachment(TimeStampModel):
    """A file the user attached to a message (checked by chat/validators.py).

    Files are uploaded as soon as they're picked, before the message exists, so
    `chat_message` starts empty and is filled in when the message is sent.
    `created_by` (from TimeStampModel) records who uploaded it.
    """

    chat_message = models.ForeignKey(
        'chat.ChatMessage', on_delete=models.CASCADE, related_name='attachments', null=True, blank=True,
    )
    attachment_type = models.CharField(max_length=6, choices=ChatAttachmentType.choices)
    attachment_file = models.FileField(upload_to=attachment_path)
    original_name = models.CharField(max_length=255, default='')
    mime_type = models.CharField(max_length=100, default='')  # e.g. 'image/png', checked on upload

    objects = ChatAttachmentQuerySet.as_manager()

    # @property lets templates write {{ attachment.is_image }} like a normal field.
    @property
    def is_image(self):
        return self.mime_type.startswith('image/')

    def __str__(self):
        return self.original_name or f'Attachment {self.pk}'
