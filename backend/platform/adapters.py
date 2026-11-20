"""Official source adapters. All windows refer to observation end timestamps in UTC."""

import csv
import hashlib
import io
import json
import logging
import re
import tempfile
import time
import zipfile
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime
from itertools import groupby
from urllib.parse import urljoin
from uuid import UUID

import httpx

from backend.platform.catalog import POLLUTANTS
from backend.services import environmental_sources as dwd
from backend.services.environment_contracts import digest
from backend.services.water_sources import finite_number, observation_time, parse_water_station

logger = logging.getLogger("droplet.ingestion")
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
BERLIN = ZoneInfo("Europe/Berlin")
CET = timezone(HOUR)
UBA_URL = "https://luftdaten.umweltbundesamt.de/api/air-data/v4"
GAUGE_DATASETS = {"W": ("water_level", "cm"), "Q": ("discharge", "m³/s")}
WEATHER_DATASETS = {
    "precipitation": ("RR", "rr", "R1", "QN_8", dwd.DWD_PRECIPITATION_STATIONS_URL,
                      dwd.DWD_PRECIPITATION_PRODUCT_URL),
    "temperature": ("TU", "tu", "TT_TU", "QN_9", dwd.DWD_TEMPERATURE_STATIONS_URL,
                    dwd.DWD_TEMPERATURE_PRODUCT_URL),
}


@dataclass
class Station:
    provider_id: str
    name: str
    latitude: float
    longitude: float
    datasets: dict[str, tuple[str, ...]]
    metadata: dict = field(default_factory=dict)
    active: bool = True


@dataclass
class Sample:
    metric: str
    start: datetime
    end: datetime
    value: float | None
    resolution: str
    quality: str
    url: str
    metadata: dict = field(default_factory=dict)
    flags: dict = field(default_factory=dict)


@dataclass
class Batch:
    # Provider response for one or several stations. A missing station is an empty batch.
    samples: dict[str, list[Sample]]
    rejected: int = 0


class ProviderClient:
    def __init__(self, http):
        self.http = http

    def download(self, url, target, *, params=None, limit=32_000_000):
        for attempt in range(3):
            target.seek(0)
            target.truncate()
            checksum = hashlib.sha256()
            size = 0
            delay = 2 ** attempt
            try:
                with self.http.stream("GET", url, params=params) as response:
                    if response.status_code in (429, 503):
                        retry = response.headers.get("Retry-After", "")
                        try:
                            delay = float(retry) if retry.isdigit() else (
                                parsedate_to_datetime(retry) - datetime.now(UTC)
                            ).total_seconds()
                        except (TypeError, ValueError):
                            pass
                    response.raise_for_status()
                    for block in response.iter_bytes(65536):
                        size += len(block)
                        if size > limit:
                            raise ValueError("provider_response_too_large")
                        target.write(block)
                        checksum.update(block)
                target.seek(0)
                return checksum.hexdigest()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in (429, 500, 502, 503, 504) or attempt == 2 or delay > 60:
                    raise
            except httpx.TransportError:
                if attempt == 2:
                    raise
            time.sleep(max(1, delay))

    def json(self, url, params=None):
        target = io.BytesIO()
        self.download(url, target, params=params)
        return json.load(target)

    def text(self, url):
        target = io.BytesIO()
        self.download(url, target, limit=8_000_000)
        return target.getvalue().decode("latin1")


class Pegelonline:
    id = "pegelonline"
    batch_size = timedelta(days=7)
    lookback = timedelta(days=31)
    overlap = DAY
    publication_delay = timedelta(minutes=10)
    grouped = False

    def stations(self, client, now):
        payload = client.json(dwd.PEGELONLINE_URL, {
            "includeTimeseries": "true", "includeCurrentMeasurement": "true",
            "includeCharacteristicValues": "true",
        })
        if not isinstance(payload, list) or not payload:
            raise ValueError("empty_gauge_catalogue")
        invalid = 0
        for row in payload:
            try:
                provider_id = str(UUID(row["uuid"]))
                lat, lon = finite_number(row["latitude"]), finite_number(row["longitude"])
                name = row.get("longname") or row["shortname"]
                river = row["water"].get("longname") or row["water"]["shortname"]
                series = {
                    item["shortname"]: item for item in row["timeseries"]
                    if item.get("shortname") in GAUGE_DATASETS
                    and item.get("unit") == GAUGE_DATASETS[item["shortname"]][1]
                }
                if not series or not -90 <= lat <= 90 or not -180 <= lon <= 180:
                    continue
                yield Station(provider_id, name, lat, lon,
                              {"pegelonline." + code.lower(): (GAUGE_DATASETS[code][0],) for code in series},
                              {"river": river, "series": series})
            except (KeyError, TypeError, ValueError):
                invalid += 1
        if invalid:
            logger.info("gauge_catalogue_skipped count=%s", invalid)

    def fetch(self, client, dataset, stations, start, end):
        station, = stations
        code = dataset.rsplit(".", 1)[1].upper()
        metric, _unit = GAUGE_DATASETS[code]
        url = dwd.PEGELONLINE_URL.removesuffix(".json") + f"/{station.provider_id}/{code}/measurements.json"
        payload = client.json(url, {"start": start.isoformat(timespec="seconds"), "end": end.isoformat(timespec="seconds")})
        if not isinstance(payload, list):
            raise ValueError("invalid_gauge_measurements")
        series = station.metadata["series"][code]
        points, rejected = [], 0
        for row in payload:
            try:
                stamp = observation_time(row["timestamp"], end)
                if not start < stamp <= end:
                    continue
                value = finite_number(row["value"])
                flags = {key: row.get(key) for key in ("stateMnwMhw", "stateNswHsw")}
                if "commented" in flags.values() or (code == "Q" and value < 0):
                    raise ValueError("invalid_gauge_value")
                metadata = {"samplingMinutes": series.get("equidistance"), "recordHash": digest(row)}
                if code == "W":
                    parsed = parse_water_station("catalogue", {
                        "uuid": station.provider_id, "longname": station.name, "latitude": station.latitude,
                        "longitude": station.longitude, "water": {"longname": station.metadata["river"]},
                        "timeseries": [series | {"currentMeasurement": row}],
                    }, end)
                    zero = parsed["gauge_zero"]
                    if zero and zero.get("validFrom"):
                        valid_from = datetime.fromisoformat(zero["validFrom"])
                        if valid_from.tzinfo is None:
                            valid_from = valid_from.replace(tzinfo=BERLIN)
                        if valid_from > stamp:
                            zero = None
                    metadata.update(gaugeZero=zero, condition=parsed["condition"], references=[
                        ref for ref in parsed["references"]
                        if not ref.get("validFrom") or ref["validFrom"] <= stamp.date().isoformat()
                    ])
                points.append(Sample(metric, stamp, stamp, value, "instant", "provisional", url, metadata, flags))
            except (ValueError, TypeError, KeyError):
                rejected += 1
        return Batch({station.provider_id: points}, rejected)


def weather_locations(archive, station_id):
    name = f"Metadaten_Geographie_{station_id}.txt"
    if name not in archive.namelist() or archive.getinfo(name).file_size > 256_000:
        return []
    with archive.open(name) as raw:
        rows = csv.DictReader(io.TextIOWrapper(raw, encoding="latin1"), delimiter=";")
        locations = []
        for row in rows:
            try:
                if int(row["Stations_id"]) != int(station_id):
                    continue
                latitude = finite_number(row["Geogr.Breite"])
                longitude = finite_number(row["Geogr.Laenge"])
                if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
                    continue
                start = row["von_datum"].strip()
                end = row["bis_datum"].strip()
                datetime.strptime(start, "%Y%m%d")
                if end:
                    datetime.strptime(end, "%Y%m%d")
                locations.append((start, end, {
                    "latitude": latitude, "longitude": longitude,
                    "elevationM": finite_number(row["Stationshoehe"]),
                }))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    return sorted(locations, key=lambda item: item[0], reverse=True)


def dwd_samples(rows, station_id, kind, url, start, end, quality, archive_hash, locations=()):
    _, _, value_key, flag_key, _, _ = WEATHER_DATASETS[kind]
    rain = kind == "precipitation"
    # Conflicting duplicates become gaps, and never participate in rolling totals.
    points, conflicts = {}, set()
    for raw in rows:
        if raw.get("STATIONS_ID", "").lstrip("0") != station_id.lstrip("0"):
            continue
        stamp = dwd._parse_dwd_timestamp(raw.get("MESS_DATUM"))
        if not stamp or not start - DAY < stamp <= end:
            continue
        try:
            value = finite_number(raw.get(value_key))
            if value == -999:
                value = None
            elif rain and value < 0:
                continue
        except (TypeError, ValueError):
            continue
        if stamp in points and points[stamp][0] != value:
            conflicts.add(stamp)
        points[stamp] = (value, raw.get(flag_key), digest(raw))
    output, window = [], deque(maxlen=24)
    for stamp, (value, flag, row_hash) in sorted(points.items()):
        if stamp in conflicts:
            continue
        observed_day = stamp.strftime("%Y%m%d")
        location = next((geo for left, right, geo in locations
                         if left <= observed_day and (not right or right >= observed_day)), None)
        metadata = {"recordHash": row_hash, "archiveHash": archive_hash, "sourceTimezone": "UTC"}
        if location:
            metadata["stationLocation"] = location
        flags = {flag_key: flag, "archiveQuality": quality}
        if value is None:
            flags["missingCode"] = -999
        status = "withdrawn" if value is None else quality
        if not rain:
            if stamp > start:
                output.append(Sample(kind, stamp, stamp, value, "hourly", status, url,
                                     metadata | {"heightM": 2}, flags))
            continue
        window.append((stamp, value, flag, location))
        if stamp <= start:
            continue
        output.append(Sample(kind, stamp - HOUR, stamp, value, "hourly", status, url, metadata, flags))
        if (len(window) == 24 and stamp - window[0][0] == 23 * HOUR
                and all(item[3] == location for item in window)):
            missing = sum(item[1] is None for item in window)
            total = None if missing else round(sum(item[1] for item in window), 2)
            output.append(Sample(kind, stamp - DAY, stamp, total, "rolling_24h",
                                 "withdrawn" if missing else quality, url,
                                 {"hoursCovered": 24 - missing, "archiveHash": archive_hash,
                                  "stationLocation": location},
                                 {flag_key: sorted({item[2] for item in window if item[2]}),
                                  "archiveQuality": quality}))
    return output, len(conflicts)


class Dwd:
    id = "dwd"
    batch_size = timedelta(days=500)
    lookback = timedelta(days=365 * 5 + 2)
    overlap = timedelta(days=7)
    publication_delay = DAY
    grouped = False

    def __init__(self):
        self.historical = {}

    def stations(self, client, now):
        stations = {}
        for kind, (_, _, _, _, catalog, _) in WEATHER_DATASETS.items():
            historical_url = catalog.replace("/recent/", "/historical/")
            recent = dwd._parse_dwd_station_description(client.text(catalog))
            historical = dwd._parse_dwd_station_description(client.text(historical_url), include_inactive=True)
            active = {item.station_id for item in recent}
            for item in historical + recent:
                station = stations.setdefault(item.station_id, Station(
                    item.station_id, item.name, item.latitude, item.longitude, {},
                    {"sourceTimezone": "UTC", "recentDatasets": []}, active=False,
                ))
                station.datasets[f"dwd.hourly_{kind}"] = (kind,)
                if item.station_id in active:
                    station.active = True
                    if kind not in station.metadata["recentDatasets"]:
                        station.metadata["recentDatasets"].append(kind)
                    station.latitude, station.longitude, station.name = item.latitude, item.longitude, item.name
        return stations.values()

    def archives(self, client, kind):
        if kind not in self.historical:
            code, _, _, _, _, template = WEATHER_DATASETS[kind]
            base = template.split("/recent/")[0] + "/historical/"
            listing = client.text(base)
            files = sorted(set(re.findall(rf'stundenwerte_{code}_(\d{{5}})_(\d{{8}})_(\d{{8}})_hist\.zip', listing)))
            self.historical[kind] = {
                key: list(group) for key, group in groupby(files, key=lambda item: item[0])
            }, base
        return self.historical[kind]

    def fetch(self, client, dataset, stations, start, end):
        station, = stations
        kind = dataset.removeprefix("dwd.hourly_")
        code, member, _, _, _, template = WEATHER_DATASETS[kind]
        files, base = self.archives(client, kind)
        archives = []
        for station_id, first, last in files.get(station.provider_id, ()):
            if first <= end.strftime("%Y%m%d") and last >= (start - DAY).strftime("%Y%m%d"):
                archives.append((urljoin(base, f"stundenwerte_{code}_{station_id}_{first}_{last}_hist.zip"), "validated"))
        if kind in station.metadata["recentDatasets"]:
            archives.insert(0, (template.format(station_id=station.provider_id), "provisional"))
        points, rejected = {}, 0
        for url, quality in archives:
            try:
                with tempfile.TemporaryFile() as target:
                    archive_hash = client.download(url, target)
                    with zipfile.ZipFile(target) as archive:
                        entries = [item for item in archive.infolist() if item.filename.startswith(f"produkt_{member}_stunde_")]
                        if len(entries) != 1 or entries[0].file_size > 80_000_000:
                            raise ValueError("invalid_dwd_archive")
                        locations = weather_locations(archive, station.provider_id)
                        with archive.open(entries[0]) as raw:
                            rows = ({key.strip(): value.strip() for key, value in row.items() if key and value is not None}
                                    for row in csv.DictReader(io.TextIOWrapper(raw, encoding="latin1"), delimiter=";"))
                            samples, conflicts = dwd_samples(rows, station.provider_id, kind, url, start, end, quality,
                                                            archive_hash, locations)
                points.update({(sample.resolution, sample.end): sample for sample in samples})
                rejected += conflicts
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 404 or quality != "provisional":
                    raise
        return Batch({station.provider_id: list(points.values())}, rejected)


class Uba:
    id = "uba"
    batch_size = DAY
    lookback = timedelta(days=365 * 5 + 2)
    overlap = timedelta(days=3)
    publication_delay = timedelta(hours=3)
    grouped = True

    def stations(self, client, now):
        from backend.services.air_quality import parse_stations

        # The catalogue includes retired stations that can still have historical measurements.
        rows = parse_stations(client.json(UBA_URL + "/stations/json", {"use": "airquality"}),
                              datetime.min.replace(year=1900, tzinfo=UTC))
        for item in rows.values():
            until = item["original"].get("station active to")
            active = not until or until >= now.astimezone(CET).date().isoformat()
            yield Station(item["id"], item["name"], item["latitude"], item["longitude"],
                          {"uba.airquality.v4": ()}, item, active)

    def fetch(self, client, dataset, stations, start, end):
        params = {
            "date_from": start.astimezone(CET).date().isoformat(),
            "date_to": end.astimezone(CET).date().isoformat(), "time_from": 1, "time_to": 24,
        }
        payload = client.json(UBA_URL + "/airquality/json", params)
        by_id = {item.provider_id: item.metadata for item in stations}
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ValueError("uba_measurement_schema")
        # Date requests include portions outside this batch. Filter by fixed CET
        # first so records after a historical end are not marked as bad data.
        from backend.services.air_quality import parse_observations, source_time

        bounded = {}
        for station_id, hours in data.items():
            if station_id not in by_id:
                continue
            if not isinstance(hours, dict):
                raise ValueError("uba_hour_schema")
            bounded[station_id] = {}
            for stamp, values in hours.items():
                try:
                    inside = start <= source_time(stamp) < end
                except (TypeError, ValueError):
                    inside = True  # Keep malformed rows visible to the parser.
                if inside:
                    bounded[station_id][stamp] = values
        rows, rejected = parse_observations({"data": bounded}, by_id, end)
        samples = {}
        for item in rows:
            if not start < item["end"] <= end:
                continue
            provider_id = item["station"]["id"]
            samples.setdefault(provider_id, []).append(Sample(
                POLLUTANTS[item["pollutant"]], item["start"], item["end"], item["value"],
                "hourly", "provisional", item["sourceUrl"],
                {"averagingSeconds": 3600, "recordHash": digest(item["original"]), "sourceTimezone": "CET"},
                {"officialIndex": item["index"], "componentIndex": item["componentIndex"],
                 "incomplete": item["incomplete"], "assessmentVersion": "uba-lqi/v4"},
            ))
        # A complete, valid provider record can withdraw a previously supplied component.
        if not rejected:
            for provider_id, records in samples.items():
                for _, group in groupby(sorted(records, key=lambda sample: sample.end), key=lambda sample: sample.end):
                    existing = list(group)
                    base = existing[0]
                    for metric in sorted(set(POLLUTANTS.values()) - {point.metric for point in existing}):
                        records.append(Sample(metric, base.start, base.end, None, "hourly", "withdrawn",
                                              base.url, base.metadata, base.flags))
        return Batch(samples, len(rejected))


ADAPTERS = {adapter.id: adapter for adapter in (Pegelonline, Dwd, Uba)}
