"""Tools Claude can call. Add new ones to TOOLS and they are offered to the model automatically.

Each tool lives in its own module. The @tool decorator turns a normal Python
function into a LangChain tool. The model never sees the code, only the function
name, the type hints and the docstring, so the docstring is written *for the
model*: it explains when and how to use the tool.

When you add a tool, also give it friendly labels in labels.py.
"""
from .calculator import calculate
from .clock import get_current_datetime
from .search import web_search

TOOLS = [get_current_datetime, calculate, web_search]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}  # look a tool up by the name the model asked for
