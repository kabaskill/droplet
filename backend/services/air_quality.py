"""UBA v4 hourly observations only. JSON times are fixed CET (UBA API PDF §3).
No model, forecast, threshold reconstruction or city-wide assessment.
"""
from datetime import UTC, datetime, timedelta, timezone
from backend.services.environment_contracts import finite

BASE_URL = "https://luftdaten.umweltbundesamt.de/api/air-data/v4"
PRODUCT = "uba.airquality.v4"
CET = timezone(timedelta(hours=1))
COMPONENTS = {1: "PM10", 9: "PM2.5", 5: "NO2", 3: "O3"}


def source_time(value):
    # UBA JSON uses MEZ year-round, unlike the CSV export.
    if isinstance(value, str) and value.endswith(" 24:00:00"):
        # UBA labels the last hour's end with the date of the observation.
        midnight = datetime.strptime(value, "%Y-%m-%d 24:00:00").replace(tzinfo=CET)
        return midnight.astimezone(UTC) + timedelta(days=1)
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CET).astimezone(UTC)


def parse_stations(payload, now):
    fields = payload.get("indices", [])
    required = {"station id", "station name", "station longitude", "station latitude",
                "station setting name", "station type name", "station active to"}
    if not required.issubset(fields) or not isinstance(payload.get("data"), dict):
        raise ValueError("uba_station_schema")
    result = {}
    for key, values in payload["data"].items():
        row = dict(zip(fields, values))
        if str(row.get("station id")) != key:
            raise ValueError("uba_station_identity")
        until = row["station active to"]
        if until and until < now.astimezone(CET).date().isoformat():
            continue
        lon, lat = float(row["station longitude"]), float(row["station latitude"])
        if not (-180 <= finite(lon) <= 180 and -90 <= finite(lat) <= 90):
            raise ValueError("uba_station_coordinates")
        result[key] = dict(id=key, name=row["station name"], longitude=lon, latitude=lat,
            setting=row["station setting name"], stationType=row["station type name"],
            code=row.get("station code"), original=row)
    if not result:
        raise ValueError("uba_empty_catalogue")
    return result


def parse_observations(payload, stations, now):
    if not isinstance(payload.get("data"), dict):
        raise ValueError("uba_measurement_schema")
    rows, rejected = [], []
    for station_id, hours in payload["data"].items():
        if station_id not in stations:
            continue
        if not isinstance(hours, dict):
            raise ValueError("uba_hour_schema")
        for start, values in hours.items():
            try:
                begin, end = source_time(start), source_time(values[0])
                if end - begin != timedelta(hours=1) or end > now + timedelta(minutes=5):
                    raise ValueError("uba_invalid_window")
                if end < now - timedelta(hours=72):
                    continue
                index, incomplete = values[1:3]
                if type(index) is not int or index not in range(5) or incomplete not in (0, 1):
                    raise ValueError("uba_invalid_assessment")
                components = [v for v in values[3:] if isinstance(v, list) and v[0] in COMPONENTS]
                ids = [v[0] for v in components]
                if len(ids) != len(set(ids)):
                    raise ValueError("uba_duplicate_component")
                for component in components:
                    try:
                        value = finite(component[1])
                        if value < 0 or type(component[2]) is not int or component[2] not in range(5):
                            raise ValueError("uba_invalid_component")
                        rows.append(dict(station=stations[station_id], pollutant=COMPONENTS[component[0]],
                            value=value, start=begin, end=end, index=index,
                            componentIndex=component[2], incomplete=bool(incomplete),
                            # The bounded hourly product does not provide a final-validation flag.
                            quality="provisional", original={"start": start, "values": values},
                            sourceUrl=BASE_URL + "/airquality/json?station=" + station_id
                                + "&date_from=" + start[:10] + "&date_to=" + start[:10]
                                + "&time_from=1&time_to=24"))
                    except (ValueError, TypeError, IndexError):
                        rejected.append("uba_invalid_component")
            except (ValueError, TypeError, IndexError):
                rejected.append("uba_invalid_hour")
    return rows, rejected
