"""Credential resolution via 1Password (op-secret).

Resolution order per credential:
  1. Direct literal environment value (`GARMIN_EMAIL`/`GARMIN_USERNAME` and
     `GARMIN_PASSWORD`), used when credentials are pre-resolved on the host for
     Docker (`op-secret exec ... -- docker compose up`) or during local tests.
     If the env var itself is an `op://` reference, it is resolved via step 2.
  2. 1Password vault via the host `op-secret` helper (`op-secret read <ref>`),
     which retrieves the Bots service-account token from the macOS login
     keychain (or `OP_SERVICE_ACCOUNT_TOKEN`) and runs `op read` with
     `OP_LOAD_DESKTOP_APP_SETTINGS=0`.
  3. Direct `op read` fallback when `op-secret` is unavailable (e.g. inside a
     container) and `OP_SERVICE_ACCOUNT_TOKEN` is present.

No secret value or service-account token is ever logged or included in errors.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from typing import Any

from . import config

logger = logging.getLogger("garmin_health_mcp.secrets")

_OP_FALLBACK_BINS = ("/opt/homebrew/bin/op", "/usr/local/bin/op")
_PLACEHOLDER_MARKERS = (
    "REPLACE_ME",
    "REPLACEME",
    "PLACEHOLDER",
    "CHANGEME",
    "<YOUR",
)
_PLACEHOLDER_EXACT = frozenset({
    "your-email@example.com",
    "your-password",
    "changeme",
})


class MissingCredentialsError(RuntimeError):
    """Raised when Garmin credentials cannot be resolved or are placeholders."""


def _is_placeholder(value: str) -> bool:
    stripped = value.strip()
    lower = stripped.lower()
    if lower in _PLACEHOLDER_EXACT:
        return True
    upper = stripped.upper()
    return any(marker in upper for marker in _PLACEHOLDER_MARKERS)


def _op_binary() -> str | None:
    found = shutil.which("op")
    if found:
        return found
    for candidate in _OP_FALLBACK_BINS:
        if os.path.exists(candidate):
            return candidate
    return None


def _run_op_secret_read(binary: str, ref: str, *, timeout: float = 20.0) -> str:
    try:
        proc = subprocess.run(
            [binary, "read", ref],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MissingCredentialsError(
            f"Failed to invoke op-secret for '{ref}': {exc}"
        ) from exc

    if proc.returncode != 0:
        first_err = (proc.stderr or "").strip().splitlines()
        reason = first_err[0] if first_err else f"exit code {proc.returncode}"
        raise MissingCredentialsError(
            f"op-secret could not read '{ref}': {reason}"
        )

    value = proc.stdout.strip()
    if not value:
        raise MissingCredentialsError(f"1Password returned an empty value for '{ref}'.")
    return value


def _run_op_cli_read(ref: str, *, timeout: float = 20.0) -> str:
    op_bin = _op_binary()
    token = os.environ.get("OP_SERVICE_ACCOUNT_TOKEN") or os.environ.get("one_password_sa")
    if not op_bin or not token:
        raise MissingCredentialsError(
            f"op-secret helper not found and no OP_SERVICE_ACCOUNT_TOKEN + op CLI "
            f"available to resolve '{ref}'."
        )

    env = {
        **os.environ,
        "OP_SERVICE_ACCOUNT_TOKEN": token,
        "OP_LOAD_DESKTOP_APP_SETTINGS": "0",
    }
    try:
        proc = subprocess.run(
            [op_bin, "read", "--no-newline", ref],
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MissingCredentialsError(
            f"Failed to invoke op CLI for '{ref}': {exc}"
        ) from exc

    if proc.returncode != 0:
        raise MissingCredentialsError(
            f"1Password CLI failed reading '{ref}' (exit {proc.returncode})."
        )

    value = proc.stdout.strip()
    if not value:
        raise MissingCredentialsError(f"1Password returned an empty value for '{ref}'.")
    return value


def read_op_ref(ref: str) -> tuple[str, str]:
    """Resolve an `op://vault/item/field` reference via op-secret (primary)."""
    if not ref.startswith("op://"):
        raise MissingCredentialsError(f"Invalid 1Password reference '{ref}': must start with op://")

    helper = config.op_secret_bin()
    if helper:
        return _run_op_secret_read(helper, ref), "1password:op-secret"

    return _run_op_cli_read(ref), "1password:op-cli"


def _resolve_field(
    field: str,
    env_names: tuple[str, ...],
    default_ref: str,
) -> tuple[str, str]:
    ref_to_read = default_ref
    for env_name in env_names:
        raw = os.environ.get(env_name, "").strip()
        if not raw:
            continue
        if raw.startswith("op://"):
            ref_to_read = raw
            break
        if _is_placeholder(raw):
            raise MissingCredentialsError(
                f"'{field}' in environment variable {env_name} is still a placeholder."
            )
        logger.debug("Resolved Garmin %s from env:%s", field, env_name)
        return raw, f"env:{env_name}"

    value, source = read_op_ref(ref_to_read)
    if _is_placeholder(value):
        raise MissingCredentialsError(
            f"'{field}' at '{ref_to_read}' is still a placeholder — update 1Password before starting."
        )
    logger.debug("Resolved Garmin %s from %s (%s)", field, source, ref_to_read)
    return value, source


def credentials() -> tuple[str, str]:
    """Return `(username, password)` from 1Password via `op-secret` (or env override)."""
    username, _ = _resolve_field(
        "username",
        ("GARMIN_EMAIL", "GARMIN_USERNAME"),
        config.op_username_ref(),
    )
    password, _ = _resolve_field(
        "password",
        ("GARMIN_PASSWORD",),
        config.op_password_ref(),
    )
    return username, password


def describe_credential_sources(*, verify: bool = False) -> dict[str, Any]:
    """Return non-sensitive diagnostic info about credential configuration."""
    helper = config.op_secret_bin()
    info: dict[str, Any] = {
        "op_secret_bin": helper,
        "op_secret_available": bool(helper),
        "op_vault": config.op_vault(),
        "op_item": config.op_item(),
        "username_ref": config.op_username_ref(),
        "password_ref": config.op_password_ref(),
        "env_username_set": bool(
            os.environ.get("GARMIN_EMAIL", "").strip()
            or os.environ.get("GARMIN_USERNAME", "").strip()
        ),
        "env_password_set": bool(os.environ.get("GARMIN_PASSWORD", "").strip()),
    }
    if verify:
        try:
            _, user_src = _resolve_field(
                "username",
                ("GARMIN_EMAIL", "GARMIN_USERNAME"),
                config.op_username_ref(),
            )
            _, pass_src = _resolve_field(
                "password",
                ("GARMIN_PASSWORD",),
                config.op_password_ref(),
            )
            info["resolvable"] = True
            info["username_source"] = user_src
            info["password_source"] = pass_src
        except MissingCredentialsError as exc:
            info["resolvable"] = False
            info["error"] = str(exc)
    return info
