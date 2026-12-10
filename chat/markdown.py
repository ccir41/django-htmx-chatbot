"""Turn the model's Markdown answers into safe HTML, on the server.

Why on the server? With htmx the browser just shows the HTML it is given, so the
server does all the rendering (no JavaScript Markdown library needed). The same
function is used both when a page loads (via the `markdown` template filter in
`templatetags/chat_tags.py`) and while a reply streams in (`streaming.py`).
"""
import mistune
from django.utils.safestring import mark_safe


class SafeRenderer(mistune.HTMLRenderer):
    """HTML renderer tuned for text written by an AI model.

    The text comes from outside our control, so we treat it like user input:
    - `escape=True` (below) turns any raw HTML in it, such as <script>, into
      harmless visible text.
    - mistune already replaces dangerous links like `javascript:...`.
    - images are not loaded at all (see `image`).
    """

    def link(self, text, url, title=None):
        html = super().link(text, url, title)
        # Open links in a new tab, and don't let that tab control ours (`noopener`).
        return html.replace('<a ', '<a target="_blank" rel="noopener noreferrer" ', 1)

    def image(self, text, url, title=None):
        # Loading a remote image sends a request to someone else's server, and the
        # URL itself could carry data out of the chat. Show only the alt text.
        return text


# Build the parser once when the module is imported, then reuse it for every call.
_to_html = mistune.create_markdown(
    renderer=SafeRenderer(escape=True),
    plugins=['strikethrough', 'table', 'url'],  # GitHub-style ~~strike~~, tables, bare URLs
)


def render_markdown(text: str) -> str:
    """Markdown in, HTML out, marked as safe for Django templates.

    Django escapes every variable in a template by default. `mark_safe` tells it
    "this HTML was already made safe, print it as-is". Only use it on HTML you
    produced yourself, like here.
    """
    return mark_safe(_to_html(text or ''))
