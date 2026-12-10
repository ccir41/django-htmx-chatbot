"""The composer: sending a message (and /summarize), Stop, chat titles, the command menu."""
import logging

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .. import commands, streaming
from ..forms import MessageForm
from ..llm import client, summaries
from ..models import ChatSession
from .common import alert, get_session_or_404, sidebar_context

logger = logging.getLogger(__name__)


@require_POST
def send(request):
    """Handle the composer form (`hx-post`). Returns HTML that htmx appends to #thread."""
    user = request.user
    if not user.is_authenticated:
        return alert(request, 'Log in or sign up to start chatting.', login_required=True)

    form = MessageForm(request.POST, user=user)
    if not form.is_valid():
        return alert(request, form.first_error())
    if not settings.ANTHROPIC_API_KEY:
        return alert(request, 'ANTHROPIC_API_KEY is not set. Add it to your .env file.')

    text = form.cleaned_data['message']
    session = form.cleaned_data['session']
    files = form.cleaned_data['attachments']
    think = form.cleaned_data['think']

    if commands.find(text) == commands.SUMMARIZE:
        return _summarize(request, session)

    request.session['think'] = think  # remember the toggle (see common.page_context)

    created = session is None
    if created:
        session = ChatSession.objects.create_for(user, text or files[0].original_name)
    session.add_user_message(text, files, user)

    context = sidebar_context(user, session)
    context.update({
        'chat_session': session, 'text': text, 'attachments': files, 'created': created, 'think': think,
    })
    response = render(request, 'partials/send_response.html', context)

    # Response headers are another way to give htmx instructions:
    # HX-Trigger fires a browser event on the form; `hx-on:message-sent` clears it.
    response['HX-Trigger'] = 'message-sent'
    if created:
        # Show the new chat's address in the URL bar (without reloading the page).
        response['HX-Replace-Url'] = reverse('chat:session', args=[session.uuid])
    return response


def _summarize(request, session):
    """The `/summarize` command. The command itself is never stored as a message."""
    summary, notice = None, None
    if session is None or not session.active_messages().exists():
        notice = 'There is nothing to summarize yet.'
    else:
        try:
            summary = summaries.summarize_session(session, request.user)
        except Exception as exc:
            logger.exception('Summarizing failed for session %s', session.pk)
            return alert(request, client.describe_error(exc))
        if summary is None:
            notice = 'This chat is already summarized. Nothing new to add.'

    response = render(request, 'partials/summarize_response.html', {'summary': summary, 'notice': notice})
    response['HX-Trigger'] = 'message-sent'
    return response


@require_POST
def stop(request):
    """The Stop button (`hx-post`, `hx-swap="none"`): ask the running stream to end.

    The stream notices on its next chunk, saves what it has, and sends its usual
    `done` event, so the page updates through the normal path.
    """
    session = ChatSession.objects.get_for_user(request.user, request.POST.get('session_uuid', ''))
    if session is not None:
        streaming.request_stop(session)
    return HttpResponse(status=204)  # 204 No Content: htmx has nothing to swap


@login_required
@require_POST
def title(request, session_uuid):
    """Write an AI title for a new chat (called once by `hx-trigger="load"`)."""
    session = get_session_or_404(request, session_uuid)
    session.session_title = summaries.generate_title(session)
    session.save(update_fields=['session_title'])
    return render(request, 'partials/title_response.html', {'chat_session': session})


@require_GET
def command_suggestions(request):
    """The menu above the composer while typing a slash command.

    The textarea calls this with `hx-get` as you type (only when the text starts
    with "/"); the HTML that comes back replaces the menu's content. An empty
    response empties the menu, and CSS hides an empty menu.
    """
    suggestions = commands.suggest(request.GET.get('message', ''))
    return render(request, 'components/command_menu.html', {'commands': suggestions})
