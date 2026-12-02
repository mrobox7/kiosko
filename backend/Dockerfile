# syntax=docker/dockerfile:1
# The ordering server: FastAPI on :8010, dish pictures at /images.
# Config comes from the environment at runtime (DATABASE_URL); nothing secret is baked in.
# To load the menu once:  docker run --rm -e DATABASE_URL=... <image> python -m app.seed

# ---- build: the virtualenv, from the lockfile only ----------------------------------------------
FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.3 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_NO_BUILD=1
WORKDIR /srv
# Dependencies first, so editing app code does not reinstall them. --no-build: every dependency
# must come as a wheel (all have linux/arm64 ones), so nothing is silently compiled.
RUN --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# ---- run ----------------------------------------------------------------------------------------
FROM python:3.14-slim
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /srv
COPY --from=build /srv/.venv /srv/.venv
COPY app ./app
COPY seed ./seed
COPY static ./static
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8010
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8010/health', timeout=2)"]
# One process, bound to all interfaces so the other containers can reach it.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010"]
