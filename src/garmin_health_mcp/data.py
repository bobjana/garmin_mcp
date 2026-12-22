"""Garmin Connect health data fetchers and time-point queries."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger("garmin_health_mcp.data")

EXTENDED_METRICS = (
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
)

QUERY_METRICS = ("heart_rate", "stress", "body_battery", "steps")


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def get_date_range(
    days: int | None = None,
    start: str | None = None,
    end: str | None = None,
) -> tuple[str, str]:
    """Calculate an inclusive `(start_date, end_date)` YYYY-MM-DD range."""
    if start and end:
        start_dt = datetime.strptime(start, "%Y-%m-%d")
        end_dt = datetime.strptime(end, "%Y-%m-%d")
        if start_dt > end_dt:
            raise ValueError("start_date must be on or before end_date")
        return start, end

    if start and not end:
        datetime.strptime(start, "%Y-%m-%d")
        return start, _today()

    end_dt = datetime.strptime(end, "%Y-%m-%d") if end else datetime.now()
    lookback = max(1, int(days or 7))
    start_dt = end_dt - timedelta(days=lookback)
    return start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d")


def _iter_dates(start_date: str, end_date: str) -> list[str]:
    current = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")
    dates: list[str] = []
    while current <= end_dt:
        dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)
    return dates


def fetch_sleep(
    client: Any,
    days: int = 7,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch sleep duration, stages, and scores across a date range."""
    start_date, end_date = get_date_range(days, start, end)
    sleep_data: list[dict[str, Any]] = []

    for date_str in _iter_dates(start_date, end_date):
        try:
            data = client.get_sleep_data(date_str)
            if not data:
                continue
            sleep_dto = data.get("dailySleepDTO") or {}
            if sleep_dto:
                sleep_scores = sleep_dto.get("sleepScores") or {}
                overall = sleep_scores.get("overall") or {}
                sleep_data.append(
                    {
                        "date": date_str,
                        "sleep_time_seconds": sleep_dto.get("sleepTimeSeconds"),
                        "deep_sleep_seconds": sleep_dto.get("deepSleepSeconds"),
                        "light_sleep_seconds": sleep_dto.get("lightSleepSeconds"),
                        "rem_sleep_seconds": sleep_dto.get("remSleepSeconds"),
                        "awake_seconds": sleep_dto.get("awakeSleepSeconds"),
                        "sleep_score": overall.get("value"),
                        "restless_periods": data.get("restlessMomentsCount"),
                        "avg_hr": sleep_dto.get("averageHeartRate"),
                        "avg_hrv": data.get("avgOvernightHrv"),
                        "avg_respiration": sleep_dto.get("averageRespirationValue"),
                    }
                )
        except Exception as exc:
            logger.debug("No sleep data for %s: %s", date_str, exc)

    return {"sleep": sleep_data, "start": start_date, "end": end_date}


def fetch_hrv(
    client: Any,
    days: int = 30,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch overnight Heart Rate Variability (HRV) summary data."""
    start_date, end_date = get_date_range(days, start, end)
    hrv_data: list[dict[str, Any]] = []

    for date_str in _iter_dates(start_date, end_date):
        try:
            data = client.get_hrv_data(date_str)
            if data and "hrvSummary" in data:
                summary = data["hrvSummary"] or {}
                hrv_data.append(
                    {
                        "date": date_str,
                        "last_night_avg": summary.get("lastNightAvg"),
                        "last_night_5min_high": summary.get("lastNight5MinHigh"),
                        "last_night_5min_low": summary.get("lastNight5MinLow"),
                        "weekly_avg": summary.get("weeklyAvg"),
                        "baseline_balanced_low": summary.get("baselineBalancedLow"),
                        "baseline_balanced_high": summary.get("baselineBalancedHigh"),
                        "status": summary.get("status"),
                    }
                )
        except Exception as exc:
            logger.debug("No HRV data for %s: %s", date_str, exc)

    return {"hrv": hrv_data, "start": start_date, "end": end_date}


def fetch_body_battery(
    client: Any,
    days: int = 7,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch Garmin Body Battery recovery metrics."""
    start_date, end_date = get_date_range(days, start, end)
    bb_data: list[dict[str, Any]] = []

    for date_str in _iter_dates(start_date, end_date):
        try:
            data = client.get_body_battery(date_str)
            if data and len(data) > 0:
                day_data = data[0] or {}
                values_array = day_data.get("bodyBatteryValuesArray") or []
                values = [
                    v[1]
                    for v in values_array
                    if isinstance(v, (list, tuple)) and len(v) > 1 and v[1] is not None
                ]
                bb_data.append(
                    {
                        "date": date_str,
                        "charged": day_data.get("charged"),
                        "drained": day_data.get("drained"),
                        "highest": max(values) if values else None,
                        "lowest": min(values) if values else None,
                    }
                )
        except Exception as exc:
            logger.debug("No Body Battery data for %s: %s", date_str, exc)

    return {"body_battery": bb_data, "start": start_date, "end": end_date}


def fetch_heart_rate(
    client: Any,
    days: int = 7,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch daily resting, max, and min heart rate."""
    start_date, end_date = get_date_range(days, start, end)
    hr_data: list[dict[str, Any]] = []

    for date_str in _iter_dates(start_date, end_date):
        try:
            data = client.get_heart_rates(date_str)
            if data:
                hr_data.append(
                    {
                        "date": date_str,
                        "resting_hr": data.get("restingHeartRate"),
                        "max_hr": data.get("maxHeartRate"),
                        "min_hr": data.get("minHeartRate"),
                    }
                )
        except Exception as exc:
            logger.debug("No heart rate data for %s: %s", date_str, exc)

    return {"heart_rate": hr_data, "start": start_date, "end": end_date}


def fetch_activities(
    client: Any,
    days: int = 30,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch workouts and activities within a date range."""
    start_date, end_date = get_date_range(days, start, end)
    activities = client.get_activities_by_date(start_date, end_date, activitytype="") or []

    activity_list: list[dict[str, Any]] = []
    for activity in activities:
        activity_list.append(
            {
                "activity_id": activity.get("activityId"),
                "date": (activity.get("startTimeLocal") or "").split(" ")[0],
                "activity_type": (activity.get("activityType") or {}).get("typeKey"),
                "activity_name": activity.get("activityName"),
                "duration_seconds": activity.get("duration"),
                "distance_meters": activity.get("distance"),
                "calories": activity.get("calories"),
                "avg_hr": activity.get("averageHR"),
                "max_hr": activity.get("maxHR"),
                "elevation_gain": activity.get("elevationGain"),
                "avg_speed": activity.get("averageSpeed"),
            }
        )

    return {
        "activities": activity_list,
        "start": start_date,
        "end": end_date,
        "count": len(activity_list),
    }


def fetch_stress(
    client: Any,
    days: int = 7,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch all-day stress summaries."""
    start_date, end_date = get_date_range(days, start, end)
    stress_data: list[dict[str, Any]] = []

    for date_str in _iter_dates(start_date, end_date):
        try:
            data = client.get_stress_data(date_str)
            if data:
                stress_data.append(
                    {
                        "date": date_str,
                        "avg_stress": data.get("avgStressLevel"),
                        "max_stress": data.get("maxStressLevel"),
                        "rest_stress": data.get("restStressLevel"),
                        "activity_stress": data.get("activityStressLevel"),
                        "low_stress_duration": data.get("lowStressDuration"),
                        "medium_stress_duration": data.get("mediumStressDuration"),
                        "high_stress_duration": data.get("highStressDuration"),
                    }
                )
        except Exception as exc:
            logger.debug("No stress data for %s: %s", date_str, exc)

    return {"stress": stress_data, "start": start_date, "end": end_date}


def fetch_summary(
    client: Any,
    days: int = 7,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch combined health summary with averages across all core metrics."""
    start_date, end_date = get_date_range(days, start, end)

    sleep = fetch_sleep(client, days, start, end).get("sleep", [])
    hrv = fetch_hrv(client, days, start, end).get("hrv", [])
    bb = fetch_body_battery(client, days, start, end).get("body_battery", [])
    hr = fetch_heart_rate(client, days, start, end).get("heart_rate", [])
    activities = fetch_activities(client, days, start, end).get("activities", [])

    sleep_times = [s["sleep_time_seconds"] for s in sleep if s.get("sleep_time_seconds")]
    avg_sleep_hours = (sum(sleep_times) / len(sleep_times) / 3600) if sleep_times else 0.0

    sleep_scores = [s["sleep_score"] for s in sleep if s.get("sleep_score") is not None]
    avg_sleep_score = (sum(sleep_scores) / len(sleep_scores)) if sleep_scores else 0.0

    hrv_values = [h["last_night_avg"] for h in hrv if h.get("last_night_avg") is not None]
    avg_hrv = (sum(hrv_values) / len(hrv_values)) if hrv_values else 0.0

    rhr_values = [h["resting_hr"] for h in hr if h.get("resting_hr") is not None]
    avg_rhr = (sum(rhr_values) / len(rhr_values)) if rhr_values else 0.0

    bb_charged = [b["charged"] for b in bb if b.get("charged") is not None]
    avg_bb_charged = (sum(bb_charged) / len(bb_charged)) if bb_charged else 0.0

    total_calories = sum(a.get("calories") or 0 for a in activities)

    return {
        "summary": {
            "period": f"{start_date} to {end_date}",
            "days": days,
            "avg_sleep_hours": round(avg_sleep_hours, 1),
            "avg_sleep_score": round(avg_sleep_score, 1),
            "avg_hrv_ms": round(avg_hrv, 1),
            "avg_resting_hr": round(avg_rhr, 1),
            "avg_body_battery_charged": round(avg_bb_charged, 1),
            "total_activities": len(activities),
            "total_calories": total_calories,
        },
        "sleep": sleep,
        "hrv": hrv,
        "body_battery": bb,
        "heart_rate": hr,
        "activities": activities,
    }


def fetch_profile(client: Any) -> dict[str, Any]:
    """Fetch user profile and connected devices."""
    full_name = client.get_full_name()
    stats = client.get_user_summary(_today()) or {}
    devices: Any = None
    try:
        devices = client.get_devices()
    except Exception:
        pass

    return {
        "profile": {
            "name": full_name,
            "display_name": stats.get("displayName"),
            "email": stats.get("email"),
            "devices": devices,
        }
    }


def fetch_extended_metric(
    client: Any,
    metric: str,
    date: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Fetch an extended Garmin Connect metric (readiness, SpO2, body comp, etc.)."""
    target_date = date or _today()

    if metric == "training_readiness":
        return {"training_readiness": client.get_training_readiness(target_date), "date": target_date}
    if metric == "training_status":
        return {"training_status": client.get_training_status(target_date), "date": target_date}
    if metric == "body_composition":
        return {"body_composition": client.get_body_composition(target_date), "date": target_date}
    if metric == "weigh_ins":
        start_date, end_date = get_date_range(30, start, end)
        return {
            "weigh_ins": client.get_weigh_ins(start_date, end_date),
            "start": start_date,
            "end": end_date,
        }
    if metric == "spo2":
        return {"spo2": client.get_spo2_data(target_date), "date": target_date}
    if metric == "respiration":
        return {"respiration": client.get_respiration_data(target_date), "date": target_date}
    if metric == "steps":
        return {"steps": client.get_steps_data(target_date), "date": target_date}
    if metric == "floors":
        return {"floors": client.get_floors(target_date), "date": target_date}
    if metric == "intensity_minutes":
        return {
            "intensity_minutes": client.get_intensity_minutes_data(target_date),
            "date": target_date,
        }
    if metric == "hydration":
        return {"hydration": client.get_hydration_data(target_date), "date": target_date}
    if metric == "stress_detailed":
        return {"stress_detailed": client.get_all_day_stress(target_date), "date": target_date}
    if metric == "max_metrics":
        return {"max_metrics": client.get_max_metrics(target_date), "date": target_date}
    if metric == "fitness_age":
        return {"fitness_age": client.get_fitnessage_data(target_date), "date": target_date}
    if metric == "endurance_score":
        return {"endurance_score": client.get_endurance_score(target_date), "date": target_date}
    if metric == "hill_score":
        return {"hill_score": client.get_hill_score(target_date), "date": target_date}
    if metric == "hr_intraday":
        return {"heart_rate_intraday": client.get_heart_rates(target_date), "date": target_date}

    raise ValueError(f"Unsupported extended metric: {metric}")


def fetch_golf_summary(client: Any, start: int = 0, limit: int = 100) -> dict[str, Any]:
    """Fetch read-only golf scorecard summaries."""
    scorecards = client.get_golf_summary(start=start, limit=limit)
    return {"scorecards": scorecards, "start": start, "limit": limit}


def fetch_golf_scorecard(client: Any, scorecard_id: int | str) -> dict[str, Any]:
    """Fetch a read-only golf scorecard."""
    return {"scorecard": client.get_golf_scorecard(scorecard_id)}


def fetch_golf_shot_data(
    client: Any, scorecard_id: int | str, hole_numbers: str | None = None
) -> dict[str, Any]:
    """Fetch read-only golf shot data for a scorecard."""
    if hole_numbers is None:
        shots = client.get_golf_shot_data(scorecard_id)
    else:
        shots = client.get_golf_shot_data(scorecard_id, hole_numbers=hole_numbers)
    return {"shots": shots}


def parse_time(time_str: str, date_str: str | None = None) -> datetime:
    """Parse common time formats into a local datetime."""
    base_date = date_str or _today()
    formats = (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%H:%M:%S",
        "%H:%M",
        "%I:%M %p",
        "%I %p",
    )
    for fmt in formats:
        try:
            if "%Y" in fmt:
                return datetime.strptime(time_str, fmt)
            return datetime.strptime(f"{base_date} {time_str}", f"%Y-%m-%d {fmt}")
        except ValueError:
            continue
    raise ValueError(f"Could not parse time: {time_str}")


def _normalize_timestamp(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
        except ValueError:
            return None
    if isinstance(value, (int, float)):
        ts = int(value)
        return ts // 1000 if ts > 10_000_000_000 else ts
    return None


def _find_closest_datapoint(
    target_time: datetime,
    data_array: list[Any],
    timestamp_key: str = "startTimeInSeconds",
) -> dict[str, Any] | None:
    if not data_array:
        return None
    target_ts = int(target_time.timestamp())
    closest: dict[str, Any] | None = None
    min_diff = float("inf")

    for raw in data_array:
        if isinstance(raw, (list, tuple)) and len(raw) >= 2:
            item = {"startTimeInSeconds": _normalize_timestamp(raw[0]), "value": raw[1]}
        elif isinstance(raw, dict):
            item = raw
        else:
            continue

        ts = _normalize_timestamp(item.get(timestamp_key))
        if ts is None:
            ts = _normalize_timestamp(item.get("startGMT"))
        if ts is None:
            continue

        diff = abs(ts - target_ts)
        if diff < min_diff:
            min_diff = diff
            closest = item

    return closest


def query_metric_at_time(
    client: Any,
    metric: str,
    time_str: str,
    date_str: str | None = None,
) -> dict[str, Any]:
    """Query intraday heart rate, stress, body battery, or steps closest to a time."""
    target_time = parse_time(time_str, date_str)
    date = target_time.strftime("%Y-%m-%d")

    if metric == "heart_rate":
        data = client.get_heart_rates(date) or {}
        values = data.get("heartRateValues") or data.get("allDayHR") or []
        closest = _find_closest_datapoint(target_time, values)
        if not closest:
            return {"error": "No heart rate data found near requested time", "date": date}
        actual_ts = _normalize_timestamp(closest.get("startTimeInSeconds")) or 0
        return {
            "metric": "heart_rate",
            "requested_time": time_str,
            "actual_time": datetime.fromtimestamp(actual_ts).strftime("%Y-%m-%d %H:%M:%S"),
            "heart_rate": closest.get("heartRateValue") or closest.get("value"),
            "date": date,
        }

    if metric == "stress":
        data = client.get_all_day_stress(date) or {}
        values = data.get("stressValuesArray") or []
        closest = _find_closest_datapoint(target_time, values)
        if not closest:
            return {"error": "No stress data found near requested time", "date": date}
        return {
            "metric": "stress",
            "requested_time": time_str,
            "stress_level": closest.get("stressLevel") or closest.get("value"),
            "date": date,
        }

    if metric == "body_battery":
        data = client.get_body_battery(date) or []
        if not data:
            return {"error": "No Body Battery data for this date", "date": date}
        values = (data[0] or {}).get("bodyBatteryValuesArray") or []
        closest = _find_closest_datapoint(target_time, values)
        if not closest:
            return {"error": "No Body Battery data found near requested time", "date": date}
        return {
            "metric": "body_battery",
            "requested_time": time_str,
            "body_battery": closest.get("value"),
            "date": date,
        }

    if metric == "steps":
        data = client.get_steps_data(date) or []
        values = data if isinstance(data, list) else (data.get("stepsArray") or [])
        closest = _find_closest_datapoint(target_time, values)
        if not closest:
            return {"error": "No steps data found near requested time", "date": date}
        return {
            "metric": "steps",
            "requested_time": time_str,
            "steps": closest.get("steps") or closest.get("value"),
            "date": date,
        }

    raise ValueError(f"Unsupported query metric: {metric}")
