"""Canonical validation and product policy; no localized or provider-fetched state."""
import hashlib
import json
import math
from datetime import UTC, datetime, timedelta

API_VERSION = "environment/1"
VIEW_VERSION = "city-air/4"
INTERPRETATION_VERSION = "measured-findings/2"
NORMALIZATION_VERSION = "measured/2"
PRODUCTS = {"water": "pegelonline.w", "rainfall": "dwd.hourly_precipitation", "temperature": "dwd.hourly_temperature", "air": "uba.airquality.v4"}
POLICIES = {
    "air": {"freshnessHours": 3, "checkSeconds": 3600, "retentionDays": 395},
    "water": {"freshnessHours": 2, "checkSeconds": 1800, "retentionDays": 395},
    "rainfall": {"freshnessHours": 36, "checkSeconds": 86400, "retentionDays": 395},
    "temperature": {"freshnessHours": 36, "checkSeconds": 86400, "retentionDays": 395},
}


def canonical(value):
    def default(item):
        if isinstance(item, datetime):
            return item.replace(tzinfo=UTC).isoformat() if item.tzinfo is None else item.astimezone(UTC).isoformat()
        raise TypeError(type(item).__name__)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, default=default)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("invalid_number")
    return value


def validate_observation(family, values, now):
    if family not in PRODUCTS:
        raise ValueError("unknown_product")
    for key in ("station_id", "station_name", "source_url"):
        if not isinstance(values.get(key), str) or not values[key].strip():
            raise ValueError("missing_identity")
    if not -90 <= finite(values.get("latitude")) <= 90 or not -180 <= finite(values.get("longitude")) <= 180:
        raise ValueError("invalid_coordinates")
    keys = ("observed_at", "received_at") if family == "water" else ("window_start", "window_end", "received_at")
    for key in keys:
        stamp = values.get(key)
        if not isinstance(stamp, datetime) or stamp.tzinfo is None:
            raise ValueError("timezone_required")
        if stamp > now + timedelta(minutes=5):
            raise ValueError("future_timestamp")
    if family == "water":
        finite(values.get("level_cm"))
        if values.get("condition") not in {"low", "normal", "high", "unknown"}:
            raise ValueError("invalid_condition")
        for reference in values.get("references", []):
            finite(reference.get("value"))
        zero = values.get("gauge_zero")
        if zero is not None:
            finite(zero.get("value"))
    else:
        if finite(values.get("total_mm")) < 0:
            raise ValueError("negative_rainfall")
        if values["window_end"] - values["window_start"] != timedelta(hours=24):
            raise ValueError("incomplete_window")
    evidence = values.get("_evidence", {})
    if evidence.get("quality", "unknown") not in {"unknown", "provisional", "validated"}:
        raise ValueError("invalid_quality")
    if len(canonical(evidence).encode()) > 65536:
        raise ValueError("source_record_too_large")
