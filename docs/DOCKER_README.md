# Garmin Health MCP Server - Docker Setup

This Docker container packages the [Garmin Health MCP Server](https://github.com/eversonl/garmin-health-mcp-server) for easy deployment and use with Claude Desktop or other MCP clients.

## Quick Start

### 1. Build and Run with Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/eversonl/garmin-health-mcp-server.git
cd garmin-health-mcp-server

# Create .env file with your credentials
echo "GARMIN_EMAIL=your-email@example.com" > .env
echo "GARMIN_PASSWORD=your-password" >> .env

# Build and run
docker-compose up -d

# Authenticate with Garmin Connect (one-time setup)
docker exec -it garmin-health-mcp-server python3 scripts/garmin_auth.py login --email your-email@example.com --password your-password
```

### 2. Run with Docker directly

```bash
# Build the image
docker build -t garmin-health-mcp .

# Run the container
docker run -d \
  --name garmin-health-mcp \
  -e GARMIN_EMAIL=your-email@example.com \
  -e GARMIN_PASSWORD=your-password \
  -v garmin_tokens:/root/.garminconnect \
  garmin-health-mcp
```

### 3. Use with Claude Desktop

Add to your Claude Desktop configuration file:

**macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "garmin-health": {
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e", "GARMIN_EMAIL=your-email@example.com",
        "-e", "GARMIN_PASSWORD=your-password",
        "-v", "garmin_tokens:/root/.garminconnect",
        "garmin-health-mcp"
      ]
    }
  }
}
```

## Features

- **Sleep Analysis**: Hours, stages (light/deep/REM), quality scores
- **Body Battery**: Garmin's proprietary recovery metric (0-100)
- **HRV Tracking**: Heart rate variability trends
- **Activity Data**: Workouts by type, calories, duration, pace
- **Health Metrics**: Resting heart rate, stress levels
- **Interactive Charts**: Generate HTML dashboards

## Available Tools

| Tool | Description |
|------|-------------|
| `get_sleep_data` | Sleep hours, stages, quality scores |
| `get_body_battery` | Recovery metric (0-100) |
| `get_hrv_data` | Heart rate variability trends |
| `get_heart_rate` | Resting, max, min heart rate |
| `get_activities` | Workout/exercise data |
| `get_stress_levels` | All-day stress tracking |
| `get_summary` | Combined health overview |
| `get_user_profile` | Account and device info |
| `generate_chart` | Create interactive HTML visualizations |

## Authentication

The container persists authentication tokens in a Docker volume (`garmin_tokens`). After the initial login, you won't need to re-authenticate unless the tokens expire.

To re-authenticate:

```bash
docker exec -it garmin-health-mcp-server python3 scripts/garmin_auth.py login --email your-email@example.com --password your-password
```

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `GARMIN_EMAIL` | Your Garmin Connect email | Yes |
| `GARMIN_PASSWORD` | Your Garmin Connect password | Yes |

## Volumes

| Volume | Path | Description |
|--------|------|-------------|
| `garmin_tokens` | `/root/.garminconnect` | Persistent storage for authentication tokens |

## Docker MCP Registry

This container follows the [Docker MCP Registry](https://github.com/docker/mcp-registry) patterns for local MCP servers:

- Uses `server.yaml` for configuration
- Containerized with Docker
- Supports environment variables for secrets
- Persists state using Docker volumes

## Troubleshooting

### Authentication Issues

If you see authentication errors:

1. Verify your credentials work at [Garmin Connect](https://connect.garmin.com)
2. Re-run the authentication command
3. Check that the volume is mounted correctly

### Container Won't Start

Check logs:

```bash
docker logs garmin-health-mcp-server
```

### Claude Desktop Can't Connect

Ensure the Docker command in your Claude Desktop config uses `-i` (interactive) flag for stdio transport:

```json
"args": ["run", "-i", "--rm", ...]
```

## License

MIT - See original repository for details.

## Credits

- Original MCP Server: [eversonl/garmin-health-mcp-server](https://github.com/eversonl/garmin-health-mcp-server)
- Docker MCP Registry Patterns: [docker/mcp-registry](https://github.com/docker/mcp-registry)
