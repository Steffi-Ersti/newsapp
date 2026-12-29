"""Verschlüsselt eine Nachricht wie im Betrieb und entschlüsselt sie wie das Handy."""
import base64, contextlib, io, json, os, sys
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import benachrichtigen as b, warten as w, http_ece
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization as z
u = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=").decode()
pub = lambda k: k.public_key().public_bytes(z.Encoding.X962, z.PublicFormat.UncompressedPoint)
geraet, vapid, auth = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
code = u(json.dumps({"k": u(vapid.private_numbers().private_value.to_bytes(32, "big")), "s": {"endpoint": "https://push.example/abc", "keys": {"p256dh": u(pub(geraet)), "auth": u(auth)}}}).encode())
os.environ["PUSH_CODE"] = code
def still(**k):
    with contextlib.redirect_stdout(io.StringIO()): return b.main(**k)
def senden(status=201, **k):
    with mock.patch("requests.post") as p:
        p.return_value = mock.Mock(status_code=status, reason="", text=""); r = still(**k); return r, p
r, p = senden(test=True)
assert r == 0
klar = http_ece.decrypt(p.call_args.kwargs["data"], private_key=geraet, auth_secret=auth, version="aes128gcm")
assert json.loads(klar)["title"] == "Test erfolgreich"
kopf = {k.lower(): v for k, v in p.call_args.kwargs["headers"].items()}
assert u(pub(vapid)) in kopf["authorization"], "falscher Schlüssel"
assert senden(410, test=True)[0] == 1
os.environ["PUSH_CODE"] = code[:50]; assert still(test=True) == 1
os.environ["PUSH_CODE"] = ""; assert still() == 0
m = lambda t, *th: {"titel": t, "themen": list(th)}
leer = {r: [] for r in ("versicherung", "warnung", "politik", "wirtschaft", "hannover", "allgemein")}
assert b.text({"tag": leer}) is None
t = b.text({"tag": {**leer, "versicherung": [m("V1"), m("VHV-Meldung", "VHV")], "politik": [m("P1")]}})
assert t == {"title": "3 neue Meldungen", "body": "• VHV-Meldung\n• V1\n• P1"}, t
d = lambda *a: datetime(*a, tzinfo=timezone.utc)
assert w.sekunden(d(2026, 1, 15, 5, 30), "07:30") == 3600      # Winterzeit
assert w.sekunden(d(2026, 7, 15, 4, 30), "07:30") == 3600      # Sommerzeit
assert w.sekunden(d(2026, 1, 15, 7, 0), "07:30") == 0          # verspätet: sofort
print("Push-Tests bestanden")
