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

FROM runtime AS debug
RUN uv sync --frozen --no-dev --group debug
CMD ["sh","entrypoint.sh","uv","run","python","-Xfrozen_modules=off","-m","debugpy","--listen","0.0.0.0:5678","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]

FROM runtime AS test
RUN uv sync --frozen
CMD ["uv","run","pytest","-q"]
