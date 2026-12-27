FROM ghcr.io/astral-sh/uv:0.12.5 AS uv
FROM python:3.12-slim

COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 \
    HOME=/home/anar \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

RUN groupadd --gid 10001 anar && \
    useradd --uid 10001 --gid 10001 --create-home anar && \
    mkdir -p /app/var/private-materials && \
    chown -R 10001:10001 /app/var
COPY main.py ./
COPY miniapp ./miniapp
COPY fronted/miniapp ./fronted/miniapp
COPY admin_frontend ./admin_frontend

RUN mkdir -p /home/anar/.cache/uv && \
    chown -R 10001:10001 /home/anar

USER 10001:10001
EXPOSE 1488
CMD ["uv", "run", "--no-sync", "main.py"]
