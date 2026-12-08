# Klare-Nacht-Wecker 🌌🌫️

Prüft jeden Tag gegen 15 Uhr, ob **heute oder morgen Nacht** gut für
**Sternenfotos** oder **Nebelfotos** wird, und schickt dann eine Push-Nachricht
über [ntfy](https://ntfy.sh) aufs Handy. Ist keine gute Nacht in Sicht, kommt nichts.

- Wetter: [Open-Meteo](https://open-meteo.com) (kostenlos, kein API-Key)
- Sonne, Dämmerung und Mond: lokal berechnet mit `ephem`
- Läuft per GitHub Actions (`.github/workflows/nachtwecker.yml`)
- Ergebnis der nächsten 5 Nächte landet in `data/vorhersage.json` (für die spätere Web-App)

## Einstellungen: `config.json`

| Wert | Bedeutung |
|---|---|
| `orte` | Liste deiner Orte: `name`, `lat`, `lon`, `hoehe_m`, `sterne_melden`, `nebel_melden` |
| `benachrichtigung.ab_score` | Ab diesem Score (0–100) gibt es eine Nachricht |
| `benachrichtigung.naechte` | Wie viele Nächte geprüft werden (2 = heute + morgen) |
| `sterne.bewoelkung_gut` / `_schlecht` | Bis hier volle Punkte / ab hier 0 Punkte (in %) |
| `sterne.mond_strafe` | Wie stark ein Mond über dem Horizont abzieht (0.6 = Vollmond −60 %) |
| `sterne.mond_ignorieren_unter_prozent` | Schmale Sichel wird ignoriert |
| `nebel.ende_uhrzeit` | Nebelfenster geht vom Sonnenuntergang bis zu dieser Uhrzeit morgens |
| `nebel.*_gut` / `*_schlecht` | Grenzwerte für Taupunkt-Abstand, Feuchte, Wind, Sichtweite |
| `*.gute_stunde_ab` | Ab diesem Stunden-Score zählt eine Stunde zum „besten Fenster“ |
| `*.min_stunden` | So lang sollte das Fenster mindestens sein, sonst gibt's Abzug |

## So wird bewertet

**Sterne** (nur Stunden, in denen die Sonne mehr als 18° unter dem Horizont steht;
im Hochsommer gibt es das in Plauen nicht, dann gelten 12°):
Wolken-Punkte × Mond-Abzug (nur wenn der Mond über dem Horizont steht) × Dunst-Abzug.
Regen = 0 Punkte.

**Nebel** (Sonnenuntergang bis 8 Uhr): gewichteter Mittelwert aus
Taupunkt-Abstand (30 %), Luftfeuchte (20 %), Wind (20 %) und Sichtweite (30 %).
Meldet das Wettermodell selbst Nebel, gibt es mindestens 90 Punkte.

Der **Nacht-Score** ist der Durchschnitt des längsten zusammenhängenden Blocks guter Stunden.

## Lokal ausprobieren

```bash
pip install -r requirements.txt
python -m nachtwecker --trocken         # nur anzeigen
NTFY_TOPIC=dein-topic python -m nachtwecker --test   # Testnachricht
python -m unittest discover -s tests -t .
```
