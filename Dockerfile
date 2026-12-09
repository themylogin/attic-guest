FROM debian:bookworm-slim AS css
ADD --chmod=755 --checksum=sha256:e47695cee3f0d90623a91f3939b08bdee610eb5ad99340adff9d4145b284d6cc \
    https://github.com/tailwindlabs/tailwindcss/releases/download/v4.3.5/tailwindcss-linux-x64 /usr/local/bin/tailwindcss
WORKDIR /build
ADD --checksum=sha256:b1e758e7a719ca213ec51b2ebcc58678dd5b79a845b2853cb8a7426b53680762 \
    https://github.com/saadeghi/daisyui/releases/download/v5.8.3/daisyui.mjs attic_guest/styles/daisyui.mjs
ADD --checksum=sha256:e3dc6a029c5e98dadb1eb108aa7559dfc6dbe35b0334677093ce044f93e3197c \
    https://github.com/saadeghi/daisyui/releases/download/v5.8.3/daisyui-theme.mjs attic_guest/styles/daisyui-theme.mjs
COPY attic_guest/styles/app.css attic_guest/styles/
COPY attic_guest/templates attic_guest/templates
COPY attic_guest/rendering.py attic_guest/
RUN tailwindcss -i attic_guest/styles/app.css -o /out/app.css --minify

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/venv PATH=/venv/bin:$PATH PYTHONPATH=/app
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY alembic.ini ./
COPY migrations migrations
COPY attic_guest attic_guest
COPY --from=css /out/app.css attic_guest/static/app.css
ENV DATABASE_URL=sqlite+aiosqlite:////data/attic_guest.db
CMD ["uvicorn", "attic_guest.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM app AS test
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-install-project
COPY tests tests

FROM mcr.microsoft.com/playwright/python:v1.65.3-noble AS e2e
COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/venv PATH=/venv/bin:$PATH UV_PYTHON_PREFERENCE=only-managed
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --only-group e2e --no-install-project
COPY tests/e2e tests/e2e
