"""Tool: the current date and time in any timezone."""
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain_core.tools import tool


@tool
def get_current_datetime(timezone_name: str = 'UTC') -> str:
    """Get the current date and time.

    Use this whenever the answer depends on today's date or the current time.

    Args:
        timezone_name: IANA timezone name, for example 'UTC', 'Europe/London' or 'America/New_York'.
    """
    try:
        now = datetime.now(ZoneInfo(timezone_name))
    except (ZoneInfoNotFoundError, ValueError):
        return f"Unknown timezone '{timezone_name}'. Use an IANA name such as 'UTC' or 'Europe/London'."
    return now.strftime(f'%A, %d %B %Y, %H:%M:%S ({timezone_name}, UTC%z)')
