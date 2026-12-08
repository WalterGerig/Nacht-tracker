"""Push-Nachricht über ntfy (https://ntfy.sh)."""

import json
import urllib.request


def sende(server, topic, titel, text, tags=None, prioritaet=3, klick_url=None):
    nachricht = {
        "topic": topic,
        "title": titel,
        "message": text,
        "tags": tags or [],
        "priority": prioritaet,
    }
    if klick_url:
        nachricht["click"] = klick_url
    anfrage = urllib.request.Request(
        server.rstrip("/"),
        data=json.dumps(nachricht).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(anfrage, timeout=30) as antwort:
        if antwort.status >= 300:
            raise RuntimeError(f"ntfy antwortet mit {antwort.status}")
