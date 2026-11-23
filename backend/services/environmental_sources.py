import csv
import io
import logging
import math
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Mapping

import requests


LOGGER = logging.getLogger(__name__)

PEGELONLINE_URL = "https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json"
DWD_TEMPERATURE_STATIONS_URL = (
    "https://opendata.dwd.de/climate_environment/CDC/observations_germany/"
    "climate/hourly/air_temperature/recent/TU_Stundenwerte_Beschreibung_Stationen.txt"
)
DWD_PRECIPITATION_STATIONS_URL = (
    "https://opendata.dwd.de/climate_environment/CDC/observations_germany/"
    "climate/hourly/precipitation/recent/RR_Stundenwerte_Beschreibung_Stationen.txt"
)
DWD_TEMPERATURE_PRODUCT_URL = (
    "https://opendata.dwd.de/climate_environment/CDC/observations_germany/"
    "climate/hourly/air_temperature/recent/stundenwerte_TU_{station_id}_akt.zip"
)
DWD_PRECIPITATION_PRODUCT_URL = (
    "https://opendata.dwd.de/climate_environment/CDC/observations_germany/"
    "climate/hourly/precipitation/recent/stundenwerte_RR_{station_id}_akt.zip"
)
DWD_SOURCE_KIND_TEMPERATURE = "temperature"
DWD_SOURCE_KIND_PRECIPITATION = "precipitation"
MAX_SOURCE_LABEL_LENGTH = 160


class SourceFetchError(RuntimeError):
    pass


@dataclass(frozen=True)
class RegionSourceTarget:
    latitude: float
    longitude: float
    station: str
    water: str


@dataclass(frozen=True)
class DwdStation:
    latitude: float
    longitude: float
    name: str
    station_id: str


REGION_SOURCE_TARGETS = {
    "baden-wurttemberg": RegionSourceTarget(
        latitude=48.7758,
        longitude=9.1829,
        station="STUTTGART",
        water="NECKAR",
    ),
    "bavaria": RegionSourceTarget(
        latitude=48.5745,
        longitude=13.4657,
        station="PASSAU DONAU",
        water="DONAU",
    ),
    "berlin": RegionSourceTarget(
        latitude=52.52,
        longitude=13.405,
        station="BERLIN-CHARLOTTENBURG",
        water="SPREE",
    ),
    "brandenburg": RegionSourceTarget(
        latitude=52.3415,
        longitude=14.5514,
        station="FRANKFURT1 (ODER)",
        water="ODER",
    ),
    "bremen": RegionSourceTarget(
        latitude=53.0793,
        longitude=8.8017,
        station="BREMEN",
        water="WESER",
    ),
    "hamburg": RegionSourceTarget(
        latitude=53.5511,
        longitude=9.9937,
        station="HAMBURG-ST.PAULI",
        water="ELBE",
    ),
    "hesse": RegionSourceTarget(
        latitude=50.1109,
        longitude=8.6821,
        station="FRANKFURT OSTHAFEN",
        water="MAIN",
    ),
    "lower-saxony": RegionSourceTarget(
        latitude=51.4197,
        longitude=9.6506,
        station="HANN.MUENDEN",
        water="WESER",
    ),
    "mecklenburg-vorpommern": RegionSourceTarget(
        latitude=54.0924,
        longitude=12.0991,
        station="ROSTOCK",
        water="WARNOW",
    ),
    "north-rhine-westphalia": RegionSourceTarget(
        latitude=51.4344,
        longitude=6.7623,
        station="DUISBURG-RUHRORT",
        water="RHEIN",
    ),
    "rhineland-palatinate": RegionSourceTarget(
        latitude=49.9929,
        longitude=8.2473,
        station="MAINZ",
        water="RHEIN",
    ),
    "saarland": RegionSourceTarget(
        latitude=49.2402,
        longitude=6.9969,
        station="SAARBRUECKEN",
        water="SAAR",
    ),
    "saxony": RegionSourceTarget(
        latitude=51.0504,
        longitude=13.7373,
        station="DRESDEN",
        water="ELBE",
    ),
    "saxony-anhalt": RegionSourceTarget(
        latitude=52.1205,
        longitude=11.6276,
        station="MAGDEBURG",
        water="ELBE",
    ),
    "schleswig-holstein": RegionSourceTarget(
        latitude=54.3233,
        longitude=10.1228,
        station="LAUENBURG",
        water="ELBE",
    ),
    "thuringia": RegionSourceTarget(
        latitude=50.9848,
        longitude=11.0299,
        station="ERFURT",
        water="GERA",
    ),
}

_DWD_STATION_CACHE: dict[str, list[DwdStation]] = {}


def _dwd_station_index(
    http: requests.Session,
    source_kind: str,
    timeout: float,
) -> list[DwdStation]:
    cached = _DWD_STATION_CACHE.get(source_kind)

    if cached is not None:
        return cached

    url = (
        DWD_TEMPERATURE_STATIONS_URL
        if source_kind == DWD_SOURCE_KIND_TEMPERATURE
        else DWD_PRECIPITATION_STATIONS_URL
    )
    response = http.get(url, timeout=timeout)
    response.raise_for_status()
    stations = _parse_dwd_station_description(response.content.decode("latin-1"))
    _DWD_STATION_CACHE[source_kind] = stations

    return stations


def _parse_dwd_station_description(raw_text: str, *, include_inactive=False) -> list[DwdStation]:
    stations = []
    active_cutoff = int((datetime.now(UTC) - timedelta(days=14)).strftime("%Y%m%d"))

    for line in raw_text.splitlines():
        if not line or line.startswith(("Stations_id", "-----------")):
            continue

        parts = line.split(maxsplit=6)

        if len(parts) < 7:
            continue

        station_id, _, until_date, _, latitude, longitude, remainder = parts

        try:
            if not include_inactive and int(until_date) < active_cutoff:
                continue

            stations.append(
                DwdStation(
                    latitude=float(latitude),
                    longitude=float(longitude),
                    name=remainder[:41].strip(),
                    station_id=station_id,
                )
            )
        except ValueError:
            continue

    return stations


def _fetch_dwd_product_text(
    http: requests.Session,
    url: str,
    product_prefix: str,
    timeout: float,
) -> str:
    response = http.get(url, timeout=timeout)
    response.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        product_names = [
            name
            for name in archive.namelist()
            if name.startswith(product_prefix) and name.endswith(".txt")
        ]

        if not product_names:
            raise SourceFetchError(f"DWD product missing {product_prefix}")

        return archive.read(product_names[0]).decode("latin-1")


def _read_dwd_rows(raw_text: str) -> list[dict[str, str]]:
    rows = []
    reader = csv.DictReader(io.StringIO(raw_text), delimiter=";")

    for row in reader:
        rows.append(
            {
                key.strip(): value.strip()
                for key, value in row.items()
                if key is not None and value is not None
            }
        )

    return rows


def _find_water_level_series(station: Mapping[str, Any]) -> dict[str, Any]:
    timeseries = station.get("timeseries")

    if not isinstance(timeseries, list):
        raise SourceFetchError("station has no timeseries")

    for series in timeseries:
        if isinstance(series, dict) and series.get("shortname") == "W":
            return series

    raise SourceFetchError("station has no W timeseries")


def _parse_dwd_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None

    try:
        return datetime.strptime(value, "%Y%m%d%H").replace(tzinfo=UTC)
    except ValueError:
        return None


def _distance_km(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    radius_km = 6371.0
    delta_latitude = math.radians(latitude_b - latitude_a)
    delta_longitude = math.radians(longitude_b - longitude_a)
    start_latitude = math.radians(latitude_a)
    end_latitude = math.radians(latitude_b)
    haversine = (
        math.sin(delta_latitude / 2) ** 2
        + math.cos(start_latitude)
        * math.cos(end_latitude)
        * math.sin(delta_longitude / 2) ** 2
    )

    return radius_km * 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))
