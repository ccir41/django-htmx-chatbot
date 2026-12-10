"""Forms: checking what the browser sent before the views act on it.

A Django form takes the raw request data (`request.POST`, `request.FILES`),
checks every field, and gives you either clean Python values in
`form.cleaned_data` or readable messages in `form.errors`. Views then follow
the usual pattern:

    form = MessageForm(request.POST, user=request.user)
    if not form.is_valid():
        ...show form.first_error()...
    form.cleaned_data['message']   # a clean, stripped string
"""
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError

from .models import ChatAttachment, ChatAttachmentType, ChatSession
from .validators import MAX_FILES, check_attachment


class FirstErrorMixin:
    """Our htmx views show one message at a time in the alert box above the composer."""

    def first_error(self) -> str:
        # form.errors is a dict: {'field name': [messages], '__all__': [messages]}
        return next(iter(self.errors.values()))[0]


class MessageForm(FirstErrorMixin, forms.Form):
    """The composer: a message, the chat it belongs to, attached files and the Think toggle."""

    # required=False: a message may be just attachments. CharField strips spaces by default.
    message = forms.CharField(
        required=False,
        max_length=settings.CHAT_MAX_MESSAGE_CHARS,
        error_messages={'max_length': f'Messages are limited to {settings.CHAT_MAX_MESSAGE_CHARS} characters.'},
    )
    # The hidden input; empty on the "new chat" screen.
    session_uuid = forms.UUIDField(required=False, error_messages={'invalid': 'Chat not found.'})
    # A ticked checkbox is sent as think=on; an unticked one isn't sent at all -> False.
    think = forms.BooleanField(required=False)

    def __init__(self, *args, user, **kwargs):
        # `user` is a keyword-only argument (after *args): MessageForm(request.POST, user=request.user)
        super().__init__(*args, **kwargs)
        self.user = user

    def clean(self):
        """Checks that need several fields, or the database. Runs after the per-field checks."""
        cleaned = super().clean()

        # Which chat? None means "start a new one".
        cleaned['session'] = None
        if cleaned.get('session_uuid'):
            cleaned['session'] = ChatSession.objects.get_for_user(self.user, cleaned['session_uuid'])
            if cleaned['session'] is None:
                self.add_error('session_uuid', 'Chat not found.')

        # One hidden `attachment_ids` input per attached file, hence getlist().
        cleaned['attachments'] = ChatAttachment.objects.pending_for(self.user, self.data.getlist('attachment_ids'))
        if len(cleaned['attachments']) > MAX_FILES:
            raise ValidationError(f'You can attach up to {MAX_FILES} files per message.')

        if not cleaned.get('message') and not cleaned['attachments'] and 'message' not in self.errors:
            raise ValidationError('Type a message first.')
        return cleaned


class AttachmentForm(FirstErrorMixin, forms.Form):
    """One uploaded file.

    The upload view makes one form per file, so a bad file is reported while
    the good ones are still accepted.
    """

    file = forms.FileField()

    def clean_file(self):
        # Django calls clean_<fieldname>() after the field's own checks. Raising
        # ValidationError here (check_attachment does) becomes an error on `file`.
        uploaded = self.cleaned_data['file']
        self.content_type = check_attachment(uploaded)
        return uploaded

    def save(self, user) -> ChatAttachment:
        """Store the checked file. It belongs to no message until the message is sent."""
        uploaded = self.cleaned_data['file']
        return ChatAttachment.objects.create(
            attachment_file=uploaded,
            original_name=uploaded.name[:255],
            mime_type=self.content_type,
            attachment_type=ChatAttachmentType.INPUT,
            created_by=user,
            updated_by=user,
        )


class RenameForm(FirstErrorMixin, forms.ModelForm):
    """Renaming a chat from the sidebar.

    A ModelForm builds its fields from a model: here just `session_title`, with the
    model's max_length (255) and "required" rules. `form.save()` writes it back to
    the ChatSession passed as `instance=`.
    """

    class Meta:
        model = ChatSession
        fields = ['session_title']
        error_messages = {'session_title': {'required': 'A chat needs a title.'}}

    def clean_session_title(self):
        # Squash runs of spaces/newlines, like the automatic titles.
        return ' '.join(self.cleaned_data['session_title'].split())
