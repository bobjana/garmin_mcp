# System-wide Garmin Health MCP server container.
# The Linux venv is built here; host .venv is excluded via .dockerignore.
FROM python:3.12-slim

ENV UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GARMIN_MCP_TRANSPORT=streamable-http \
    GARMIN_MCP_HOST=0.0.0.0 \
    GARMIN_MCP_PORT=8767 \
    GARMIN_MCP_PATH=/mcp \
    GARMIN_TOKEN_DIR=/data/tokens \
    GARMIN_CHART_OUTPUT_DIR=/tmp/garmin-health-charts

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin garmin \
    && mkdir -p /data/tokens /tmp/garmin-health-charts \
    && chown -R garmin:garmin /data /tmp/garmin-health-charts

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev \
    && chown -R garmin:garmin /app

ENV PATH="/app/.venv/bin:$PATH"
USER garmin
EXPOSE 8767
CMD ["garmin-health-mcp"]
