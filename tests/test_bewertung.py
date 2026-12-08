"""Tests mit künstlichen Wetterdaten (ohne Internet)."""

import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from nachtwecker import bewertung

CFG = json.loads((Path(__file__).parent.parent / "config.json").read_text(encoding="utf-8"))
TZ = ZoneInfo("Europe/Berlin")
ORT = CFG["orte"][0]


def kuenstliches_wetter(start, tage=3, **werte):
    basis = {
        "temperature_2m": 2.0, "dew_point_2m": -4.0, "relative_humidity_2m": 65,
        "cloud_cover": 5, "cloud_cover_low": 0, "cloud_cover_mid": 0, "cloud_cover_high": 5,
        "precipitation": 0.0, "wind_speed_10m": 8.0, "visibility": 30000, "weather_code": 0,
    }
    basis.update(werte)
    t0 = datetime.combine(start, datetime.min.time(), tzinfo=TZ).astimezone(timezone.utc)
    return [dict(basis, zeit=t0 + timedelta(hours=i)) for i in range(24 * tage)]


class TestBewertung(unittest.TestCase):
    def test_klare_neumondnacht_ist_gut(self):
        tag = date(2026, 12, 9)  # kurz vor Neumond
        n = bewertung.bewerte_nacht(ORT, tag, kuenstliches_wetter(tag), CFG, TZ)
        print("\n", n["sterne"])
        self.assertGreaterEqual(n["sterne"]["score"], 85)
        self.assertLess(n["nebel"]["score"], 30)

    def test_bewoelkt_ist_schlecht(self):
        tag = date(2026, 12, 9)
        n = bewertung.bewerte_nacht(ORT, tag, kuenstliches_wetter(tag, cloud_cover=90), CFG, TZ)
        self.assertLess(n["sterne"]["score"], 10)

    def test_vollmond_drueckt_score(self):
        tag = date(2026, 12, 23)  # nahe Vollmond
        n = bewertung.bewerte_nacht(ORT, tag, kuenstliches_wetter(tag), CFG, TZ)
        print("\n", n["sterne"]["score"], n["sterne"]["begruendung"])
        self.assertLess(n["sterne"]["score"], 60)

    def test_nebelnacht(self):
        tag = date(2026, 12, 9)
        w = kuenstliches_wetter(tag, temperature_2m=1.0, dew_point_2m=0.6, relative_humidity_2m=98,
                                wind_speed_10m=3, visibility=400, cloud_cover=100, cloud_cover_low=100)
        n = bewertung.bewerte_nacht(ORT, tag, w, CFG, TZ)
        print("\n", n["nebel"]["score"], n["nebel"]["fenster"], n["nebel"]["begruendung"])
        self.assertGreaterEqual(n["nebel"]["score"], 90)
        self.assertLess(n["sterne"]["score"], 10)

    def test_sommer_ohne_astronomische_nacht(self):
        tag = date(2026, 6, 21)
        n = bewertung.bewerte_nacht(ORT, tag, kuenstliches_wetter(tag), CFG, TZ)
        self.assertIn("keine astronomische Nacht", n["sterne"]["begruendung"])

    def test_fenster_nur_teilweise_klar(self):
        tag = date(2026, 12, 9)
        w = kuenstliches_wetter(tag, cloud_cover=95)
        for s in w:
            lokal = s["zeit"].astimezone(TZ)
            if lokal.date() == date(2026, 12, 10) and 1 <= lokal.hour < 5:
                s["cloud_cover"] = 0
        n = bewertung.bewerte_nacht(ORT, tag, w, CFG, TZ)
        self.assertEqual(n["sterne"]["fenster"], "01–05 Uhr")

    def test_bestes_fenster_bevorzugt_laengeren_block(self):
        t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        h = timedelta(hours=1)
        scores = [(t, 95), (t + h, 10), (t + 2 * h, 70), (t + 3 * h, 75), (t + 4 * h, 80)]
        score, block = bewertung.bestes_fenster(scores, 60, 2)
        self.assertEqual(len(block), 3)
        self.assertEqual(score, 75)


if __name__ == "__main__":
    unittest.main()
