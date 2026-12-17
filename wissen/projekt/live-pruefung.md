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

# Beschaffungseinstieg: `recherche_lauf` (Option c)

Der Beschaffungs- und Browser-Einstieg für den erweiterten Live-Nachweis:

```bash
python3 -m aggregator.recherche_lauf [--datum YYYY-MM-DD] [--profil PFAD] \
  [--uebersicht-url URL] [--port N] [--moli-bin PFAD] \
  [--max-klicks N] [--timeout S]
```

- **Start:** `MoliPagingBrowser` (`aggregator/recherche_browser.py`) startet `moli serve` über `MoliServeTransport` mit persistentem Profil und führt die hydratisierte Suche samt Rückwärtsblättern ohne manuelle Zwischenschritte aus.
- **Optionen:** `--datum` setzt das Bezugsdatum (`YYYY-MM-DD`; Standard Vortag in `Europe/Berlin`), `--profil` das Moli-Profil (Standard `.browser-profile/`), `--uebersicht-url` die Übersichtsseite (Standard Börse-Stuttgart), `--port` den Moli-Port (Standard freier Port), `--moli-bin` den Moli-Pfad (Standard `/root/.local/bin/moli`), `--max-klicks` die maximale Klickzahl (Standard `40`), `--timeout` das Gesamt-Timeout in Sekunden (Standard `180`).
- **Default-Datum:** Vortag in `Europe/Berlin` (`bezugsdatum_standard`); ein explizites `--datum` wird unverändert verwendet; ungültige Argumente brechen mit Exit-Code `2` ab (Meldung auf stderr, keine Dateien).
- **Ausgabe auf Stdout:** `status=…`, `artikel_url=…`, `klicks=…`, `laufbericht=…`, je Beleg `beleg_<schlüssel>=…` sowie bei Bedarf `fehler_code=…` und `fehler=…`.
- **Exit-Codes:** wie in der Tabelle unten (`0`/`1`/`2`/`3`).

`aggregator/live_lauf.py` bleibt für den Ein-Seiten-Pfad und T28–T30 unverändert; `recherche_lauf` ist der zusätzliche Einstieg für Agent und `tester` (S2 über `--uebersicht-url`).

# Autonomes Rückwärtsblättern und Hydration

- **Layout/Hydration:** `MoliPagingBrowser` nutzt `moli serve` mit `layout="mock"` (kein Layout-Flag). Nur dort hydratisiert der Bereich „Finanznachrichten“ real (Befund 2026-12-17: 10 dpa-Einträge, `aria-busy=0`); mit `--lazy`/`--realtime` blieben in Proben `aria-busy=true`-Skeletons. Der bestehende `live_lauf`-Pfad bleibt Default `"lazy"` für Screenshots.
- **Warten:** Ein JS-Prädikat prüft, dass keine `[aria-busy="true"]`-Skeletons mehr vorhanden sind und Nachrichten-Links gerendert wurden; das Warten ist auf `--timeout` (Default 180 s) begrenzt. Bei Timeout endet der Lauf sauber als `fehler`/`hydration_timeout` mit Belegen — kein Layout-Wechsel-Loop.
- **Treffer und Klicks:** `finde_tagesvorschau` erkennt auch ausgeschriebene deutsche Monatsnamen. Ohne Treffer aktiviert der Ablauf ausschließlich sichtbare, aktive Elemente „Weitere Finanznachrichten“ per DOM-Aktivierung (`el.click()` erst nach Sichtbarkeits-/Aktiv-Prüfung; `Input.dispatchMouseEvent` wird von Moli-CDP nicht unterstützt), wartet auf neue Einträge und wiederholt bis zum Treffer oder einer Abbruchgrenze: `max_klicks` (Default 40), Gesamt-Timeout, fehlender/deaktivierter Button (`kein_weiterer_button`), unveränderte Einträge (`keine_neuen_eintraege`) oder `max_klicks_erreicht`. Nach dem Fund wird nicht weitergeblättert.
- **Einmaliger Filter:** Wenn die Standardliste nicht hydriert oder erschöpft ist, wird höchstens einmal der sichtbare Filter „Termine“ geklickt; einen zweiten Filterversuch gibt es nicht.
- **Screenshot:** Der Artikel-Screenshot wird erst nach dem Schließen der Paging-Serve-Sitzung (Profil-Lock) über `moli fetch --lazy -d screenshot --profile-dir <profil> <url>` erzeugt — echter Moli-Browser, kein HTTP-/Fixture-Fallback.
- **Klickprotokoll:** `daten/roh/<datum>/uebersicht_klicks.json` enthält `bezugsdatum`, `klicks`, `eintraege`, `filter_versuch`, `hydration`, `layout`, `max_klicks`, `timeout_s` und `protokoll` (Hydration-, Filter-, Klick- und Stopp-Ereignisse).
- **Abbruch:** Kein HTTP-/`curl`-Fallback, kein Fixture-Ersatz im Live-Pfad, kein Retry-/Umgehungs-Loop; eine Blockade beendet den Lauf sofort (0 Klicks).

# End-to-End-Einstieg: `e2e_lauf` (Option c)

```bash
python3 -m aggregator.e2e_lauf [--datum YYYY-MM-DD] [--termin-datum YYYY-MM-DD] \
  [--quelle ID] [--mit-agent]
```

- **Pipeline:** liest `daten/roh/<datum>/artikel.txt` und `daten/laeufe/<datum>/lauf.json` aus der Beschaffung, leitet `termin_datum` aus der Artikelüberschrift ab (Override `--termin-datum`), führt A2 `parse_tagesvorschau` → A3 `recherchiere_termine` → A4 `schreibe_wochendateien` aus und schreibt `daten/laeufe/<datum>/e2e.json` sowie die passende Wochendatei. A2/A3/A4/A6 werden nur genutzt, nicht geändert.
- **Recherche:** Der Standard-Runner ist `KeinErgebnisRunner` — er liefert `nicht_gefunden` mit Hinweis und erfindet keine Ergebnisse oder Quellen. Für den Akzeptanznachweis ist ein Runner injizierbar (Test T83 belegt `veroeffentlicht` mit offizieller Quelle bis in die Wochendatei).
- **Wochendateien/Archiv:** `montag.txt` … `samstag.txt` im Projektroot (Kalendertag des Termins, Sonntag → `samstag.txt`); der Altbestand wird vor dem Schreiben unter `daten/archiv/wochendateien/<lauf_id>/<dateiname>` archiviert.
- **`--mit-agent`:** startet zuerst `news-browser` über `aggregator.opencode_runner`; die Pipeline läuft danach außerhalb des Agenten (der Agent schreibt keine Wochendateien). Protokolle: `auftrag.json`, `opencode_events.jsonl`, `agent_antwort.txt` unter `daten/laeufe/<datum>/`. Nur bei Agent-Erfolg wird weitergemacht.
- **Ausgabe auf Stdout:** `status=… datum=… termin_datum=… terminanzahl=… recherchiert=… nicht_gefunden=… schreibziele=… laufbericht=… e2e_bericht=… fehler=…`.
- **Exit-Codes:** `0` = erfolg, `3` = blockiert, `1` = alle anderen Status (inkl. `fehler`/`nicht_gefunden`, mit `e2e.json`), `2` = Aufruffehler (keine Dateien).

# OpenCode-Live-Verfahren (Hy4 flash)

- **Modellwahl verbindlich:** `opencode-go/hy4-flash` (Hy4 flash) für den Hauptagenten, alle Subagenten und den Live-Lauf; gesetzt in `opencode.jsonc` (`"model": "opencode-go/hy4-flash"`) und im Frontmatter von `.opencode/agents/news-browser.md` (`model: opencode-go/hy4-flash`). Der Live-E2E (`e2e_lauf --mit-agent`) übergibt `--model opencode-go/hy4-flash` explizit über den A9-eigenen `prozess_start`-Wrapper an `opencode run`; `aggregator/opencode_runner.py` (A6) bleibt unverändert.
- **Nicht-interaktiver Aufrufvertrag:**

```bash
opencode run --standalone --agent news-browser --format json --auto \
  --title "Newscheck <datum>" --file daten/laeufe/<datum>/auftrag.json "<prompt>"
```

  (gebaut über `aggregator.opencode_runner`; optional `--session <ID>`; bei expliziter Modellangabe `--model opencode-go/hy4-flash`). `--standalone` isoliert den Lauf, `--format json` liefert Events, `--auto` genehmigt nur per Berechtigung Erlaubtes.
- **Protokolle unter `daten/laeufe/<datum>/`:** `opencode_events.jsonl` (JSON-Events inkl. `sessionID`, `text`, `step_finish`), `agent_antwort.txt` (nicht-leere Antwort), `auftrag.json` (Datum, Belegpfad, Agent, Prompt). Der Live-Nachweis nennt Session-ID und Exit-Code `0` des Runner-Aufrufs.
- **Agentenrechte (fail-closed):** Schreiben nur unter `daten/roh/**` und `daten/laeufe/**`; Denies für `**`, Code, `wissen/**`, `.git/**`, `git *`, `rm *`, Subagenten, `webfetch`, `websearch`. Shell-Allow für `/root/.local/bin/moli *`, `python3 -m aggregator.live_lauf *`, `python3 -m aggregator.browser *` (A5-Recht, bleibt) und additiv `python3 -m aggregator.recherche_lauf *`. Der Agent schreibt keine Wochendateien/Code/Git/Wissen; `e2e_lauf --mit-agent` läuft außerhalb des Agenten.

# Exit-Codes

Die Abbildung gilt für `live_lauf`, `recherche_lauf` und `e2e_lauf` (jeweils Status → Exit-Code); ein Aufruffehler (ungültiges Datum/Argument) liefert `2` und legt keine Dateien an.

| Exit-Code | Bedeutung |
|---|---|
| `0` | `erfolg` |
| `1` | `nicht_gefunden` oder `fehler`; `daten/laeufe/<datum>/lauf.json` ist vorhanden |
| `2` | Aufruffehler (ungültiges Datum/Argument); Meldung auf stderr, keine Dateien angelegt |
| `3` | `blockiert` (Quelle blockiert; Laufbericht und Blockade-Belege vorhanden) |

Bei `e2e_lauf` werden alle Status außer `erfolg` und `blockiert` mit Exit `1` abgebildet; `e2e.json` ist dann vorhanden. Ein Aufruffehler (`2`) erzeugt keine Dateien.

# Ablageorte und Belege

Alle Laufzeitbelege sind gitignored (`.gitignore` führt `daten/roh/`, `daten/laeufe/`, `daten/archiv/` und `.browser-profile/`); die Wochendateien im Projektroot sind bewusst versioniert:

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
| `daten/roh/<datum>/uebersicht_klicks.json` | Klick-/Hydration-Protokoll des Rückwärtsblätterns (`recherche_lauf`) |
| `daten/laeufe/<datum>/e2e.json` | E2E-Bericht (A2 → A3 → A4): Status, `termin_datum`, Zähler, `schreibziele`, Belege, optional Agent-Protokolle |
| `daten/laeufe/<datum>/auftrag.json` | OpenCode-Auftrag (Datum, Belegpfad, Agent, Prompt) |
| `daten/laeufe/<datum>/opencode_events.jsonl` | JSON-Events des echten OpenCode-Laufs inkl. Session-ID |
| `daten/laeufe/<datum>/agent_antwort.txt` | Antwort des Agenten `news-browser` |
| `montag.txt` … `samstag.txt` (Projektroot) | Ziel-Wochendatei mit dem `NEWSCHECK-AGGREGAT`-Block (versioniert) |
| `daten/archiv/wochendateien/<lauf_id>/<dateiname>` | archivierter Altbestand der Wochendatei (gitignored) |

**Zusätzliche Pflichtbelege im erweiterten Pfad:** `recherche_lauf` schreibt zusätzlich `uebersicht_klicks.json`; im Erfolgspfad von `e2e_lauf` kommen `e2e.json`, die beschriebene Wochendatei und ggf. das Archiv des Altbestands hinzu.

**Belegmindestumfang im Erfolgsfall:** `uebersicht.html`, `artikel.html`, `artikel.txt`, `artikel.png` (gültiges PNG, > 0 Bytes) und `lauf.json` mit `status: "erfolg"` sowie allen vier Rohpfaden unter `belege`. Fehlt `artikel.png` bzw. schlägt der Screenshot fehl, gilt der Lauf als `fehler` mit `fehler_code: "screenshot_fehler"` und nicht als Erfolg.

**Belegmindestumfang bei Blockade:** `uebersicht.html`, `blockade_uebersicht.png` (bei Blockade der Übersicht) bzw. `artikel.html`, `blockade_artikel.png` (bei Blockade des Artikels) und `lauf.json` mit `status: "blockiert"` und `fehler_code` (z. B. `http_403`, `cloudflare_marker`). Es gibt keinen `artikel.txt` und keine Wiederholungs-/Umgehungsschleife.

**Belegmindestumfang bei `nicht_gefunden`:** `uebersicht.html` und `lauf.json` mit `status: "nicht_gefunden"`; Exit-Code `1`.

# Pflichten je `tester`-Szenario

1. **Pflicht: konkretes reales Ergebnis + Ablageort.** Das Szenario mit konkretem realem Ergebnis dokumentieren (Befehl, Exit-Code, Status, tatsächliche URL/Pfade, bestanden/nicht bestanden) — keine Erwartungswerte als Ergebnis.
2. Den Ablageort aller erzeugten Belege nennen, mindestens den Pfad unter `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json`.
3. Die Belege bis zur Abnahme aufbewahren; sie nicht löschen oder überschreiben. Für weitere Szenarien ein eigenes Bezugsdatum verwenden, damit vorherige Belege erhalten bleiben.
4. Bei einer Blockade der echten Seite den realen Befund dokumentieren; keine Umgehungsversuche.
5. Im erweiterten Pfad den echten OpenCode-Lauf mit Hy4 flash (`opencode-go/hy4-flash`), Session-ID und Protokollpfaden nennen; bei `--mit-agent` zusätzlich `e2e.json`, Ziel-Wochendatei und Archivpfad. Der Agent bleibt auf Belegpfade beschränkt; Wochendateien entstehen außerhalb des Agenten.

# S1/S2-Vorlage

## S1 — Live-Erfolg mit Rückwärtsblättern, OpenCode-Lauf und Wochendatei (Option c, Hauptpfad)

- **Vorbedingung:** `python3 -m pytest aggregator/tests/ -q` grün; bestehende Belege unter `daten/roh/2026-12-15/` und `daten/laeufe/2026-12-15/` bleiben unangetastet. Bezugsdatum `<Datum>` (Vortag in `Europe/Berlin` oder explizit); der exakt passende `TAGESVORSCHAU:`-Artikel zum Bezugsdatum wird gewählt (Bezugsdatum 2026-12-16 → „Termine am 16. Dezember 2026“), das Schreibziel/`termin_datum` ist der Folgetag des Bezugsdatums (2026-12-16 → `termin_datum=2026-12-17` → `donnerstag.txt`; `--termin-datum` überschreibt).
- **Befehl:** `python3 -m aggregator.e2e_lauf --datum <Datum> --mit-agent` (optional `--termin-datum YYYY-MM-DD`, `--quelle boerse-stuttgart`). Der Lauf startet den Agenten über den Aufrufvertrag `opencode run --standalone --agent news-browser --format json --auto --title "Newscheck <Datum>" --file daten/laeufe/<Datum>/auftrag.json "<Prompt>"` mit `opencode-go/hy4-flash`; der Agent ruft autonom `python3 -m aggregator.recherche_lauf --datum <Datum>` auf. Danach führt `e2e_lauf` die Pipeline A2 → A3 → A4 außerhalb des Agenten aus.
- **Erwartetes reales Ergebnis:**
  - `opencode_events.jsonl` enthält gültige JSON-Events mit Session-ID, `agent_antwort.txt` ist nicht leer, der Runner meldet Exit-Code `0`.
  - `lauf.json` hat `status: "erfolg"`, absolute `https://www.boerse-stuttgart.de/…-`Artikel-URL, `abgerufen_am` mit Berlin-Offset, Klickprotokoll (mindestens 1 Klick, wenn der Treffer nicht auf der ersten Seite liegt) und Belege.
  - Belege vorhanden: `uebersicht.html` (real gerenderte Übersicht, keine Cloudflare-/Captcha-Seite), `uebersicht_klicks.json`, `artikel.html`, `artikel.txt` (vollständiger Text mit den Terminen des Tages), `artikel.png` (gültiges PNG, > 0 Bytes).
  - `e2e.json` hat `status: "erfolg"`, `terminanzahl > 0`, `termin_datum` aus der Überschrift, `recherchiert`/`nicht_gefunden`, `schreibziele` mit der passenden Wochendatei und `artikel_url`; der Standard-Runner erfindet keine Ergebnisse.
  - Die passende Wochendatei im Projektroot enthält einen neuen `===== NEWSCHECK-AGGREGAT | <Terminsdatum> | boerse-stuttgart | lauf=<lauf_id> =====`-Block; der vorherige Inhalt ist byte-genau unter `daten/archiv/wochendateien/<lauf_id>/<dateiname>` archiviert.
  - Kein HTTP-/`curl`-Fallback, kein Fixture-Ersatz im Live-Pfad, kein Umgehungs-Loop.
- **Ablageort:** `daten/roh/<Datum>/`, `daten/laeufe/<Datum>/{lauf.json,e2e.json,opencode_events.jsonl,agent_antwort.txt,auftrag.json}`, Wochendatei im Projektroot, Archiv unter `daten/archiv/wochendateien/<lauf_id>/`.
- **Dokumentation im `# Ergebnisse`:** Datum/Uhrzeit, exakter OpenCode-/E2E-Befehl, Session-ID, Exit-Codes, Bezugsdatum, Terminsdatum, Status, Klickanzahl, Artikel-URL, Belegpfade, Wochendatei-Pfad, kurzer Auszug aus `artikel.txt`, `lauf.json`, `e2e.json` und dem Wochendatei-Block, `git status --short` (nur erwartete Wochendatei geändert), bestanden/nicht bestanden.

```markdown
### S1 — Live-Erfolg (<Aufgabe/Datum>)
- Datum/Uhrzeit: YYYY-MM-DD HH:MM
- Befehl: `python3 -m aggregator.e2e_lauf --datum YYYY-MM-DD --mit-agent`
- OpenCode: `opencode run --standalone --agent news-browser --format json --auto --title "Newscheck <Datum>" --file …`, Modell `opencode-go/hy4-flash`, Session-ID: …
- Exit-Codes: Agent 0 | e2e 0 | recherche 0
- Bezugsdatum: YYYY-MM-DD | Terminsdatum: YYYY-MM-DD | Status: erfolg | Klicks: …
- Artikel-URL: https://www.boerse-stuttgart.de/…
- Belege: `daten/roh/<Datum>/{uebersicht.html,uebersicht_klicks.json,artikel.html,artikel.txt,artikel.png}`
- Berichte: `daten/laeufe/<Datum>/{lauf.json,e2e.json,opencode_events.jsonl,agent_antwort.txt,auftrag.json}`
- Wochendatei: `<tag>.txt` (Block lauf=…) | Archiv: `daten/archiv/wochendateien/<lauf_id>/<tag>.txt`
- Auszug artikel.txt / lauf.json / e2e.json / Wochendatei-Block: …
- `git status --short`: …
- Ergebnis: bestanden / nicht bestanden
```

## S1-Regressionspfad — Live-Erfolg (A1-Ablauf, unverändert, T28–T30)

Der Ein-Seiten-Pfad `python3 -m aggregator.live_lauf` bleibt für T28–T30 und die A1-Regression unverändert; die Aussagen dieses Abschnitts gelten weiterhin:

- **Befehl:** `python3 -m aggregator.live_lauf --datum <Vortag YYYY-MM-DD>` (oder ohne `--datum`, dann Vortag in `Europe/Berlin`).
- **Erwartetes reales Ergebnis:** Exit-Code `0`; `status=erfolg`; absolute Börse-Stuttgart-Artikel-URL; `laufbericht=daten/laeufe/<datum>/lauf.json`; alle vier Rohbelege inkl. `artikel.png` (gültiges PNG, > 0 Bytes) vorhanden; `lauf.json` enthält `status: "erfolg"`, `artikel_url`, `abgerufen_am` mit Berlin-Offset und `belege`.
- **Ablageort:** `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json` (gitignored, bis zur Abnahme aufbewahren).

```markdown
### S1-Regressionspfad — Live-Erfolg (<Aufgabe/Datum>)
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

- **Befehl:** `python3 -m aggregator.recherche_lauf --datum <S2-Datum> --uebersicht-url http://127.0.0.1:8765/blockade` mit eigenem Bezugsdatum (z. B. Vortag minus ein Tag), damit die S1-Belege unter `daten/roh/<Datum>/` und der bestehende S2-Beleg unter `daten/roh/2026-12-15/` unverändert bleiben. Alternativ bleibt `python3 -m aggregator.live_lauf --datum <S2-Datum> --uebersicht-url http://127.0.0.1:8765/blockade` als Regression verfügbar. S2 wird nicht über den Agenten ausgeführt.
- **Erwartetes reales Ergebnis:** Exit-Code `3`; Prozess endet innerhalb des Timeouts ohne Klick-, Wiederholungs- oder Umgehungsschleife (`klicks == 0`); `lauf.json` mit `status: "blockiert"` und `fehler_code` (`http_403` oder `cloudflare_marker`); `uebersicht.html`, `uebersicht_klicks.json` und `blockade_uebersicht.png` (gültiges PNG, > 0 Bytes) vorhanden; kein `artikel.html` und kein `artikel.txt`.
- **Ablageort:** `daten/roh/<S2-Datum>/blockade_uebersicht.png`, `daten/roh/<S2-Datum>/uebersicht.html`, `daten/roh/<S2-Datum>/uebersicht_klicks.json`, `daten/laeufe/<S2-Datum>/lauf.json`. Die Belege `daten/roh/2026-12-15/` und `daten/laeufe/2026-12-15/` bleiben unverändert.

```markdown
### S2 — Blockade/Nachweis sauberer Abbruch (<Aufgabe/Datum>)
- Datum: YYYY-MM-DD
- Befehl: `python3 -m aggregator.recherche_lauf --datum <S2-Datum> --uebersicht-url http://127.0.0.1:8765/blockade`
- Exit-Code: 3 | Klicks: 0
- Bezugsdatum: YYYY-MM-DD | Status: blockiert | fehler_code: http_403 / cloudflare_marker
- Belege: `daten/roh/<S2-Datum>/uebersicht.html`, `uebersicht_klicks.json`, `blockade_uebersicht.png`; `daten/laeufe/<S2-Datum>/lauf.json`
- Bestehender S2-Beleg 2026-12-15: unverändert
- Dauer/Beendigungsverhalten: …
- Ergebnis: bestanden / nicht bestanden
```

# Aufbewahrung bis zur Abnahme

Die Belege unter `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json` sowie das Profil `.browser-profile/` sind gitignored und damit nicht Teil des Commits. Sie bleiben bis zur Abnahme durch die Projektleitung auf der Platte erhalten und werden nicht von Hand bearbeitet. Neue Läufe nutzen eigene Bezugsdatum-Ordner, damit einmal erzeugte Nachweise unverändert nachvollziehbar bleiben.

Im erweiterten Pfad kommen die E2E-/OpenCode-Protokolle unter `daten/laeufe/<datum>/` und das Wochendatei-Archiv unter `daten/archiv/wochendateien/<lauf_id>/` (ebenfalls gitignored) hinzu; die beschriebene Ziel-Wochendatei im Projektroot ist der bewusst versionierte, für die Projektleitung sichtbare E2E-Beleg und wird bis zur Abnahme nicht von Hand überschrieben.
