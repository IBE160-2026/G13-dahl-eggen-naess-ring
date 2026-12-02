# The one backend image (AD-14). Built from the repo root:
#   docker build -f backend/Dockerfile .
# CI reads the uv version from the FROM line below, so both use the same uv.
FROM ghcr.io/astral-sh/uv:0.12.10 AS uv

FROM python:3.12-slim

COPY --from=uv /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /srv/backend

# Dependencies first, so code changes don't reinstall them.
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --locked --no-dev --no-install-project

COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/entrypoint.sh ./entrypoint.sh
# The game content, loaded and checked at startup (AD-7). app/shared/content/paths.py
# finds it four levels above its folder: /srv/content.
COPY content /srv/content

RUN useradd --system --no-create-home --uid 10001 lifemode
USER lifemode

EXPOSE 8000
ENTRYPOINT ["/bin/sh", "/srv/backend/entrypoint.sh"]
