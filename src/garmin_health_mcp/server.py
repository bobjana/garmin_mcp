"""System-wide Garmin Health MCP server (stdio and Streamable HTTP)."""

from __future__ import annotations

import argparse
import logging
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from . import auth, charts, config, data

logger = logging.getLogger("garmin_health_mcp.server")

mcp = MCPServer("garmin-health")

ChartType = Literal["sleep", "body_battery", "hrv", "activities", "dashboard"]
ExtendedMetric = Literal[
    "training_readiness",
    "training_status",
    "body_composition",
    "weigh_ins",
    "spo2",
    "respiration",
    "steps",
    "floors",
    "intensity_minutes",
    "hydration",
    "stress_detailed",
    "max_metrics",
    "fitness_age",
    "endurance_score",
    "hill_score",
    "hr_intraday",
]
QueryMetric = Literal["heart_rate", "stress", "body_battery", "steps"]


@mcp.tool()
def get_sleep_data(
    days: int = 7,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get sleep data including duration, stages (light/deep/REM), and quality scores."""
    return auth.call_with_reauth(
        lambda client: data.fetch_sleep(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_body_battery(
    days: int = 7,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get Body Battery data (Garmin's recovery metric, 0-100)."""
    return auth.call_with_reauth(
        lambda client: data.fetch_body_battery(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_hrv_data(
    days: int = 30,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get Heart Rate Variability (HRV) summary data in milliseconds."""
    return auth.call_with_reauth(
        lambda client: data.fetch_hrv(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_heart_rate(
    days: int = 7,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get resting, max, and min daily heart rate data."""
    return auth.call_with_reauth(
        lambda client: data.fetch_heart_rate(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_activities(
    days: int = 30,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get workout and activity data including type, duration, calories, and distance."""
    return auth.call_with_reauth(
        lambda client: data.fetch_activities(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_stress_levels(
    days: int = 7,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get all-day stress level summary data."""
    return auth.call_with_reauth(
        lambda client: data.fetch_stress(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_summary(
    days: int = 7,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get combined health summary with averages across sleep, HRV, heart rate, Body Battery, and activities."""
    return auth.call_with_reauth(
        lambda client: data.fetch_summary(client, days=days, start=start_date, end=end_date)
    )


@mcp.tool()
def get_user_profile() -> dict[str, Any]:
    """Get Garmin Connect user profile information and connected devices."""
    return auth.call_with_reauth(data.fetch_profile)


@mcp.tool()
def generate_chart(
    chart_type: ChartType,
    days: int = 30,
    output_path: str | None = None,
) -> dict[str, Any]:
    """Generate an interactive HTML chart (sleep, body_battery, hrv, activities, or dashboard)."""
    return auth.call_with_reauth(
        lambda client: charts.generate_chart_file(
            client,
            chart_type=chart_type,
            days=days,
            output_path=output_path,
        )
    )


@mcp.tool()
def get_golf_summary(start: int = 0, limit: int = 100) -> dict[str, Any]:
    """Get read-only golf scorecards summary (paginated by start/limit)."""
    return auth.call_with_reauth(
        lambda client: data.fetch_golf_summary(client, start=start, limit=limit)
    )


@mcp.tool()
def get_golf_scorecard(scorecard_id: int) -> dict[str, Any]:
    """Get a read-only golf scorecard by scorecard ID."""
    return auth.call_with_reauth(
        lambda client: data.fetch_golf_scorecard(client, scorecard_id)
    )


@mcp.tool()
def get_golf_shot_data(
    scorecard_id: int, hole_numbers: str | None = None
) -> dict[str, Any]:
    """Get read-only golf shot data for a scorecard, optionally limited to hole numbers (e.g. "1,2,3")."""
    return auth.call_with_reauth(
        lambda client: data.fetch_golf_shot_data(
            client, scorecard_id, hole_numbers=hole_numbers
        )
    )


@mcp.tool()
def get_extended_metric(
    metric: ExtendedMetric,
    date: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Get an extended Garmin Connect metric (training_readiness, training_status, body_composition, weigh_ins, spo2, respiration, steps, floors, intensity_minutes, hydration, stress_detailed, max_metrics, fitness_age, endurance_score, hill_score, hr_intraday)."""
    return auth.call_with_reauth(
        lambda client: data.fetch_extended_metric(
            client,
            metric=metric,
            date=date,
            start=start_date,
            end=end_date,
        )
    )


@mcp.tool()
def query_metric_at_time(
    metric: QueryMetric,
    time: str,
    date: str | None = None,
) -> dict[str, Any]:
    """Query intraday heart_rate, stress, body_battery, or steps closest to a specific time."""
    return auth.call_with_reauth(
        lambda client: data.query_metric_at_time(
            client,
            metric=metric,
            time_str=time,
            date_str=date,
        )
    )


@mcp.tool()
def get_auth_status() -> dict[str, Any]:
    """Report Garmin token-store and 1Password (op-secret) credential status without revealing secrets."""
    return auth.auth_status(verify_secrets=False)


def build_transport_security() -> TransportSecuritySettings:
    """Build DNS-rebinding protection settings for Streamable HTTP."""
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=config.allowed_hosts(),
        allowed_origins=config.allowed_origins(),
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="garmin-health-mcp",
        description="System-wide Garmin Health MCP server",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default=None,
        help="MCP transport (default: GARMIN_MCP_TRANSPORT or stdio)",
    )
    parser.add_argument("--host", default=None, help="Bind host for streamable-http")
    parser.add_argument("--port", type=int, default=None, help="Bind port for streamable-http")
    parser.add_argument("--path", default=None, help="HTTP path for streamable-http")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    transport = args.transport or config.transport()
    if transport == "stdio":
        mcp.run()
        return

    if transport != "streamable-http":
        raise SystemExit(f"Unknown GARMIN_MCP_TRANSPORT: {transport}")

    host = args.host or config.host()
    port = args.port or config.port()
    path = args.path or config.mcp_path()

    logger.info("Starting Garmin Health MCP server on http://%s:%s%s", host, port, path)
    mcp.run(
        "streamable-http",
        host=host,
        port=port,
        streamable_http_path=path,
        stateless_http=True,
        json_response=True,
        transport_security=build_transport_security(),
    )


if __name__ == "__main__":
    main()
