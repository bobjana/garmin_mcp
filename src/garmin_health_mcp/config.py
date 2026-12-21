"""Configuration for the Garmin Health MCP server.

All settings are read dynamically from environment variables so tests and
wrappers can override defaults without reloading modules.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

DEFAULT_TRANSPORT = "stdio"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8767
DEFAULT_PATH = "/mcp"

DEFAULT_OP_VAULT = "Bots"
DEFAULT_OP_ITEM = "Garmin"
DEFAULT_OP_SECRET_BIN = "/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret"

_DEFAULT_ALLOWED_HOSTS = (
    "127.0.0.1:*",
    "localhost:*",
    "host.docker.internal:*",
    "garmin-health-mcp:*",
)
_DEFAULT_ALLOWED_ORIGINS = (
    "http://127.0.0.1:*",
    "http://localhost:*",
    "http://host.docker.internal:*",
)


def _csv_env(name: str) -> list[str]:
    raw = os.environ.get(name, "")
    return [item.strip() for item in raw.split(",") if item.strip()]


def transport() -> str:
    return os.environ.get("GARMIN_MCP_TRANSPORT", DEFAULT_TRANSPORT).strip() or DEFAULT_TRANSPORT


def host() -> str:
    return os.environ.get("GARMIN_MCP_HOST", DEFAULT_HOST).strip() or DEFAULT_HOST


def port() -> int:
    raw = os.environ.get("GARMIN_MCP_PORT", str(DEFAULT_PORT)).strip()
    return int(raw) if raw else DEFAULT_PORT


def mcp_path() -> str:
    return os.environ.get("GARMIN_MCP_PATH", DEFAULT_PATH).strip() or DEFAULT_PATH


def allowed_hosts() -> list[str]:
    hosts = list(_DEFAULT_ALLOWED_HOSTS)
    for extra in _csv_env("GARMIN_MCP_ALLOWED_HOSTS"):
        if extra not in hosts:
            hosts.append(extra)
    return hosts


def allowed_origins() -> list[str]:
    origins = list(_DEFAULT_ALLOWED_ORIGINS)
    for extra in _csv_env("GARMIN_MCP_ALLOWED_ORIGINS"):
        if extra not in origins:
            origins.append(extra)
    return origins


def token_dir() -> Path:
    override = os.environ.get("GARMIN_TOKEN_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".local" / "state" / "garmin-health-mcp" / "tokens"


def chart_output_dir() -> Path:
    override = os.environ.get("GARMIN_CHART_OUTPUT_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path(tempfile.gettempdir()) / "garmin-health-charts"


def op_vault() -> str:
    return os.environ.get("GARMIN_OP_VAULT", DEFAULT_OP_VAULT).strip() or DEFAULT_OP_VAULT


def op_item() -> str:
    return os.environ.get("GARMIN_OP_ITEM", DEFAULT_OP_ITEM).strip() or DEFAULT_OP_ITEM


def op_username_ref() -> str:
    override = os.environ.get("GARMIN_OP_USERNAME_REF", "").strip()
    if override:
        return override
    return f"op://{op_vault()}/{op_item()}/username"


def op_password_ref() -> str:
    override = os.environ.get("GARMIN_OP_PASSWORD_REF", "").strip()
    if override:
        return override
    return f"op://{op_vault()}/{op_item()}/password"


def op_secret_bin() -> str | None:
    """Locate the host op-secret helper script."""
    explicit = os.environ.get("OP_SECRET_BIN", "").strip()
    if explicit:
        return explicit if os.path.exists(explicit) else None

    found = shutil.which("op-secret")
    if found:
        return found

    if os.path.exists(DEFAULT_OP_SECRET_BIN):
        return DEFAULT_OP_SECRET_BIN

    return None
