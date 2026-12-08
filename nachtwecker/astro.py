"""Sonne und Mond, lokal berechnet mit der Bibliothek ephem."""

import math
from datetime import datetime, time, timedelta, timezone

import ephem


def _beobachter(lat, lon, hoehe_m=0):
    obs = ephem.Observer()
    obs.lat = str(lat)
    obs.lon = str(lon)
    obs.elevation = hoehe_m or 0
    return obs


def _utc_naiv(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _aus_ephem(datum):
    return datum.datetime().replace(tzinfo=timezone.utc)


def sonnen_hoehe(lat, lon, dt, hoehe_m=0):
    obs = _beobachter(lat, lon, hoehe_m)
    obs.date = _utc_naiv(dt)
    sonne = ephem.Sun(obs)
    return math.degrees(sonne.alt)


def mond_daten(lat, lon, dt, hoehe_m=0):
    """Gibt (Höhe in Grad, beleuchteter Anteil in Prozent) zurück."""
    obs = _beobachter(lat, lon, hoehe_m)
    obs.date = _utc_naiv(dt)
    mond = ephem.Moon(obs)
    return math.degrees(mond.alt), float(mond.phase)


def _naechstes(obs, koerper, start, ende, art, horizont="0", mitte=False):
    """Nächster Auf-/Untergang zwischen start und ende, sonst None."""
    obs.date = _utc_naiv(start)
    obs.horizon = horizont
    try:
        if art == "auf":
            d = obs.next_rising(koerper, use_center=mitte)
        else:
            d = obs.next_setting(koerper, use_center=mitte)
    except (ephem.AlwaysUpError, ephem.NeverUpError):
        return None
    zeit = _aus_ephem(d)
    return zeit if start <= zeit <= ende else None


def nacht_ereignisse(lat, lon, datum, tz, hoehe_m=0):
    """Ereignisse der Nacht, die am Abend von `datum` beginnt (lokales Datum)."""
    mittag = datetime.combine(datum, time(12), tzinfo=tz)
    naechster_mittag = mittag + timedelta(days=1)
    obs = _beobachter(lat, lon, hoehe_m)
    obs.pressure = 0  # Refraktion steckt schon im Horizont -0:34

    sonne = ephem.Sun()
    untergang = _naechstes(obs, sonne, mittag, naechster_mittag, "unter", "-0:34")
    aufgang = _naechstes(obs, sonne, mittag, naechster_mittag, "auf", "-0:34")
    astro_ende = _naechstes(obs, sonne, mittag, naechster_mittag, "unter", "-18", mitte=True)
    astro_beginn = _naechstes(obs, sonne, mittag, naechster_mittag, "auf", "-18", mitte=True)
    nautisch_ende = _naechstes(obs, sonne, mittag, naechster_mittag, "unter", "-12", mitte=True)
    nautisch_beginn = _naechstes(obs, sonne, mittag, naechster_mittag, "auf", "-12", mitte=True)

    nacht_start = untergang or mittag
    nacht_ende = aufgang or naechster_mittag
    mond = ephem.Moon()
    mond_auf = _naechstes(obs, mond, nacht_start, nacht_ende, "auf", "-0:34")
    mond_unter = _naechstes(obs, mond, nacht_start, nacht_ende, "unter", "-0:34")

    mitternacht = nacht_start + (nacht_ende - nacht_start) / 2
    _, mond_prozent = mond_daten(lat, lon, mitternacht, hoehe_m)
    mond_hoehe_start, _ = mond_daten(lat, lon, nacht_start, hoehe_m)

    return {
        "sonnenuntergang": untergang,
        "sonnenaufgang": aufgang,
        "astro_dunkel_ab": astro_ende,
        "astro_dunkel_bis": astro_beginn,
        "nautisch_dunkel_ab": nautisch_ende,
        "nautisch_dunkel_bis": nautisch_beginn,
        "mond_aufgang": mond_auf,
        "mond_untergang": mond_unter,
        "mond_prozent": round(mond_prozent),
        "mond_oben_bei_start": mond_hoehe_start > 0,
    }
