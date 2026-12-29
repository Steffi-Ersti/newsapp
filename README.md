# Kurz informiert

Private News-Übersicht: Versicherung (VHV Gruppe zuerst, sofern es Meldungen gibt), Warnungen (Datenlecks und andere Sicherheitsprobleme, sofern es welche gibt), Politik, Wirtschaft, Hannover, Allgemein.

## Einrichten
1. Im Repository unter **Settings > Pages** bei **Source** "GitHub Actions" wählen.
2. Unter **Actions > News aktualisieren** auf **Run workflow** tippen.
3. Die Adresse `https://steffi-ersti.github.io/newsapp/` am Handy öffnen und zum Startbildschirm hinzufügen.

## Betrieb
- Abruf täglich um 7:15 Uhr und nachmittags gegen 16 Uhr (Sommerzeit 17 Uhr). Um 7:30 Uhr kommt die Benachrichtigung, sofern es Meldungen gibt. Startet GitHub den Morgenlauf stark verspätet, kommt sie später.
- Benachrichtigung einrichten: in der App ganz unten. Der Code gehört nur in das Secret `PUSH_CODE`, bei mehreren Geräten ein Code je Zeile.
- Quellen ändern: `quellen.json`. Welche Quelle gerade ausfällt, steht unten in der App.
- Anzahl je Rubrik, Themen und Suchbegriffe: oben in `scripts/sammeln.py`.
- Tests: `python tests/test_sammeln.py`

## Sortierung
Feste Regeln, keine KI. Mehr Punkte bekommt eine Meldung, wenn mehrere Quellen darüber berichten, wenn sie neu ist und wenn sie VHV, Vorstandswechsel oder deine Fachthemen betrifft. Artikel, die als kostenpflichtig gekennzeichnet sind, fallen heraus.
Die App zeigt Überschrift, gekürzten Anreißer und Link. Die Texte gehören den jeweiligen Quellen.
