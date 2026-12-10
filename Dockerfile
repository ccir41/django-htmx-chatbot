# The image for the Django app. docker-compose.yml builds it and runs it next to
# a PostgreSQL container. Build it on its own with: docker build -t chatbot .
#
# Each instruction below makes a cached "layer". Docker reuses a layer until
# something it depends on changes, so the order matters: things that rarely
# change (Python, the dependencies) come first, our code (which changes all
# the time) comes last.

# A small Debian image with Python 3.13 (the version in .python-version).
FROM python:3.13-slim

# uv, the tool that installs our dependencies, copied from its official image.
COPY --from=ghcr.io/astral-sh/uv:0.9.18 /uv /usr/local/bin/uv

ENV \
    # Print logs straight away instead of buffering them (so `docker compose logs` is live).
    PYTHONUNBUFFERED=1 \
    # Don't write __pycache__ folders into the project (it's mounted from your machine in dev).
    PYTHONDONTWRITEBYTECODE=1 \
    # Put the virtualenv outside /app. docker-compose.yml mounts your project
    # folder over /app, which would otherwise hide a /app/.venv made here.
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    # Copy packages into the venv instead of linking them from uv's cache.
    UV_LINK_MODE=copy \
    # Use the venv's python/django without typing `uv run`.
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# 1. Dependencies only. Copying just these two files first means this slow step
#    is cached and skipped on rebuilds, unless pyproject.toml or uv.lock changed.
#    --locked: install exactly the versions in uv.lock (fail if it's out of date).
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-cache

# 2. The code. .dockerignore keeps .venv, .env, the SQLite file, media, etc. out.
COPY . .

# Run as an ordinary user, not root: if the app were ever compromised, the
# attacker couldn't change the system inside the container. User id 1000 is
# usually your own id on Linux and WSL, so files the app writes into the
# mounted project folder (uploads in media/) belong to you, not to root.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/media && chown -R app /app
USER app

EXPOSE 8000

# The default command. docker-compose.yml runs migrations first, then this.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
