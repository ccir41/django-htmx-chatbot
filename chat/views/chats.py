"""Managing chats from the sidebar's "⋯" menu: pin, rename, delete.

Each action answers with fresh sidebar HTML, so the server stays the single
source of truth for the list (no JavaScript moving items around).
"""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from ..forms import RenameForm
from .common import get_session_or_404, open_chat, sidebar_context


def _chat_list(request):
    """The whole chat list (components/sidebar_chats.html), with the open chat highlighted."""
    return render(request, 'components/sidebar_chats.html', sidebar_context(request.user, open_chat(request)))


def _chat_item(request, session):
    """One sidebar entry, plus a new browser-tab title when it's the chat on screen."""
    return render(request, 'partials/sidebar_item_response.html', {
        'chat': session, 'current_session': open_chat(request),
    })


@login_required
@require_POST
def pin(request, session_uuid):
    """Pin or unpin (hx-post). The response replaces #sidebar-chats (hx-target + outerHTML)."""
    session = get_session_or_404(request, session_uuid)
    session.pinned = not session.pinned
    # update_fields: only write this column. Leaving `updated_at` out keeps the
    # chat's place in the list (auto_now only runs for fields that are saved).
    session.save(update_fields=['pinned'])
    return _chat_list(request)


@login_required
@require_http_methods(['DELETE'])
def delete(request, session_uuid):
    """Delete a chat (hx-delete, after the browser's hx-confirm dialog).

    It's a "soft delete": the row is only marked is_deleted, so it disappears
    everywhere in the app (every query filters it out) but can still be
    restored from the Django admin.
    """
    session = get_session_or_404(request, session_uuid)
    was_open = open_chat(request) == session
    session.is_deleted = True
    session.save(update_fields=['is_deleted', 'updated_at'])

    if was_open:
        # The chat on screen is gone: HX-Location tells htmx to load another page,
        # the same way a boosted link would (no full reload).
        response = HttpResponse()
        response['HX-Location'] = reverse('chat:home')
        return response
    return _chat_list(request)


@login_required
@require_http_methods(['GET', 'POST'])
def rename(request, session_uuid):
    """GET: swap the sidebar entry for a small form. POST: save it, swap the entry back.

    Why POST and not PUT? Django only parses form data into request.POST for POST
    requests. With hx-put you'd have to read request.body yourself.
    """
    session = get_session_or_404(request, session_uuid)
    if request.method == 'POST':
        form = RenameForm(request.POST, instance=session)
        if form.is_valid():
            # commit=False fills in the object without saving, so we can save just
            # the title (and not bump updated_at, which would move the chat to the top).
            form.save(commit=False).save(update_fields=['session_title'])
            return _chat_item(request, session)
    else:
        form = RenameForm(instance=session)
    return render(request, 'components/sidebar_rename.html', {'chat': session, 'form': form})


@login_required
@require_GET
def chat_item(request, session_uuid):
    """One sidebar entry. Used to cancel renaming (Escape or the ✕ button)."""
    return _chat_item(request, get_session_or_404(request, session_uuid))
