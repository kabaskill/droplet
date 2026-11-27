"""Versioned, reproducible interpretations of comparable station observations.

No translated prose or cross-topic score is stored here. Each historical day has
one vote, regardless of sampling frequency. See docs/condition-assessments.md.
"""
from calendar import monthrange
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from math import ceil

from backend.platform.queries import rows
from backend.repositories.discovery import CURRENT_HOURS

VERSION = "station-assessments/2"
TOPICS = {"water_level": "water", "discharge": "discharge", "precipitation": "rainfall",
          "temperature": "temperature", "pm25": "air", "pm10": "air", "no2": "air", "o3": "air"}


def compatible(a, b):
    if a["station_id"] != b["station_id"] or a["metric_id"] != b["metric_id"] or a["resolution"] != b["resolution"]:
        return False
    if a["end_at"] - a["start_at"] != b["end_at"] - b["start_at"]:
        return False
    keys = ["stationLocation"]
    if a["metric_id"] == "water_level":
        # Unknown gauge datums cannot establish comparable heights.
        if not a["metadata"].get("gaugeZero") or not b["metadata"].get("gaugeZero"):
            return False
        keys.append("gaugeZero")
    return all(a["metadata"].get(key) == b["metadata"].get(key) for key in keys)


def evidence(point):
    return dict(observation_id=point["id"], revision=point["revision"], observed_at=point["end_at"],
                quality=point["quality"])


def quantile(values, fraction):
    values = sorted(values)
    position = (len(values) - 1) * fraction
    lower = int(position)
    return values[lower] + (values[ceil(position)] - values[lower]) * (position - lower)


def assess(current, history, now):
    result = dict(interpretation_version=VERSION, evaluated_at=now, valid_until=now + timedelta(minutes=10),
                  availability="missing", current=None, change=None, week_change=None, seasonal=None, record=None,
                  history_status="insufficient", reference_years=0, official_condition=None)
    if current is None:
        return result
    result["current"] = current
    limit = timedelta(hours=CURRENT_HOURS[TOPICS[current["metric_id"]]])
    age = now - current["end_at"]
    if current["value"] is None or current["quality"] == "withdrawn":
        result["availability"] = "withdrawn"
        return result
    if age < -timedelta(minutes=5):
        result["availability"] = "future"
        return result
    if age > limit:
        result["availability"] = "stale"
        return result
    result["availability"] = "current"
    result["valid_until"] = min(result["valid_until"], current["end_at"] + limit + timedelta(microseconds=1))
    if current["metric_id"] == "water_level" and current["metadata"].get("condition") in {"low", "normal", "high"}:
        result["official_condition"] = current["metadata"]["condition"]
    usable = [p for p in history if p["value"] is not None and p["quality"] != "withdrawn"
              and p["end_at"] < current["end_at"] and compatible(current, p)]
    for field, hours in (("change", 24), ("week_change", 168)):
        target = current["end_at"] - timedelta(hours=hours)
        candidates = [p for p in usable if abs(p["end_at"] - target) <= timedelta(hours=1)]
        if candidates:
            before = min(candidates, key=lambda p: (abs(p["end_at"] - target), p["end_at"]))
            delta = current["value"] - before["value"]
            result[field] = dict(direction="rising" if delta > 0 else "falling" if delta < 0 else "unchanged",
                                 delta=delta, elapsed_hours=(current["end_at"] - before["end_at"]).total_seconds() / 3600,
                                 evidence=[evidence(before), evidence(current)])
    # Normalize again here so this pure function enforces equal daily weight,
    # even when called without the SQL projection (e.g. replaying evidence).
    daily = {}
    clock = current["end_at"].astimezone(UTC)
    seconds = clock.hour * 3600 + clock.minute * 60 + clock.second
    for point in usable:
        stamp = point["end_at"].astimezone(UTC)
        distance = abs(stamp.hour * 3600 + stamp.minute * 60 + stamp.second - seconds)
        if distance > 3600 or stamp.date() >= clock.date():
            continue
        key = (distance, stamp, -point["revision"])
        if stamp.date() not in daily or key < daily[stamp.date()][0]:
            daily[stamp.date()] = (key, point)
    comparable = [entry[1] for entry in daily.values()]
    # Previous complete calendar years; same month and same UTC hour (+/- 1h).
    seasonal = defaultdict(list)
    for point in comparable:
        stamp = point["end_at"]
        if current["end_at"].year - 10 <= stamp.year < current["end_at"].year and stamp.month == current["end_at"].month:
            seasonal[stamp.year].append(point)
    eligible = {year: points for year, points in seasonal.items()
                if len({p["end_at"].date() for p in points}) >= ceil(monthrange(year, current["end_at"].month)[1] * .8)}
    result["reference_years"] = len(eligible)
    if len(eligible) >= 5:
        points = [p for group in eligible.values() for p in group]
        values = [p["value"] for p in points]
        low, median, high = (quantile(values, q) for q in (.1, .5, .9))
        value = current["value"]
        result["history_status"] = "sufficient"
        result["seasonal"] = dict(classification="below" if value < low else "above" if value > high else "typical",
                                  lower=low, median=median, upper=high, samples=len(points),
                                  years=sorted(eligible), month=current["end_at"].month,
                                  evidence=[evidence(p) for p in points])
    # Record claims describe only the available comparable daily readings.
    # Require at least two years and 80% daily coverage over the actual span.
    if comparable:
        first = min(p["end_at"] for p in comparable)
        span = (current["end_at"].date() - first.date()).days + 1
        days = len({p["end_at"].date() for p in comparable} | {current["end_at"].date()})
        values = [p["value"] for p in comparable]
        if span >= 730 and days >= ceil(span * .8):
            kind = "lowest" if current["value"] < min(values) else "highest" if current["value"] > max(values) else None
            if kind:
                result["record"] = dict(kind=kind, start=first, end=current["end_at"], days=days,
                                        evidence=[evidence(p) for p in comparable] + [evidence(current)])
    return result


def read_assessment(session, station, metric, resolution, now=None):
    now = now or datetime.now(UTC)
    latest = rows(session, """
        SELECT o.*, m.unit FROM observations o JOIN metrics m ON m.id=o.metric_id
        WHERE station_id=:station AND metric_id=:metric AND resolution=:resolution
          AND end_at<=:now+interval '5 minutes'
        ORDER BY end_at DESC,id DESC LIMIT 1
    """, station=station, metric=metric, resolution=resolution, now=now)
    if not latest:
        return assess(None, [], now)
    current = latest[0]
    # The latest point (including a withdrawal) governs current eligibility.
    if current["value"] is None or now-current["end_at"] > timedelta(hours=CURRENT_HOURS[TOPICS[metric]]):
        return assess(current, [], now)
    recent = rows(session, """
        SELECT o.* FROM observations o
        WHERE station_id=:station AND metric_id=:metric AND resolution=:resolution
          AND (end_at BETWEEN :target-interval '1 hour' AND :target+interval '1 hour'
               OR end_at BETWEEN :week-interval '1 hour' AND :week+interval '1 hour')
        ORDER BY end_at,id DESC
    """, station=station, metric=metric, resolution=resolution, target=current["end_at"]-timedelta(hours=24),
                  week=current["end_at"]-timedelta(hours=168))
    points = rows(session, """
        SELECT DISTINCT ON ((end_at AT TIME ZONE 'UTC')::date) o.*
        FROM observations o
        WHERE station_id=:station AND metric_id=:metric AND resolution=:resolution
          AND end_at>=:start AND end_at<:end
          AND abs(extract(epoch FROM ((end_at AT TIME ZONE 'UTC')::time - CAST(:clock AS time))))<=3600
        ORDER BY (end_at AT TIME ZONE 'UTC')::date,
          abs(extract(epoch FROM ((end_at AT TIME ZONE 'UTC')::time - CAST(:clock AS time)))),end_at,id DESC
    """, station=station, metric=metric, resolution=resolution,
                  start=current["end_at"].replace(year=current["end_at"].year-10, month=1, day=1, hour=0, minute=0, second=0, microsecond=0), end=current["end_at"],
                  clock=current["end_at"].astimezone(UTC).time().replace(tzinfo=None))
    return assess(current, points + recent, now)
