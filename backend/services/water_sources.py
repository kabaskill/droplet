"""Observed water/rainfall only: no scores, modeled weather, or synthetic fallbacks."""

import logging
import math
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any, Mapping
from uuid import UUID

import requests

from backend.services import environmental_sources as sources

LOGGER = logging.getLogger(__name__)
MAX_STATION_DISTANCE_KM = 50
SOURCE_ERRORS = (
    requests.RequestException,
    sources.SourceFetchError,
    ValueError,
    TypeError,
    KeyError,
    zipfile.BadZipFile,
)


def finite_number(value: Any) -> float:
    if value is None or isinstance(value, bool):
        raise ValueError("Missing numeric measurement")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Non-finite measurement")
    return result


def observation_time(value: Any, now: datetime) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Missing observation timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Observation timestamp must have a timezone")
    parsed = parsed.astimezone(UTC)
    if parsed > now + timedelta(minutes=5):
        raise ValueError("Observation timestamp is in the future")
    return parsed


def parse_water_station(
    region_id: str, station: Mapping[str, Any], now: datetime
) -> dict:
    station_id = str(UUID(str(station["uuid"])))
    series = sources._find_water_level_series(station)
    if series.get("unit") != "cm":
        raise ValueError("Unsupported gauge unit")
    measurement = series["currentMeasurement"]
    if not isinstance(measurement, Mapping):
        raise ValueError("Missing gauge measurement")
    level = finite_number(measurement["value"])
    observed_at = observation_time(measurement.get("timestamp"), now)
    # Signed gauge heights are valid. Never clamp them or interpret zero as absence.
    condition = measurement.get("stateMnwMhw")
    if condition == "commented" or measurement.get("stateNswHsw") == "commented":
        raise ValueError("Gauge reports a malfunction or source comment")
    if condition not in {"low", "normal", "high"}:
        condition = "unknown"
    references = []
    for item in series.get("characteristicValues") or []:
        if (
            not isinstance(item, dict)
            or item.get("unit") != "cm"
            or not isinstance(item.get("shortname"), str)
        ):
            continue
        try:
            value = finite_number(item.get("value"))
        except (ValueError, TypeError):
            continue
        reference = {
            key: item[key]
            for key in (
                "shortname",
                "longname",
                "unit",
                "validFrom",
                "timespanStart",
                "timespanEnd",
                "occurrences",
            )
            if key in item
        }
        reference["value"] = value
        references.append(reference)
    zero = series.get("gaugeZero")
    if isinstance(zero, dict) and isinstance(zero.get("unit"), str):
        try:
            zero = {
                "value": finite_number(zero.get("value")),
                "unit": zero["unit"],
                "validFrom": zero.get("validFrom"),
            }
        except (ValueError, TypeError):
            zero = None
    else:
        zero = None
    name = station.get("longname") or station.get("shortname")
    water_metadata = station.get("water")
    if not isinstance(water_metadata, Mapping):
        raise ValueError("Missing river identity")
    water = water_metadata.get("longname") or water_metadata.get("shortname")
    if not isinstance(name, str) or not name or not isinstance(water, str) or not water:
        raise ValueError("Missing gauge identity")
    latitude, longitude = (
        finite_number(station["latitude"]),
        finite_number(station["longitude"]),
    )
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Invalid gauge coordinates")
    return dict(
        _evidence={"quality": "unknown", "flags": {key: measurement.get(key) for key in ("stateMnwMhw", "stateNswHsw")},
                   "original": {"station": dict(station)}, "basis": "source_record"},
        region_id=region_id,
        station_id=station_id,
        station_name=name,
        water_body=water,
        latitude=latitude,
        longitude=longitude,
        level_cm=level,
        condition=condition,
        observed_at=observed_at,
        received_at=now,
        gauge_zero=zero,
        references=references,
        source_url=f"https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations/{station_id}/W.json?includeCurrentMeasurement=true&includeCharacteristicValues=true",
    )


def parse_rainfall_product(
    raw_text: str, station_id: str, now: datetime
) -> tuple[datetime, datetime, float]:
    """Require all 24 hourly observations; a partial sum is not 24-hour rainfall."""
    hours: dict[datetime, float | None] = {}
    conflicts = set()
    for row in sources._read_dwd_rows(raw_text):
        if row.get("STATIONS_ID", "").lstrip("0") != station_id.lstrip("0"):
            continue
        stamp = sources._parse_dwd_timestamp(row.get("MESS_DATUM"))
        if stamp is None:
            continue
        if stamp > now + timedelta(minutes=5):
            raise ValueError("Rainfall timestamp is in the future")
        try:
            value = finite_number(row.get("R1"))
            if value < 0:
                value = None
        except (ValueError, TypeError):
            value = None
        if stamp in hours and hours[stamp] != value:
            conflicts.add(stamp)
        hours[stamp] = None if stamp in conflicts else value
    if not hours:
        raise ValueError("No rainfall observations for the selected station")
    end = max(hours)
    values = [hours.get(end - timedelta(hours=offset)) for offset in range(24)]
    if any(value is None for value in values):
        raise ValueError("Incomplete 24-hour rainfall window")
    return end - timedelta(hours=24), end, round(sum(values), 2)
