FROM python:3.12-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_SYNC=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
RUN mkdir -p /data
EXPOSE 8000
CMD ["sh","entrypoint.sh"]

FROM runtime AS test
RUN uv sync --frozen
CMD ["uv","run","pytest","-q"]
