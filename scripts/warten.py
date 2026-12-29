#!/usr/bin/env python3
"""Wartet bis zu einer Uhrzeit deutscher Zeit (Aufruf: warten.py 07:15). Ist sie vorbei, geht es sofort weiter."""
import sys, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

def sekunden(jetzt, uhrzeit, hoechstens=3 * 3600):
    h, m = map(int, uhrzeit.split(":"))
    j = jetzt.astimezone(ZoneInfo("Europe/Berlin"))
    rest = (j.replace(hour=h, minute=m, second=0, microsecond=0) - j).total_seconds()
    return rest if 0 < rest <= hoechstens else 0

if __name__ == "__main__":
    s = sekunden(datetime.now(timezone.utc), sys.argv[1])
    print(f"Warte {s / 60:.0f} Minuten bis {sys.argv[1]} Uhr", flush=True)
    time.sleep(s)
