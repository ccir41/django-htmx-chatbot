"""Full pages (everything else in views/ returns HTML fragments for htmx)."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .common import get_session_or_404, page_context


def home(request):
    """New-chat screen. Works for anonymous and logged-in users."""
    return render(request, 'index.html', page_context(request))


@login_required
def session_detail(request, session_uuid):
    """An existing chat, with its messages rendered on the server."""
    session = get_session_or_404(request, session_uuid)
    context = page_context(request, session)
    context.update({'chat_session': session, 'items': session.display_items()})
    return render(request, 'index.html', context)
