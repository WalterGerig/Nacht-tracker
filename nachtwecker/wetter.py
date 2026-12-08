"""Stündliche Wetterdaten von Open-Meteo (kostenlos, ohne API-Key)."""

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API_URL = "https://api.open-meteo.com/v1/forecast"

FELDER = [
    "temperature_2m",
    "dew_point_2m",
    "relative_humidity_2m",
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
    "precipitation",
    "wind_speed_10m",
    "visibility",
    "weather_code",
]


def hole_wetter(lat, lon, zeitzone, tage=7, versuche=3):
    """Gibt eine Liste von Stunden zurück: [{"zeit": datetime (UTC), "temperature_2m": ..., ...}]."""
    parameter = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(FELDER),
        "timezone": zeitzone,
        "timeformat": "unixtime",
        "wind_speed_unit": "kmh",
        "forecast_days": tage,
    }
    url = API_URL + "?" + urllib.parse.urlencode(parameter)
    letzter_fehler = None
    for versuch in range(versuche):
        try:
            with urllib.request.urlopen(url, timeout=30) as antwort:
                daten = json.load(antwort)
            return wandle_um(daten)
        except Exception as fehler:  # Netzwerk kann mal wackeln
            letzter_fehler = fehler
            time.sleep(5 * (versuch + 1))
    raise RuntimeError(f"Open-Meteo nicht erreichbar: {letzter_fehler}")


def wandle_um(daten):
    stuendlich = daten["hourly"]
    stunden = []
    for i, ts in enumerate(stuendlich["time"]):
        eintrag = {"zeit": datetime.fromtimestamp(ts, tz=timezone.utc)}
        for feld in FELDER:
            werte = stuendlich.get(feld)
            eintrag[feld] = werte[i] if werte is not None else None
        stunden.append(eintrag)
    return stunden
