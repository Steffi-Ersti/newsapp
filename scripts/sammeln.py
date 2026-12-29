#!/usr/bin/env python3
"""Sammelt Meldungen aus quellen.json, sortiert sie und schreibt data/news.json.
Braucht nur Python 3.11+, keine Zusatzpakete und keine Zugangsschlüssel."""
import concurrent.futures as cf, hashlib, html, json, re, sys, urllib.parse, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
UA = "NewsUeberblick/1.0 (private Leseapp)"
RUBRIKEN = ["versicherung", "warnung", "politik", "wirtschaft", "hannover", "allgemein"]
TAG = {"versicherung": 5, "warnung": 3, "politik": 3, "wirtschaft": 3, "hannover": 3, "allgemein": 3}
WOCHE = {"versicherung": 12, "warnung": 6, "politik": 6, "wirtschaft": 6, "hannover": 6, "allgemein": 6}
STUNDEN = {"versicherung": 48, "warnung": 48, "hannover": 36}          # sonst 24
AUFHEBEN_TAGE = 8

I = re.I
VHV = re.compile(r"\bVHV\b|\bHannoversche[nr]? (?:Leben|Lebensversicherung|Versicherung)|\bVAV Versicherung|\bWAVE Management\b")
# "Hannoversche" allein ist nur in der Fachpresse eindeutig
VHV_FACH = re.compile(r"\bHannoversche[nr]?\b(?! (?:Allgemeine Zeitung|Volksbank|Verkehrs|Stra|Land|Werk|Messe|Rück|Kassen|Unternehm|Fach|Makler|Büro))")
VERS = re.compile(r"versicher|assekuran|insur|\bGDV\b|\bEIOPA\b|\bPKV\b|Solvency|Solvabilit|Altersvorsorge|Allianz (?:SE|Leben|Vers)|\bErgo\b|Munich Re|Hannover Rück|Talanx|\bHDI\b", I)
# Sozialversicherung ist kein Branchenthema
KEINE = re.compile(r"(?:arbeitslosen|sozial|renten|pflege|kranken)versicher(?!\w*(?:er\b|ern\b|ungskonzern))|versichert(?:e|en)? (?:er|sie|dass)|eidesstattlich", I)
AMT = re.compile(r"vorst[aä]nd|aufsichtsr[aä]t|\b(?:CEO|CFO|CIO|COO|CTO|CRO|CDO)\b|vorstandschef|geschäftsführ|board of (?:directors|supervisors)|chairperson", I)
WECHSEL = re.compile(r"\bwird\b|verl[aä]ss|\bberuf(?:t|en)\b|bestell|ernenn|ernannt|nachfolg|folgt auf|übernimmt|wechsel|scheid|ausgeschieden|tritt|rückt|neue[rnsm]?\b (?:\S+ )?(?:vorst|aufsichts|geschäftsf|c[efiotrd]o\b|chef)|abschied|\bgeht\b|appoint|elect|zieht .* ein|verstärkt|verlängert", I)
PERSONALIE = re.compile(r"führungswechsel|vorstandswechsel|chefwechsel|personalie|neue[rs]? (?:\S+[- ])?(?:chef|vorstand|vorständin|ceo)|(?:vorstands|aufsichtsrats)(?:vorsitz|chef).{0,60}(?:nachfolg|wechsel|abschied)", I)
THEMEN = {
  "Leben & Vorsorge": re.compile(r"lebensversicher|altersvorsorge|riester|rürup|überschussbeteiligung|laufende verzinsung|deklaration|garantiezins|höchstrechnungszins|frühstart-?rente|altersvorsorgedepot|berufsunfähig|risikoleben|\bbAV\b|betriebliche altersv|rentenversicherung", I),
  "IT & KI": re.compile(r"\bKI\b|künstliche intelligenz|\bAI\b|\bSaaS\b|cloud|digitalis|insurtech|software|kernsystem|bestandssystem|bestandsführung|\bDORA\b|cyber|\bIT\b|plattform|msg life|Guidewire|Faktor Zehn|adesso", 0),
  "Regulierung": re.compile(r"bafin|eiopa|solvency|solvabilit|regulier|aufsicht(?!sr)|\bIDD\b|\bVAG\b|\bBGH\b|gesetz|provisionsverbot|stresstest", I),
  "Markt & Zahlen": re.compile(r"fusion|übernahme|zusammenschluss|verschmelz|halbjahr|quartal|geschäftsjahr|bilanz|beitragseinnahmen|gewinn(?:sprung|einbruch|rückgang|prognose|ziel)|jahresüberschuss|\brating|schaden-kosten|combined ratio|bestandsübertrag|marktanteil", I),
}
BEZAHLT = re.compile(r"^\s*\(?(?:S\+|Z\+|F\+|SZ Plus|Abo|H\+|Plus)\)?[\s:|]|\((?:S\+|Z\+|F\+|Abo|Plus)\)|SPIEGEL\+|/plus/|[?&]premium", I)
UNWICHTIG = re.compile(r"liveblog|livestream|podcast|quiz|horoskop|gewinnspiel|\bvideo:|tagesschau in 100|wettervorhersage|lottozahlen|sendung vom|bilder des tages|das war in der region|\bund tipps\b|: tipps|, wie man|rezept|^anzeige\b|advertorial", I)
# Warnungen: nur, was Privatleute betrifft. Lücken und Störungen zählen nur bei verbreiteten Produkten.
ALLTAG = re.compile(r"whatsapp|signal\b|telegram|instagram|facebook|tiktok|iphone|ipad|\bios\b|macos|\bapple\b|android|samsung|pixel|windows|microsoft|outlook|office|chrome|firefox|\bedge\b|google|gmail|gmx|web\.de|paypal|klarna|amazon|ebay|fritz.?box|telekom|vodafone|\bo2\b|router|bluetooth|onlinebanking|sparkasse|postbank|\bdhl\b|deutsche bahn|passwort|zoom\b|teams\b|chatgpt|github|npm\b", I)
WARNUNG = [
  ("Datenleck", re.compile(r"daten-?(?:leck|panne|diebstahl|abfluss|klau|raub)|(?:kunden|nutzer|patienten|bank|zugangs)daten\b.*(?:gestohlen|abgeflossen|erbeutet|geleakt|kopiert|offen|im (?:netz|darknet))|daten (?:von|aus)\b.*(?:gestohlen|abgeflossen|erbeutet|geleakt)|\bleak\b|(?:cyber|hacker)-?(?:angriff|attacke)|ransomware", I), None),
  ("Betrug", re.compile(r"phishing|smishing|quishing|betrugsmasche|fake-?shop|betrüger|online-?betrug|schadsoftware|banking-?trojaner|abzocke", I), None),
  ("Sicherheitslücke", re.compile(r"sicherheitslücke|schwachstelle|sicherheitsleck|zero-?day|notfall-?(?:update|patch)|sicherheits-?(?:update|patch)", I), ALLTAG),
  ("Rückruf", re.compile(r"\brückruf|produktwarnung|lebensmittelwarnung", I), None),
]
GESUND = re.compile(r"grippe|corona|infektion|impf|krankenkasse|arznei|medikament|patient|krankenh|gesundheit", I)
TECHNIK = re.compile(r"\bKI\b|künstliche intelligenz|chatgpt|störung|totalausfall", I)
# Bewusst nicht in der App: Sport, Kultur, Promis, Börsenkurse, Wetter, Verkehr
RAUS_URL = re.compile(r"sportschau|/sport/|/kultur/|/unterhaltung/|/panorama/leute|/leute/|/boerse/|marktbericht|/wetter/|/verkehr/", I)
RAUS = re.compile(r"bundesliga|champions league|\bDFB\b|hannover 96|torjäger|weltcup|olympi|\bDAX\b|börsentag|wall street|unwetterwarn|wetterdienst|glatteis|straßenglätte|\bstaus?\b|vollsperrung|zugausfäll|bahnstreik|warnstreik im nahverkehr|\bwetter\b|wind und regen|schneefall", I)
STOPP = set("der die das den dem des ein eine einer eines einem einen und oder in im an am auf aus bei mit nach von vom vor zu zum zur für über unter gegen ohne ist sind war wird werden hat haben will soll sollen kann nicht noch nur auch als wie was wer sich so es er sie mehr neue neuer neues neuen durch um bis dass".split())


class Text(HTMLParser):
    def __init__(s): super().__init__(); s.t = []; s.aus = 0
    def handle_starttag(s, tag, a): s.aus += tag in ("script", "style")
    def handle_endtag(s, tag): s.aus -= tag in ("script", "style") and s.aus > 0
    def handle_data(s, d):
        if not s.aus: s.t.append(d)

def klartext(x):
    if not x: return ""
    p = Text(); p.feed(html.unescape(x) if "&lt;" in x else x); p.close()
    return re.sub(r"\s+", " ", " ".join(p.t)).strip()

def kuerzen(t, n=170):
    t = re.sub(r"\s*(?:\[…\]|\[\.\.\.\]|\.\.\.|… ?weiterlesen.*|The post .* appeared first.*|Der Beitrag .* erschien zuerst.*)$", "", t).strip()
    if len(t) <= n: return t
    satz = re.match(r"^(.{60,%d}[.!?])(?=\s)" % n, t)
    return satz.group(1) if satz else t[:n].rsplit(" ", 1)[0].rstrip(",;:–-") + " …"

_robots = {}
def erlaubt(url):
    host = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(r, timeout=10) as a: rp.parse(a.read(300000).decode("utf-8", "replace").splitlines())
        except Exception: rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch(UA, url)

def holen(url, grenze=4_000_000):
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"): raise ValueError("ungültige Adresse")
    if not erlaubt(url): raise PermissionError("Abruf laut robots.txt nicht erlaubt")
    r = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/html;q=0.8, */*;q=0.5", "Accept-Language": "de"})
    with urllib.request.urlopen(r, timeout=20) as a: return a.read(grenze)

def datum(s):
    s = (s or "").strip()
    if not s: return None
    try: d = parsedate_to_datetime(s)
    except Exception:
        try: d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError: return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)

def feed_lesen(roh):
    if b"<!ENTITY" in roh[:5000]: raise ValueError("Feed mit Entitäten abgelehnt")
    wurzel, aus = ET.fromstring(roh.lstrip()), []
    name = lambda e: e.tag.rsplit("}", 1)[-1].lower()
    for e in wurzel.iter():
        if name(e) not in ("item", "entry"): continue
        f, link = {}, ""
        for k in e:
            n = name(k)
            if n == "link":
                if k.get("href"):
                    if k.get("rel", "alternate") == "alternate": link = k.get("href")
                else: link = link or (k.text or "").strip()
            elif n not in f: f[n] = "".join(k.itertext())
        aus.append((klartext(f.get("title")), link, klartext(f.get("description") or f.get("summary") or ""),
                    datum(f.get("pubdate") or f.get("published") or f.get("date") or f.get("updated"))))
    return aus

class Links(HTMLParser):
    """Newsroom der VHV: Datum (TT.MM.JJJJ) steht vor Überschrift und Link."""
    def __init__(s, basis): super().__init__(); s.b, s.d, s.ue, s.h, s.aus = basis, None, "", False, {}
    def handle_starttag(s, tag, a):
        if tag in ("h1", "h2", "h3", "h4"): s.h, s.ue = True, ""
        if tag == "a": s.eintrag(dict(a).get("href") or "")
    def eintrag(s, href):
        m = re.search(r"/newsroom/news/([\w%-]+)/?$", href.split("?")[0])
        if m: s.aus.setdefault(m[1], {"url": urllib.parse.urljoin(s.b, href), "d": None, "t": ""}); s.jetzt = s.aus[m[1]]; s.fuell()
    def fuell(s):
        j = getattr(s, "jetzt", None)
        if j:
            j["d"] = j["d"] or s.d; j["t"] = j["t"] or s.ue.strip()
    def handle_endtag(s, tag):
        if tag in ("h1", "h2", "h3", "h4"): s.h = False
    def handle_data(s, x):
        if s.h: s.ue += x
        m = re.search(r"\b(\d{2})\.(\d{2})\.(\d{4})\b", x)
        if m:
            s.d = datetime(int(m[3]), int(m[2]), int(m[1]), 8, tzinfo=timezone.utc)

def passt(slug, titel):
    """Gehört die Überschrift wirklich zu diesem Link? Vergleich über die Wörter der Adresse."""
    w = lambda x: set(re.findall(r"[a-z]{4,}", x.lower().translate(str.maketrans({"ä":"ae","ö":"oe","ü":"ue","ß":"ss"}))))
    a, b = w(slug), w(titel)
    return bool(a & b) and len(a & b) >= min(2, len(a))

def vhv_lesen(roh, basis):
    text = roh.decode("utf-8", "replace")
    p = Links(basis); p.feed(text); aus = []
    heads = [klartext(h) for h in re.findall(r"<h[1-6][^>]*>(.*?)</h[1-6]>", text, re.S | I)]
    # Datum zu jeder Überschrift: das letzte Datum davor
    vor = {}
    for m in re.finditer(r"<h[1-6][^>]*>(.*?)</h[1-6]>", text, re.S | I):
        ds = re.findall(r"\b(\d{2})\.(\d{2})\.(\d{4})\b", text[:m.start()])
        if ds: vor.setdefault(klartext(m[1]), datetime(int(ds[-1][2]), int(ds[-1][1]), int(ds[-1][0]), 8, tzinfo=timezone.utc))
    for slug, e in p.aus.items():
        t = next((h for h in heads if passt(slug, h)), "")
        if t and t in vor: aus.append((t, e["url"], "", vor[t]))
    if not aus: raise ValueError("Seitenaufbau nicht erkannt")
    return aus

def feed_suchen(seite):
    text = holen(seite).decode("utf-8", "replace")
    for tag in re.findall(r"<link\b[^>]*>", text, I):
        if re.search(r"application/(?:rss|atom)\+xml", tag, I) and not re.search(r"comment|kommentar", tag, I):
            m = re.search(r"href=[\"']([^\"']+)", tag, I)
            if m: yield urllib.parse.urljoin(seite, html.unescape(m[1]))

def quelle_lesen(q):
    fehler = ""
    def versuche():
        yield from q["feeds"]
        if q.get("seite"): yield from feed_suchen(q["seite"])
    try:
        for url in versuche():
            try:
                roh = holen(url)
                e = vhv_lesen(roh, url) if q.get("art") == "vhv" else feed_lesen(roh)
                if e: return q, e, ""
                fehler = "Feed ist leer"
            except Exception as x: fehler = f"{type(x).__name__}: {x}"[:140]
    except Exception as x: fehler = fehler or f"{type(x).__name__}: {x}"[:140]
    return q, [], fehler or "Kein Feed gefunden"

def einordnen(q, titel, teaser, url=""):
    """Liefert Rubrik und Themen. None = nicht aufnehmen."""
    text, rub = f"{titel} {teaser}", q["rubrik"]
    fach = rub == "versicherung"
    vhv = bool(VHV.search(text) or (fach and VHV_FACH.search(text)) or q.get("art") == "vhv")
    branche = bool(VERS.search(KEINE.sub(" ", text)))
    if fach and q.get("nur_treffer") and not (branche or vhv): return None
    if rub == "hannover" and q.get("nur_treffer") and not re.search(r"\bHannover", text): return None
    if vhv or (not fach and VERS.search(KEINE.sub(" ", titel))): rub = "versicherung"
    elif not fach and re.search(r"\bHannover(?:s|aner\w*)?\b", titel): rub = "hannover"
    if rub != "versicherung":
        warn = [n for n, r, nur in WARNUNG if r.search(titel) and (not nur or nur.search(text))]
        if warn: return "warnung", warn
        if q["rubrik"] == "warnung" or RAUS.search(titel) or RAUS_URL.search(url): return None
    themen = []
    if rub == "allgemein": themen = [n for n, r in (("Gesundheit", GESUND), ("Technik & KI", TECHNIK)) if r.search(titel)]
    if rub == "versicherung":
        if vhv: themen.append("VHV")
        if PERSONALIE.search(titel) or (AMT.search(titel) and WECHSEL.search(titel) and not re.search(r"[:?] ?[„\"»]", titel)): themen.append("Vorstand")
        themen += [n for n, r in THEMEN.items() if r.search(text)]
    return rub, themen

def woerter(t):
    return {w[:7] for w in re.findall(r"[a-zäöüß0-9]{3,}", t.lower()) if w not in STOPP}

def aehnlich(a, b):
    g = len(a & b)
    return g >= 3 and g / min(len(a), len(b)) >= .5

def punkte(m, jetzt, halbwert):
    alter = max(0, (jetzt - datum(m["zeit"])).total_seconds() / 3600)
    p = m["gewicht"] + 2.5 * (len(m["quellen"]) - 1)
    t = m["themen"]
    p += 100 * ("VHV" in t) + 5 * ("Vorstand" in t) + 4 * ("Datenleck" in t) + 1.5 * min(2, len([x for x in t if x not in ("VHV", "Vorstand")]))
    return p - alter / halbwert

ALLERWELT = set("Deutschland Deutsche Deutscher Berlin Jahr Jahre Jahren Menschen Prozent Euro Millionen Milliarden Bund Land Länder Regierung Bundesregierung Polizei Politik Wirtschaft Statistik Politiker Präsident Minister Zukunft Bericht Studie Kritik Ende Start Beginn Erneut Experte Wegen Nach Neue Neuer Mehr Diese Dieser Keine Viele Heute Silvester Weihnachten Winter Unternehmen Verkauf".split())
def stichwoerter(t):
    return {w for w in re.findall(r"[A-ZÄÖÜ][A-Za-zäöüßÄÖÜ]{3,}", t.replace("-", " ")) if w not in ALLERWELT}

def gewichtige_themen(ms, jetzt):
    """Wie oft kommt ein Stichwort in den letzten 36 Stunden in den allgemeinen Nachrichten vor?"""
    z = {}
    for m in ms:
        if m["rubrik"] in ("politik", "wirtschaft", "allgemein") and jetzt - datum(m["zeit"]) < timedelta(hours=36):
            for w in stichwoerter(m["titel"]): z[w] = z.get(w, 0) + 1
    return z

def reihen(k, rub, jetzt, halbwert, themen):
    """Beste zuerst. Ein großes Thema zählt mehr, füllt aber nicht die ganze Rubrik."""
    rest, oft, quellen = list(k), {}, {}
    def wert(g):
        p = punkte(g, jetzt, halbwert)
        if rub in ("politik", "wirtschaft", "allgemein"):
            w = stichwoerter(g["titel"]); p += min(5, .7 * max([themen.get(x, 1) - 1 for x in w] or [0]))
            p -= 4 * max([oft.get(x, 0) for x in w] or [0])
        if rub == "hannover": p += 2 * bool(re.search(r"\bHannover", g["titel"] + g["teaser"]))
        return p - (.8 * quellen.get(g["quelle"], 0) if rub == "versicherung" else 0)
    while rest:
        g = max(rest, key=wert); rest.remove(g); yield g
        quellen[g["quelle"]] = quellen.get(g["quelle"], 0) + 1
        for x in stichwoerter(g["titel"]): oft[x] = oft.get(x, 0) + 1

def buendeln(ms):
    """Gleiche Geschichte aus mehreren Quellen wird eine Meldung."""
    gruppen = []
    for m in sorted(ms, key=lambda m: (-m["gewicht"], m["zeit"])):
        w = woerter(m["titel"])
        for g in gruppen:
            if aehnlich(w, g["_w"]) and abs((datum(m["zeit"]) - datum(g["zeit"])).total_seconds()) < 72 * 3600:
                if m["quelle"] not in [x["name"] for x in g["quellen"]]: g["quellen"].append({"name": m["quelle"], "url": m["url"]})
                g["themen"] = list(dict.fromkeys(g["themen"] + m["themen"]))
                if m["rubrik"] == "versicherung" or (g["rubrik"] == "allgemein"): g["rubrik"] = m["rubrik"]
                g["teaser"] = g["teaser"] or m["teaser"]
                break
        else: gruppen.append({**m, "_w": w, "themen": list(m["themen"]), "quellen": [{"name": m["quelle"], "url": m["url"]}]})
    return gruppen

def kennung(url): return hashlib.sha1(url.split("?")[0].split("#")[0].encode()).hexdigest()[:12]

def frei(url):
    """False nur, wenn der Artikel sich selbst als kostenpflichtig auszeichnet (schema.org)."""
    try: return not re.search(rb'isAccessibleForFree\\?"\s*:\s*\\?"?\s*false', holen(url, 1_500_000), I)
    except Exception: return True

def auswahl(gruppen, jetzt, grenzen, fenster, halbwert, pruefen, archiv):
    aus, themen = {}, gewichtige_themen(archiv.values(), jetzt)
    for r in RUBRIKEN:
        k = [g for g in gruppen if g["rubrik"] == r and jetzt - datum(g["zeit"]) <= timedelta(hours=fenster(r))]
        liste = []
        for g in reihen(k, r, jetzt, halbwert, themen):
            if len(liste) >= grenzen[r] and "VHV" not in g["themen"]: break
            offen = []
            for q in g["quellen"]:                       # nur frei lesbare Fassungen behalten
                a = archiv.get(kennung(q["url"]), {})
                if a.get("frei") is None: a["frei"] = pruefen(q["url"])
                if a["frei"]: offen.append((q, a))
            if not offen: continue
            q, a = offen[0]
            g.update(quellen=[x for x, _ in offen], url=q["url"], titel=a.get("titel", g["titel"]), teaser=a.get("teaser") or "")
            liste.append({k2: g[k2] for k2 in ("id", "titel", "teaser", "url", "zeit", "themen", "quellen")})
        aus[r] = liste
    return aus

def verarbeiten(gelesen, archiv, jetzt, pruefen=frei):
    status = {}
    for q, eintraege, fehler in gelesen:
        s = status.setdefault(q["name"], {"name": q["name"], "ok": False, "fehler": ""})
        s["ok"] |= not fehler; s["fehler"] = s["fehler"] or fehler
        for titel, url, teaser, zeit in eintraege:
            if not titel or not re.match(r"https?://", url or "") or not zeit: continue
            if zeit > jetzt + timedelta(hours=2) or jetzt - zeit > timedelta(days=AUFHEBEN_TAGE): continue
            if BEZAHLT.search(titel) or BEZAHLT.search(url) or UNWICHTIG.search(titel): continue
            o = einordnen(q, titel, teaser, url)
            if not o: continue
            i = kennung(url)
            alt = archiv.get(i, {})
            if alt and RUBRIKEN.index(alt["rubrik"]) < RUBRIKEN.index(o[0]): continue
            if alt: zeit = min(zeit, datum(alt["zeit"]))   # manche Feeds setzen die Uhrzeit bei jedem Abruf neu
            titel = re.sub(r"^([^:–]{3,45}) - (?=\S)", r"\1: ", titel)
            archiv[i] = {"id": i, "titel": titel, "teaser": kuerzen(teaser), "url": url, "zeit": min(zeit, jetzt).isoformat(timespec="minutes"),
                         "rubrik": o[0], "themen": o[1], "quelle": q["name"], "gewicht": q["gewicht"], "frei": alt.get("frei")}
    for i, m in list(archiv.items()):
        if jetzt - datum(m["zeit"]) > timedelta(days=AUFHEBEN_TAGE): del archiv[i]
    g = buendeln(archiv.values())
    return {"stand": jetzt.isoformat(timespec="minutes"),
            "tag": auswahl(g, jetzt, TAG, lambda r: STUNDEN.get(r, 24), 8, pruefen, archiv),
            "woche": auswahl(g, jetzt, WOCHE, lambda r: 168, 72, pruefen, archiv),
            "quellen": sorted(status.values(), key=lambda s: (s["ok"], s["name"]))}

def main():
    quellen = json.loads((WURZEL / "quellen.json").read_text("utf-8"))["quellen"]
    ap = WURZEL / "data" / "archiv.json"
    archiv = json.loads(ap.read_text("utf-8")) if ap.exists() else {}
    with cf.ThreadPoolExecutor(8) as p: gelesen = list(p.map(quelle_lesen, quellen))
    for q, e, f in gelesen: print(f"{'ok    ' if not f else 'FEHLER'} {q['name']} ({q['rubrik']}): {len(e)} Einträge {f}")
    if not any(e for _, e, _ in gelesen): sys.exit("Keine Quelle erreichbar, alter Stand bleibt erhalten.")
    d = verarbeiten(gelesen, archiv, datetime.now(timezone.utc))
    (WURZEL / "data").mkdir(exist_ok=True)
    ap.write_text(json.dumps(archiv, ensure_ascii=False, indent=0), "utf-8")
    (WURZEL / "data" / "news.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    print({r: len(x) for r, x in d["tag"].items()})

if __name__ == "__main__": main()
