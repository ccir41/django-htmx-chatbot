# Django + htmx Chatbot

A ChatGPT-style chatbot built with **Python (Django)** and **htmx**. There's no React
and almost no JavaScript. It's a learning project: the code is commented to explain
*why* each part exists, not just what it does.

**The big idea of htmx:** the server returns **HTML**, not JSON. HTML attributes like
`hx-post` and `hx-target` tell the browser where to send a request and where to put
the HTML that comes back. All the logic and rendering stays in Python and Django templates.

## What it can do

- **Streaming answers** from Claude, rendered as Markdown on the server
- **Think mode**: a toggle that makes Claude think harder and streams a summary of its thinking
- **Tools** Claude can use: the date and time, a calculator, and web search (Tavily, via `requests`),
  shown with friendly labels ("Searching the web…") and a collapsible "Used 2 tools" list
- **Attachments**: images, PDFs and text files, checked by their real content
- **Slash commands** with suggestions: `/summarize` condenses a long chat
- **Chat history** in the sidebar, with a "⋯" menu to **pin**, **rename** and **delete** chats
- **Stop** a running answer; whatever was written so far is kept
- **Account menu** behind your avatar, with a **profile picture** you can upload in a modal

## Getting started

### With Docker (recommended): the app + PostgreSQL

You need [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on Windows/macOS).

```bash
cp .env.sample .env              # then put your Anthropic API key in .env
                                 # (optional: TAVILY_API_KEY for web search, free at tavily.com)
docker compose up --build        # builds the image, starts PostgreSQL, migrates, runs Django
```

Open http://localhost:8000, sign up, and start chatting. Type `/summarize` to
condense a long chat (start typing `/` to see the commands),
or click the paperclip to attach JPG, PNG, PDF, TXT or MD files.

Your project folder is mounted into the container, so editing a `.py` file reloads
the server just like `runserver` on your machine. Everyday commands:

```bash
docker compose up -d                 # start in the background (add --build after changing dependencies)
docker compose logs -f web           # follow Django's output
docker compose exec web python manage.py test             # run the tests (on PostgreSQL)
docker compose exec web python manage.py createsuperuser  # an account for /admin/
docker compose exec db psql -U chatbot                    # look inside the database with SQL
docker compose down                  # stop (the data is kept in a Docker volume)
docker compose down -v               # stop AND delete the database
```

Port 8000 already in use? Run `APP_PORT=8080 docker compose up` (or put `APP_PORT=8080` in `.env`).

**Moving your chats over from SQLite.** If you used the app without Docker before, copy
your data into PostgreSQL (with `docker compose up` running):

```bash
uv run python manage.py dumpdata --natural-foreign --natural-primary \
    -e contenttypes -e auth.permission -e admin.logentry -e sessions -o data.json
docker compose exec web python manage.py loaddata data.json
rm data.json
```

### Without Docker: SQLite

You need Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync                          # create .venv and install dependencies
cp .env.sample .env              # then put your Anthropic API key in .env
uv run python manage.py migrate  # create the database tables
uv run python manage.py createsuperuser   # optional: an account for /admin/
uv run python manage.py runserver
```

Without `POSTGRES_HOST` in the environment, `project/settings.py` uses a SQLite file
(`db.sqlite3`) instead of PostgreSQL. The code doesn't care which: Django's ORM writes
the right SQL for each.

Run the tests (they fake the AI, so they need no API key):

```bash
uv run python manage.py test
```

## Project map

```
Dockerfile          How to build the app's image (Python + dependencies + code)
docker-compose.yml  Runs the app and PostgreSQL together: `docker compose up`
project/            Django settings (incl. PostgreSQL vs SQLite) and the top-level urls.py
base/               Shared pieces: TimeStampModel, the APP_NAME context processor
user/               Custom User model, log in / sign up / log out
chat/                  organised the Django way: "fat models, thin views"
  models.py            ChatSession, ChatMessage, ChatAttachment, and what a chat can do
                       (add_messages, display_items, awaiting_reply ...)
  managers.py          Reusable queries: ChatSession.objects.for_user(user), .sidebar(user) ...
  forms.py             MessageForm, AttachmentForm, RenameForm (a ModelForm):
                       all checks on what the browser sent
  validators.py        Checking uploaded files by their real content
  urls.py              Which URL goes to which view
  views/               ★ Start reading here. One file per feature:
    pages.py             full pages (new chat, a chat)
    messages.py          send (+ /summarize), stop, title, the command menu
    stream.py            the Server-Sent Events endpoint
    attachments.py       upload / view / delete files
    chats.py             the sidebar's "⋯" menu: pin, rename, delete
    common.py            helpers the views share
  streaming.py         Turning an answer into SSE events (painting, Stop, the lock)
  commands.py          Slash commands (/summarize) and the suggestions for them
  markdown.py          Markdown -> safe HTML, on the server
  templatetags/        The {{ text|markdown }} template filter
  llm/                 Everything that talks to Claude (no HTTP or HTML in here)
    client.py            the Claude client, Think-mode settings, friendly API errors
    reply.py             the main answer: streaming + the tool loop
    history.py           stored messages -> what Claude receives (incl. attached files)
    summaries.py         /summarize and chat titles
    prompts.py           all prompt text in one place
    tools/               one file per tool (clock, calculator, web search via `requests`)
                         plus labels.py with their human-friendly names
  tests/               One test file per area (test_views, test_stream, test_llm ...)
templates/
  base.html         Loads htmx, turns on hx-boost
  index.html        ★ The chat page and the composer form (lots of htmx comments)
  components/       Pieces used on full pages *and* in htmx responses
  partials/         HTML returned only to htmx requests
static/js/app.js    The only custom JavaScript: small UI conveniences (Enter to send,
                    auto-scroll, closing menus, keyboard control of the command menu)
static/css/         Styles, including CSS-only UI states with :has()
ui_design_stitch/   The original design mock-ups
```

## How one message travels

```
 Browser                                          Django
 ───────                                          ──────
 1. Submit the composer <form hx-post=...>  ───►  views/messages.py: send()
                                                   saves the user message
    htmx appends the HTML to #thread        ◄───   returns: user bubble
                                                         + empty assistant bubble
                                                         + out-of-band updates
                                                           (sidebar, alert, session id)

 2. The assistant bubble has sse-connect    ───►  views/stream.py: stream()
    (a Server-Sent Events connection)              llm/reply.py asks Claude
    "message" events fill in the text        ◄───   event: message  (Markdown -> HTML)
    "tools" shows the running tool           ◄───   event: tools
    "done" replaces the whole bubble         ◄───   event: done     (finished message)

 3. New chat only: the finished message has
    <div hx-trigger="load" hx-post=...>     ───►  views/messages.py: title()
    the sidebar title updates out of band    ◄───   returns: <title> + sidebar <span>

 Stop button: hx-post                       ───►  views/messages.py: stop() sets a flag
                                                   the stream checks between chunks
```

## htmx features used, and where

| Feature | What it does | Where |
|---|---|---|
| `hx-boost` | Links and forms load pages via AJAX, swapping only the `<body>` | `templates/base.html` |
| `hx-post`, `hx-target`, `hx-swap` | Send a form, put the response HTML somewhere | `templates/index.html` (composer) |
| `hx-swap-oob` | One response updates *several* places on the page | `partials/send_response.html`, `partials/chat_alert.html` |
| `HX-Trigger` response header | Server fires a browser event (`message-sent`) | `chat/views/messages.py` → `hx-on:message-sent` in `index.html` |
| `HX-Replace-Url` response header | Server updates the address bar | `chat/views/messages.py` (`send`) |
| `HX-Reswap: none` response header | Server cancels the normal swap | `chat/views/common.py` (`alert`) |
| `hx-on:<event>` | Run a bit of JS when an event happens | `index.html` (`this.reset()`) |
| `hx-sync`, `hx-disabled-elt` | Prevent double submits, disable the button meanwhile | `index.html` |
| `hx-trigger="load"` | Send a request as soon as an element appears | `components/message_assistant.html` |
| `hx-headers` | Send Django's CSRF token with every htmx request | `templates/base.html` |
| SSE extension (`sse-connect`, `sse-swap`, `sse-close`) | Stream a reply token by token | `components/message_streaming.html` |
| `hx-trigger="input[filter] changed delay:150ms"` | Ask the server only for "/..." text, once typing pauses | `index.html` (textarea → command menu) |
| `hx-encoding="multipart/form-data"` | Upload files | `index.html` (`#attachment-input`) |
| `hx-delete` + `hx-target="closest ..."` | Delete something and remove its own element | `components/attachment_chip.html` |
| `hx-disinherit`, `hx-params` | Stop children inheriting attributes / sending form fields | `index.html`, `attachment_chip.html` |
| Out-of-band swap of a checkbox | Keep the Think toggle on after `form.reset()` | `partials/think_toggle.html` |
| SSE `thinking` event | Stream the model's thinking summary into a `<details>` box | `components/message_streaming.html` |
| `hx-confirm` + `htmx:confirm` event | Ask "Are you sure?" before sending, in a Bootstrap modal instead of the browser's dialog | `components/sidebar_item.html` (Delete), `components/confirm_modal.html`, `static/js/app.js` |
| `hx-target="closest li"` + `hx-swap="outerHTML"` | Swap an element for a form and back (inline editing) | `components/sidebar_item.html`, `sidebar_rename.html` |
| `hx-trigger="keyup[key=='Escape']"` | React to one specific key | `components/sidebar_rename.html` (cancel rename) |
| `HX-Current-URL` request header | htmx tells the server which page you're on | `chat/views/common.py` (`open_chat`) |
| `HX-Location` response header | Server sends the browser to another page, htmx-style | `chat/views/chats.py` (`delete`) |
| `hx-trigger="show.bs.modal from:..."` | Load content when a *Bootstrap* event fires (any event works) | `templates/user/profile_picture_modal.html` |
| `HX-Trigger: close-modal` response header | Server says "done, close the dialog" | `user/views.py` → `static/js/app.js` |
| `.htmx-request` class | CSS styling while a request runs (spinner) | `static/css/custom.css` |
| `<title>` in a response | Updates the browser tab title | `partials/title_response.html` |

## Django features used, and where

| Feature | What it does | Where |
|---|---|---|
| Custom QuerySet / manager | Named, reusable queries: `ChatSession.objects.for_user(user)` | `chat/managers.py` |
| Model methods ("fat models") | A chat knows how to add messages, summarize, show itself | `chat/models.py` |
| `Form` / `clean()` / `add_error()` | Check request data, collect readable errors | `chat/forms.py` (`MessageForm`) |
| `ModelForm`, `save(commit=False)` | A form built from a model; save only chosen fields | `chat/forms.py` (`RenameForm`), `views/chats.py` |
| `ValidationError` validators | Reject bad uploads with a message for the user | `chat/validators.py` |
| `StreamingHttpResponse` | Send a response piece by piece (Server-Sent Events) | `chat/views/stream.py` |
| `request.session` | Remember a per-browser setting (the Think toggle) | `chat/views/common.py`, `views/messages.py` |
| Cache as a lock | `cache.add()` stops two streams for one chat | `chat/streaming.py` |
| `forms.ImageField` + Pillow | Check an upload is a real image, then crop it to a square | `user/forms.py` (`ProfilePictureForm`) |
| Soft delete | Hide rows with `is_deleted` instead of removing them | `base/models.py`, `views/chats.py` |
| `resolve()` | Find which URL pattern (and chat) an address points to | `chat/views/common.py` |
| Custom template filter / tag | `{{ text\|markdown }}`, `{% static_v %}` | `chat/templatetags/`, `base/templatetags/` |
| Context processor | `{{ APP_NAME }}` in every template | `base/context_processors.py` |
| Database settings from the environment | PostgreSQL in Docker, SQLite otherwise, same code | `project/settings.py` (`DATABASES`) |
| `dumpdata` / `loaddata` | Copy data between databases as JSON | "Moving your chats over" above |

## Ideas to try (good exercises)

1. **Add a tool.** Write a new `@tool` function in its own file in `chat/llm/tools/`, add it to
   `TOOLS` in `chat/llm/tools/__init__.py`, and give it friendly labels in `labels.py`
   ("Searching the web" / "Searched the web").
2. **Search your chats.** Add a search box above the chat list with
   `hx-get` + `hx-trigger="input changed delay:300ms"` that returns
   `components/sidebar_chats.html` filtered with `session_title__icontains`.
3. **Copy an answer.** Add a "copy" button under each answer. Hint: this one needs no
   server at all: a few lines of JavaScript with `navigator.clipboard.writeText()`.
4. **Regenerate an answer.** A button on the last answer that deletes it (soft delete) and
   opens a new streaming bubble, reusing `components/message_streaming.html`.
5. **Undo delete.** After deleting a chat, show a small "Undo" toast for a few seconds
   (out-of-band swap) whose button `hx-post`s to a view that sets `is_deleted = False`.

## How this project was created

```bash
uv init
uv add django==6.1.4 pillow python-dotenv langchain langchain-anthropic mistune requests "psycopg[binary]"
django-admin startproject project .
python manage.py startapp base
python manage.py startapp user
python manage.py startapp chat
python manage.py makemigrations user chat
python manage.py migrate
uv run python manage.py runserver
```

---

## Sample Screens
![alt Home](home.png)

![alt Thinking](thinking.png)

![alt Summarize](summary.png)