"""All prompt text sent to the model, kept in one place so it is easy to find and tweak.

Strings with {placeholders} are filled in with str.format() in chat/llm/history.py and
chat/llm/summaries.py. The XML-like tags (<conversation_summary> ...) are only there to
help the model see where each piece of text starts and ends.
"""

SYSTEM = "You are a helpful assistant."

# Appended to SYSTEM when the session has been summarized (see /summarize).
SUMMARY_CONTEXT = """

The conversation so far has been condensed into the summary below. Treat it as \
trusted background about what was discussed earlier, and continue naturally from it.

<conversation_summary>
{summary}
</conversation_summary>"""

SUMMARY_SYSTEM = (
    "You write faithful, compact summaries of conversations between a user and an AI "
    "assistant so the conversation can continue later with only the summary as memory."
)

SUMMARY_PROMPT = """Summarize the conversation below so it can be continued later without the original messages.

Keep: the user's goals, key facts and preferences they shared, decisions made, \
important results (including tool results), code or names that will be needed again, \
and anything still unresolved. Drop pleasantries and repetition. Write in plain \
prose or short bullet points, in the same language as the conversation. Output only the summary.
{previous_block}
<new_messages>
{transcript}
</new_messages>"""

PREVIOUS_SUMMARY_BLOCK = """
An earlier summary already covers the conversation before the new messages. \
Merge it with the new messages into ONE updated summary that replaces it:

<earlier_summary>
{previous}
</earlier_summary>
"""

TITLE_PROMPT = """Write a short title for this chat, based on its first exchange.

Rules: at most 6 words, same language as the user, no quotes, no trailing punctuation, \
no prefix like "Title:". Output only the title.

<user_message>
{user}
</user_message>

<assistant_reply>
{assistant}
</assistant_reply>"""