"""Template tags shared by the whole project. Load with {% load base_tags %}."""
import os

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def static_v(path):
    """Like {% static %}, but adds ?v=<when the file last changed>.

    Browsers keep copies of CSS/JS files and may not ask for them again. When the
    file changes, its URL changes too (custom.css?v=1765361820), so the browser
    has to download the new version: no more "I changed the CSS but nothing
    happened". This is called cache busting.
    """
    url = static(path)
    file_path = finders.find(path)  # where the file is on disk (in STATICFILES_DIRS)
    if file_path:
        url += f'?v={int(os.path.getmtime(file_path))}'
    return url
