FROM ghcr.io/astral-sh/uv:0.9.17 AS uv
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

COPY --from=uv /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
RUN uv sync --frozen --no-dev

CMD ["uv", "run", "--no-sync", "uvicorn", "miniapp.api:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
