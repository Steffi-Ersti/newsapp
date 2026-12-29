#!/usr/bin/env python3
"""Schickt die Morgenmeldung an die App. Der Code aus der App steht im GitHub-Secret PUSH_CODE.
Gibt den Code und die Geräteadresse nie aus, weil die Protokolle öffentlich sind."""
import base64, json, os, sys
from pathlib import Path

def text(d):
    """Titel und Text aus den Meldungen von heute, None wenn es nichts gibt."""
    t = d["tag"]; alle = [m for r in t.values() for m in r]
    if not alle: return None
    vhv = [m for m in t["versicherung"] if "VHV" in m["themen"]]
    vorn = vhv + t.get("warnung", [])[:1] + [m for m in t["versicherung"] if m not in vhv][:1] + t["politik"][:1] + t["wirtschaft"][:1] + alle
    titel = list(dict.fromkeys(m["titel"] for m in vorn))[:3]
    n = len(alle)
    return {"title": f"{n} neue Meldungen" if n > 1 else "1 neue Meldung", "body": "\n".join("• " + (x if len(x) <= 90 else x[:88].rsplit(" ", 1)[0] + " …") for x in titel)}

def codes(roh):
    for z in roh.split():
        d = json.loads(base64.urlsafe_b64decode(z + "=" * (-len(z) % 4)))
        if not d["s"]["endpoint"].startswith("https://"): raise ValueError
        yield d["k"], d["s"]

def main(test=False):
    roh = os.environ.get("PUSH_CODE", "").strip()
    if not roh: print("Noch kein PUSH_CODE hinterlegt, keine Benachrichtigung."); return 0
    n = {"title": "Test erfolgreich", "body": "Ab jetzt kommt morgens um 7:30 Uhr deine Übersicht."} if test else \
        text(json.loads((Path(__file__).parent.parent / "data/news.json").read_text("utf-8")))
    if not n: print("Keine neuen Meldungen, keine Benachrichtigung."); return 0
    try: ziele = list(codes(roh))
    except Exception: print("::error::PUSH_CODE ist unvollständig. Bitte in der App neu erzeugen und komplett einfügen."); return 1
    from pywebpush import webpush, WebPushException
    fehler = 0
    for k, abo in ziele:
        try: webpush(abo, json.dumps(n), vapid_private_key=k, vapid_claims={"sub": "https://steffi-ersti.github.io"}, ttl=4 * 3600, timeout=20); print("Benachrichtigung gesendet.")
        except WebPushException as x:
            c = x.response.status_code if x.response is not None else "?"; fehler = 1
            print(f"::error::Senden fehlgeschlagen (Status {c})." + (" Das Abo ist abgelaufen, bitte in der App neu einrichten." if c in (403, 404, 410) else ""))
        except Exception as x: fehler = 1; print(f"::error::Senden fehlgeschlagen ({type(x).__name__}).")
    return fehler

if __name__ == "__main__": sys.exit(main("--test" in sys.argv))
