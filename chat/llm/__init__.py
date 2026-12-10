"""Everything that talks to the language model (Claude, through LangChain).

This is a plain Python package inside the `chat` app, not a Django app of its
own: it has no models, views or URLs. It knows nothing about HTTP or HTML. It
gets a ChatSession, talks to Claude, and gives back plain Python data.

    client.py     the Claude client and the Think / normal settings
    reply.py      the main chat answer: streaming + the tool loop
    history.py    stored messages -> the message list Claude receives
    summaries.py  /summarize and chat titles
    prompts.py    all prompt text
    tools/        functions Claude can call (clock, calculator, web search)
"""
