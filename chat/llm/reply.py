"""The main chat answer: streamed piece by piece, with tools.

This module only yields plain Python data; `chat/streaming.py` turns it into
Server-Sent Events for the browser. Keeping them apart means you can test or
reuse the AI logic without a browser.
"""
import logging

from langchain_core.messages import AIMessage, ToolMessage

from . import client, history
from .tools import TOOLS, TOOLS_BY_NAME

logger = logging.getLogger(__name__)

# A model could keep asking for tools forever. After this many rounds we stop
# offering tools, which forces it to write a normal text answer.
MAX_TOOL_ROUNDS = 5


def _run_tool(call) -> ToolMessage:
    """Run one tool the model asked for. Never raises: errors go back to the model as text."""
    tool = TOOLS_BY_NAME.get(call['name'])
    if tool is None:
        return ToolMessage(
            content=f"Unknown tool: {call['name']}", tool_call_id=call['id'],
            name=call['name'], status='error',
        )
    try:
        return tool.invoke(call)  # a ToolCall dict in -> a ToolMessage out
    except Exception as exc:
        logger.exception('Tool %s failed', call['name'])
        return ToolMessage(
            content=f'Tool failed: {exc}', tool_call_id=call['id'],
            name=call['name'], status='error',
        )


def _to_ai_message(final, text: str) -> AIMessage:
    """Turn the merged stream chunks into one AIMessage we can save.

    We keep the *complete* content blocks (thinking, text, tool calls), not just
    the text: the API wants thinking blocks sent back unchanged in later requests,
    and each one carries a `signature` that proves it wasn't edited.
    """
    if final is None:
        return AIMessage(content=text)
    return AIMessage(
        content=final.content,
        tool_calls=final.tool_calls,
        response_metadata=final.response_metadata,
        usage_metadata=final.usage_metadata,
    )


def _thinking_text(chunk) -> str:
    """The piece of thinking in a streamed chunk, if any.

    Text arrives as `chunk.text`, but thinking is only found in the chunk's
    content blocks: [{'type': 'thinking', 'thinking': '...'}].
    """
    if not isinstance(chunk.content, list):
        return ''
    return ''.join(
        block.get('thinking', '') for block in chunk.content
        if isinstance(block, dict) and block.get('type') == 'thinking'
    )


def stream_assistant_reply(session, user, think=False, should_stop=lambda: False):
    """Stream the assistant's answer to the newest user message, and save it.

    This is a *generator*: instead of returning one value at the end, it `yield`s
    small updates while it works, so the browser can show text as it arrives:

        ('thinking', {'text': 'Let me'})                            a piece of thinking (Think mode)
        ('token', {'text': 'Hel'})                                  a piece of text
        ('tool',  {'id': ..., 'name': 'calculate', 'status': ...})  a tool started / finished
        ('error', {'message': '...'})                               something went wrong

    How a turn works:
      1. Send the history to the model and stream its answer.
      2. If the answer asks for tools, run them, add the results to the history
         and go back to 1 (one "round"). Otherwise we're done.

    `think` turns on Think mode (see THINK_MODE in client.py).
    `should_stop` is a function checked while streaming; when it returns True
    (the user pressed Stop) we end early and keep the text generated so far.
    """
    messages = history.build_context(session)
    base_model = client.get_chat_model()
    tool_model = base_model.bind_tools(TOOLS)  # same model, but told which tools exist
    mode = client.THINK_MODE if think else client.NORMAL_MODE

    pending = ''  # streamed text that has not been saved to the database yet
    separator_needed = False
    thought_before = False  # thinking from an earlier round was already sent
    # try/finally: the `finally` block runs however we leave this function: normal
    # end, an exception, the user pressing Stop, or the browser disconnecting.
    try:
        for round_no in range(MAX_TOOL_ROUNDS + 1):
            # On the last round tools are not offered, forcing a final text answer.
            model = tool_model if round_no < MAX_TOOL_ROUNDS else base_model
            final = None
            pending = ''
            thinking_separator = thought_before
            # **mode passes the settings as keyword arguments: stream(messages, output_config=...)
            for chunk in model.stream(messages, **mode):
                if should_stop():
                    return
                # Chunks can be added together; the sum holds the complete message,
                # including thinking and tool calls that arrived in pieces.
                final = chunk if final is None else final + chunk
                thought = _thinking_text(chunk)
                if thought:
                    if thinking_separator:  # a new round of thinking: start a new paragraph
                        yield 'thinking', {'text': '\n\n'}
                        thinking_separator = False
                    thought_before = True
                    yield 'thinking', {'text': thought}
                piece = str(chunk.text)
                if not piece:
                    continue
                if separator_needed:  # text before and after a tool call: keep them apart
                    yield 'token', {'text': '\n\n'}
                    separator_needed = False
                pending += piece
                yield 'token', {'text': piece}

            ai = _to_ai_message(final, pending)
            if final is not None and final.response_metadata.get('stop_reason') == 'refusal':
                # Safety checks declined the request (a normal response, not an error).
                yield 'error', {'message': 'Claude declined to answer this request.'}
                return
            if not ai.tool_calls:
                # A plain answer: save it and finish.
                if pending.strip():
                    session.add_messages([ai], user)
                    pending = ''
                else:
                    yield 'error', {'message': 'The model returned an empty response. Please try again.'}
                return

            # The model asked for tools. Run each one and tell the browser about it.
            tool_messages = []
            for call in ai.tool_calls:
                yield 'tool', {'id': call['id'], 'name': call['name'], 'status': 'running'}
                result = _run_tool(call)
                tool_messages.append(result)
                yield 'tool', {'id': call['id'], 'name': call['name'], 'status': result.status or 'success'}

            # Save the request and its results together: the API rejects a history
            # where a tool call has no matching result.
            session.add_messages([ai, *tool_messages], user)
            pending = ''
            messages += [ai, *tool_messages]
            separator_needed = bool(str(ai.text).strip())  # only if there was visible text before the tools
    finally:
        if pending:  # stopped, disconnected or failed part-way: keep what was generated
            try:
                session.add_messages([AIMessage(content=pending)], user)
            except Exception:
                logger.exception('Could not save partial reply for session %s', session.pk)
