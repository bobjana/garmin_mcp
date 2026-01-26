# Installation Guide

Choose your installation path based on your use case:

## 🔵 For Claude Desktop Users (MCP Server)

**Best for**: Using Garmin data in Claude Desktop app, no Clawdbot needed

### Quick Install

```bash
# 1. Clone and setup
git clone https://github.com/eversonl/garmin-health-mcp-server.git
cd garmin-health-mcp-server
npm install

# 2. Install Python dependencies
pip3 install garminconnect fitparse gpxpy

# 3. Setup credentials
cp .env.example .env
# Edit .env with your Garmin email/password

# 4. Authenticate
npm run auth

# 5. Test
npm test
```

### Configure Claude Desktop

Edit your config file:
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

Add:

```json
{
  "mcpServers": {
    "garmin-health": {
      "command": "node",
      "args": ["/FULL/PATH/TO/garmin-health-mcp-server/index.js"],
      "env": {
        "GARMIN_EMAIL": "your-email@example.com",
        "GARMIN_PASSWORD": "your-password"
      }
    }
  }
}
```

**⚠️ Use the FULL absolute path** where you cloned the repo!

Restart Claude Desktop completely (quit, don't just close window).

### Verify

Ask Claude:

> "What Garmin tools do you have?"

> "How did I sleep last night?"

---

## 🟢 For Clawdbot Users (Skill)

**Best for**: Automated health monitoring, scheduled reports, integration with other skills

### Quick Install

```bash
# Using clawdhub (recommended)
clawdhub install garmin-health-analysis

# Or manually
cd ~/.clawdbot/skills
git clone https://github.com/eversonl/ClawdBot-garmin-health-analysis.git garmin-health-analysis
cd garmin-health-analysis
bash install.sh
```

### Configure

Add to `~/.clawdbot/clawdbot.json`:

```json
{
  "skills": {
    "entries": {
      "garmin-health-analysis": {
        "enabled": true,
        "env": {
          "GARMIN_EMAIL": "your-email@example.com",
          "GARMIN_PASSWORD": "your-password"
        }
      }
    }
  }
}
```

### Authenticate

```bash
cd ~/.clawdbot/skills/garmin-health-analysis
python3 scripts/garmin_auth.py login
```

### Verify

In Clawdbot chat:

> "Show me my Garmin health summary for the past week"

---

## 🔵🟢 Using Both?

You can use both installations simultaneously! They share the same authentication tokens.

**Use cases:**
- **Clawdbot**: Morning health summary, proactive workout notifications, weekly reports
- **Claude Desktop**: Quick ad-hoc queries during the day

**Shared auth**: Tokens are stored in `~/.clawdbot/garmin-tokens.json` or `~/.garmin-tokens.json`. Authenticate once, works everywhere.

---

## Troubleshooting

### Python Dependencies

If `pip3 install` fails with "externally-managed-environment":

```bash
# Try --user flag
pip3 install --user garminconnect fitparse gpxpy

# Or --break-system-packages (if you know what you're doing)
pip3 install --break-system-packages garminconnect fitparse gpxpy

# Or use a virtual environment (recommended for advanced users)
python3 -m venv venv
source venv/bin/activate
pip install garminconnect fitparse gpxpy
```

### Authentication Fails

1. Check credentials are correct
2. Try logging into [Garmin Connect](https://connect.garmin.com) website
3. If you have 2FA enabled, you may need to create an app-specific password
4. Run auth again: `npm run auth` (MCP) or `python3 scripts/garmin_auth.py login` (Clawdbot)

### MCP Server Not Loading

1. Check path in `claude_desktop_config.json` is **absolute** (starts with `/` or `C:\`)
2. Verify `index.js` exists at that path
3. Check Claude Desktop logs:
   - **macOS**: Console.app → filter for "Claude"
   - **Windows**: Event Viewer
4. Try running manually: `node /path/to/index.js` to see errors

### No Data Returned

1. Check device was worn during the requested time period
2. Some metrics require specific devices (Body Battery needs HRV-capable watches)
3. New accounts may have limited historical data
4. Garmin may be rate-limiting - wait a few minutes

---

## Next Steps

- **[Read the full README](README.md)** for detailed feature documentation
- **[Check the Clawdbot SKILL.md](https://github.com/eversonl/ClawdBot-garmin-health-analysis/blob/main/SKILL.md)** for automation examples
- **[Review health_analysis.md](https://github.com/eversonl/ClawdBot-garmin-health-analysis/blob/main/references/health_analysis.md)** for metric interpretation

---

**Need help?** Open an issue on GitHub!
