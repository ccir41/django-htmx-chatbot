"""Attached files: uploading them, and showing or deleting one."""
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods, require_POST

from ..forms import AttachmentForm
from ..models import ChatAttachment
from ..validators import MAX_FILES
from .common import alert


@require_POST
def upload_attachments(request):
    """Files picked with the paperclip are uploaded straight away (hx-post, multipart).

    Returns a chip per accepted file (appended to #attachment-list). Each chip has
    a hidden `attachment_ids` input, so sending the form tells `send` which files
    belong to the message. Rejected files are listed in the alert box instead.
    """
    if not request.user.is_authenticated:
        return alert(request, 'Log in to attach files.', login_required=True)

    uploads = request.FILES.getlist('files')  # request.FILES holds uploaded files
    if len(uploads) > MAX_FILES:
        return alert(request, f'You can attach up to {MAX_FILES} files per message.')

    saved, problems = [], []
    for uploaded in uploads:
        # One form per file: `files=` is where a form looks for uploads.
        form = AttachmentForm(files={'file': uploaded})
        if form.is_valid():
            saved.append(form.save(request.user))
        else:
            problems.append(f'"{uploaded.name}": {form.first_error()}')

    return render(request, 'partials/attachments_uploaded.html', {
        'attachments': saved, 'message': ' '.join(problems), 'oob': True,
    })


@login_required
@require_http_methods(['GET', 'DELETE'])
def attachment(request, attachment_id):
    """GET: show the file (thumbnails, opening a PDF). DELETE: remove an unsent file.

    Files are served through this view, not as public /media/ URLs, so we can
    check that the file belongs to whoever is asking.
    """
    item = get_object_or_404(ChatAttachment, pk=attachment_id, created_by=request.user, is_deleted=False)

    if request.method == 'DELETE':
        # The chip's remove button: hx-delete, hx-target="closest .attachment-chip",
        # hx-swap="outerHTML". Our empty response replaces the chip, removing it.
        if item.chat_message_id is None:  # files of sent messages stay
            item.attachment_file.delete(save=False)  # the file on disk
            item.delete()                            # the database row
        return HttpResponse('')

    # Text files are shown as plain text, so the browser never runs anything in them.
    content_type = 'text/plain; charset=utf-8' if item.mime_type.startswith('text/') else item.mime_type
    return FileResponse(item.attachment_file.open('rb'), content_type=content_type, filename=item.original_name)
