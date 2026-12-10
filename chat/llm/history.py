"""Turning the stored conversation into what Claude receives.

Each ChatMessage row stores a LangChain message as a dict (`message_to_dict`);
`ChatMessage.as_langchain()` turns it back. This module adds the parts that only
matter when talking to the model: the system prompt, the /summarize summary,
attached files, and plain-text transcripts.
"""
import base64

from langchain_core.messages import HumanMessage, SystemMessage

from .prompts import SUMMARY_CONTEXT, SYSTEM

TOOL_RESULT_TRANSCRIPT_LIMIT = 1500


def thinking_of(message) -> str:
    """The thinking summary saved in an AI message's content blocks ('' if none)."""
    if not isinstance(message.content, list):
        return ''
    parts = [
        block.get('thinking', '').strip() for block in message.content
        if isinstance(block, dict) and block.get('type') == 'thinking'
    ]
    return '\n\n'.join(part for part in parts if part)


def content_block(attachment) -> dict:
    """One attachment as a LangChain content block, ready to send to the model.

    Images and PDFs are sent as base64 (binary data written as plain text).
    Text files are pasted into the message, wrapped in tags so the model can
    tell where the file starts and ends.
    """
    try:
        with attachment.attachment_file.open('rb') as f:
            data = f.read()
    except FileNotFoundError:
        return {'type': 'text', 'text': f'[The file "{attachment.original_name}" is no longer available.]'}

    if attachment.is_image:
        return {'type': 'image', 'base64': base64.b64encode(data).decode(), 'mime_type': attachment.mime_type}
    if attachment.mime_type == 'application/pdf':
        return {'type': 'file', 'base64': base64.b64encode(data).decode(), 'mime_type': 'application/pdf'}
    text = data.decode('utf-8', errors='replace')
    return {'type': 'text', 'text': f'<attached_file name="{attachment.original_name}">\n{text}\n</attached_file>'}


def with_attachments(row):
    """A stored row as a LangChain message, with its attached files included.

    Attachments live in their own table, not in `content`, so megabytes of file
    data aren't copied into the message JSON. They're added only here, when
    talking to the model: files first, then the user's text.
    """
    message = row.as_langchain()
    files = list(row.attachments.all())
    if message.type != 'human' or not files:
        return message
    blocks = [content_block(a) for a in files]
    text = str(message.text)
    if text:
        blocks.append({'type': 'text', 'text': text})
    return HumanMessage(content=blocks)


def build_context(session):
    """The exact list of LangChain messages sent to the model for this chat."""
    summary, rows = session.summary_state()
    system = SYSTEM + (SUMMARY_CONTEXT.format(summary=summary) if summary else '')
    return [SystemMessage(content=system), *(with_attachments(row) for row in rows)]


def format_transcript(rows) -> str:
    """The conversation as plain text, for the summary prompt."""
    lines = []
    for row in rows:
        message = row.as_langchain()
        text = str(message.text).strip()
        if message.type == 'human':
            names = ', '.join(a.original_name for a in row.attachments.all())
            if names:
                lines.append(f'User attached: {names}')
            lines.append(f'User: {text}')
        elif message.type == 'ai':
            if text:
                lines.append(f'Assistant: {text}')
            for call in message.tool_calls:
                lines.append(f"Assistant called tool {call['name']} with {call['args']}")
        elif message.type == 'tool':
            if len(text) > TOOL_RESULT_TRANSCRIPT_LIMIT:
                text = text[:TOOL_RESULT_TRANSCRIPT_LIMIT] + '… [truncated]'
            lines.append(f'Tool result ({message.name}): {text}')
    return '\n\n'.join(lines)


def first_exchange(session):
    """(first user message, assistant text that answered it) for title generation."""
    user_text, assistant_parts = '', []
    for row in session.active_messages():
        message = row.as_langchain()
        if message.type == 'human':
            if user_text:
                break
            user_text = str(message.text)
        elif message.type == 'ai' and user_text:
            assistant_parts.append(str(message.text))
    return user_text, '\n\n'.join(p for p in assistant_parts if p.strip())
