"""Garmin Connect authentication and token-store management."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
from pathlib import Path
from typing import Any, Callable, TypeVar

from garminconnect import Garmin, GarminConnectAuthenticationError

from . import config, secrets

logger = logging.getLogger("garmin_health_mcp.auth")

T = TypeVar("T")

_lock = threading.Lock()
_cached_client: Garmin | None = None


class GarminAuthError(RuntimeError):
    """Raised when Garmin Connect authentication fails."""


def reset_client_cache() -> None:
    """Clear the in-memory cached Garmin client (used in tests and re-auth)."""
    global _cached_client
    with _lock:
        _cached_client = None


def _ensure_token_dir(target_dir: Path) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        target_dir.chmod(0o700)
    except OSError:
        pass
    return target_dir


def _has_saved_tokens(target_dir: Path) -> bool:
    if not target_dir.is_dir():
        return False
    return any(target_dir.iterdir())


def _dump_tokens(client: Garmin, target_dir: Path) -> None:
    """Persist Garmin tokens across garminconnect 0.3.x (`client.dump`) and 0.2.x (`garth.dump`)."""
    tokenstore = str(target_dir)
    if hasattr(client, "client") and hasattr(client.client, "dump"):
        client.client.dump(tokenstore)
    elif hasattr(client, "garth") and hasattr(client.garth, "dump"):
        client.garth.dump(tokenstore)
    else:
        raise GarminAuthError("Unsupported garminconnect client: cannot persist tokens")


def _login_fresh(
    email: str | None = None,
    password: str | None = None,
    *,
    token_dir: Path | None = None,
) -> Garmin:
    target_dir = _ensure_token_dir(token_dir or config.token_dir())

    if not email or not password:
        try:
            resolved_email, resolved_password = secrets.credentials()
        except secrets.MissingCredentialsError as exc:
            raise GarminAuthError(str(exc)) from exc
        email = email or resolved_email
        password = password or resolved_password

    try:
        client = Garmin(email, password)
        client.login()
        _dump_tokens(client, target_dir)
        try:
            target_dir.chmod(0o700)
        except OSError:
            pass
        logger.info("Authenticated with Garmin Connect and saved tokens to %s", target_dir)
        return client
    except GarminConnectAuthenticationError as exc:
        raise GarminAuthError(
            "Garmin Connect authentication failed; verify credentials in 1Password "
            f"({config.op_username_ref()} / {config.op_password_ref()})."
        ) from exc
    except Exception as exc:
        raise GarminAuthError(f"Garmin Connect login failed: {exc}") from exc


def login(
    email: str | None = None,
    password: str | None = None,
    *,
    token_dir: Path | None = None,
) -> Garmin:
    """Perform a fresh Garmin Connect login and persist OAuth tokens."""
    global _cached_client
    with _lock:
        client = _login_fresh(email, password, token_dir=token_dir)
        _cached_client = client
        return client


def get_client(*, force_refresh: bool = False, token_dir: Path | None = None) -> Garmin:
    """Return an authenticated Garmin client.

    Uses the cached in-memory client when available, otherwise loads persisted
    OAuth tokens from `GARMIN_TOKEN_DIR`, and falls back to a fresh login using
    1Password credentials via `op-secret`.
    """
    global _cached_client
    target_dir = token_dir or config.token_dir()

    with _lock:
        if _cached_client is not None and not force_refresh:
            return _cached_client

        if not force_refresh and _has_saved_tokens(target_dir):
            try:
                client = Garmin()
                client.login(tokenstore=str(target_dir))
                _cached_client = client
                logger.debug("Loaded Garmin session from tokenstore %s", target_dir)
                return client
            except Exception as exc:
                logger.warning(
                    "Saved Garmin tokens at %s failed (%s); re-authenticating via 1Password",
                    target_dir,
                    exc,
                )

        client = _login_fresh(token_dir=target_dir)
        _cached_client = client
        return client


def call_with_reauth(fn: Callable[[Garmin], T]) -> T:
    """Invoke a Garmin API call, retrying once with fresh auth if tokens expired."""
    client = get_client()
    try:
        return fn(client)
    except GarminConnectAuthenticationError:
        logger.warning("Garmin session expired mid-request; refreshing authentication")
        client = get_client(force_refresh=True)
        return fn(client)


def auth_status(*, verify_secrets: bool = False) -> dict[str, Any]:
    """Inspect token store and credential resolution status without leaking secrets."""
    target_dir = config.token_dir()
    tokens_present = _has_saved_tokens(target_dir)
    status: dict[str, Any] = {
        "token_dir": str(target_dir),
        "tokens_present": tokens_present,
        "cached_session": _cached_client is not None,
        "credentials": secrets.describe_credential_sources(verify=verify_secrets),
    }
    return status


def cli_main(argv: list[str] | None = None) -> None:
    """CLI entrypoint (`garmin-health-auth`) for login, status, and secret checks."""
    parser = argparse.ArgumentParser(
        prog="garmin-health-auth",
        description="Authenticate Garmin Health MCP using 1Password via op-secret",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser(
        "login",
        help="Authenticate with Garmin Connect using 1Password credentials and save tokens",
    )
    subparsers.add_parser(
        "status",
        help="Show token store and 1Password credential configuration status",
    )
    subparsers.add_parser(
        "check-secrets",
        help="Verify Garmin username/password resolve from 1Password without printing values",
    )

    args = parser.parse_args(argv)

    if args.command == "login":
        try:
            client = login()
            name = None
            try:
                name = client.get_full_name()
            except Exception:
                pass
            print(
                json.dumps(
                    {
                        "authenticated": True,
                        "token_dir": str(config.token_dir()),
                        "user": name,
                    },
                    indent=2,
                )
            )
            sys.exit(0)
        except GarminAuthError as exc:
            print(f"error: {exc}", file=sys.stderr)
            sys.exit(1)

    if args.command == "status":
        print(json.dumps(auth_status(verify_secrets=False), indent=2))
        sys.exit(0)

    if args.command == "check-secrets":
        info = auth_status(verify_secrets=True)
        print(json.dumps(info, indent=2))
        sys.exit(0 if info["credentials"].get("resolvable") else 1)


if __name__ == "__main__":
    cli_main()
