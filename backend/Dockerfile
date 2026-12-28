FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY models models
COPY landlords landlords

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "landlords.server:app", "--host", "0.0.0.0", "--port", "8000", "--ws-max-size", "16384"]
