"""Custom QuerySets: reusable, named database queries for the chat models.

`ChatSession.objects` is a *manager*: the starting point for queries. By giving a
model its own QuerySet class (and `QuerySet.as_manager()` in models.py) we can add
our own methods next to Django's `filter()`, `get()` and friends, and chain them:

    ChatSession.objects.for_user(request.user).order_by('-updated_at')

Rule of thumb: queries that return *many* rows go here; behaviour of *one* row
(one chat, one message) goes on the model class itself in models.py.
"""
from django.core.exceptions import ValidationError
from django.db import models

from .llm.summaries import title_from_text


class ChatSessionQuerySet(models.QuerySet):
    def active(self):
        """Not soft-deleted (see `is_deleted` on TimeStampModel)."""
        return self.filter(is_deleted=False)

    def for_user(self, user):
        """Only this user's chats.

        Filtering by user is what stops one person from opening someone else's
        chat by guessing its URL, so every lookup goes through here.
        """
        if not user.is_authenticated:
            return self.none()  # an empty QuerySet: logged-out visitors have no chats
        return self.active().filter(user=user)

    def get_for_user(self, user, session_uuid):
        """The user's chat with this uuid, or None (also for a malformed uuid)."""
        try:
            return self.for_user(user).filter(uuid=session_uuid).first()
        except (ValueError, ValidationError):  # e.g. "abc" isn't a valid uuid
            return None

    def create_for(self, user, first_message):
        """Start a new chat, titled after the first message until the AI title arrives."""
        return self.create(
            user=user,
            session_title=title_from_text(first_message),
            created_by=user,
            updated_by=user,
        )

    def sidebar(self, user):
        """(pinned, recent) chats for the sidebar, newest activity first."""
        chats = list(self.for_user(user).order_by('-updated_at')[:100])
        return [c for c in chats if c.pinned], [c for c in chats if not c.pinned]


class ChatMessageQuerySet(models.QuerySet):
    def active(self):
        """Not deleted, oldest first, with attachments loaded.

        TimeStampModel orders newest first, so we order by id explicitly here.
        prefetch_related loads all the messages' attachments in one extra query,
        instead of one query per message when we loop over them (the "N+1" problem).
        """
        return self.filter(is_deleted=False).order_by('id').prefetch_related('attachments')


class ChatAttachmentQuerySet(models.QuerySet):
    def pending_for(self, user, ids):
        """The user's uploaded-but-not-yet-sent attachments with these ids.

        The ids come from hidden inputs in the browser, so they could be anything.
        Filtering by `created_by=user` means nobody can attach someone else's file.
        """
        ids = [i for i in ids if str(i).isdigit()]
        return list(
            self.filter(pk__in=ids, created_by=user, chat_message__isnull=True, is_deleted=False).order_by('id')
        )
