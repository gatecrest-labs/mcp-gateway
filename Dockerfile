FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"

COPY mcp_gateway/ mcp_gateway/
COPY manage_tokens.py ./

RUN useradd --system --uid 999 --no-create-home --shell /sbin/nologin appuser \
    && mkdir -p /app/config /app/secrets \
    && chown -R appuser:appuser /app
ENV HOME=/tmp PYTHONUNBUFFERED=1
USER appuser

EXPOSE 8200

# Streamable HTTP on /mcp, health check on /healthz. Stateless, so more than one
# pod can run behind the Service.
CMD ["python", "-m", "mcp_gateway", "--http", "--port", "8200"]
