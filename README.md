# Garmin Health MCP Server

A system-wide [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server exposing Garmin Connect health, recovery, sleep, HRV, heart rate, stress, and activity data to any MCP-compatible client or agent.

Credentials stay in **1Password** (`Bots` vault, item `Garmin`, fields `username` and `password`) and are read at runtime through the host `op-secret` helper (`/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret`). No plaintext Garmin password or 1Password service-account token is stored in this repository.

## Architecture

- **Pure Python (`uv` + `mcp` SDK + `garminconnect`)**, aligned with sibling servers in `infra/mcp/`.
- **Dual transport**:
  - **Streamable HTTP** (`http://127.0.0.1:8767/mcp`) for always-on system-wide access across local agents, desktop apps, and containers (`http://garmin-health-mcp:8767/mcp` on `hermes_default`).
  - **stdio** for on-demand subprocess execution by any MCP host.
- **Secrets via `op-secret`**: Reads `op://Bots/Garmin/username` and `op://Bots/Garmin/password` via `op-secret read` (backed by the `op-bots` macOS login keychain item). In Docker, secrets are resolved on the host via `op-secret exec` at container start.
- **Persistent OAuth token store**: Garmin session tokens are cached in `~/.local/state/garmin-health-mcp/tokens` (`0700`) on the host (or `/data/tokens` in Docker) and automatically refreshed via 1Password if missing or expired.

## Available Tools

| Tool | Description |
| --- | --- |
| `get_sleep_data` | Sleep duration, stages (light/deep/REM/awake), quality scores, overnight HRV |
| `get_body_battery` | Garmin Body Battery recovery metrics (charged, drained, peak, lowest) |
| `get_hrv_data` | Overnight Heart Rate Variability (HRV) averages, baselines, and status |
| `get_heart_rate` | Daily resting, max, and min heart rate |
| `get_activities` | Workouts/activities with type, duration, distance, calories, heart rate, elevation |
| `get_stress_levels` | All-day stress averages, peaks, and duration breakdown |
| `get_summary` | Combined health overview with averages across all core metrics |
| `get_user_profile` | Garmin Connect profile and connected devices |
| `generate_chart` | Render a standalone interactive Chart.js HTML report (`sleep`, `body_battery`, `hrv`, `activities`, `dashboard`) |
| `get_golf_summary` | Read-only golf scorecards summary (`start`, `limit`) |
| `get_golf_scorecard` | Read-only golf scorecard by `scorecard_id` |
| `get_golf_shot_data` | Read-only golf shot data by `scorecard_id`, optional `hole_numbers` (e.g. `1,2,3`) |
| `get_extended_metric` | Extended metrics (`training_readiness`, `training_status`, `body_composition`, `weigh_ins`, `spo2`, `respiration`, `steps`, `floors`, `intensity_minutes`, `hydration`, `stress_detailed`, `max_metrics`, `fitness_age`, `endurance_score`, `hill_score`, `hr_intraday`) |
| `query_metric_at_time` | Intraday lookup for `heart_rate`, `stress`, `body_battery`, or `steps` closest to a given time |
| `get_auth_status` | Non-sensitive status of the token store and `op-secret` configuration |

## Prerequisites

- **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/)
- **1Password CLI (`op`)** and the host **`op-secret`** helper (`/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret`) configured with the `op-bots` keychain item
- A **Garmin** item in the 1Password `Bots` vault with `username` and `password` fields
- **Docker** (OrbStack on macOS) if running containerized

## Setup (Host)

```bash
uv sync

# Verify 1Password credentials resolve via op-secret (never prints secret values)
uv run garmin-health-auth check-secrets

# Prime the persistent Garmin OAuth token store (~/.local/state/garmin-health-mcp/tokens)
uv run garmin-health-auth login
```

## Running System-Wide

### Option 1: macOS `launchd` Service (Recommended for Host)

Runs on loopback (`http://127.0.0.1:8767/mcp`) under your login session so it can invoke `op-secret` directly with zero secrets in the plist:

```bash
cp launchd/com.dviljoen.garmin-health-mcp.plist ~/Library/LaunchAgents/
launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/com.dviljoen.garmin-health-mcp.plist
```

Operations:

```bash
# Restart
launchctl kickstart -k "gui/$(id -u)/com.dviljoen.garmin-health-mcp"

# Logs
tail -f ~/Library/Logs/garmin-health-mcp.{out,err}.log

# Uninstall
launchctl bootout "gui/$(id -u)/com.dviljoen.garmin-health-mcp"
```

### Option 2: Docker Compose (Always-On Container)

Resolve Garmin credentials on the host using `op-secret exec` and start the container (never write plaintext credentials into `.env`):

```bash
/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret exec \
  GARMIN_EMAIL='op://Bots/Garmin/username' \
  GARMIN_PASSWORD='op://Bots/Garmin/password' \
  -- docker compose up -d --build
```

The container listens on `http://127.0.0.1:8767/mcp` on the host and joins `hermes_default` (`http://garmin-health-mcp:8767/mcp` from sibling containers). Stop with `docker compose stop`.

### Option 3: On-Demand `stdio`

Any MCP client can spawn the server over standard I/O without running a background service:

```bash
uv run --directory /Users/dviljoen/Development/zynafin/infra/mcp/garmin-health-mcp-server garmin-health-mcp
```

Leave `GARMIN_EMAIL` and `GARMIN_PASSWORD` unset so the server resolves them on demand through `op-secret`.

## Connecting Any MCP Client

### Streamable HTTP (Recommended)

Point any MCP client (IDE, CLI agent, desktop app, or gateway) at the running service:

```json
{
  "mcpServers": {
    "garmin-health": {
      "url": "http://127.0.0.1:8767/mcp"
    }
  }
}
```

For container-based clients on `hermes_default` (e.g. Hermes `config.yaml`):

```yaml
mcp_servers:
  garmin_health:
    url: "http://garmin-health-mcp:8767/mcp"
```

### Stdio

```json
{
  "mcpServers": {
    "garmin-health": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/Users/dviljoen/Development/zynafin/infra/mcp/garmin-health-mcp-server",
        "garmin-health-mcp"
      ]
    }
  }
}
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `GARMIN_MCP_TRANSPORT` | `stdio` (`streamable-http` in Docker/launchd) | MCP transport (`stdio` or `streamable-http`) |
| `GARMIN_MCP_HOST` | `127.0.0.1` (`0.0.0.0` in Docker) | HTTP bind address |
| `GARMIN_MCP_PORT` | `8767` | HTTP listen port |
| `GARMIN_MCP_PATH` | `/mcp` | Streamable HTTP endpoint path |
| `GARMIN_MCP_ALLOWED_HOSTS` | empty | Extra comma-separated `Host` headers allowed by DNS-rebinding guard |
| `GARMIN_MCP_ALLOWED_ORIGINS` | empty | Extra comma-separated HTTP `Origin` headers allowed |
| `GARMIN_TOKEN_DIR` | `~/.local/state/garmin-health-mcp/tokens` (`/data/tokens` in Docker) | Persistent Garmin OAuth token directory |
| `GARMIN_CHART_OUTPUT_DIR` | `<tmp>/garmin-health-charts` | Output directory when `generate_chart` omits `output_path` |
| `GARMIN_OP_VAULT` | `Bots` | 1Password vault name |
| `GARMIN_OP_ITEM` | `Garmin` | 1Password item title |
| `GARMIN_OP_USERNAME_REF` | `op://Bots/Garmin/username` | Explicit 1Password reference for username |
| `GARMIN_OP_PASSWORD_REF` | `op://Bots/Garmin/password` | Explicit 1Password reference for password |
| `OP_SECRET_BIN` | `/Users/dviljoen/Development/zynafin/infra/op-secret/op-secret` | Path to the host `op-secret` helper |
| `GARMIN_EMAIL` / `GARMIN_PASSWORD` | unset | Pre-resolved credentials (used by Docker via `op-secret exec` or dev overrides; `op://` values are resolved via `op-secret`) |

## Verification & Tests

```bash
uv run python -m unittest discover -s tests -v
```

Unit tests are fully offline and never contact Garmin Connect or 1Password.

## Additional Documentation

Legacy and platform-specific guides are archived under [`docs/`](docs/).

## License

MIT
