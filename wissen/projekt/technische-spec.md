---
type: Specification
title: Technische Spec
description: Architektur, OpenCode-Automatisierung, agentischer Browser-Worker, Quellen-Adapter, Datenmodell und Ausgabeformat für den täglichen Nachrichten-Aggregator.
tags: [projekt, spezifikation, architektur, opencode, moli]
status: draft
---

# Überblick

Der Aggregator besteht aus zwei bewusst getrennten Ebenen:

1. **Deterministischer Orchestrator (Python, `aggregator/`):** steuert Termine, Läufe, Quellen, Validierung, Idempotenz, Schreiben der Wochendateien und den Laufbericht.
2. **Agentischer Beschaffungs-Worker (OpenCode-Agent + Moli-Browser):** findet und liest Seiten wie ein Mensch, recherchiert Ergebnisse und liefert strukturierte JSON-Daten mit Belegen.

Die Ebenen kommunizieren über ein definiertes JSON-Ergebnis und Datei-Belege. Der Orchestrator verlässt sich nie ungeprüft auf Agentenausgaben; er validiert das Ergebnis gegen das Schema, bevor er in die Wochendateien schreibt.

# Architektur

## Komponenten

| Komponente | Ort (geplant) | Aufgabe |
|---|---|---|
| CLI & Laufsteuerung | `aggregator/cli.py`, `aggregator/lauf.py` | `run`-Befehl, Datum, Sperre, Laufverzeichnis, Aufruf OpenCode, Validierung, Exit-Codes |
| OpenCode-Runner | `aggregator/opencode_runner.py` | startet `opencode run --standalone --agent news-browser --format json --auto`; parst Event-Stream, merkt Session-ID, Timeout, Logging |
| Quellen-Registry | `aggregator/quellen/registry.py` | lädt aktivierte Quellen-Adapter; erste Quelle `boerse-stuttgart` |
| Quellen-Adapter | `aggregator/quellen/boerse_stuttgart.py` | Prompt/Extraktionsauftrag für TAGESVORSCHAU, Normalisierung der Termine, Quellen-Metadaten |
| Browser-Helfer | `aggregator/browser.py` + `moli serve` | menschenähnliche Navigationsprimitive über CDP/WebDriver (Scrollen, Maus, Klick, Warten), persistente Profile, Screenshots |
| Live-Einstieg | `aggregator/live_lauf.py` | `python3 -m aggregator.live_lauf`: startet `moli serve` über `MoliBrowser`, führt die Tagesvorschau-Erfassung aus, legt Belege/Laufbericht unter `daten/` ab und bildet den Status auf Exit-Codes ab |
| Beschaffungseinstieg | `aggregator/recherche_lauf.py` | `python3 -m aggregator.recherche_lauf`: hydratisierte Suche mit Rückwärtsblättern über `MoliPagingBrowser`; schreibt Belege inkl. `uebersicht_klicks.json` und `lauf.json`, Exit-Codes `0/1/2/3` |
| Paging-Browser | `aggregator/recherche_browser.py` | `MoliPagingBrowser`/`suche_und_extrahiere`: Hydration-Warten, begrenztes Klicken „Weitere Finanznachrichten“, einmaliger Filter „Termine“, Artikel-Extraktion; Screenshot via `moli fetch --lazy -d screenshot` nach Sitzungsende |
| E2E-Einstieg | `aggregator/e2e_lauf.py` | `python3 -m aggregator.e2e_lauf`: A2 → A3 → A4 aus Beschaffungsbelegen, `e2e.json`, Wochendatei/Archiv, optional `--mit-agent` über `opencode_runner` |
| Parser/Normalizer | `aggregator/parser.py` | zerlegt Artikeltext in Termine, erkennt Kategorien, Uhrzeiten, Länder, mehrzeilige Einträge |
| Recherche-Orchestrierung | im Agenten + `aggregator/recherche.py` | je Termin Ergebnis recherchieren, Status/Quelle normalisieren |
| Writer | `aggregator/writer.py` | tagesgenaue, idempotente Ausgabe in `montag.txt` … `samstag.txt` |
| Agenten-Definition | `.opencode/agents/news-browser.md` | OpenCode-Agent mit eng begrenzten Rechten und Browser-/Rechercheauftrag |
| Tests | `aggregator/tests/` | Unit-Tests mit Fixtures, Mock-Runner, keine Live-Website in Unit-Tests |

## Ablauf eines Tageslaufs

1. `python3 -m aggregator run [--datum YYYY-MM-DD] [--quelle boerse-stuttgart]` startet den Lauf (Standard-Datum: Vortag in Europe/Berlin).
2. Laufverzeichnis `daten/laeufe/<datum>/` anlegen, Lock setzen, Alt-Lauf idempotent prüfen.
3. Orchestrator ruft den OpenCode-Agenten `news-browser` mit dem Quellenauftrag auf.
4. (A9-Stand) Agent bzw. Lauf führt die Tagesvorschau-Erfassung über den Live-Einstieg `python3 -m aggregator.live_lauf` aus; der Einstieg startet `moli serve --lazy` mit persistentem Browserprofil, öffnet die Übersichtsseite, sucht den passenden `TAGESVORSCHAU:`-Artikel, folgt dem Link, liest den Artikel und speichert Belege (Screenshot, Roh-HTML/Markdown) unter `daten/roh/<datum>/`.
5. (geplant A5/A6, noch nicht Teil des A9-Stands) Agent recherchiert jeden Termin über Websuche und gezielte Quellenbesuche (bei Bedarf denselben Browser-Worker) und liefert strukturiertes JSON. Diese Recherchestufe setzt voraus, dass die Agentenrechte separat und additiv um `webfetch`/`websearch` erweitert werden; im A9-Stand sind beide gesperrt.
6. Orchestrator validiert das JSON, normalisiert Termine, prüft Pflichtfelder und Quellen.
7. Writer hängt je Kalendertag einen eindeutig markierten Block an die passende Wochendatei an; bereits vorhandene Laufmarker werden übersprungen.
8. Laufbericht `daten/laeufe/<datum>/lauf.json` schreiben (Status, Terminanzahl, Treffer, Blockaden, Session-ID, Dauer, Belegpfade); Exit-Code setzen.
9. (Erweiterung Option (c)) Der dokumentierte Live-E2E-Nachweis läuft über `python3 -m aggregator.e2e_lauf --datum <D> --mit-agent`: `news-browser` beschafft über `recherche_lauf` (Rückwärtsblättern/Hydration), danach führt `e2e_lauf` A2 → A3 → A4 außerhalb des Agenten aus und schreibt `e2e.json` sowie die Wochendatei. A2/A3/A4/A6 bleiben unverändert.

## OpenCode-Automatisierung

Der nicht-interaktive Weg ist lokal verifiziert:

```bash
opencode run --standalone --format json --title "Automation-Smoke" "Antworte ausschließlich mit OK."
```

Er liefert JSON-Events (u. a. `sessionID`, `text`, `step_finish`) und Exit-Code 0.

**Gewählter Weg für den täglichen Lauf:**

```bash
opencode run --standalone --agent news-browser --format json --auto \
  --title "Newscheck <datum>" --file <auftrag.json> "<prompt>"
```

- `--standalone` isoliert den Lauf von der interaktiven Shared-Service-Session.
- `--agent news-browser` nutzt den dedizierten Browser-/Recherche-Agenten.
- `--format json` liefert maschinenlesbare Ereignisse; der Runner extrahiert Session-ID und letzte strukturierte Antwort.
- `--auto` genehmigt nur, was die Agenten-Berechtigungen erlauben; gefährliche Aktionen bleiben per `deny` gesperrt.
- Der Runner setzt einen harten Timeout (Default 20 Minuten) und beendet bei Überschreitung den Prozess; Wiederholung mit `--session <ID>` ist vorgesehen.
- Für spätere Steuerung über Web/API steht `opencode serve` mit HTTP-API bzw. `opencode api` bereit; im MVP genügt `opencode run`.
- **Modellwahl verbindlich:** `opencode-go/hy4-flash` (Hy4 flash) für den Hauptagenten, alle Subagenten und den Live-Lauf; gesetzt in `opencode.jsonc` (`"model": "opencode-go/hy4-flash"`) und im Frontmatter von `.opencode/agents/news-browser.md` (`model: opencode-go/hy4-flash`). `aggregator/e2e_lauf.py` (A9) ergänzt beim `--mit-agent`-Lauf `--model opencode-go/hy4-flash` idempotent über einen `prozess_start`-Wrapper; `aggregator/opencode_runner.py` (A6) baut den Aufruf unverändert ohne `--model` und optional mit `--session <ID>`. Der Runner-Timeout beträgt Default 20 Minuten; Events/Antwort werden unter `daten/laeufe/<datum>/` protokolliert.

**Rechte des Agenten `news-browser` (fail-closed, Stand A9):**
- Schreiben nur in `daten/roh/**` und `daten/laeufe/**`; Schreiben auf `**` (u. a. Code, `wissen/`, Wochendateien, `.git/**`) ist gesperrt.
- Shell nur für `/root/.local/bin/moli *` und `python3 -m aggregator.live_lauf *` erlaubt; jeder andere Shell-Befehl ist gesperrt, insbesondere `git *` und `rm *`.
- `webfetch` und `websearch` sind gesperrt; Subagenten sind gesperrt.
- Kein Rückfall auf HTTP/`curl`; ist Moli oder der Live-Einstieg nicht nutzbar, bricht der Agent mit klarer Meldung ab.
- **Geplante Erweiterung A5/A6 (nicht Teil von A9):** Die für A5/A6 benötigten Rechte — `python3 -m aggregator.browser *` für die Navigationsausbaustufe und ggf. `webfetch`/`websearch` für die Terminrecherche — werden erst additiv und in einer eigenen, separaten Änderung an `.opencode/agents/news-browser.md` ergänzt.
- **Stand Erweiterung Option (c) (umgesetzt):** `.opencode/agents/news-browser.md` enthält zusätzlich das Shell-Allow `python3 -m aggregator.recherche_lauf *`; das A5-Recht `python3 -m aggregator.browser *` bleibt erhalten. Edit-Rechte weiterhin nur `daten/roh/**` und `daten/laeufe/**`; Denies für `**`/Code/`wissen/**`/`.git/**`, `git *`, `rm *`, Subagenten, `webfetch`, `websearch` (fail-closed). `webfetch`/`websearch` bleiben gesperrt. Der Agent schreibt keine Wochendateien; `e2e_lauf --mit-agent` führt die Pipeline außerhalb des Agenten aus.

## Agentischer Browser-Worker (Moli)

- **Engine:** `moli serve --lazy` (CDP/WebDriver/BiDi) mit eigenem Port auf `127.0.0.1`; Standard-Binary `/root/.local/bin/moli`. `--lazy` ist erforderlich, damit `Page.captureScreenshot` funktioniert (ohne Layout meldet Moli „unsupported operation“). `MoliBrowser` in `aggregator/beschaffung.py` nutzt den Transport/CDP-Client `MoliServeTransport` in `aggregator/moli_browser.py`, um den Prozess zu starten, per `/status` auf Bereitschaft zu warten und ihn per CDP-WebSocket zu steuern (`Page.navigate`, `Page.loadEventFired`, `Network.responseReceived` für den HTTP-Status, `Runtime.evaluate` für das HTML, `Page.captureScreenshot` für Screenshots). Persistentes Profil unter `.browser-profile/` (gitignored), damit Cookies/Consent-Sitzungen erhalten bleiben; `--profil` überschreibt es.
- **Menschenähnliche Navigation:** Seitenaufbau abwarten, lesen, schrittweise scrollen (kleine Inkremente mit unregelmäßigen Pausen), echte Mausbewegungen/Hover vor Klicks, Klicks auf sichtbare Ziele statt direkter URL-Sprünge, gelegentliche Rückwärtsbewegung, keine parallelen Abrufe derselben Quelle.
- **Zeitverhalten:** randomisierte Wartezeiten zwischen Aktionen (Größenordnung 0,4–1,5 s, Lesepausen 2–5 s), konfigurierbar und mit Obergrenze, damit ein Tageslauf endlich bleibt.
- **Session-Hygiene:** Ein Lauf nutzt eine Browser-Session; bei Blockade wird sauber beendet und gemeldet.
- **Blockade-Erkennung:** HTTP 403/429/503, Cloudflare-/Captcha-Marker, leere Hauptinhalte oder fehlende erwartete Seitenelemente → Status `blockiert` mit Beleg-Screenshot; kein Umgehungs-Loop.
- **Belege:** `daten/roh/<datum>/uebersicht.html`, `artikel.html`, `artikel.txt` und `artikel.png` (Erfolgs-Screenshot der Artikelseite; Pflicht im Erfolgspfad) unter `daten/roh/<datum>/`; bei Blockade `blockade_uebersicht.png` bzw. `blockade_artikel.png`. Quell-URL und Abrufzeitpunkt stehen im Laufbericht. Fehlt `artikel.png` bzw. schlägt der Screenshot fehl, gilt der Lauf als `fehler` mit `fehler_code: "screenshot_fehler"`.
- **Fallback:** Wenn `moli serve` nicht startet oder keine Navigation möglich ist, bricht der Lauf mit klarer Meldung ab; kein Rückfall auf rohes `curl`/`requests` gegen blockierende Seiten.

### Umsetzung A5 (Browser-Worker)

- **Modul:** `aggregator/browser.py` mit `ZeitKonfig`/`Zeitsteuerung` (Defaults Aktionspausen 0,4–1,5 s, Lesepausen 2–5 s, `obergrenze_s=30.0`; Uhr, Sleep und RNG injizierbar), `BrowserTransport`-Protocol, `MenschlicheNavigation` (schrittweises Scrollen, Mausbewegung/Hover, Klick nur auf sichtbare, nicht navigierende Ziele, Warten mit Timeout, höchstens eine Rückwärtsbewegung je Navigation), `QuellenSperre` (`threading.Lock` je Quelle/Host, seriell), quellunabhängiger Blockadeerkennung (`http_403`/`http_429`/`http_503`, `cloudflare_marker`, `captcha_marker`, `leerer_inhalt`, `element_fehlt`), `BrowserWorker`, Belegschreiben und CLI.
- **Belege:** `daten/roh/<datum>/browser_<slug>_<hash>.html`, `.md`, `.png` sowie kanonisches Manifest `<basis>.beleg.json` (URL, `abgerufen_am` mit Zeitzone, Status, Statuscode, Fehler-Code, relative Belegpfade); `beleg.json` im Datumsordner ist der Index des zuletzt geschriebenen Laufs. Alle Dateien werden atomar geschrieben; A9-Belege (`uebersicht.html`, `artikel.html`) bleiben unberührt.
- **CLI:** `python3 -m aggregator.browser --url <url> [--bezugsdatum YYYY-MM-DD] [--erwartetes-element <selektor>] [--projekt-root <pfad>]`; Exit-Codes `0` = Erfolg, `3` = blockiert, `1` = Fehler (inkl. `moli serve`-Startfehler, kein HTTP-Fallback).
- **Moli-Integration:** `MoliNavigationsTransport` in `aggregator/browser.py` nutzt den CDP-Client von `MoliServeTransport` (Elementerkennung, Maus, Scrollen, Klick, Zurück, Screenshot; Start/Stop/Profil in A9); additiv nach A9-Commit ergänzt, Protokolle in `aggregator/moli_browser.py`/`aggregator/beschaffung.py` unverändert.
- **Agentenrecht:** `.opencode/agents/news-browser.md` erlaubt additiv `python3 -m aggregator.browser *`; alle übrigen Rechte bleiben fail-closed.

## Live-Einstieg und Live-Prüfung

- **Modul:** `aggregator/live_lauf.py`, Aufruf `python3 -m aggregator.live_lauf [--datum YYYY-MM-DD] [--profil PFAD] [--uebersicht-url URL] [--port N] [--moli-bin PFAD]`.
- **Ablauf:** startet `moli serve --lazy` selbst über `MoliBrowser` (`aggregator/beschaffung.py`; Transport/CDP-Client in `aggregator/moli_browser.py`) und ruft `erfasse_tagesvorschau` (`aggregator/tagesvorschau.py`) auf; keine manuellen Zwischenschritte. Standard-Bezugsdatum ist der Vortag in `Europe/Berlin` (`bezugsdatum_standard`); `--datum` überschreibt es, `--uebersicht-url` die Übersichtsseite (Standard: Börse-Stuttgart-Übersicht).
- **Ablageorte:** Belege unter `daten/roh/<datum>/` und Laufbericht `daten/laeufe/<datum>/lauf.json`. Im Erfolgsfall sind `uebersicht.html`, `artikel.html`, `artikel.txt` und `artikel.png` vorhanden; der Laufbericht listet die Belegpfade unter `belege` sowie `status`, `artikel_url`, `bezugsdatum`, `abgerufen_am`, `fehler_code` und `quellen_abrufe`. Bei Blockade entstehen `blockade_uebersicht.png` bzw. `blockade_artikel.png`; `artikel.txt` bleibt aus.
- **Exit-Codes:** `0` = `erfolg`; `1` = `nicht_gefunden` oder `fehler` (mit `lauf.json`); `2` = Aufruffehler (ungültiges Datum/Argument, Meldung auf stderr, keine Dateien); `3` = `blockiert`.
- **Gitignore:** `daten/roh/`, `daten/laeufe/` und `.browser-profile/` sind gitignored; Belege werden bis zur Abnahme aufbewahrt.
- **Live-Prüfmuster:** Pflichten je `tester`-Szenario, S1/S2-Vorlagen und Blockade-Nachweis stehen in [Live-Prüfmuster](/projekt/live-pruefung.md).

## Beschaffungseinstieg `recherche_lauf` (Option c)

- **CLI:** `python3 -m aggregator.recherche_lauf [--datum YYYY-MM-DD] [--profil PFAD] [--uebersicht-url URL] [--port N] [--moli-bin PFAD] [--max-klicks N] [--layout lazy|realtime|mock] [--timeout S]`.
- **Optionen/Defaults:** `--datum` = Vortag in `Europe/Berlin` (`bezugsdatum_standard`), `--profil` = `.browser-profile/`, `--uebersicht-url` = Börse-Stuttgart-Übersicht, `--port` = freier Port, `--moli-bin` = `/root/.local/bin/moli`, `--max-klicks` = `15`, `--layout` = `mock` (Hydration; `MoliServeTransport` selbst bleibt Default `lazy`), `--timeout` = `60.0` s. Ungültige Argumente → Exit `2` (stderr, keine Dateien).
- **Ablageorte:** `daten/roh/<datum>/uebersicht.html`, `uebersicht_klicks.json`, `artikel.html`, `artikel.txt`, `artikel.png` (Erfolg) bzw. `blockade_uebersicht.png`/`blockade_artikel.png` (Blockade); `daten/laeufe/<datum>/lauf.json` im bestehenden `Laufbericht`-Format. Stdout nennt `status`, `artikel_url`, `klicks`, `laufbericht`, `beleg_*`, ggf. `fehler_code`/`fehler`.
- **Exit-Codes:** `0` = erfolg, `3` = blockiert, `1` = `nicht_gefunden`/`fehler` (inkl. `hydration_timeout`, `screenshot_fehler`), `2` = Aufruffehler. `aggregator/live_lauf.py` bleibt für den Ein-Seiten-Pfad und T28–T30 unverändert.

## Autonomes Rückwärtsblättern / Hydration (Option c)

- **Modul:** `aggregator/recherche_browser.py` mit `Blaetterergebnis`, Protocol `PagingBrowser` und `MoliPagingBrowser` (kombiniert `MoliServeTransport` und `MoliBrowser`; `MoliTransport`/`MoliBrowser`-Protocol in `aggregator/beschaffung.py` bleiben unverändert).
- **Layout-Befund:** `MoliPagingBrowser` nutzt `moli serve` im Standardmodus `layout="mock"` (kein Layout-Flag), weil nur dort der Bereich „Finanznachrichten“ real hydratisiert (`aria-busy=0`, 10 dpa-Einträge; Befund 2026-12-17). Mit `--lazy`/`--realtime` blieben in Proben `aria-busy=true`-Skeletons. `MoliServeTransport` akzeptiert additiv `layout="lazy"|"realtime"|"mock"` (Default `lazy`) sowie `js_auswerten`, `html_auslesen`, `warte_auf_bedingung` und `klicke_text` (CDP-Mausklick, kein JS-`.click()`-Bypass).
- **Ablauf:** JS-Prädikat wartet auf gerenderte Nachrichten-Links ohne `aria-busy="true"` (Timeout statt Endlosschleife); `finde_tagesvorschau` erkennt ausgeschriebene deutsche Monatsnamen. Ohne Treffer klickt der Ablauf sichtbar/aktiv „Weitere Finanznachrichten“, wartet auf neue Einträge und wiederholt bis Treffer oder Abbruchgrenze: `max_klicks` (Default 15), Gesamt-Timeout, kein/deaktivierter Button (`kein_weiterer_button`), unveränderte Einträge (`keine_neuen_eintraege`), `max_klicks_erreicht`. Einmaliger Fallback „Termine“-Filter, kein zweiter Versuch.
- **Screenshot:** `MoliPagingBrowser.screenshot()` schließt zuerst die Serve-Sitzung (Profil-Lock) und ruft dann `/root/.local/bin/moli fetch --lazy -d screenshot --profile-dir <profil> <url>` auf; echter Moli-Browser, kein HTTP-/Fixture-Fallback, kein Layout-Wechsel-Loop.
- **Grenzen:** Kein HTTP-/`curl`-/`requests`-Fallback, kein Fixture-Ersatz im Live-Pfad, kein Retry-/Umgehungs-Loop; Blockade beendet sofort (0 Klicks); Hydration-Timeout endet als `fehler`/`hydration_timeout` mit Belegen.

## End-to-End-Pipeline `e2e_lauf` (Option c)

- **CLI:** `python3 -m aggregator.e2e_lauf [--datum YYYY-MM-DD] [--termin-datum YYYY-MM-DD] [--quelle ID] [--mit-agent]`; Default-Quelle `boerse-stuttgart`, Default-Datum Vortag in `Europe/Berlin`.
- **Pipeline:** liest `daten/roh/<datum>/artikel.txt` und `daten/laeufe/<datum>/lauf.json`, leitet `termin_datum` via `extrahiere_termin_datum` aus der Überschrift ab (Override `--termin-datum`), ruft A2 `parse_tagesvorschau` → A3 `recherchiere_termine` → A4 `schreibe_wochendateien(..., ergebnisse=...)` und schreibt `daten/laeufe/<datum>/e2e.json` atomar. A2/A3/A4/A6 werden nur genutzt, nicht geändert.
- **KeinErgebnisRunner:** Default-Runner liefert je Termin `nicht_gefunden` mit Hinweis (`"Keine Ergebnisrecherche im A9-Browser-Live-Nachweis"`); keine erfundenen Ergebnisse/Quellen. Für die Akzeptanz ist ein Runner injizierbar (T83: `veroeffentlicht` mit offizieller Quelle bis in die Wochendatei). Die eigentliche Live-Recherche-Anbindung bleibt A3/A5/A6.
- **Ausgabe/Exit-Codes:** Stdout `status datum termin_datum terminanzahl recherchiert nicht_gefunden schreibziele laufbericht e2e_bericht fehler`; `0` = erfolg, `3` = blockiert, `1` = sonstige Status (mit `e2e.json`), `2` = Aufruffehler (keine Dateien). Fehlerpfade schreiben keine Wochendatei.
- **`--mit-agent`:** ruft `aggregator.opencode_runner.run_opencode` mit `agent="news-browser"`, `cwd=projekt_root` und exakt `opencode run --standalone --agent news-browser --format json --auto --title "Newscheck <datum>" --file <auftrag.json> "<prompt>"` (Modell `opencode-go/hy4-flash`); protokolliert `auftrag.json`, `opencode_events.jsonl`, `agent_antwort.txt`; die Pipeline läuft nur bei Agent-Erfolg und außerhalb des Agenten (kein Wochendatei-Schreiben durch den Agenten).

## Quellen-Adapter & Erweiterbarkeit

- Jede Quelle ist ein Adapter mit stabilem Vertrag: `id`, `name`, `basis_url`, `bezugsdatum`, `auftragstext`, `normalisiere(rohdaten) -> Termine`.
- Aktivierung über Konfiguration (z. B. `aggregator/quellen.yaml`), nicht über Codeänderung im Kern.
- Gemeinsames Terminmodell und gemeinsamer Writer für alle Quellen; weitere der zehn Aggregationsschritte ergänzen Adapter, Stories und Tests.
- Quellen dürfen eigene Extraktionshinweise mitbringen, müssen aber dasselbe Ergebnis-JSON liefern.

# Technologien & Werkzeuge

- Python 3.13, Standardbibliothek; vorhandene Pakete `requests`, `beautifulsoup4`, `websocket-client` (keine neuen Abhängigkeiten nötig).
- OpenCode v2.5.1 (`opencode run --standalone --format json`), Agentendefinition unter `.opencode/agents/`.
- `moli` v1.1.32 (`moli serve`, CDP/WebDriver; Profil, Screenshots).
- pytest für Unit-/Integrationstests; Moli für Live-Szenarien des `tester`.

# Build-, Start- & Test-Befehle

- **Build:** kein Build-Schritt (Python).
- **Tageslauf:** `python3 -m aggregator run --datum 2026-12-16 --quelle boerse-stuttgart`
- **Live-Einstieg (A9):** `python3 -m aggregator.live_lauf --datum 2026-12-16` (startet `moli serve` selbst; Belege unter `daten/roh/<datum>/`, Laufbericht `daten/laeufe/<datum>/lauf.json`)
- **Beschaffung (Option c):** `python3 -m aggregator.recherche_lauf --datum 2026-12-16` (Default-Layout `mock`, `--max-klicks 15`, `--timeout 60`)
- **Live-E2E (Option c):** `python3 -m aggregator.e2e_lauf --datum 2026-12-16 --mit-agent` (OpenCode/Hy4 flash plus A2 → A3 → A4; `e2e.json`, Wochendatei, Archiv)
- **Trockenlauf/Plan:** `python3 -m aggregator run --dry-run`
- **Tests:** `python3 -m pytest aggregator/tests/ -q`
- **Bestehende Tests:** `python3 -m pytest tools/tests/ -q` (dürfen nicht regressieren)
- **Setup-Prüfung:** `bash definitions/verify.sh .`

# Datenmodell

**Termin (JSON):**
- `termin_id`: deterministischer Hash aus Quelle, Datum, Kategorie, Uhrzeit, Subjekt, Beschreibung
- `quelle`: `boerse-stuttgart`
- `bezugsdatum`: `YYYY-MM-DD`
- `termin_datum`: `YYYY-MM-DD` (aus Artikel oder Bezugsdatum)
- `kategorie`: `unternehmen` | `konjunktur` | `sonstiges`
- `uhrzeit`: `HH:MM` oder `null`
- `land`: z. B. `DEU`, `USA`, `EUR` oder `null`
- `subjekt`: Unternehmen/Institution
- `beschreibung`: vollständiger Termintext inkl. Fortsetzungszeilen
- `quelle_url`: Artikel-URL
- `rohdaten_pfad`: Pfad zum Beleg

**RechercheErgebnis (JSON):**
- `termin_id`
- `status`: `veroeffentlicht` | `entschieden` | `verschoben` | `abgesagt` | `kein_ergebnis` | `nicht_gefunden`
- `ergebnis`: knapper Ergebnistext (leer bei `nicht_gefunden`)
- `quellen`: Liste `{url, titel, abgerufen_am}`
- `konfidenz`: `hoch` | `mittel` | `niedrig`
- `hinweis`: optional (z. B. „Termin lag in der Zukunft“)

**Recherche (A3, `aggregator/recherche.py`):**
- Deterministische Normalisierung/Orchestrierung ohne eigenen Netzwerk-, Browser- oder OpenCode-Zugriff; der Runner wird injiziert (`runner(auftrag: RechercheAuftrag) -> Mapping | JSON-String`), die reale Anbindung erfolgt über A5/A6.
- Funktionen: `normalisiere_rechercheergebnis(termin_id, rohdaten, uhr=uhr_jetzt)`, `klassifiziere_quelle(url, ...)` (`offiziell` | `agentur` | `sonstige`), `quellen_prioritaet(url, ...)`, `bestimme_konfidenz(quellen)`, `auftrag_aus_termin(termin)`, `recherchiere_termin(termin, runner, uhr=...)`, `recherchiere_termine(termine, runner, uhr=...)`; `RechercheLaufErgebnis.aktualisiere_laufbericht(bericht)` setzt `recherchiert` und `nicht_gefunden` idempotent und gibt den Bericht zurück.
- Regeln: Quellen müssen gültige `http`/`https`-URLs mit Host sein (sonst verworfen); ohne gültige Quelle wird das Ergebnis `nicht_gefunden`. Quellen werden nach URL dedupliziert und nach Priorität `offiziell` → `agentur` → `sonstige` sortiert. Konfidenz deterministisch aus Quellen: `hoch` bei mindestens einer offiziellen Quelle, `mittel` bei Agenturquelle oder ≥2 sonstigen Quellen, `niedrig` sonst/leer; Agenten-Konfidenz wird ignoriert. Ungültige/fehlende Agentenantworten und Runner-Ausnahmen führen je Termin zu `nicht_gefunden` mit `hinweis`; fehlende/ungültige `abgerufen_am`-Angaben werden über die injizierte Uhr (`Europe/Berlin`) ergänzt.
- Laufbericht-Zähler: `recherchiert` = Anzahl Termine mit Status ≠ `nicht_gefunden`; `nicht_gefunden` = Anzahl Termine mit Status `nicht_gefunden`.
- Default-Annahmen Q1–Q5 sind umgesetzt und bleiben offen zur Antwort der Projektleitung (siehe [A3](/aufgaben/a3-ergebnisse-recherchieren.md)).

**Laufbericht (`daten/laeufe/<datum>/lauf.json`):**
- `lauf_id`, `datum`, `quelle`, `status` (`erfolg` | `teilweise` | `blockiert` | `fehler` | `nicht_gefunden`; `nicht_gefunden` gilt, wenn kein passender Quellenartikel für das Bezugsdatum existiert)
- `session_id` (OpenCode), `dauer_sekunden`, `artikel_url`, `terminanzahl`, `recherchiert`, `nicht_gefunden`, `schreibziele`, `fehler`, `belege`
- Im Live-Einstieg (`aggregator/live_lauf.py`) enthält der Laufbericht `lauf_id`, `datum`, `quelle`, `status`, `artikel_url`, `abgerufen_am`, `bezugsdatum`, `belege`, `fehler`, `fehler_code` und `quellen_abrufe`; `belege` listet die Pfade der erzeugten Rohbelege inkl. `artikel.png` (Erfolg) bzw. `blockade_*.png` (Blockade).
- **Beschaffung/`recherche_lauf` (additiv):** `daten/roh/<datum>/uebersicht_klicks.json` mit `bezugsdatum`, `klicks`, `eintraege`, `filter_versuch`, `hydration`, `layout`, `max_klicks`, `timeout_s` und `protokoll`; der `Laufbericht` behält sein Format, `quellen_abrufe` listet je Abruf `url`, `abgerufen_am` und `status`, die Klickzahl erscheint auf Stdout (`klicks=…`).

**E2E-Bericht (`daten/laeufe/<datum>/e2e.json`):**
- `lauf_id`, `datum`, `bezugsdatum`, `termin_datum`, `quelle`, `status`, `artikel_url`, `terminanzahl`, `recherchiert`, `nicht_gefunden`, `schreibziele`, `archiviert`, `uebersprungen`, `belege`, `laufbericht`, `e2e_bericht`, `auftrag`, `opencode_events`, `agent_antwort`, `session_id`, `fehler`, `fehler_code`, `erstellt_am`.
- Mit `--mit-agent` sind `auftrag`, `opencode_events` und `agent_antwort` gesetzt und zeigen auf `auftrag.json`, `opencode_events.jsonl` und `agent_antwort.txt` unter `daten/laeufe/<datum>/`.

# Ausgabeformat der Wochendateien

- **Dateien:** `montag.txt`, `dienstag.txt`, `mittwoch.txt`, `donnerstag.txt`, `freitag.txt`, `samstag.txt` im Projektroot.
- **Mapping:** Kalendertag des Termins: Montag→`montag.txt`, …, Freitag→`freitag.txt`, Samstag/Sonntag→`samstag.txt` (Altcode-Fallback). Fehlt ein Terminsdatum, gilt das Bezugsdatum des Laufs.
- **Blockformat (Klartext, maschinenfreundlich):**

```text
===== NEWSCHECK-AGGREGAT | <YYYY-MM-DD> | <quelle> | lauf=<lauf_id> =====
[TERMINE UNTERNEHMEN]
Termin: 07:00 | DEU | Thyssenkrupp Nucera, Jahreszahlen (endgültig)
Beschreibung: 10.00 Bilanz-Pk, 8.00 Analystencall
Ergebnis: ...
Status: veroeffentlicht
Quellen: https://... (abgerufen 2026-12-16T18:00:00+01:00)
...
[TERMINE KONJUNKTUR]
...
[SONSTIGE TERMINE]
...
===== ENDE NEWSCHECK-AGGREGAT | lauf=<lauf_id> =====
```

- **Idempotenz:** Vor dem Schreiben wird geprüft, ob der Laufmarker bereits in der Zieldatei steht; wenn ja, wird nicht erneut geschrieben. Schreiben atomar (temporäre Datei + Ersetzen) unter Datei-Lock.
- **Altbestand:** Vor dem ersten Schreiben wird der Altbestand gesichert/archiviert (siehe offene Frage Q1 im Konzept; Default: archivieren und leer starten). Im E2E-Lauf liegt das Archiv unter `daten/archiv/wochendateien/<lauf_id>/<dateiname>` (gitignored); die Ziel-Wochendatei bleibt als sichtbarer Beleg im Projektroot.

# Schnittstellen

- **CLI:** `python3 -m aggregator run [--datum YYYY-MM-DD] [--quelle ID] [--dry-run] [--force]`
- **Live-Einstieg:** `python3 -m aggregator.live_lauf [--datum YYYY-MM-DD] [--profil PFAD] [--uebersicht-url URL] [--port N] [--moli-bin PFAD]`; Belege `daten/roh/<datum>/uebersicht.html`, `artikel.html`, `artikel.txt`, `artikel.png` (Erfolg; Pflicht) bzw. `blockade_uebersicht.png`/`blockade_artikel.png`, Laufbericht `daten/laeufe/<datum>/lauf.json`.
- **Beschaffung:** `python3 -m aggregator.recherche_lauf [--datum YYYY-MM-DD] [--profil PFAD] [--uebersicht-url URL] [--port N] [--moli-bin PFAD] [--max-klicks N] [--layout lazy|realtime|mock] [--timeout S]`; Belege `daten/roh/<datum>/{uebersicht.html,uebersicht_klicks.json,artikel.html,artikel.txt,artikel.png}` (bei Blockade `blockade_*.png`), `daten/laeufe/<datum>/lauf.json`, Exit `0/1/2/3`, Stdout inkl. `klicks=…`.
- **Live-E2E:** `python3 -m aggregator.e2e_lauf [--datum YYYY-MM-DD] [--termin-datum YYYY-MM-DD] [--quelle ID] [--mit-agent]`; `daten/laeufe/<datum>/e2e.json`, Wochendatei `montag.txt` … `samstag.txt`, Archiv `daten/archiv/wochendateien/<lauf_id>/`, optional `auftrag.json`/`opencode_events.jsonl`/`agent_antwort.txt`.
- **OpenCode-Auftrag:** JSON-Datei mit Quelle, Bezugsdatum, Zielstruktur, Ausgabepfad für Agenten-Ergebnis; Antwort des Agenten als JSON.
- **Dateien:** Wochendateien, `daten/roh/<datum>/`, `daten/laeufe/<datum>/lauf.json`.
- **Ausgabe-Exit-Codes:** `0` = `erfolg`, `1` = `nicht_gefunden` oder `fehler` (mit Laufbericht), `2` = Aufruffehler (keine Dateien), `3` = `blockiert`. Live-Prüfmuster: [live-pruefung.md](/projekt/live-pruefung.md).

# Laufnachweis, Fehlerklassifikation und manueller Nachlauf (A8)

- **Status-zu-Exit-Code-Mapping:** Verbindliche Quelle ist `aggregator/nachweis.py` (`STATUS_EXIT_CODES`, `exit_code(status)`): `erfolg` → `0`, `teilweise` → `1`, `fehler` → `1`, `nicht_gefunden` → `1`, `blockiert` → `3`; ein Aufruffehler liefert `2` (setzt die aufrufende CLI, z. B. A6). Ein unbekannter Status ist ein Programmierfehler (`ValueError`). Das A9-Mapping in `aggregator/live_lauf.py` bleibt unverändert; T37 prüft die Übereinstimmung.
- **Blockade- vs. Fehler-Codes:** Blockade-Codes sind `http_403`, `http_429`, `http_503`, `cloudflare_marker`, `captcha_marker`, `leerer_inhalt` (`BLOCKADE_FEHLER_CODES`; `klassifiziere_fehler` → `"blockade"`). Alle anderen gesetzten Codes (u. a. `abruf_fehler`, `screenshot_fehler`) und unbekannte Codes gelten fail-closed als Fehler (`"fehler"`); `None`/leer ergibt `None`.
- **Fail-closed-Statusnormalisierung (`effektiver_status`):** Unbekannte Status werden zu `fehler`. Ein Blockade-Code hebt jeden Status auf `blockiert` (nie Herabstufung von `blockiert`); ein Fehler-Code hebt `erfolg`/`nicht_gefunden` auf `fehler`; `teilweise` bleibt ohne Blockade-Code `teilweise`. `pruefe_laufbericht` meldet einen dem `fehler_code` widersprechenden Status.
- **`teilweise`/Teilresultate:** `Teilresultat` (`schritt`, `status`, `hinweis`, `belege`; `als_dict()`) und `status_aus_teilschritten(statusliste)` aggregieren Teilschritte deterministisch: `blockiert` dominiert; alle `erfolg` → `erfolg`; `erfolg` gemischt mit anderen → `teilweise`; sonst Vorrang `teilweise` vor `fehler` vor `nicht_gefunden`. Leere Liste oder unbekannter Status wirft `ValueError`. Ein Laufbericht mit `status: teilweise` dokumentiert Teilresultate (z. B. Artikel gelesen, Recherche unvollständig) und verlangt eine nicht-leere `fehler`-Begründung; `teilweise` wird mit Exit `1` abgebildet.
- **Nachweisprüfung (`aggregator/nachweis.py`):** `pruefe_laufbericht(bericht)` prüft Pflichtfelder, Status, statusabhängige Pflichten (`erfolg`/`blockiert`/`fehler`/`teilweise`), doppelte Belegpfade und additive Felder; `pruefe_belege(bericht, projekt_root)` verlangt je Beleg einen relativen, nicht-leeren Pfad unter `daten/roh/<datum>/`; `pruefe_nachweis(projekt_root, datum)` bündelt beides in `NachweisPruefung` (`vorhanden`, `status`, `exit_code`, `belege_geprueft`, `beleg_bestand`, `bericht_probleme`, `beleg_probleme`, `ok`). Die Prüfung ist rein lesend.
- **Prüf-CLI (manueller Fallback):** `python3 -m aggregator.nachweis pruefen --datum YYYY-MM-DD [--projekt-root PFAD] [--json]` (Subbefehl `pruefen`, `haupt(...)`). Eigene Exit-Codes der Prüfung: `0` = Bericht vorhanden und konsistent, `1` = Bericht fehlt oder inkonsistent, `2` = Aufruffehler (ungültige/fehlende Argumente, Meldung auf stderr, keine Dateien). Diese Codes sind unabhängig von den Lauf-Exit-Codes (`0/1/2/3`) der Lauf-CLI (`python3 -m aggregator run`, A6). Textausgabe enthält `datum`, `laufbericht`, `vorhanden`, `status`, `exit_code`, `belege_geprueft`, `beleg_bestand`, `pruefung=ok|fehlerhaft` und bei Befunden `problem=…`; `--json` liefert die Schlüssel `datum`, `laufbericht`, `vorhanden`, `status`, `exit_code`, `belege_geprueft`, `beleg_bestand`, `bericht_probleme`, `beleg_probleme`, `ok`.
- **`--force`/neue `lauf_id`-Semantik:** `entscheide_nachlauf(projekt_root, datum, *, lauf_id=None, force=False, quelle=...)` ist eine reine Leseentscheidung und liefert `NachlaufEntscheidung` (`aktion`: `ausfuehren` | `ueberspringen` | `nacharbeiten`): kein `lauf.json` → `ausfuehren`; `lauf.json` unlesbar oder `status != erfolg` oder abweichende Quelle → `nacharbeiten`; `erfolg` mit `force=True` oder abweichender angefragter `lauf_id` → `nacharbeiten`; sonst `ueberspringen`. `vorherige_lauf_id`, `vorheriger_status` und `vorheriger_bericht_unlesbar` werden mitgeführt.
- **Archivierung und Belegaufbewahrung:** `vorbereiten_nachlauf(...)` archiviert bei `nacharbeiten` die alte `daten/laeufe/<datum>/lauf.json` nach `daten/laeufe/<datum>/lauf_<alte_lauf_id>.json` (nur anlegen, nie überschreiben; ohne lesbare `lauf_id` `lauf_unbekannt.json`; kein Archiv bei `ueberspringen`/`ausfuehren`) und liefert `archiv_pfad` sowie `beleg_bestand`. `belege_zusammenfuehren(alt, neu)` bildet die reihenfolgetreue, duplikatfreie Vereinigung (alt zuerst). Dateien unter `daten/roh/<datum>/` werden erhalten und von keiner A8-Funktion gelöscht, gekürzt oder überschrieben; alte Archive bleiben liegen.
- **Additive Laufbericht-Felder (P4):** Der `Laufbericht` wird am Ende um Felder mit Defaults erweitert, ohne A1/A3-Felder umzubenennen oder umzuordnen: `gestartet_am: str = ""`, `beendet_am: str = ""`, `dauer_sekunden: float | None = None`, `session_id: str | None = None`, `terminanzahl: int = 0`, `recherchiert: int = 0`, `nicht_gefunden: int = 0`, `schreibziele: list[str] = []`, `teilresultate: list[dict] = []`, `vorlauf_lauf_id: str | None = None`. `pruefe_laufbericht` validiert zusätzlich parsebare Zeitstempel mit `beendet_am >= gestartet_am`, `dauer_sekunden >= 0` und `teilresultate` als Liste von Objekten mit `schritt` und gültigem Status.

# Nicht-funktionale Anforderungen

- **Nachvollziehbarkeit:** Jede Ausgabe ist auf Quelle, Abrufzeitpunkt und Lauf-ID zurückführbar.
- **Robustheit:** Validierung vor jedem Schreiben; bei Schemafehlern oder Blockade kein Teil-Schreiben in die Wochendateien ohne gekennzeichneten Laufbericht.
- **Idempotenz:** Wiederholte Läufe desselben Datums erzeugen keine Duplikate.
- **Betrieb:** Ein Tageslauf ist ohne interaktive Eingabe startbar; Timeout und Abbruch sind definiert.
- **Keine Geheimnisse in Dateien/Logs;** Telegram/Config nur über bestehende Werkzeuge.
- **Ressourcen:** sequenzielle Navigation, keine Massenabrufe; Laufzeitbudget konfigurierbar.

# Teststrategie

- **Unit-Tests:** Parser mit dem Beispieltext aus der Anforderung (drei Kategorien, mehrzeilige Termine, Termine ohne Uhrzeit), Datums-Mapping inkl. Sonntag→`samstag.txt`, Writer-Idempotenz/Locking, Schema-Validierung, Quellen-Registry.
- **Runner-Tests:** Mock von `opencode`-Subprozess mit JSON-Events; Timeout- und Fehlerpfade.
- **Browser-Tests:** Moli-Szenarien gegen die Live-Seite durch `tester` (Navigation, Blockade-Erkennung, Beleg-Screenshots inkl. `artikel.png`), nicht in Unit-Suiten; Nachweispflichten und S1/S2-Vorlagen siehe [Live-Prüfmuster](/projekt/live-pruefung.md).
- **Live-/E2E-Nachweis (Option c):** S1 über `python3 -m aggregator.e2e_lauf --datum <D> --mit-agent` mit echtem OpenCode-Lauf (`opencode-go/hy4-flash`), Rückwärtsblättern/Hydration, Belegen, `e2e.json`, Wochendatei und Archiv; S2 über `recherche_lauf --uebersicht-url http://127.0.0.1:8765/blockade` mit eigenem Datum (bestehender S2-Beleg 2026-12-15 bleibt unangetastet). Pflicht je Szenario: konkretes reales Ergebnis + Ablageort. Mock-/Fixture-Tests allein sind kein Abnahme-Nachweis; Dokumentationsabnahme T88.
- **Regression:** bestehende `tools/`- und App-Tests bleiben grün.
