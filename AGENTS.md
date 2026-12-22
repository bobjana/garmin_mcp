# AGENTS.md

Guidance and invariants for coding agents working in `garmin-health-mcp-server`.

## Project Overview & Package Boundaries

- `src/garmin_health_mcp/config.py`: Dynamic environment configuration (transport, host/port, DNS-rebinding allowlists, token/chart paths, `op-secret` path, 1Password vault/item refs). Must stay dependency-free on other internal modules.
- `src/garmin_health_mcp/secrets.py`: 1Password credential lookup via the host `op-secret` service (`/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret`), placeholder rejection, and non-sensitive source diagnostics.
- `src/garmin_health_mcp/auth.py`: Thread-safe Garmin Connect session cache, persistent OAuth tokenstore (`~/.local/state/garmin-health-mcp/tokens`), automatic re-authentication on expired tokens, and the `garmin-health-auth` CLI.
- `src/garmin_health_mcp/data.py`: Pure Garmin Connect data fetchers (sleep, HRV, Body Battery, heart rate, stress, activities, summary, profile, extended metrics, read-only golf scorecard/shot-data fetchers, and intraday time-point queries). Keep transport-agnostic.
- `src/garmin_health_mcp/charts.py`: Headless Chart.js HTML dashboard renderer. Must never invoke `webbrowser.open()` or spawn GUI processes.
- `src/garmin_health_mcp/server.py`: `MCPServer` tool registrations and dual-transport runner (`stdio` and `streamable-http`) with `TransportSecuritySettings`.
- `launchd/com.dviljoen.garmin-health-mcp.plist`: macOS LaunchAgent template (loopback Streamable HTTP, no secrets).
- `Dockerfile` & `compose.yaml`: Always-on containerized Streamable HTTP deployment (`hermes_default` network, loopback port `8767`, `garmin_tokens` volume).
- `docs/`: Archived/supplemental documentation. Keep only `README.md` and `AGENTS.md` at the repository root.

## Build, Test, and Verification Commands

Run from the repository root:

```bash
uv sync
uv run python -m unittest discover -s tests -v
uv run garmin-health-auth status
docker compose config --quiet
```

Live credential check (never prints secret values; requires host keychain access):

```bash
uv run garmin-health-auth check-secrets
```

## Security & Privacy Rules

- **Never** read, print, log, commit, or embed Garmin credentials, 1Password service-account tokens, or Garmin OAuth tokens from `.env`, `~/.local/state/garmin-health-mcp/`, or `op-secret`.
- **1Password via `op-secret` is the canonical credential source**: default references are `op://Bots/Garmin/username` and `op://Bots/Garmin/password`, resolved through `/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret` (overridable via `OP_SECRET_BIN`).
- **Never** store plaintext `GARMIN_EMAIL`, `GARMIN_PASSWORD`, or `OP_SERVICE_ACCOUNT_TOKEN` in `.env`, `compose.yaml`, `launchd/*.plist`, or client MCP configs. For Docker, resolve on the host via `op-secret exec`.
- **Reject placeholders**: Keep placeholder validation in `secrets.py` so unfilled template strings never trigger failed Garmin logins or account lockouts.
- **Keep HTTP exposure local**: Bind loopback (`127.0.0.1:8767`) by default and keep `TransportSecuritySettings(enable_dns_rebinding_protection=True, ...)` enabled for `streamable-http`.
- **Keep the server client-agnostic**: Do not add Claude-only paths, configs (e.g. `.mcp.json` with hardcoded local paths), or client-specific assumptions.

## Technical Invariants & Gotchas

- **`secrets.py`**:
  - Always invoke `op-secret read <ref>` on the host; when falling back to `op read`, always set `OP_LOAD_DESKTOP_APP_SETTINGS=0` so background daemons never trigger desktop-app approval prompts.
  - Sanitize all error messages so neither passwords nor `OP_SERVICE_ACCOUNT_TOKEN` can leak into exceptions or MCP tool outputs.
- **`auth.py`**:
  - Guard client creation and token refresh with `_lock` so concurrent Streamable HTTP requests do not race on login.
  - Keep tokenstore permissions at `0o700`.
- **`server.py`**:
  - Use `stateless_http=True` and `json_response=True` on `streamable-http` to match `infra/mcp/supermemory` and ensure clean client reconnection across restarts.
  - Keep the Docker `HEALTHCHECK` hitting MCP `initialize` on loopback without calling Garmin Connect or 1Password.
- **Root documentation layout**:
  - Only `README.md` and `AGENTS.md` belong at the repository root; place all other markdown documentation under `docs/`.

## Change Hygiene

- Add or update offline unit tests under `tests/` for every behavioral change.
- Keep `README.md`, `AGENTS.md`, `.env.example`, `compose.yaml`, and `launchd/com.dviljoen.garmin-health-mcp.plist` synchronized whenever environment variables, ports, or CLI entrypoints change.
