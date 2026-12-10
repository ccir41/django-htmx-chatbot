"""Small helpers shared by the chat views."""
from urllib.parse import urlparse

from django.http import Http404
from django.shortcuts import render
from django.urls import Resolver404, resolve

from ..models import ChatSession
from ..validators import ACCEPT


def sidebar_context(user, current=None):
    """Template variables for the chat list in the sidebar (components/sidebar_chats.html)."""
    pinned, recent = ChatSession.objects.sidebar(user)
    return {'pinned_chats': pinned, 'recent_chats': recent, 'current_session': current}


def page_context(request, session=None):
    """Template variables for a full chat page (index.html)."""
    context = sidebar_context(request.user, session)
    context['attachment_accept'] = ACCEPT  # file types for the file picker
    # request.session is Django's per-browser storage (kept server-side, found via a
    # cookie). We remember the Think toggle there so it survives page reloads.
    context['think'] = request.session.get('think', False)
    return context


def get_session_or_404(request, session_uuid):
    """The logged-in user's chat, or a 404 page (also when it's someone else's chat)."""
    session = ChatSession.objects.get_for_user(request.user, session_uuid)
    if session is None:
        raise Http404
    return session


def alert(request, message, *, login_required=False):
    """Show an error above the composer, without adding anything to the conversation.

    htmx doesn't swap 4xx/5xx responses by default, so (like Django's own form views
    do for invalid forms) we answer with status 200 and steer the swap instead:
    - the alert element carries `hx-swap-oob`, so it replaces #chat-alert,
    - the `HX-Reswap: none` header cancels the normal swap into #thread.
    """
    response = render(request, 'partials/chat_alert.html', {
        'message': message, 'login_required': login_required, 'oob': True,
    })
    response['HX-Reswap'] = 'none'
    return response


def open_chat(request):
    """The chat the user has open in the page that sent this htmx request, or None.

    htmx sends the page's address with every request in the `HX-Current-URL`
    header. Django's resolve() tells us which URL pattern it matches, so we can
    find the chat: useful to highlight it in the sidebar or to leave it when it's deleted.
    """
    path = urlparse(request.headers.get('HX-Current-URL', '')).path
    try:
        match = resolve(path)
    except Resolver404:
        return None
    if match.view_name != 'chat:session':
        return None
    return ChatSession.objects.get_for_user(request.user, match.kwargs['session_uuid'])
