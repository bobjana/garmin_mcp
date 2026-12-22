"""Unit tests for Garmin health data fetchers and charts."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from garmin_health_mcp import charts, data


class _FakeGarminClient:
    def get_sleep_data(self, date_str: str):
        return {
            "dailySleepDTO": {
                "sleepTimeSeconds": 28800,
                "deepSleepSeconds": 7200,
                "lightSleepSeconds": 14400,
                "remSleepSeconds": 7200,
                "awakeSleepSeconds": 600,
                "sleepScores": {"overall": {"value": 85}},
                "averageHeartRate": 52,
                "averageRespirationValue": 14.5,
            },
            "restlessMomentsCount": 4,
            "avgOvernightHrv": 62,
        }

    def get_hrv_data(self, date_str: str):
        return {
            "hrvSummary": {
                "lastNightAvg": 62,
                "lastNight5MinHigh": 80,
                "lastNight5MinLow": 48,
                "weeklyAvg": 60,
                "baselineBalancedLow": 50,
                "baselineBalancedHigh": 75,
                "status": "BALANCED",
            }
        }

    def get_body_battery(self, date_str: str):
        return [
            {
                "charged": 55,
                "drained": 45,
                "bodyBatteryValuesArray": [
                    [1700000000000, None],
                    [1700003600000, 88],
                    [1700007200000, 35],
                ],
            }
        ]

    def get_heart_rates(self, date_str: str):
        return {
            "restingHeartRate": 50,
            "maxHeartRate": 165,
            "minHeartRate": 45,
            "heartRateValues": [
                [1700000000000, 58],
                [1700003600000, 72],
            ],
        }

    def get_activities_by_date(self, start: str, end: str, activitytype: str = ""):
        return [
            {
                "activityId": 12345,
                "startTimeLocal": f"{start} 07:30:00",
                "activityType": {"typeKey": "running"},
                "activityName": "Morning Run",
                "duration": 1800,
                "distance": 5000,
                "calories": 350,
                "averageHR": 145,
                "maxHR": 168,
                "elevationGain": 40,
                "averageSpeed": 2.78,
            }
        ]

    def get_stress_data(self, date_str: str):
        return {"avgStressLevel": 28, "maxStressLevel": 70}

    def get_full_name(self):
        return "Jane Runner"

    def get_user_summary(self, date_str: str):
        return {"displayName": "janerunner", "email": "jane@example.org"}

    def get_devices(self):
        return [{"productDisplayName": "Forerunner 965"}]


class _GolfClient:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def get_golf_summary(self, start: int = 0, limit: int = 100):
        self.calls.append(("summary", start, limit))
        return [{"id": 1}]

    def get_golf_scorecard(self, scorecard_id):
        self.calls.append(("scorecard", scorecard_id))
        return {"id": scorecard_id}

    def get_golf_shot_data(self, scorecard_id, hole_numbers=None):
        self.calls.append(("shots", scorecard_id, hole_numbers))
        return {"holes": [1]}


class TestDataAndCharts(unittest.TestCase):
    def test_get_date_range_validates_order(self) -> None:
        self.assertEqual(
            data.get_date_range(start="2026-01-01", end="2026-01-03"),
            ("2026-01-01", "2026-01-03"),
        )
        with self.assertRaises(ValueError):
            data.get_date_range(start="2026-01-05", end="2026-01-01")

    def test_fetch_summary_aggregates_metrics(self) -> None:
        client = _FakeGarminClient()
        res = data.fetch_summary(client, days=2, start="2026-01-01", end="2026-01-02")
        summary = res["summary"]
        self.assertEqual(summary["avg_sleep_hours"], 8.0)
        self.assertEqual(summary["avg_sleep_score"], 85.0)
        self.assertEqual(summary["avg_hrv_ms"], 62.0)
        self.assertEqual(summary["avg_resting_hr"], 50.0)
        self.assertEqual(summary["avg_body_battery_charged"], 55.0)
        self.assertEqual(summary["total_activities"], 1)
        self.assertEqual(summary["total_calories"], 350)

    def test_body_battery_ignores_none_samples(self) -> None:
        client = _FakeGarminClient()
        res = data.fetch_body_battery(client, start="2026-01-01", end="2026-01-01")
        day = res["body_battery"][0]
        self.assertEqual(day["highest"], 88)
        self.assertEqual(day["lowest"], 35)

    def test_generate_chart_file_writes_html_headlessly(self) -> None:
        client = _FakeGarminClient()
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "dashboard.html"
            res = charts.generate_chart_file(
                client,
                chart_type="dashboard",
                days=2,
                output_path=str(out_file),
            )
            self.assertEqual(res["output_path"], str(out_file))
            self.assertEqual(res["charts_rendered"], 4)
            html = out_file.read_text(encoding="utf-8")
            self.assertIn("chart.js", html.lower())
            self.assertIn("Sleep Analysis", html)

    def test_golf_fetchers_wrap_and_pass_through(self) -> None:
        client = _GolfClient()
        self.assertEqual(
            data.fetch_golf_summary(client, start=5, limit=10),
            {"scorecards": [{"id": 1}], "start": 5, "limit": 10},
        )
        self.assertEqual(
            data.fetch_golf_scorecard(client, 42), {"scorecard": {"id": 42}}
        )
        self.assertEqual(
            data.fetch_golf_shot_data(client, 42, hole_numbers="1,2"),
            {"shots": {"holes": [1]}},
        )
        self.assertEqual(
            data.fetch_golf_shot_data(client, 43), {"shots": {"holes": [1]}}
        )
        self.assertEqual(
            client.calls,
            [
                ("summary", 5, 10),
                ("scorecard", 42),
                ("shots", 42, "1,2"),
                ("shots", 43, None),
            ],
        )


if __name__ == "__main__":
    unittest.main()
