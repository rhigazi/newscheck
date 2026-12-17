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
| Parser/Normalizer | `aggregator/parser.py` | zerlegt Artikeltext in Termine, erkennt Kategorien, Uhrzeiten, Länder, mehrzeilige Einträge |
| Recherche-Orchestrierung | im Agenten + `aggregator/recherche.py` | je Termin Ergebnis recherchieren, Status/Quelle normalisieren |
| Writer | `aggregator/writer.py` | tagesgenaue, idempotente Ausgabe in `montag.txt` … `samstag.txt` |
| Agenten-Definition | `.opencode/agents/news-browser.md` | OpenCode-Agent mit eng begrenzten Rechten und Browser-/Rechercheauftrag |
| Tests | `aggregator/tests/` | Unit-Tests mit Fixtures, Mock-Runner, keine Live-Website in Unit-Tests |

## Ablauf eines Tageslaufs

1. `python3 -m aggregator run [--datum YYYY-MM-DD] [--quelle boerse-stuttgart]` startet den Lauf (Standard-Datum: Vortag in Europe/Berlin).
2. Laufverzeichnis `daten/laeufe/<datum>/` anlegen, Lock setzen, Alt-Lauf idempotent prüfen.
3. Orchestrator ruft den OpenCode-Agenten `news-browser` mit dem Quellenauftrag auf.
4. Agent startet bzw. nutzt `moli serve` mit persistentem Browserprofil, öffnet die Übersichtsseite, sucht den passenden `TAGESVORSCHAU:`-Artikel, folgt dem Link, liest den Artikel und speichert Belege (Screenshot, Roh-HTML/Markdown) unter `daten/roh/<datum>/`.
5. Agent recherchiert jeden Termin über Websuche und gezielte Quellenbesuche (bei Bedarf denselben Browser-Worker) und liefert strukturiertes JSON.
6. Orchestrator validiert das JSON, normalisiert Termine, prüft Pflichtfelder und Quellen.
7. Writer hängt je Kalendertag einen eindeutig markierten Block an die passende Wochendatei an; bereits vorhandene Laufmarker werden übersprungen.
8. Laufbericht `daten/laeufe/<datum>/lauf.json` schreiben (Status, Terminanzahl, Treffer, Blockaden, Session-ID, Dauer, Belegpfade); Exit-Code setzen.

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

**Rechte des Agenten `news-browser` (fail-closed):**
- erlaubt: `read`, `glob`, `grep`, `webfetch`, `websearch`, Browser-/Recherche-Shellbefehle (z. B. `moli *`, `python3 -m aggregator.browser *`)
- Schreiben nur in `daten/roh/**` und `daten/laeufe/**`; keine Änderungen an Code, `wissen/`, Wochendateien oder Git
- keine Subagenten, keine Git-Befehle, keine Netzwerkbefehle außerhalb des Browser-Helfers und der erlaubten Web-Tools

## Agentischer Browser-Worker (Moli)

- **Engine:** `moli serve` (CDP/WebDriver/BiDi) mit eigenem Port; persistentes Profil unter `.browser-profile/` (gitignored), damit Cookies/Consent-Sitzungen erhalten bleiben.
- **Menschenähnliche Navigation:** Seitenaufbau abwarten, lesen, schrittweise scrollen (kleine Inkremente mit unregelmäßigen Pausen), echte Mausbewegungen/Hover vor Klicks, Klicks auf sichtbare Ziele statt direkter URL-Sprünge, gelegentliche Rückwärtsbewegung, keine parallelen Abrufe derselben Quelle.
- **Zeitverhalten:** randomisierte Wartezeiten zwischen Aktionen (Größenordnung 0,4–1,5 s, Lesepausen 2–5 s), konfigurierbar und mit Obergrenze, damit ein Tageslauf endlich bleibt.
- **Session-Hygiene:** Ein Lauf nutzt eine Browser-Session; bei Blockade wird sauber beendet und gemeldet.
- **Blockade-Erkennung:** HTTP 403/429/503, Cloudflare-/Captcha-Marker, leere Hauptinhalte oder fehlende erwartete Seitenelemente → Status `blockiert` mit Beleg-Screenshot; kein Umgehungs-Loop.
- **Belege:** Screenshot(s), extrahierter Artikeltext und Quell-URL mit Abrufzeitpunkt unter `daten/roh/<datum>/`.
- **Fallback:** Wenn `moli serve` nicht startet oder keine Navigation möglich ist, bricht der Lauf mit klarer Meldung ab; kein Rückfall auf rohes `curl`/`requests` gegen blockierende Seiten.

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
- **Altbestand:** Vor dem ersten Schreiben wird der Altbestand gesichert/archiviert (siehe offene Frage Q1 im Konzept; Default: archivieren und leer starten).

# Schnittstellen

- **CLI:** `python3 -m aggregator run [--datum YYYY-MM-DD] [--quelle ID] [--dry-run] [--force]`
- **OpenCode-Auftrag:** JSON-Datei mit Quelle, Bezugsdatum, Zielstruktur, Ausgabepfad für Agenten-Ergebnis; Antwort des Agenten als JSON.
- **Dateien:** Wochendateien, `daten/roh/<datum>/`, `daten/laeufe/<datum>/lauf.json`.
- **Ausgabe-Exit-Codes:** `0` Erfolg, `1` Teil-/Fehler mit Bericht, `2` Aufruffehler, `3` Quelle blockiert. (Detail beim Planner festzulegen.)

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
- **Browser-Tests:** Moli-Szenarien gegen die Live-Seite durch `tester` (Navigation, Blockade-Erkennung, Beleg-Screenshots), nicht in Unit-Suiten.
- **Regression:** bestehende `tools/`- und App-Tests bleiben grün.
