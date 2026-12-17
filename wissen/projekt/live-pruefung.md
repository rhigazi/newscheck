---
type: Playbook
title: Live-Prüfmuster
description: Verbindliches Prüfmuster für Live-Szenarien des tester mit aggregator.live_lauf, Exit-Codes, Belegpflichten, S1/S2-Vorlagen und Aufbewahrung bis zur Abnahme.
tags: [projekt, test, live, moli, pruefung]
---

# Zweck und Geltung

Dieses Prüfmuster gilt für alle Live-Szenarien des `tester` in Folgeaufgaben: Jedes Szenario wird mit dem echten Moli-Browser und der echten Zielquelle durchgeführt und mit konkretem realem Ergebnis samt Ablageort dokumentiert.

**Mock-/Fixture-Tests allein sind kein Abnahme-Nachweis.** Unit- und Integrationstests mit Mocks/Fixtures belegen die Logik, ersetzen aber keinen echten Live-Lauf. Abweichende Szenarien (z. B. ein Blockade-Nachweis über einen lokalen Fixture-Server) sind in der Aufgabe ausdrücklich zu benennen.

# Live-Einstieg

Der dokumentierte Einstieg für die Tagesvorschau-Erfassung (A1-Ablauf) ist:

```bash
python3 -m aggregator.live_lauf [--datum YYYY-MM-DD] [--profil PFAD] \
  [--uebersicht-url URL] [--port N] [--moli-bin PFAD]
```

- **Start:** Der Einstieg startet `moli serve --lazy` selbst über `MoliBrowser` (`aggregator/beschaffung.py`; Transport/CDP-Client in `aggregator/moli_browser.py`) und führt die Erfassung ohne manuelle Zwischenschritte aus.
- **Optionen:** `--datum` setzt das Bezugsdatum (`YYYY-MM-DD`); ohne Angabe gilt der Vortag in `Europe/Berlin`. `--profil` überschreibt das persistente Moli-Profil (Standard: `.browser-profile/` im Projektroot), `--uebersicht-url` die Übersichtsseite (Standard: Börse-Stuttgart-Übersicht), `--port` den Moli-Port (Standard: freier Port), `--moli-bin` den Moli-Pfad (Standard: `/root/.local/bin/moli`).
- **Bezugsdatum:** Standard ist der Vortag in `Europe/Berlin` (`bezugsdatum_standard`). Ein explizites `--datum` wird unverändert verwendet; ungültige Datumsangaben brechen mit Exit-Code `2` ab.
- **Ausgabe auf Stdout:** `status=…`, `artikel_url=…`, `laufbericht=…`, je Beleg `beleg_<schlüssel>=…` sowie bei Bedarf `fehler_code=…` und `fehler=…`.

# Exit-Codes

| Exit-Code | Bedeutung |
|---|---|
| `0` | `erfolg` |
| `1` | `nicht_gefunden` oder `fehler`; `daten/laeufe/<datum>/lauf.json` ist vorhanden |
| `2` | Aufruffehler (ungültiges Datum/Argument); Meldung auf stderr, keine Dateien angelegt |
| `3` | `blockiert` (Quelle blockiert; Laufbericht und Blockade-Belege vorhanden) |

# Ablageorte und Belege

Alle Laufzeitbelege sind gitignored (`.gitignore` führt `daten/roh/`, `daten/laeufe/` und `.browser-profile/`):

| Pfad | Inhalt |
|---|---|
| `daten/roh/<datum>/uebersicht.html` | Roh-HTML der Übersichtsseite |
| `daten/roh/<datum>/artikel.html` | Roh-HTML der Artikelseite |
| `daten/roh/<datum>/artikel.txt` | extrahierter Artikeltext |
| `daten/roh/<datum>/artikel.png` | Screenshot der Artikelseite (Erfolgs-Screenshot) |
| `daten/roh/<datum>/blockade_uebersicht.png` | Blockade-Screenshot der Übersicht |
| `daten/roh/<datum>/blockade_artikel.png` | Blockade-Screenshot der Artikelseite |
| `daten/laeufe/<datum>/lauf.json` | Laufbericht mit Status, Artikel-URL, Bezugsdatum, Abrufzeitpunkt, Belegpfaden und Fehlercode |
| `.browser-profile/` | persistentes Moli-Profil (gitignored) |

**Belegmindestumfang im Erfolgsfall:** `uebersicht.html`, `artikel.html`, `artikel.txt`, `artikel.png` (gültiges PNG, > 0 Bytes) und `lauf.json` mit `status: "erfolg"` sowie allen vier Rohpfaden unter `belege`. Fehlt `artikel.png` bzw. schlägt der Screenshot fehl, gilt der Lauf als `fehler` mit `fehler_code: "screenshot_fehler"` und nicht als Erfolg.

**Belegmindestumfang bei Blockade:** `uebersicht.html`, `blockade_uebersicht.png` (bei Blockade der Übersicht) bzw. `artikel.html`, `blockade_artikel.png` (bei Blockade des Artikels) und `lauf.json` mit `status: "blockiert"` und `fehler_code` (z. B. `http_403`, `cloudflare_marker`). Es gibt keinen `artikel.txt` und keine Wiederholungs-/Umgehungsschleife.

**Belegmindestumfang bei `nicht_gefunden`:** `uebersicht.html` und `lauf.json` mit `status: "nicht_gefunden"`; Exit-Code `1`.

# Pflichten je `tester`-Szenario

1. Das Szenario mit konkretem realem Ergebnis dokumentieren (Befehl, Exit-Code, Status, tatsächliche URL/Pfade, bestanden/nicht bestanden) — keine Erwartungswerte als Ergebnis.
2. Den Ablageort aller erzeugten Belege nennen, mindestens den Pfad unter `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json`.
3. Die Belege bis zur Abnahme aufbewahren; sie nicht löschen oder überschreiben. Für weitere Szenarien ein eigenes Bezugsdatum verwenden, damit vorherige Belege erhalten bleiben.
4. Bei einer Blockade der echten Seite den realen Befund dokumentieren; keine Umgehungsversuche.

# S1/S2-Vorlage

## S1 — Live-Erfolg (A1-Ablauf)

- **Befehl:** `python3 -m aggregator.live_lauf --datum <Vortag YYYY-MM-DD>` (oder ohne `--datum`, dann Vortag in `Europe/Berlin`).
- **Erwartetes reales Ergebnis:** Exit-Code `0`; `status=erfolg`; absolute Börse-Stuttgart-Artikel-URL; `laufbericht=daten/laeufe/<datum>/lauf.json`; alle vier Rohbelege inkl. `artikel.png` (gültiges PNG, > 0 Bytes) vorhanden; `lauf.json` enthält `status: "erfolg"`, `artikel_url`, `abgerufen_am` mit Berlin-Offset und `belege`.
- **Ablageort:** `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json` (gitignored, bis zur Abnahme aufbewahren).

```markdown
### S1 — Live-Erfolg (<Aufgabe/Datum>)
- Datum: YYYY-MM-DD
- Befehl: `python3 -m aggregator.live_lauf --datum YYYY-MM-DD`
- Exit-Code: 0
- Bezugsdatum: YYYY-MM-DD | Status: erfolg
- Artikel-URL: https://www.boerse-stuttgart.de/…
- Belege: `daten/roh/<datum>/uebersicht.html`, `artikel.html`, `artikel.txt`, `artikel.png`
- Screenshot: `daten/roh/<datum>/artikel.png` (<Bytes>, PNG-Signatur geprüft)
- Auszug `artikel.txt`: …
- Auszug `lauf.json`: …
- Ergebnis: bestanden / nicht bestanden
```

## S2 — Blockade/Nachweis sauberer Abbruch

- **Vorbereitung:** Lokaler Blockade-Server auf `127.0.0.1:8765`, der jede Anfrage mit HTTP `403` und dem Cloudflare-Fixture `aggregator/tests/fixtures/boerse_stuttgart/blockade_cloudflare.html` beantwortet (Python-Standardbibliothek; kein Eingriff in die Produktions-URL):

```bash
python3 -c '
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
html = Path("aggregator/tests/fixtures/boerse_stuttgart/blockade_cloudflare.html").read_bytes()
class Blockade(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(403)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)
    def log_message(self, *args):
        pass
HTTPServer(("127.0.0.1", 8765), Blockade).serve_forever()
'
```

- **Befehl:** `python3 -m aggregator.live_lauf --datum <S2-Datum> --uebersicht-url http://127.0.0.1:8765/blockade` mit eigenem Bezugsdatum (z. B. Vortag minus ein Tag), damit die S1-Belege unter `daten/roh/<Vortag>/` unverändert bleiben.
- **Erwartetes reales Ergebnis:** Exit-Code `3`; Prozess endet innerhalb des Timeouts ohne Wiederholungs-/Umgehungsschleife; `lauf.json` mit `status: "blockiert"` und `fehler_code` (`http_403` oder `cloudflare_marker`); `uebersicht.html` und `blockade_uebersicht.png` (gültiges PNG, > 0 Bytes) vorhanden; kein `artikel.html` und kein `artikel.txt`.
- **Ablageort:** `daten/roh/<S2-Datum>/blockade_uebersicht.png`, `daten/roh/<S2-Datum>/uebersicht.html`, `daten/laeufe/<S2-Datum>/lauf.json`.

```markdown
### S2 — Blockade/Nachweis sauberer Abbruch (<Aufgabe/Datum>)
- Datum: YYYY-MM-DD
- Befehl: `python3 -m aggregator.live_lauf --datum <S2-Datum> --uebersicht-url http://127.0.0.1:8765/blockade`
- Exit-Code: 3
- Bezugsdatum: YYYY-MM-DD | Status: blockiert | fehler_code: http_403 / cloudflare_marker
- Belege: `daten/roh/<S2-Datum>/uebersicht.html`, `blockade_uebersicht.png`; `daten/laeufe/<S2-Datum>/lauf.json`
- Dauer/Beendigungsverhalten: …
- Ergebnis: bestanden / nicht bestanden
```

# Aufbewahrung bis zur Abnahme

Die Belege unter `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json` sowie das Profil `.browser-profile/` sind gitignored und damit nicht Teil des Commits. Sie bleiben bis zur Abnahme durch die Projektleitung auf der Platte erhalten und werden nicht von Hand bearbeitet. Neue Läufe nutzen eigene Bezugsdatum-Ordner, damit einmal erzeugte Nachweise unverändert nachvollziehbar bleiben.
