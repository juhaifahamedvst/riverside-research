# syntax=docker/dockerfile:1
# One image for all programs: the door, the workers and the clock. The small model for the search is
# in here, because the vectors in the database belong to exactly this model. The big one isn't.

FROM python:3.14.10-slim-trixie AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0 HF_HOME=/models
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked
COPY research/__init__.py research/settings.py research/embed.py research/
RUN /app/.venv/bin/python -c "from research.embed import embedder; embedder()"

FROM python:3.14.10-slim-trixie AS runtime
ARG VERSION=dev
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" HF_HOME=/models HF_HUB_OFFLINE=1 VERSION=$VERSION
RUN useradd --system --uid 10001 --no-log-init library \
    && install -d -o library /app/data /app/traces
WORKDIR /app
COPY --from=build /models /models
COPY --from=build /app/.venv /app/.venv
COPY research research
COPY migrations migrations
COPY web web
USER 10001
EXPOSE 8000
CMD ["uvicorn", "research.api:app", "--host", "0.0.0.0", "--port", "8000"]
