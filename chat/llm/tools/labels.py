"""Human-friendly names for the tools, shown in the chat instead of function names."""
import re
from dataclasses import dataclass

# The model sees function names like `get_current_datetime`; people should see
# "Checking the date and time". When you add a tool, add its labels here too.
@dataclass(frozen=True)
class ToolLabel:
    running: str          # shown while it runs, e.g. "Calculating"
    done: str             # shown in the finished list, e.g. "Calculated"
    icon: str             # a Material Symbols icon name
    detail_arg: str = ''  # which argument to show next to the label, if any


TOOL_LABELS = {
    'get_current_datetime': ToolLabel('Checking the date and time', 'Checked the date and time', 'schedule', 'timezone_name'),
    'calculate': ToolLabel('Calculating', 'Calculated', 'calculate', 'expression'),
    'web_search': ToolLabel('Searching the web', 'Searched the web', 'travel_explore', 'query'),
}

# Matches web_search's "[1] Title" line followed by a URL line.
_SOURCE_PATTERN = re.compile(r'^\[\d+\] (?P<title>.+)\n(?P<url>https?://\S+)', re.MULTILINE)


def extract_sources(result: str) -> list:
    """[{'title': ..., 'url': ...}] found in a tool result, so the UI can show links."""
    return [match.groupdict() for match in _SOURCE_PATTERN.finditer(result or '')]


def label_for(name: str) -> ToolLabel:
    """The labels for a tool. Unknown tools get readable defaults from their name."""
    readable = name.replace('_', ' ')
    return TOOL_LABELS.get(name) or ToolLabel(f'Using {readable}', f'Used {readable}', 'build')


def describe_call(name: str, args: dict, status: str = 'running', result: str = '') -> dict:
    """Everything a template needs to show one tool call, as a plain dict."""
    label = label_for(name)
    detail = args.get(label.detail_arg, '') if label.detail_arg else ''
    if label.detail_arg == 'timezone_name' and not detail:
        detail = 'UTC'  # the tool's default
    return {
        'label': label.done if status != 'running' else label.running,
        'icon': label.icon,
        'detail': str(detail),
        'status': status,
        'result': result,
        'sources': extract_sources(result),
    }
