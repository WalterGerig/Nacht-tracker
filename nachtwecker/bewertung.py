"""Bewertung pro Stunde und pro Nacht für Sterne und Nebel."""

from datetime import datetime, time, timedelta

from . import astro

WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _linear(wert, gut, schlecht):
    """1.0 wenn `wert` gut ist, 0.0 wenn schlecht, dazwischen linear."""
    if wert is None:
        return None
    if gut == schlecht:
        return 1.0 if wert == gut else 0.0
    anteil = (wert - schlecht) / (gut - schlecht)
    return max(0.0, min(1.0, anteil))


def _uhr(dt, tz):
    return dt.astimezone(tz).strftime("%H:%M") if dt else None


def _zahl(x, stellen=1):
    return f"{x:.{stellen}f}".replace(".", ",")


# ---------------------------------------------------------------- Sterne

def sterne_stunde(stunde, mond_hoehe, mond_prozent, cfg):
    wolken = _linear(stunde["cloud_cover"], cfg["bewoelkung_gut"], cfg["bewoelkung_schlecht"])
    if wolken is None:
        wolken = 0.0
    if (stunde["precipitation"] or 0) >= cfg["regen_ab_mm"]:
        wolken = 0.0
    dunst = 1.0
    if (stunde["relative_humidity_2m"] or 0) >= cfg["dunst_feuchte_ab"]:
        dunst = cfg["dunst_faktor"]
    mond = 1.0
    if mond_hoehe > 0 and mond_prozent >= cfg["mond_ignorieren_unter_prozent"]:
        mond = 1.0 - cfg["mond_strafe"] * mond_prozent / 100
    return round(100 * wolken * dunst * mond)


# ---------------------------------------------------------------- Nebel

def nebel_stunde(stunde, cfg):
    t, td = stunde["temperature_2m"], stunde["dew_point_2m"]
    teile = [
        (0.3, _linear(None if t is None or td is None else t - td,
                      cfg["taupunkt_abstand_gut"], cfg["taupunkt_abstand_schlecht"])),
        (0.2, _linear(stunde["relative_humidity_2m"], cfg["feuchte_gut"], cfg["feuchte_schlecht"])),
        (0.2, _linear(stunde["wind_speed_10m"], cfg["wind_gut_kmh"], cfg["wind_schlecht_kmh"])),
        (0.3, _linear(stunde["visibility"], cfg["sicht_gut_m"], cfg["sicht_schlecht_m"])),
    ]
    teile = [(g, w) for g, w in teile if w is not None]  # z. B. fehlende Sichtweite
    if not teile:
        return 0
    wert = sum(g * w for g, w in teile) / sum(g for g, _ in teile)
    if (stunde["precipitation"] or 0) >= cfg["regen_stopp_mm"]:
        wert = 0.0
    score = round(100 * wert)
    if stunde["weather_code"] in (45, 48):  # Wettermodell meldet selbst Nebel
        score = max(score, 90)
    return score


# ---------------------------------------------------------------- Fenster

def bestes_fenster(stunden_scores, gute_stunde_ab, min_stunden):
    """stunden_scores: Liste (zeit, score), zeitlich sortiert.

    Gibt (nacht_score, liste_der_stunden_im_fenster) zurück.
    Das Fenster ist der längste zusammenhängende Block guter Stunden.
    """
    if not stunden_scores:
        return 0, []
    bloecke, aktuell = [], []
    for zeit, score in stunden_scores:
        if score >= gute_stunde_ab and (not aktuell or zeit - aktuell[-1][0] == timedelta(hours=1)):
            aktuell.append((zeit, score))
        else:
            if aktuell:
                bloecke.append(aktuell)
            aktuell = [(zeit, score)] if score >= gute_stunde_ab else []
    if aktuell:
        bloecke.append(aktuell)

    def mittel(block):
        return sum(s for _, s in block) / len(block)

    if not bloecke:
        # Keine wirklich gute Stunde: bestes Fenster mit min_stunden Länge zeigen
        laenge = min(min_stunden, len(stunden_scores))
        kandidaten = [stunden_scores[i:i + laenge] for i in range(len(stunden_scores) - laenge + 1)]
        bester = max(kandidaten, key=mittel)
        return round(mittel(bester)), bester

    bester = max(bloecke, key=lambda b: (len(b) >= min_stunden, len(b) * mittel(b)))
    faktor = min(1.0, len(bester) / min_stunden)
    return round(mittel(bester) * faktor), bester


def _fenster_text(block, tz):
    if not block:
        return None
    start = block[0][0].astimezone(tz)
    ende = (block[-1][0] + timedelta(hours=1)).astimezone(tz)
    return f"{start:%H}–{ende:%H} Uhr"


# ---------------------------------------------------------------- Nacht

def bewerte_nacht(ort, datum, wetter, cfg, tz):
    lat, lon, hoehe = ort["lat"], ort["lon"], ort.get("hoehe_m", 0)
    ereignisse = astro.nacht_ereignisse(lat, lon, datum, tz, hoehe)
    mittag = datetime.combine(datum, time(12), tzinfo=tz)
    nacht_stunden = [s for s in wetter if mittag <= s["zeit"] < mittag + timedelta(days=1)]

    # Sonnen- und Mondstand pro Stunde
    for s in nacht_stunden:
        s["_sonne"] = astro.sonnen_hoehe(lat, lon, s["zeit"], hoehe)
        s["_mond_hoehe"], s["_mond_prozent"] = astro.mond_daten(lat, lon, s["zeit"], hoehe)

    # --- Sterne: nur wirklich dunkle Stunden
    grenze = -18
    if not any(s["_sonne"] <= -18 for s in nacht_stunden):
        grenze = -12  # Hochsommer: keine astronomische Nacht
    sc = cfg["sterne"]
    sterne_scores = [
        (s["zeit"], sterne_stunde(s, s["_mond_hoehe"], s["_mond_prozent"], sc))
        for s in nacht_stunden if s["_sonne"] <= grenze
    ]
    sterne_score, sterne_block = bestes_fenster(sterne_scores, sc["gute_stunde_ab"], sc["min_stunden"])

    # --- Nebel: Sonnenuntergang bis Morgen-Uhrzeit
    nc = cfg["nebel"]
    nebel_ende = datetime.combine(datum + timedelta(days=1), time(nc["ende_uhrzeit"]), tzinfo=tz)
    nebel_start = (ereignisse["sonnenuntergang"] or mittag).replace(minute=0, second=0, microsecond=0)
    nebel_scores = [
        (s["zeit"], nebel_stunde(s, nc))
        for s in nacht_stunden if nebel_start <= s["zeit"] < nebel_ende
    ]
    nebel_score, nebel_block = bestes_fenster(nebel_scores, nc["gute_stunde_ab"], nc["min_stunden"])

    nach_zeit = {s["zeit"]: s for s in nacht_stunden}
    return {
        "datum": datum.isoformat(),
        "datum_text": f"{WOCHENTAGE[datum.weekday()]} {datum.day}.{datum.month}.",
        "ereignisse": {k: (_uhr(v, tz) if isinstance(v, datetime) else v) for k, v in ereignisse.items()},
        "sterne": {
            "score": sterne_score,
            "fenster": _fenster_text(sterne_block, tz),
            "begruendung": _sterne_begruendung(sterne_block, nach_zeit, ereignisse, grenze, tz),
            "stunden": [{"zeit": _uhr(z, tz), "score": sc_} for z, sc_ in sterne_scores],
        },
        "nebel": {
            "score": nebel_score,
            "fenster": _fenster_text(nebel_block, tz),
            "begruendung": _nebel_begruendung(nebel_block, nach_zeit, tz),
            "stunden": [{"zeit": _uhr(z, tz), "score": sc_} for z, sc_ in nebel_scores],
        },
    }


def _sterne_begruendung(block, nach_zeit, ev, grenze, tz):
    if not block:
        return "keine dunklen Stunden"
    teile = []
    wolken = [nach_zeit[z]["cloud_cover"] or 0 for z, _ in block]
    mittel = sum(wolken) / len(wolken)
    if mittel < 10:
        teile.append(f"kaum Wolken (Ø {mittel:.0f} %)")
    else:
        teile.append(f"Wolken Ø {mittel:.0f} %")

    prozent = ev["mond_prozent"]
    if prozent < 15:
        teile.append("kaum Mondlicht")
    else:
        mond = f"Mond {prozent:.0f} %"
        auf, unter = ev["mond_aufgang"], ev["mond_untergang"]
        if auf and unter:
            mond += f", auf {_uhr(auf, tz)}, unter {_uhr(unter, tz)}"
        elif unter:
            mond += f", geht {_uhr(unter, tz)} unter"
        elif auf:
            mond += f", geht {_uhr(auf, tz)} auf"
        elif ev["mond_oben_bei_start"]:
            mond += ", die ganze Nacht am Himmel"
        else:
            mond += ", nachts nicht zu sehen"
        teile.append(mond)

    if grenze == -12:
        teile.append("keine astronomische Nacht (Sommer)")
    elif ev["astro_dunkel_ab"]:
        teile.append(f"dunkel ab {_uhr(ev['astro_dunkel_ab'], tz)}")
    return ", ".join(teile)


def _nebel_begruendung(block, nach_zeit, tz):
    if not block:
        return "keine Daten"
    stunden = [nach_zeit[z] for z, _ in block]

    def mittel(feld):
        werte = [s[feld] for s in stunden if s[feld] is not None]
        return sum(werte) / len(werte) if werte else None

    t, td = mittel("temperature_2m"), mittel("dew_point_2m")
    teile = [f"Feuchte {mittel('relative_humidity_2m'):.0f} %"]
    if t is not None and td is not None:
        teile.append(f"Taupunkt-Abstand {_zahl(t - td)} °C")
    teile.append(f"Wind {mittel('wind_speed_10m'):.0f} km/h")
    sicht = mittel("visibility")
    if sicht is not None:
        teile.append(f"Sicht {sicht / 1000:.1f} km".replace(".", ",") if sicht >= 1000 else f"Sicht {sicht:.0f} m")
    if any(s["weather_code"] in (45, 48) for s in stunden):
        teile.append("Modell meldet Nebel")
    return ", ".join(teile)
