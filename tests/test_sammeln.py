import sys; from pathlib import Path; from datetime import datetime, timezone, timedelta
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sammeln as s
J = datetime(2026, 1, 15, 6, tzinfo=timezone.utc)
Q = lambda n, r, **k: {"name": n, "rubrik": r, "gewicht": 1, **k}
fach, pol, wir = Q("Fach", "versicherung"), Q("P", "politik"), Q("W", "wirtschaft")
def test(name, ist, soll): assert ist == soll, f"{name}: {ist!r} statt {soll!r}"
o = lambda q, t, x="": s.einordnen(q, t, x)
test("VHV", "VHV" in o(fach, "VHV startet neue Police")[1], True)
test("VHV aus Wirtschaft", o(wir, "VHV meldet Rekordjahr")[0], "versicherung")
test("Hannoversche Fach", "VHV" in o(fach, "Hannoversche senkt Beiträge")[1], True)
test("HAZ ist nicht VHV", "VHV" in o(fach, "Hannoversche Allgemeine Zeitung berichtet")[1], False)
test("Hannover Rück ist nicht VHV", "VHV" in o(fach, "Hannover Rück hebt Prognose")[1], False)
test("Vorstand", "Vorstand" in o(fach, "Beispiel AG: Meier wird neuer Vorstand")[1], True)
test("Interview", "Vorstand" in o(fach, "Beispiel-Geschäftsführer: „Die Branche wird sich ändern“")[1], False)
test("GmbH-Urteil", "Vorstand" in o(fach, "BGH entscheidet über entgangenen Gewinn einer GmbH", "Der neue Geschäftsführer klagte")[1], False)
test("Führungswechsel", "Vorstand" in o(fach, "Beispielversicherung vor Führungswechsel zum Jahresende")[1], True)
test("Füllstoff", bool(s.UNWICHTIG.search("Die Bilder des Tages aus Niedersachsen")), True)
test("Vorstand nur erwähnt", "Vorstand" in o(fach, "Kfz-Tarife im Vergleich", "Das sagt der Vorstand")[1], False)
test("Aufsichtsrat keine Regulierung", "Regulierung" in o(fach, "Neuer Aufsichtsrat")[1], False)
test("Sozialversicherung bleibt Politik", o(pol, "Koalition streitet über Krankenversicherung")[0], "politik")
test("Branche aus Politik", o(pol, "Bund plant Pflicht zur Elementarversicherung")[0], "versicherung")
test("Kleinschreibung it", "IT & KI" in o(fach, "Es ist soweit: mit Rabatt")[1], False)
test("Hannover", o(wir, "Messe Hannover baut aus")[0], "hannover")
heise, allg = Q("H", "warnung"), Q("A", "allgemein")
test("Datenleck", o(heise, "Datenleck bei Onlinehändler: Kundendaten im Netz"), ("warnung", ["Datenleck"]))
test("Datenleck aus Politik", o(pol, "Hackerangriff auf Stadtverwaltung")[0], "warnung")
test("Alltagsprodukt", o(heise, "Zero-Day: Google schließt Lücke in Chrome")[1], ["Sicherheitslücke"])
test("Nur für Admins", o(heise, "Schwachstelle in Serversoftware Beispiel"), None)
test("Kein Warnthema", o(heise, "Konferenz beginnt im März"), None)
test("Datenleck bei VHV", o(heise, "Datenleck bei VHV")[0], "versicherung")
test("Wetter", o(allg, "Unwetterwarnung für den Norden"), None)
test("Verkehr", o(Q("N", "hannover"), "A2: Vollsperrung nach Unfall"), None)
test("Sport über Adresse", s.einordnen(allg, "Ein Sieg", "", "https://x.de/sport/1"), None)
test("Gesundheit", o(allg, "Grippewelle beginnt"), ("allgemein", ["Gesundheit"]))
rss = '<?xml version="1.0"?><rss><channel><item><title>A &amp; B</title><link>https://x.de/1</link><description>&lt;p&gt;Hallo &lt;b&gt;Welt&lt;/b&gt;&lt;/p&gt;</description><pubDate>Thu, 15 Jan 2026 05:00:00 GMT</pubDate></item></channel></rss>'.encode()
test("RSS", s.feed_lesen(rss)[0][:3], ("A & B", "https://x.de/1", "Hallo Welt"))
atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title><link href="https://x.de/2"/><updated>2026-01-15T05:00:00Z</updated></entry></feed>'
test("Atom", s.feed_lesen(atom)[0][1], "https://x.de/2")
seite = '<div>News</div><div>14.01.2026</div><h3>Hannoversche erh&ouml;ht Verzinsung</h3><a href="/en/newsroom/news/hannoversche-erhoeht-verzinsung">Button</a><div>12.01.2026</div><h3>Preis für VHV Allgemeine</h3><a href="/en/newsroom/news/preis-fuer-vhv-allgemeine">Button</a>'
v = s.vhv_lesen(seite.encode(), "https://www.vhv-gruppe.de/en/newsroom/press-releases-news")
test("Newsroom", [(a, b.rsplit("/")[-1], d.day) for a, b, _, d in v], [("Hannoversche erhöht Verzinsung", "hannoversche-erhoeht-verzinsung", 14), ("Preis für VHV Allgemeine", "preis-fuer-vhv-allgemeine", 12)])
umgekehrt = '<a href="/newsroom/news/preis-fuer-vhv-allgemeine"><div>12.01.2026</div><h3>Preis für VHV Allgemeine</h3></a>'
test("Newsroom, Link außen", len(s.vhv_lesen(umgekehrt.encode(), "https://www.vhv-gruppe.de/")), 1)
h = lambda n: J - timedelta(hours=n)
gel = [(pol, [("Bundestag beschließt Haushalt für 2026", "https://p.de/1", "", h(2)), ("(S+) Exklusiv", "https://p.de/2", "", h(1)), ("Alt", "https://p.de/3", "", h(50)), ("Bezahlartikel ohne Kennzeichen", "https://p.de/bezahlt", "", h(1))], ""),
       (Q("Z", "politik"), [("Haushalt 2026: Bundestag beschließt Etat", "https://z.de/1", "", h(3))], ""),
       (fach, [("VHV erweitert Angebot", "https://f.de/1", "", h(40)), ("x", "javascript:alert(1)", "", h(1))] + [(f"Versicherer Nummer{i} meldet etwas{i}", f"https://f.de/n{i}", "", h(1)) for i in range(9)], ""),
       (Q("Kaputt", "hannover"), [], "HTTPError")]
arch = {}; d = s.verarbeiten(gel, arch, J, lambda u: "bezahlt" not in u)
test("Bündelung und Bezahlschranke", [(m["titel"], len(m["quellen"])) for m in d["tag"]["politik"]], [("Haushalt 2026: Bundestag beschließt Etat", 2)])
test("Woche enthält Älteres", "Alt" in [m["titel"] for m in d["woche"]["politik"]], True)
test("VHV zuerst", d["tag"]["versicherung"][0]["titel"], "VHV erweitert Angebot")
test("Obergrenze", len(d["tag"]["versicherung"]), 5)
test("Ausfall sichtbar", d["quellen"][0]["name"], "Kaputt")
s.verarbeiten([(pol, [], "x")], arch, J + timedelta(days=20), lambda u: True)
test("Archiv wird geleert", len(arch), 0)
gel = [(pol, [("Kanzler reist nach Paris Gipfel", "https://p.de/bezahlt", "", h(5))], ""), (Q("Z", "politik"), [("Kanzler reist zum Gipfel nach Paris", "https://z.de/9", "", h(3))], "")]
d3 = s.verarbeiten(gel, {}, J, lambda u: "bezahlt" not in u)["tag"]["politik"]
test("Freie Quelle statt Bezahlartikel", [(m["url"], len(m["quellen"])) for m in d3], [("https://z.de/9", 1)])
gel = [(pol, [(t, f"https://p.de/k{i}", "", h(i + 1)) for i, t in enumerate(["Lage in Musterland spitzt sich zu", "Musterland schließt Grenzen", "Gipfel zu Musterland geplant", "Reaktionen auf Musterland", "Partei wählt Spitze"])], "")]
d4 = [m["titel"] for m in s.verarbeiten(gel, {}, J, lambda u: True)["tag"]["politik"]]
test("Großes Thema oben, aber nicht nur", ("Musterland" in d4[0], "Partei wählt Spitze" in d4), (True, True))
print("Alle Tests bestanden")
