"""Klare-Nacht-Wecker: prüft Sterne- und Nebelnächte und schickt bei Bedarf eine Push-Nachricht.

Aufruf:
    python -m nachtwecker              # prüfen, Datei schreiben, ggf. Nachricht schicken
    python -m nachtwecker --test       # schickt immer eine Nachricht (zum Ausprobieren)
    python -m nachtwecker --trocken    # schickt nichts, zeigt nur an
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import benachrichtigung, bewertung, wetter

WURZEL = Path(__file__).resolve().parent.parent


def nacht_name(index, eintrag):
    if index == 0:
        return f"Heute Nacht ({eintrag['datum_text']})"
    if index == 1:
        return f"Morgen Nacht ({eintrag['datum_text']})"
    return eintrag["datum_text"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Klare-Nacht-Wecker")
    parser.add_argument("--config", default=WURZEL / "config.json", type=Path)
    parser.add_argument("--ausgabe", default=WURZEL / "data" / "vorhersage.json", type=Path)
    parser.add_argument("--test", action="store_true", help="Nachricht immer senden")
    parser.add_argument("--trocken", action="store_true", help="keine Nachricht senden")
    args = parser.parse_args(argv)

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg.get("zeitzone", "Europe/Berlin"))
    heute = datetime.now(tz).date()
    anzahl = max(cfg.get("vorhersage_naechte", 5), cfg["benachrichtigung"]["naechte"])
    ab_score = cfg["benachrichtigung"]["ab_score"]
    melde_naechte = cfg["benachrichtigung"]["naechte"]

    ergebnis = {
        "erstellt": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "orte": [],
    }
    meldungen = []
    for ort in cfg["orte"]:
        stunden = wetter.hole_wetter(ort["lat"], ort["lon"], str(tz), tage=min(16, anzahl + 2))
        naechte = []
        for i in range(anzahl):
            datum = heute + timedelta(days=i)
            naechte.append(bewertung.bewerte_nacht(ort, datum, stunden, cfg, tz))
        ergebnis["orte"].append({"name": ort["name"], "lat": ort["lat"], "lon": ort["lon"], "naechte": naechte})

        for i, n in enumerate(naechte[:melde_naechte]):
            for art, schalter, symbol in (("sterne", "sterne_melden", "✨ Sterne"), ("nebel", "nebel_melden", "🌫️ Nebel")):
                info = n[art]
                print(f"{ort['name']:15} {n['datum_text']:10} {art:6} {info['score']:3}  {info['fenster'] or '-':12} {info['begruendung']}")
                if ort.get(schalter, True) and info["score"] >= ab_score:
                    meldungen.append(
                        f"{symbol} {info['score']} – {ort['name']}, {nacht_name(i, n)}\n"
                        f"   {info['fenster']}: {info['begruendung']}"
                    )

    args.ausgabe.parent.mkdir(parents=True, exist_ok=True)
    args.ausgabe.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if args.trocken:
        print("\n(Trockenlauf – keine Nachricht)\n" + ("\n".join(meldungen) or "nichts zu melden"))
        return 0

    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("Fehler: NTFY_TOPIC ist nicht gesetzt.", file=sys.stderr)
        return 1
    server = cfg.get("ntfy_server", "https://ntfy.sh")
    app_url = cfg.get("app_url")

    if meldungen:
        benachrichtigung.sende(server, topic, "Gute Fotonacht in Sicht!", "\n\n".join(meldungen),
                               tags=["night_with_stars"], prioritaet=4, klick_url=app_url)
        print(f"Nachricht gesendet ({len(meldungen)} Treffer).")
    elif args.test:
        benachrichtigung.sende(server, topic, "Nachtwecker-Test",
                               "Die Verbindung klappt! Aktuell ist aber keine gute Nacht in Sicht.",
                               tags=["white_check_mark"], klick_url=app_url)
        print("Testnachricht gesendet.")
    else:
        print("Keine gute Nacht in Sicht – keine Nachricht.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
