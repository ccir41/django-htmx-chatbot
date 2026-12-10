"""The Server-Sent Events endpoint that streams an answer (logic in chat/streaming.py)."""
from django.http import StreamingHttpResponse
from django.views.decorators.http import require_GET

from .. import streaming
from ..models import ChatSession


@require_GET
def stream(request, session_uuid):
    """Opened by `sse-connect` (the browser's EventSource) on the streaming bubble."""
    session = ChatSession.objects.get_for_user(request.user, session_uuid)
    if session is None:
        events = streaming.not_found_events()
    else:
        # ?think=1 is in the sse-connect URL when the Think toggle was on.
        events = streaming.reply_events(request, session, think=request.GET.get('think') == '1')

    # StreamingHttpResponse sends each string the generator yields straight away,
    # instead of waiting for the whole response.
    response = StreamingHttpResponse(events, content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'  # stop nginx (if used) from buffering the stream
    return response
