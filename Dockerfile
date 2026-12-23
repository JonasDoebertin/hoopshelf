# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM node:26-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
COPY frontend/ ./
RUN npm run build


FROM python:3.14-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_NO_DEV=1
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=backend/pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=backend/uv.lock,target=uv.lock \
    --mount=type=bind,source=backend/.python-version,target=.python-version \
    uv sync --locked --no-install-project
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
COPY backend/src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable


FROM python:3.14-slim AS runtime
LABEL org.opencontainers.image.source="https://github.com/JonasDoebertin/hoopshelf"
ENV HOOPSHELF_DATA_DIR=/data \
    HOOPSHELF_LIBRARY_DIR=/library \
    HOOPSHELF_FRONTEND_DIR=/app/frontend \
    PUID=99 \
    PGID=100 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    PATH="/app/.venv/bin:$PATH"
COPY --from=backend /app/.venv /app/.venv
COPY --from=frontend /src/frontend/build /app/frontend
COPY LICENSE /app/LICENSE
COPY --chmod=0755 docker/entrypoint.sh /usr/local/bin/entrypoint.sh
ARG HOOPSHELF_VERSION=0.0.0-dev
ENV HOOPSHELF_VERSION=$HOOPSHELF_VERSION
ARG HOOPSHELF_REVISION=
ENV HOOPSHELF_REVISION=$HOOPSHELF_REVISION
VOLUME ["/data", "/library"]
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:8080/api/health', timeout=4)"]
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["uvicorn", "hoopshelf.main:create_default_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]
