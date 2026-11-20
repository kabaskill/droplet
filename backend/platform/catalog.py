"""Stable public source and metric identifiers."""

SOURCES = {
    "pegelonline": {
        "name": "WSV PEGELONLINE",
        "url": "https://pegelonline.wsv.de/webservice/dokuRestapi",
        "license": "DL-DE Zero 2.0",
        "license_url": "https://www.govdata.de/dl-de/zero-2-0",
        "attribution": "Wasserstraßen- und Schifffahrtsverwaltung des Bundes / PEGELONLINE",
        "datasets": ["pegelonline.w", "pegelonline.q"],
    },
    "dwd": {
        "name": "DWD Climate Data Center",
        "url": "https://opendata.dwd.de/climate_environment/CDC/",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Deutscher Wetterdienst (DWD), normalized by Droplet",
        "datasets": ["dwd.hourly_precipitation", "dwd.hourly_temperature"],
    },
    "uba": {
        "name": "UBA Luftdaten",
        "url": "https://luftdaten.umweltbundesamt.de/",
        "license": "DL-DE BY 2.0",
        "license_url": "https://www.govdata.de/dl-de/by-2-0",
        "attribution": "Umweltbundesamt mit Daten der Messnetze der Länder und des Bundes",
        "datasets": ["uba.airquality.v4"],
    },
}

# Label, canonical unit, explanation, aggregation for complete non-overlapping intervals.
METRICS = {
    "water_level": ("River gauge level", "cm", "Height above the local gauge zero.", "range"),
    "discharge": ("River discharge", "m³/s", "Volume of water passing the gauge per second.", "range"),
    "precipitation": ("Precipitation", "mm", "Water accumulated during the stated interval.", "sum"),
    "temperature": ("Air temperature", "°C", "Air temperature measured at 2 metres.", "range"),
    "pm25": ("Fine particles (PM2.5)", "µg/m³", "Hourly mean concentration of fine particles.", "range"),
    "pm10": ("Particles (PM10)", "µg/m³", "Hourly mean concentration of particles.", "range"),
    "no2": ("Nitrogen dioxide", "µg/m³", "Hourly mean nitrogen dioxide concentration.", "range"),
    "o3": ("Ozone", "µg/m³", "Hourly mean ozone concentration.", "range"),
}

POLLUTANTS = {"PM2.5": "pm25", "PM10": "pm10", "NO2": "no2", "O3": "o3"}
