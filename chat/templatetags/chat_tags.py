"""Custom template filters for the chat app.

Django looks for a `templatetags` package inside every installed app. A template
loads a module from it by file name: `{% load chat_tags %}`. Then you can write
`{{ some_text|markdown }}`.
"""
from django import template

from chat.markdown import render_markdown

# Every templatetags module needs exactly one `register` object.
register = template.Library()


@register.filter
def markdown(text):
    """Render Markdown to safe HTML: `{{ item.text|markdown }}`."""
    return render_markdown(text)
