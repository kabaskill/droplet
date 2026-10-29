# Recorded checkpoint-4 source samples

Captured from public upstream responses on 29 October 2026 around 22:00 Europe/Berlin. Tests use a fixed UTC clock and never fetch these sources. Edge cases are copies transformed in memory; they never enter the app database.

- `pegelonline.json`: the unmodified PASSAU DONAU and HOFKIRCHEN station objects selected from [the PEGELONLINE station catalogue](https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json?includeTimeseries=true&includeCurrentMeasurement=true&includeCharacteristicValues=true). W is timestamped 22:00 +01:00; HOFKIRCHEN Q is 21:45 +01:00. Fields and flags remain provider data. Source: PEGELONLINE / WSV, under the reuse terms linked in the [source register](../../../../docs/environmental-source-register.md).
- `dwd-temperature.txt`: header and last 50 data rows extracted from [DWD's Fürstenzell (05856) recent hourly temperature ZIP](https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/air_temperature/recent/stundenwerte_TU_05856_akt.zip). Latest row: 2026-10-28 23:00 UTC, TT_TU 8.5 °C, QN_9 1. Extraction is a subset, not a full archive. The parser selects the latest 48-hour span.
- `dwd-station.json`: selected station ID, name and coordinates from the accompanying DWD station metadata, serialized for deterministic tests.

Deutscher Wetterdienst (DWD), [CC BY 4.0](https://opendata.dwd.de/climate_environment/CDC/Nutzungsbedingungen_German.pdf). The fixture changes are extraction and serialization only; the test module explicitly labels synthetic modifications. Product semantics and attribution are described in [measured water/weather](../../../../docs/measured-water-weather.md).
