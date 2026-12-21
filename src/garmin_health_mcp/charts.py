"""Interactive Chart.js HTML dashboard generator for Garmin health data."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from . import config
from .data import (
    fetch_activities,
    fetch_body_battery,
    fetch_heart_rate,
    fetch_hrv,
    fetch_sleep,
)

CHART_TYPES = ("sleep", "body_battery", "hrv", "activities", "dashboard")


def generate_html(charts_data: dict[str, Any], title: str = "Garmin Health Dashboard") -> str:
    """Render an interactive standalone HTML document using Chart.js."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            color: #fff;
            padding: 20px;
            min-height: 100vh;
        }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        h1 {{ text-align: center; margin-bottom: 30px; font-size: 2.5rem; text-shadow: 2px 2px 4px rgba(0,0,0,0.3); }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }}
        .stat-card {{
            background: rgba(255, 255, 255, 0.1);
            backdrop-filter: blur(10px);
            border-radius: 12px;
            padding: 20px;
            text-align: center;
            border: 1px solid rgba(255, 255, 255, 0.2);
        }}
        .stat-value {{ font-size: 2.5rem; font-weight: bold; margin: 10px 0; }}
        .stat-label {{ font-size: 0.9rem; opacity: 0.8; text-transform: uppercase; letter-spacing: 1px; }}
        .charts-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(500px, 1fr)); gap: 30px; }}
        .chart-container {{
            background: rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(10px);
            border-radius: 16px;
            padding: 30px;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }}
        .chart-title {{ font-size: 1.3rem; margin-bottom: 20px; text-align: center; font-weight: 600; }}
        canvas {{ max-height: 400px; }}
        .footer {{ text-align: center; margin-top: 40px; opacity: 0.6; font-size: 0.9rem; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{title}</h1>
        <div class="stats-grid" id="stats"></div>
        <div class="charts-grid" id="charts"></div>
        <div class="footer">Generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</div>
    </div>
    <script>
        Chart.defaults.color = '#fff';
        Chart.defaults.borderColor = 'rgba(255, 255, 255, 0.1)';
        const chartsData = {json.dumps(charts_data)};
        function renderStats(stats) {{
            const container = document.getElementById('stats');
            for (const [label, value] of Object.entries(stats)) {{
                const card = document.createElement('div');
                card.className = 'stat-card';
                const labelEl = document.createElement('div');
                labelEl.className = 'stat-label';
                labelEl.textContent = label;
                const valueEl = document.createElement('div');
                valueEl.className = 'stat-value';
                valueEl.textContent = value;
                card.appendChild(labelEl);
                card.appendChild(valueEl);
                container.appendChild(card);
            }}
        }}
        function renderChart(config) {{
            const container = document.createElement('div');
            container.className = 'chart-container';
            const title = document.createElement('div');
            title.className = 'chart-title';
            title.textContent = config.title;
            container.appendChild(title);
            const canvas = document.createElement('canvas');
            container.appendChild(canvas);
            document.getElementById('charts').appendChild(container);
            new Chart(canvas, config.chart);
        }}
        if (chartsData.stats) renderStats(chartsData.stats);
        if (chartsData.charts) chartsData.charts.forEach(renderChart);
    </script>
</body>
</html>"""


def create_sleep_chart(sleep_data: list[dict[str, Any]]) -> dict[str, Any]:
    dates = [s["date"] for s in sleep_data if s.get("sleep_time_seconds")]
    hours = [s["sleep_time_seconds"] / 3600 for s in sleep_data if s.get("sleep_time_seconds")]
    scores = [s.get("sleep_score") for s in sleep_data if s.get("sleep_time_seconds")]
    valid_scores = [sc for sc in scores if sc is not None]

    avg_hours = sum(hours) / len(hours) if hours else 0.0
    avg_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0

    return {
        "stats": {
            "Avg Sleep": f"{avg_hours:.1f}h",
            "Avg Score": f"{avg_score:.0f}/100",
        },
        "chart": {
            "title": "Sleep Analysis",
            "chart": {
                "type": "bar",
                "data": {
                    "labels": dates,
                    "datasets": [
                        {
                            "label": "Sleep Hours",
                            "data": hours,
                            "backgroundColor": "rgba(54, 162, 235, 0.6)",
                            "borderColor": "rgba(54, 162, 235, 1)",
                            "borderWidth": 2,
                            "yAxisID": "y",
                        },
                        {
                            "label": "Sleep Score",
                            "data": scores,
                            "type": "line",
                            "borderColor": "rgba(255, 206, 86, 1)",
                            "backgroundColor": "rgba(255, 206, 86, 0.1)",
                            "borderWidth": 3,
                            "tension": 0.4,
                            "yAxisID": "y1",
                        },
                    ],
                },
                "options": {
                    "responsive": True,
                    "interaction": {"mode": "index", "intersect": False},
                    "scales": {
                        "y": {
                            "type": "linear",
                            "display": True,
                            "position": "left",
                            "title": {"display": True, "text": "Hours"},
                        },
                        "y1": {
                            "type": "linear",
                            "display": True,
                            "position": "right",
                            "title": {"display": True, "text": "Score"},
                            "grid": {"drawOnChartArea": False},
                            "max": 100,
                        },
                    },
                    "plugins": {"legend": {"display": True}},
                },
            },
        },
    }


def create_body_battery_chart(bb_data: list[dict[str, Any]]) -> dict[str, Any]:
    filtered = [b for b in bb_data if b.get("charged") is not None]
    dates = [b["date"] for b in filtered]
    charged = [b.get("charged") or 0 for b in filtered]
    highest = [b.get("highest") or 0 for b in filtered]

    avg_charged = sum(charged) / len(charged) if charged else 0.0
    avg_highest = sum(highest) / len(highest) if highest else 0.0

    colors = []
    for val in highest:
        if val >= 75:
            colors.append("rgba(75, 192, 192, 0.6)")
        elif val >= 50:
            colors.append("rgba(255, 206, 86, 0.6)")
        elif val >= 25:
            colors.append("rgba(255, 159, 64, 0.6)")
        else:
            colors.append("rgba(255, 99, 132, 0.6)")

    return {
        "stats": {
            "Avg Charged": f"+{avg_charged:.0f}",
            "Avg Peak": f"{avg_highest:.0f}/100",
        },
        "chart": {
            "title": "Body Battery (Recovery)",
            "chart": {
                "type": "bar",
                "data": {
                    "labels": dates,
                    "datasets": [
                        {
                            "label": "Highest Body Battery",
                            "data": highest,
                            "backgroundColor": colors,
                            "borderWidth": 0,
                        }
                    ],
                },
                "options": {
                    "responsive": True,
                    "scales": {
                        "y": {
                            "beginAtZero": True,
                            "max": 100,
                            "title": {"display": True, "text": "Body Battery"},
                        }
                    },
                    "plugins": {"legend": {"display": False}},
                },
            },
        },
    }


def create_hrv_chart(hrv_data: list[dict[str, Any]], hr_data: list[dict[str, Any]]) -> dict[str, Any]:
    filtered = [h for h in hrv_data if h.get("last_night_avg") is not None]
    dates = [h["date"] for h in filtered]
    hrv_values = [h["last_night_avg"] for h in filtered]
    hr_map = {h["date"]: h["resting_hr"] for h in hr_data if h.get("resting_hr") is not None}
    rhr_values = [hr_map.get(date) for date in dates]
    valid_rhr = [v for v in rhr_values if v is not None]

    avg_hrv = sum(hrv_values) / len(hrv_values) if hrv_values else 0.0
    avg_rhr = sum(valid_rhr) / len(valid_rhr) if valid_rhr else 0.0

    return {
        "stats": {
            "Avg HRV": f"{avg_hrv:.0f} ms",
            "Avg RHR": f"{avg_rhr:.0f} bpm",
        },
        "chart": {
            "title": "HRV & Resting Heart Rate",
            "chart": {
                "type": "line",
                "data": {
                    "labels": dates,
                    "datasets": [
                        {
                            "label": "HRV (ms)",
                            "data": hrv_values,
                            "borderColor": "rgba(153, 102, 255, 1)",
                            "backgroundColor": "rgba(153, 102, 255, 0.1)",
                            "borderWidth": 3,
                            "tension": 0.4,
                            "yAxisID": "y",
                        },
                        {
                            "label": "Resting HR (bpm)",
                            "data": rhr_values,
                            "borderColor": "rgba(255, 99, 132, 1)",
                            "backgroundColor": "rgba(255, 99, 132, 0.1)",
                            "borderWidth": 3,
                            "tension": 0.4,
                            "yAxisID": "y1",
                        },
                    ],
                },
                "options": {
                    "responsive": True,
                    "interaction": {"mode": "index", "intersect": False},
                    "scales": {
                        "y": {
                            "type": "linear",
                            "display": True,
                            "position": "left",
                            "title": {"display": True, "text": "HRV (ms)"},
                        },
                        "y1": {
                            "type": "linear",
                            "display": True,
                            "position": "right",
                            "title": {"display": True, "text": "Heart Rate (bpm)"},
                            "grid": {"drawOnChartArea": False},
                        },
                    },
                    "plugins": {"legend": {"display": True}},
                },
            },
        },
    }


def create_activities_chart(activities_data: list[dict[str, Any]]) -> dict[str, Any]:
    types: dict[str, dict[str, float]] = {}
    for activity in activities_data:
        activity_type = activity.get("activity_type") or "Unknown"
        bucket = types.setdefault(activity_type, {"count": 0, "calories": 0.0, "duration": 0.0})
        bucket["count"] += 1
        bucket["calories"] += activity.get("calories") or 0
        bucket["duration"] += (activity.get("duration_seconds") or 0) / 3600

    labels = list(types.keys())
    counts = [types[t]["count"] for t in labels]
    calories = [types[t]["calories"] for t in labels]

    return {
        "stats": {
            "Activities": f"{int(sum(counts))}",
            "Total Calories": f"{sum(calories):.0f}",
        },
        "chart": {
            "title": "Activities Summary",
            "chart": {
                "type": "bar",
                "data": {
                    "labels": labels,
                    "datasets": [
                        {
                            "label": "Count",
                            "data": counts,
                            "backgroundColor": "rgba(75, 192, 192, 0.6)",
                            "borderColor": "rgba(75, 192, 192, 1)",
                            "borderWidth": 2,
                            "yAxisID": "y",
                        },
                        {
                            "label": "Calories",
                            "data": calories,
                            "backgroundColor": "rgba(255, 159, 64, 0.6)",
                            "borderColor": "rgba(255, 159, 64, 1)",
                            "borderWidth": 2,
                            "yAxisID": "y1",
                        },
                    ],
                },
                "options": {
                    "responsive": True,
                    "scales": {
                        "y": {
                            "type": "linear",
                            "display": True,
                            "position": "left",
                            "title": {"display": True, "text": "Count"},
                        },
                        "y1": {
                            "type": "linear",
                            "display": True,
                            "position": "right",
                            "title": {"display": True, "text": "Calories"},
                            "grid": {"drawOnChartArea": False},
                        },
                    },
                    "plugins": {"legend": {"display": True}},
                },
            },
        },
    }


def generate_chart_file(
    client: Any,
    chart_type: str,
    days: int = 30,
    output_path: str | None = None,
) -> dict[str, Any]:
    """Fetch requested metrics, render an HTML chart, and write it to disk."""
    if chart_type not in CHART_TYPES:
        raise ValueError(f"Unsupported chart_type '{chart_type}'. Choose from: {', '.join(CHART_TYPES)}")

    charts_data: dict[str, Any] = {"stats": {}, "charts": []}

    if chart_type in ("sleep", "dashboard"):
        sleep_data = fetch_sleep(client, days).get("sleep", [])
        if sleep_data:
            built = create_sleep_chart(sleep_data)
            charts_data["stats"].update(built["stats"])
            charts_data["charts"].append(built["chart"])

    if chart_type in ("body_battery", "dashboard"):
        bb_data = fetch_body_battery(client, days).get("body_battery", [])
        if bb_data:
            built = create_body_battery_chart(bb_data)
            charts_data["stats"].update(built["stats"])
            charts_data["charts"].append(built["chart"])

    if chart_type in ("hrv", "dashboard"):
        hrv_data = fetch_hrv(client, days).get("hrv", [])
        hr_data = fetch_heart_rate(client, days).get("heart_rate", [])
        if hrv_data:
            built = create_hrv_chart(hrv_data, hr_data)
            charts_data["stats"].update(built["stats"])
            charts_data["charts"].append(built["chart"])

    if chart_type in ("activities", "dashboard"):
        activities_data = fetch_activities(client, days).get("activities", [])
        if activities_data:
            built = create_activities_chart(activities_data)
            charts_data["stats"].update(built["stats"])
            charts_data["charts"].append(built["chart"])

    title = f"Garmin {chart_type.replace('_', ' ').title()} - Last {days} Days"
    html = generate_html(charts_data, title=title)

    if output_path:
        target = Path(output_path).expanduser()
        target.parent.mkdir(parents=True, exist_ok=True)
    else:
        out_dir = config.chart_output_dir()
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = out_dir / f"garmin_{chart_type}_{stamp}.html"

    target.write_text(html, encoding="utf-8")

    return {
        "chart_type": chart_type,
        "days": days,
        "output_path": str(target),
        "charts_rendered": len(charts_data["charts"]),
        "stats": charts_data["stats"],
    }
