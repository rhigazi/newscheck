---
type: Task
title: 'A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen'
description: Echte Moli-Browser-Anbindung und ausführbarer Live-Lauf, der für A1
  und künftige Aufgaben ein prüfbares Ergebnis mit Belegen erzeugt.
task_status: im Test
phase: 6 Test
aktuell: "PM: Rückfrage S1/Live-Artikel fehlt"
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-05-agentischer-browser-worker.md
owner: ai
freigabe: true
---

# Ziel

Den in A1 angelegten `MoliBrowser`-Stub durch eine echte Moli-Browser-Anbindung ersetzen und einen ausführbaren Live-Lauf bereitstellen, der die Börse-Stuttgart-Übersicht tatsächlich über `moli serve` lädt, den `TAGESVORSCHAU:`-Artikel extrahiert, Belege und Laufbericht unter `daten/` erzeugt und das Ergebnis für die Projektleitung einsehbar macht. Die Live-Prüfung wird als wiederverwendbares Muster für die Abnahme jeder Aufgabe etabliert.

# Akzeptanzkriterien

- `MoliBrowser` ist echt implementiert: nutzt `/root/.local/bin/moli` (`moli serve`) mit persistentem Browserprofil (`.browser-profile/`, gitignored) und lädt die Börse-Stuttgart-Übersicht real; kein direkter HTTP- oder `curl`-Fallback auf blockierte Seiten.
- Ein dokumentierter, ohne manuelle Zwischenschritte startbarer Einstieg führt den A1-Ablauf live für ein Bezugsdatum aus und erzeugt `daten/roh/<datum>/` mit Belegen (Übersichts-HTML, Artikel-HTML und -Text, Screenshot) sowie `daten/laeufe/<datum>/lauf.json` mit Artikel-URL, Abrufzeitpunkt und Belegpfaden.
- Ein echter Live-Lauf wurde mindestens einmal erfolgreich ausgeführt; das Ergebnis (Belege, extrahierter Artikeltext, Laufbericht) liegt im Projekt vor und ist für die Projektleitung über einen dokumentierten Weg einsehbar.
- Blockade/Captcha/Cloudflare wird als `blockiert` mit Screenshot belegt; der Lauf endet sauber und ohne Umgehungsschleife.
- Falls der Lauf über OpenCode `opencode run` angesteuert wird, ist `.opencode/agents/news-browser.md` als dedizierter Agent mit eng begrenzten Rechten definiert (Schreiben nur unter `daten/roh/**` und `daten/laeufe/**`, keine Code-, Git- oder Wissensänderungen); der Lauf funktioniert nicht-interaktiv.
- Die Live-Prüfung ist als Muster für Folgeaufgaben in den Projektunterlagen dokumentiert: jedes `tester`-Szenario einer Aufgabe benennt ein konkretes reales Ergebnis (Datei, URL, Screenshot oder CLI-Ausgabe) samt Ablageort, das die Projektleitung einsehen kann; Mock-/Fixture-Tests allein genügen nicht als Abnahme-Nachweis.
- Die Live-Szenarien S1/S2 aus A1 sind ausgeführt und mit Beleg im Abschnitt `# Ergebnisse` dieser Aufgabe dokumentiert.
- Unit-Tests bleiben grün (`python3 -m pytest aggregator/tests/ -q`); keine neuen Abhängigkeiten ohne Ansage und Begründung; bekannte vorbestehende Testfehler werden nicht als A9-Regression gewertet.

# Testfälle (TDD)

Alle Unit-/Integrationstests laufen ohne Live-Website, ohne Netzwerk und ohne laufenden Moli-Prozess; echte Moli-/Netzwerkzugriffe sind ausschließlich Teil der Live-Szenarien S1/S2 des `tester`. Ausführung: `python3 -m pytest aggregator/tests/ -q`. Die Nummerierung setzt A1 (T1–T20) fort.

| Nr. | Testfall | Eingabe/Setup | Erwartetes Ergebnis | AK-Bezug | Paket |
|---|---|---|---|---|---|
| T21 | `MoliBrowser` nutzt Standard-Bin und startet Transport einmal | `MoliBrowser(transport=FakeTransport())`; `lade("https://example.test/seite")`; injizierte Uhr | Transport wird genau einmal gestartet; Standard-Bin ist `/root/.local/bin/moli` (nicht PATH); `Seitenabruf.abgerufen_am` ist zeitzonenbehaftet in `Europe/Berlin`; Rückgabe enthält finale URL, HTML und Status des Transports | AK1 | P1 |
| T22 | Mehrere Seitenabrufe nutzen dieselbe Transport-/Browser-Session | FakeTransport liefert für zwei URLs unterschiedliche `(finale_url, html, status_code)`; zwei `lade()`-Aufrufe | Zwei korrekte `Seitenabruf`-Objekte; Transport `navigiere` zweimal, Start genau einmal; kein direkter HTTP-Aufruf an die Ziel-URL | AK1 | P1 |
| T23 | Screenshot und idempotenter Abschluss | FakeTransport liefert PNG-Bytes (`\x89PNG\r\n\x1a\n…`); `screenshot()`; `schliesse()` zweimal | `screenshot()` liefert exakt die PNG-Bytes; `beende()` genau einmal; zweites `schliesse()` wirft nicht; Profilpfad bleibt erhalten | AK1, AK4 | P1 |
| T24 | Fehlender/startunfähiger Moli-Binary bricht klar ab, ohne HTTP-Fallback | Fake-Prozessstart wirft `FileNotFoundError` bzw. Statusabfrage läuft bis Timeout; Spy auf Transport/Netzwerk | `AbrufFehler` mit Hinweis auf `/root/.local/bin/moli` bzw. `moli serve`; kein Aufruf der Ziel-URL über urllib/requests/curl; `schliesse()` räumt auf | AK1 | P1 |
| T25 | Navigationsfehler/Timeout wird zu `AbrufFehler` | FakeTransport `navigiere` wirft Timeout-/CDP-Fehler | `AbrufFehler` mit URL in der Meldung; `MoliBrowser.schliesse()` beendet Transport; keine ungefangene Exception | AK1 | P1 |
| T26 | `MoliServeTransport` bildet Prozessargumente und wartet auf `/status` | Fake-HTTP liefert zuerst `ready:false`, dann `ready:true`; feste Port-/Profilangabe; Timeout-Fall | Prozessaufruf enthält `serve`, `--lazy`, `--host 127.0.0.1`, `--port <port>`, `--profile-dir <profil>`; Polling endet bei `ready:true`; bei Timeout `AbrufFehler("moli serve …")` und Prozess wird beendet | AK1 | P1 |
| T27 | Erfolgspfad schreibt Screenshot als Beleg | `erfasse_tagesvorschau` mit `FixtureBrowser` (Übersicht + Artikel, PNG-Bytes), `tmp_path`, feste Uhr | `status == "erfolg"`; `daten/roh/<datum>/artikel.png` enthält die Screenshot-Bytes; `belege["artikel_screenshot"]` zeigt darauf; `lauf.json` enthält vier Belegpfade inkl. `daten/roh/<datum>/artikel.png`; `browser.schliesse()` wurde aufgerufen | AK2 | P2 |
| T28 | Live-Einstieg führt A1-Ablauf aus und legt Belege/Laufbericht an | `live_lauf.haupt(["--datum", "2026-12-16"], browser_fabrik=FakeMoliBrowser, projekt_root=tmp_path, uhr=feste_uhr)` | Exit-Code `0`; Stdout nennt `status=erfolg`, `artikel_url`, `laufbericht=daten/laeufe/2026-12-16/lauf.json` und Belegpfade; Dateien `daten/roh/2026-12-16/{uebersicht.html,artikel.html,artikel.txt,artikel.png}` sowie `daten/laeufe/2026-12-16/lauf.json` mit Artikel-URL, Abrufzeitpunkt und Belegpfaden vorhanden; Browser `schliesse()` aufgerufen | AK2 | P3 |
| T29 | Default-Bezugsdatum und `--datum`-Validierung des Live-Einstiegs | `haupt([], uhr=2026-01-01T08:00+01:00)`; `haupt(["--datum", "2026-12-16"])`; `haupt(["--datum", "ungueltig"])` | Default nutzt `2025-12-31` (Vortag in `Europe/Berlin`); explizites Datum `2026-12-16`; ungültiges Datum liefert Exit-Code `2` und stderr-Meldung, keine Dateien unter `tmp_path` | AK2, Entscheidung Bezugsdatum | P3 |
| T30 | Exit-Codes und Statusabbildung des Live-Einstiegs | Fake-Browser liefert `nicht_gefunden`, `blockiert` und `fehler`; jeweils `haupt(["--datum", "2026-12-16"], …)` | `nicht_gefunden` → Exit `1` und `lauf.json`-Status `nicht_gefunden`; `blockiert` → Exit `3`, Status `blockiert` und `blockade_*.png`; `fehler` → Exit `1`, `fehler_code` gesetzt; Ausgabe nennt jeweils den Laufberichtpfad | AK2, AK4 | P3 |
| T31 | Blockade der Übersicht über realen `MoliBrowser`-Pfad, kein Retry | `MoliBrowser(transport=FakeTransport(...))` liefert Status `403` + Cloudflare-HTML + Screenshot; `erfasse_tagesvorschau` | `status == "blockiert"`, `fehler_code` `http_403` oder `cloudflare_marker`; `daten/roh/<datum>/uebersicht.html` und `blockade_uebersicht.png` vorhanden; kein `artikel.html`/`artikel.txt`; `navigiere` genau einmal, `beende` genau einmal; `lauf.json`-Status `blockiert` | AK4 | P1 |
| T32 | Blockade des Artikels nach erfolgreicher Übersicht | `MoliBrowser(transport=FakeTransport(...))`: Übersicht `200`, Artikel `403`/Cloudflare; `erfasse_tagesvorschau` | `status == "blockiert"`; `uebersicht.html`, `artikel.html`, `blockade_artikel.png` vorhanden; kein `artikel.txt`; `navigiere` genau zweimal; sauberer Abschluss ohne Umgehungsschleife | AK4 | P1 |
| T33 | Screenshot-Fehler im Erfolgspfad wird nicht als Erfolg geführt | Fake-Browser mit Übersicht + Artikel, `screenshot()` wirft `AbrufFehler("Screenshot nicht möglich")` | Kein Absturz; `status == "fehler"`, `fehler_code == "screenshot_fehler"`, `bericht.fehler` enthält Hinweis; `uebersicht.html`, `artikel.html`, `artikel.txt` vorhanden, `artikel.png` fehlt; `browser.schliesse()` aufgerufen | AK2 | P2 |
| T34 | Dedizierter Agent ist fail-closed definiert | Datei `.opencode/agents/news-browser.md` lesen/parsen | Datei existiert; Frontmatter/Regeln: Schreiben nur unter `daten/roh/**` und `daten/laeufe/**` erlaubt, Schreiben auf `**`/Code/`wissen/`/Git gesperrt; Shell nur `/root/.local/bin/moli *` und `python3 -m aggregator.live_lauf *` erlaubt, keine Git-/Subagenten-Rechte; Body beschreibt nicht-interaktive Ausführung | AK5 | P5 |
| T35 | Live-Prüfmuster und Spec sind dokumentiert | `wissen/projekt/live-pruefung.md` und `wissen/projekt/technische-spec.md` prüfen (Akzeptanzprüfung reviewer/tester) | Doku nennt Startbefehl `python3 -m aggregator.live_lauf`, Exit-Codes, Ablageorte `daten/roh/<datum>/…` und `daten/laeufe/<datum>/lauf.json`, Pflicht je `tester`-Szenario: konkretes reales Ergebnis + Ablageort, Aussage „Mock-/Fixture-Tests allein kein Abnahme-Nachweis“, Blockade-Nachweis S2, Bezugsdatum Vortag `Europe/Berlin`, `.browser-profile/` gitignored; Spec nennt `aggregator/live_lauf.py`, `artikel.png`, `--lazy`/CDP und verweist auf die Live-Prüfung | AK6 | P4 |
| T36 | Regression und Abhängigkeiten | `python3 -m pytest aggregator/tests/ -q`; Diff auf Abhängigkeitsdateien und `.gitignore` | Alle Tests grün (A1 T1–T20 angepasst + A9 T21–T35); keine neuen Abhängigkeiten; `.gitignore` ignoriert `.browser-profile/`, `daten/roh/` und `daten/laeufe/` | AK8 | P1–P5 |

### Live-Szenarien für `tester` (S1/S2 aus A1)

Die Szenarien werden nach Umsetzung von P1–P4 durch den `tester` ausgeführt und mit konkretem Ist-Ergebnis unter `# Ergebnisse` dokumentiert. Sie verwenden den echten Moli-Browser und die echte Börse-Stuttgart-Seite; Mocks/Fixtures genügen nicht. Details des Prüfmusters stehen in `wissen/projekt/live-pruefung.md`.

**S1 — Live-Erfolg (A1-Ablauf):**

- **Befehl:** `python3 -m aggregator.live_lauf --datum <Vortag YYYY-MM-DD>` (ohne `--datum` wird der Vortag in `Europe/Berlin` verwendet). Der Einstieg startet `moli serve` selbst; keine manuellen Zwischenschritte.
- **Erwartetes reales Ergebnis:** Exit-Code `0`; Ausgabe enthält `status=erfolg`, die absolute Börse-Stuttgart-Artikel-URL und den Laufberichtpfad. `daten/roh/<datum>/uebersicht.html` (nicht leer, keine Cloudflare-/Captcha-Seite), `daten/roh/<datum>/artikel.html`, `daten/roh/<datum>/artikel.txt` (extrahiert, enthält die Termine des Tages) und `daten/roh/<datum>/artikel.png` (gültiges PNG, > 0 Bytes) sind vorhanden. `daten/laeufe/<datum>/lauf.json` enthält `status: "erfolg"`, `artikel_url` (absolute `https://www.boerse-stuttgart.de/…`-URL), `abgerufen_am` (ISO-Zeitpunkt mit Berlin-Offset) und `belege` mit allen vier Rohpfaden.
- **Ablageort:** `daten/roh/<datum>/` und `daten/laeufe/<datum>/lauf.json` (beide gitignored, bis zur Abnahme aufbewahren).
- **Dokumentation im `# Ergebnisse`:** Datum, Befehl, Exit-Code, Bezugsdatum, Status, Artikel-URL, Liste der Belegpfade, Screenshot-Pfad, kurzer Auszug aus `artikel.txt` und `lauf.json`, bestanden/nicht bestanden.

**S2 — Blockade/Nachweis sauberer Abbruch:**

- **Vorbereitung:** Lokaler Blockade-Server auf `127.0.0.1:8765`, der jede Anfrage mit HTTP `403` und dem Cloudflare-Fixture `aggregator/tests/fixtures/boerse_stuttgart/blockade_cloudflare.html` beantwortet (Python-Standardbibliothek, kein Eingriff in die Produktions-URL; Beispielkommando in `wissen/projekt/live-pruefung.md`).
- **Befehl:** `python3 -m aggregator.live_lauf --datum <S2-Datum> --uebersicht-url http://127.0.0.1:8765/blockade` mit eigenem Bezugsdatum (z. B. Vortag minus ein Tag), damit die S1-Belege unter `daten/roh/<Vortag>/` unverändert erhalten bleiben.
- **Erwartetes reales Ergebnis:** Exit-Code `3`; Prozess endet innerhalb des konfigurierten Timeouts ohne Wiederholungs-/Umgehungsschleife; `daten/laeufe/<S2-Datum>/lauf.json` mit `status: "blockiert"` und `fehler_code` (`http_403` oder `cloudflare_marker`); `daten/roh/<S2-Datum>/uebersicht.html` und `daten/roh/<S2-Datum>/blockade_uebersicht.png` (gültiges PNG, > 0 Bytes) vorhanden; kein `artikel.html` und kein `artikel.txt`.
- **Ablageort:** `daten/roh/<S2-Datum>/blockade_uebersicht.png`, `daten/roh/<S2-Datum>/uebersicht.html`, `daten/laeufe/<S2-Datum>/lauf.json`.
- **Dokumentation im `# Ergebnisse`:** Datum, Befehl, Exit-Code, Status, `fehler_code`, Belegpfade inkl. Screenshot, Dauer/Beendigungsverhalten, bestanden/nicht bestanden.

# Planung (TDD)

## Leitentscheidungen

- **Echter Moli-Adapter statt Stub:** `MoliBrowser` bleibt öffentlich in `aggregator/beschaffung.py` importierbar (Protocol `Browser`, `Seitenabruf`, `AbrufFehler` bleiben unverändert). Die Implementierung liegt in neuem Modul `aggregator/moli_browser.py`; `beschaffung.py` instanziiert/verdrahtet es. Es gibt keinen HTTP-/`curl`-/`requests`-Fallback auf Zielseiten und keinen stillen Rückfall auf Fixtures.
- **Moli-Start:** Prozessaufruf exakt `/root/.local/bin/moli serve --lazy --host 127.0.0.1 --port <freier oder angegebener Port> --profile-dir <Profil>`. `--lazy` ist erforderlich, damit `Page.captureScreenshot` funktioniert (ohne Layout meldet Moli „unsupported operation“); das wurde in einer lokalen Probe mit `moli 1.1.32` verifiziert. Standardprofil ist `.browser-profile/` im Projektroot (persistent, gitignored, per `--profil` überschreibbar).
- **Steuerungsprotokoll:** `moli serve` wird über CDP (`/json/list`, WebSocket) gesteuert; `websocket-client` ist gemäß technischer Spec bereits vorhanden und damit keine neue Abhängigkeit. Lokale Steuer-HTTP-Aufrufe (`/status`, `/json/list`) gehen ausschließlich an `127.0.0.1`; der Zielseitenabruf läuft im Moli-Browser. Der HTTP-Status der Hauptnavigation wird über CDP `Network.responseReceived` (Typ `Document`) erfasst, HTML über `Runtime.evaluate` (`document.documentElement.outerHTML`), Screenshot über `Page.captureScreenshot`.
- **Start- und Fehlerverhalten:** `MoliBrowser` startet den Transport lazy beim ersten `lade()`/`screenshot()`; `schliesse()` ist idempotent und beendet Session/Prozess sauber. Fehlender Binary, Start-Timeout, Navigationsfehler und CDP-Fehler führen zu `AbrufFehler` mit klarer Meldung; kein unendliches Warten, keine Retry-Schleife bei Blockade. Standardpfad `/root/.local/bin/moli` ist nicht im PATH, wird aber als absoluter Default verwendet.
- **Dokumentierter Live-Einstieg:** Neues Modul `aggregator/live_lauf.py`, startbar mit `python3 -m aggregator.live_lauf [--datum YYYY-MM-DD] [--profil PFAD] [--uebersicht-url URL] [--port N] [--moli-bin PFAD]`. Es startet `moli serve` selbst über `MoliBrowser` und ruft `erfasse_tagesvorschau` auf; keine manuellen Zwischenschritte. `--uebersicht-url` ist eine additive Test-/S2-Option (Default bleibt die echte `UEBERSICHT_URL`). Exit-Codes: `0` = `erfolg`, `3` = `blockiert`, `1` = `fehler` oder `nicht_gefunden`, `2` = Aufruffehler (ungültiges Datum/Argumente). Die erwarteten Pfade werden auf Stdout ausgegeben.
- **Bezugsdatum:** Standard ist der Vortag in `Europe/Berlin` über `bezugsdatum_standard(uhr_jetzt())` aus `boerse_stuttgart.py`; kein passender Artikel führt zu `nicht_gefunden` (Status wie in A1, Exit `1`).
- **Belege bei Erfolg:** `erfasse_tagesvorschau` speichert zusätzlich zum bisherigen Ablauf `daten/roh/<datum>/artikel.png` (Screenshot der Artikelseite) mit Belegschlüssel `artikel_screenshot` und nimmt den Pfad in `lauf.json` unter `belege` auf. Screenshot-Fehler im Erfolgspfad gelten nicht als Erfolg (`status: "fehler"`, `fehler_code: "screenshot_fehler"`), damit ein Live-Erfolg die geforderten Belege garantiert. Blockade-Screenshots (`blockade_uebersicht.png`, `blockade_artikel.png`) bleiben wie in A1.
- **Abgrenzung A5/A6:** A9 liefert den Integrationsschnitt (`MoliBrowser` + `MoliServeTransport`) und den konkreten Live-Nachweis für A1; die generische menschenähnliche Navigationsausbaustufe (Wartesequenzen, Scroll-/Mausprimitive, Retry-/Robustheitslogik) bleibt A5. Der vollständige Tageslauf/Registry/`python3 -m aggregator run` bleibt A6. Der Live-Einstieg `live_lauf` ist kein Ersatz für A6, sondern der dokumentierte, schlanke A9-Nachweispfad.
- **OpenCode-Agent:** `.opencode/agents/news-browser.md` wird als dedizierter, nicht-interaktiver Agent mit fail-closed Rechten angelegt (Schreiben nur `daten/roh/**` und `daten/laeufe/**`, keine Code-/Git-/Wissensänderungen, Shell nur für Moli/Live-Einstieg). Der primäre A9-Nachweis läuft direkt über `python3 -m aggregator.live_lauf`; A6 verdrahtet später `opencode run --agent news-browser`.
- **Live-Prüfmuster:** Neue Projektunterlage `wissen/projekt/live-pruefung.md` legt fest: (1) jedes `tester`-Szenario nennt konkretes reales Ergebnis und Ablageort; (2) Mock-/Fixture-Tests allein sind kein Abnahme-Nachweis; (3) Belegmindestumfang und `# Ergebnisse`-Format; (4) Aufbewahrung der gitignorierten `daten/`-Belege bis zur Abnahme; (5) Blockade-Nachweis mit lokalem Fixture-Server und getrenntem Bezugsdatum. Die technische Spec wird um Live-Einstieg, Profil, `--lazy`/CDP und Erfolgs-Screenshot ergänzt.

## Module und Schnittstellen

- **`aggregator/moli_browser.py` (neu):**
  - Konstanten `MOLI_BIN = Path("/root/.local/bin/moli")`, `STANDARD_PROFIL_DIR = Path(".browser-profile")`.
  - `MoliTransport`-Protocol: `starte() -> None`, `navigiere(url: str) -> tuple[str, str, int]` (finale URL, HTML, HTTP-Status), `screenshot() -> bytes`, `beende() -> None`.
  - `MoliServeTransport`: startet den Moli-Prozess mit obigen Argumenten, wartet per `/status` auf `ready: true` (Timeout), verbindet CDP-WebSocket zum Page-Target, aktiviert `Page`/`Network`, navigiert, wartet auf `Page.loadEventFired` (Timeout), liefert Status/HTML/Screenshot; beendet Websocket und Prozess (terminate, notfalls kill) in `beende()`. Injizierbare Abhängigkeiten (`prozess_start`, `ws_connect`, `http_get`, `uhr`) für Unit-Tests.
  - Fehler werden als `AbrufFehler` (ggf. Unterklasse) gemeldet; Meldungen nennen `moli serve`/Pfad und Ursache.
- **`aggregator/beschaffung.py` (geändert):** `MoliBrowser`-Stub wird durch echte Implementierung ersetzt, die intern `MoliServeTransport` nutzt. Konstruktor: `MoliBrowser(profile_dir=STANDARD_PROFIL_DIR, moli_bin=MOLI_BIN, host="127.0.0.1", port=None, timeout=…, transport=None, uhr=uhr_jetzt)`. `lade(url)` liefert `Seitenabruf(url=finale_url, html=html, status_code=status, abgerufen_am=uhr())`; `screenshot()` liefert PNG-Bytes; `schliesse()` idempotent. Das `Browser`-Protocol bleibt unverändert.
- **`aggregator/tagesvorschau.py` (geändert):** `erfasse_tagesvorschau(..., uebersicht_url: str = UEBERSICHT_URL)` nutzt die übergebene URL für den Übersichtsabruf und als Fallback-Basis; Standard unverändert. Bei Erfolg nach dem Artikeltext wird `screenshot_sichern("artikel_screenshot", "artikel.png")` mit strikter Fehlerbehandlung (`fehler_code: "screenshot_fehler"`, Status `fehler`) aufgerufen. `finally: browser.schliesse()` bleibt.
- **`aggregator/live_lauf.py` (neu):** `haupt(argv: list[str] | None = None, *, browser_fabrik=MoliBrowser, projekt_root: Path | None = None, uhr=uhr_jetzt, ausgabe=sys.stdout, fehler_ausgabe=sys.stderr) -> int`. Argumente `--datum`, `--profil`, `--uebersicht-url`, `--port`, `--moli-bin`; Default-Datum `bezugsdatum_standard(uhr())`; ruft `erfasse_tagesvorschau` auf, gibt Status/URL/Belegpfade/Laufberichtpfad aus und bildet Status auf Exit-Codes ab. `python3 -m aggregator.live_lauf` ist der dokumentierte Einstieg.
- **`.opencode/agents/news-browser.md` (neu):** Dedizierter Agent (Frontmatter mit `mode: subagent`, Modell/Farbe wie Projektschema), fail-closed Rechte: Schreiben nur `daten/roh/**` und `daten/laeufe/**`, Schreib-Deny für `**` (Code, `wissen/`, Wochendateien, Git); Shell-Allow nur `/root/.local/bin/moli *` und `python3 -m aggregator.live_lauf *`, Shell-Deny für `*` (insbesondere `git *`, `rm *`); keine Subagenten; Body beschreibt den nicht-interaktiven Browser-/Rechercheauftrag und verweist auf `--lazy`, Profil und Belegpfade.
- **`wissen/projekt/live-pruefung.md` (neu):** Verbindliches Live-Prüfmuster für alle Folgeaufgaben inklusive S1/S2-Beispiel, Belegpflichten und `# Ergebnisse`-Vorlage.
- **`.gitignore` (geändert):** Eintrag `.browser-profile/` ergänzen (neben vorhandenen `daten/roh/` und `daten/laeufe/`).

## Granulare Umsetzungspakete (Reihenfolge, Abhängigkeiten, Konflikte)

| Paket | Priorität | Ziel und TDD-Schritte | Abhängigkeiten | Betroffene Dateien | Konfliktmarkierung |
|---|---|---|---|---|---|
| P1: Moli-Adapter & Transport | hoch | 1. Tests T21–T26, T31, T32 sowie angepasstes T3 schreiben und rot laufen lassen (`test_moli_browser.py` neu, `test_beschaffung.py` anpassen). 2. `MoliServeTransport`/CDP-Client und echtes `MoliBrowser` implementieren. 3. Tests grün, `schliesse()`/Fehlerpfade prüfen. | — | `aggregator/moli_browser.py` (neu), `aggregator/beschaffung.py`, `aggregator/tests/test_moli_browser.py` (neu), `aggregator/tests/test_beschaffung.py` | Keine Überschneidung mit P2 (P2 nutzt `tagesvorschau.py`/`test_tagesvorschau.py`); **parallel zu P2 möglich**. Gemeinsame `aggregator/`-Wurzel nur über getrennte Dateien. |
| P2: Erfolgs-Screenshot & Übersicht-Override | hoch | 1. Tests T27, T33 schreiben und bestehende T13/T14 auf neuen Beleg (`artikel.png` + `artikel_screenshot`) anpassen; rot. 2. `tagesvorschau.py`: optionalen `uebersicht_url`-Parameter und strikten Erfolgs-Screenshot implementieren. 3. Fokussierte Tests grün. | — (parallel zu P1 möglich) | `aggregator/tagesvorschau.py`, `aggregator/tests/test_tagesvorschau.py` | Keine Überschneidung mit P1; **parallel zu P1 möglich**. Nicht parallel mit P3 auf `tagesvorschau.py`-Nutzung, P3 liest nur. |
| P3: Live-Einstieg & Gitignore | hoch | 1. Tests T28–T30 (inkl. Exit-Codes, Default-Datum, `--uebersicht-url`) in `test_live_lauf.py` schreiben; rot. 2. `live_lauf.py` implementieren, `.gitignore` um `.browser-profile/` ergänzen. 3. Tests grün, `python3 -m aggregator.live_lauf --help` prüfen. | P1, P2 | `aggregator/live_lauf.py` (neu), `aggregator/tests/test_live_lauf.py` (neu), `.gitignore` | **Sequenziell nach P1 und P2** (importiert/verdrahtet beide Schnittstellen). Keine Dateiüberschneidung mit P4/P5. |
| P4: Live-Prüfmuster & Spec/Doku | hoch | 1. `wissen/projekt/live-pruefung.md` mit Prüfmuster, Befehlen, Exit-Codes, Belegpflichten, S1/S2-Vorlage und Aufbewahrung schreiben. 2. `wissen/projekt/technische-spec.md` um Live-Einstieg, `.browser-profile/`, `--lazy`/CDP, `artikel.png`, Exit-Codes und Verweis auf `live-pruefung.md` ergänzen. 3. T35 (Doku-Akzeptanzprüfung) gegenlesen. | P3 (Befehle/Exit-Codes); P5 (Agent-Verweis) kann parallel laufen | `wissen/projekt/live-pruefung.md` (neu), `wissen/projekt/technische-spec.md` | Keine Überschneidung mit P1–P3; **parallel zu P5 möglich**. Abhängigkeit von P3 für exakte Befehle/Pfade. |
| P5: Agent `news-browser` | mittel | 1. `.opencode/agents/news-browser.md` mit fail-closed Rechten und nicht-interaktiver Anleitung anlegen. 2. T34 prüfen (Rechte, Pfade, kein Git/Schreiben außerhalb `daten/roh/**`/`daten/laeufe/**`). | — (kann nach P1–P3 parallel zu P4 laufen; im Ablauf nach P3 empfohlen) | `.opencode/agents/news-browser.md` (neu) | Keine Dateiüberschneidung mit anderen Paketen; **parallel zu P4 möglich**. |
| P6: Live-Lauf S1/S2 & Ergebnisnachweis (`tester`) | hoch | 1. Nach grüner Unit-Suite P1–P4 `python3 -m pytest aggregator/tests/ -q` bestätigen. 2. S1 auf echter Börse-Stuttgart-Seite ausführen; Exit, Status, Artikel-URL, Belege/Screenshot prüfen. 3. S2 mit lokalem Blockade-Server und getrenntem Bezugsdatum ausführen; Exit `3`, Status `blockiert`, Screenshot prüfen. 4. Ist-Ergebnisse mit konkreten Pfaden/URLs unter `# Ergebnisse` dokumentieren. | P1–P4 (P5 nur bei OpenCode-Nutzung) | `daten/roh/<datum>/**`, `daten/laeufe/<datum>/**` (gitignored, Laufzeit); `wissen/aufgaben/a9-moli-browser-live-tests.md` (`# Ergebnisse`) | Keine Überschneidung mit Coder-Dateien; **sequenziell nach P1–P4**. Nicht parallel zu P7. |
| P7: OKF-Abschluss (`documenter`) | niedrig | Nach P6 Feature-/Index-/Log-Einträge zu A9 und Live-Prüfmuster aktualisieren. | P6 | `wissen/features/agentischer-browser-worker.md`, `wissen/features.md`, `wissen/log.md`, ggf. `wissen/aufgaben/index.md` | Sequenziell nach P6; kein Konflikt mit Code-Paketen. |

## Konflikt- und Abhängigkeitsprüfung

- **P1 und P2** bearbeiten getrennte Dateien (`beschaffung.py`/`moli_browser.py`/`test_beschaffung.py`/`test_moli_browser.py` vs. `tagesvorschau.py`/`test_tagesvorschau.py`) und können parallel an zwei `coder`-Sessions vergeben werden.
- **P3** setzt auf den Schnittstellen aus P1 und P2 auf und darf erst danach starten; es ändert keine Datei aus P1/P2.
- **P4 und P5** bearbeiten ausschließlich Doku bzw. Agenten-Datei und überschneiden sich nicht; beide nach P3 einplanen (P4 braucht die finalen Befehle/Exit-Codes).
- **P6** ist ein reiner `tester`-Lauf gegen die echte Seite bzw. den lokalen Blockade-Server; er schreibt nur in gitignorierte `daten/`-Pfade und in `# Ergebnisse` der A9-Aufgabe. Vor P6 müssen alle Unit-Tests grün sein.
- **Grenzen zu A5/A6/A8:** A5 darf `aggregator/moli_browser.py` später um menschenähnliche Navigationsprimitive erweitern, ohne das `Browser`-Protocol oder `MoliTransport` zu brechen; A6 darf `live_lauf`-Bausteine für `python3 -m aggregator run` nutzen, aber nicht die A9-Belegpfade/-Semantik ändern; A8 darf `lauf.json` additiv erweitern. Änderungen an `aggregator/beschaffung.py` (`Browser`-Protocol) oder `laufbericht.py`-A1-Feldern wären ein Konflikt und benötigen Rückabstimmung mit A1/A9.

## Offene Punkte / Default-Annahmen (nicht blockierend)

- **Q1 (Default): S2-Blockade-Nachweis.** Für S2 wird ein lokaler Python-Fixture-Server mit HTTP `403` und Cloudflare-Fixture über `--uebersicht-url` verwendet und ein eigenes Bezugsdatum gewählt, damit S1-Belege erhalten bleiben. Falls die echte Seite bei S1 bereits blockiert, dokumentiert der `tester` dies zusätzlich als realen Blockade-Befund; es wird keine Umgehung versucht.
- **Q2 (Default): Exit-Code `nicht_gefunden`.** Die Spec nennt `0` Erfolg, `1` Teil-/Fehler mit Bericht, `2` Aufruffehler, `3` Quelle blockiert. `nicht_gefunden` wird als Exit `1` mit vorhandenem `lauf.json`-Bericht geführt, bis die Projektleitung anders entscheidet.
- **Q3 (Default): Agent-Datei in A9.** `.opencode/agents/news-browser.md` wird in A9 angelegt, obwohl der primäre Live-Nachweis direkt über `python3 -m aggregator.live_lauf` läuft; A6 verdrahtet `opencode run --agent news-browser`. Damit ist die Bedingung aus dem Akzeptanzkriterium erfüllt und US-05 vorbereitet.
- **Q4 (Default): Erfolgs-Screenshot strikt.** Fehlt der Screenshot im Erfolgspfad, gilt der Lauf als `fehler` (`screenshot_fehler`) statt still `erfolg`; Blockade-Screenshot-Fehler bleiben wie in A1 nicht fatal (`blockiert` mit Hinweis).

# Kontext

- User Story: [us-05-agentischer-browser-worker](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- Bezug: A1 (deterministischer Kern; `MoliBrowser`-Stub in `aggregator/beschaffung.py`), A5 (Browser-Worker), A6 (OpenCode-Tageslauf), A8 (Laufnachweis) sowie [technische Spec](/projekt/technische-spec.md) Abschnitte „Agentischer Browser-Worker (Moli)“ und „OpenCode-Automatisierung“.
- Projektleitung: A1 wird ohne echten Live-Test nicht abgenommen; jede Aufgabe soll so getestet werden können, dass ein echtes, für die Projektleitung einsehbares Ergebnis entsteht.
- Abgrenzung: A9 liefert den Integrationsschnitt und echten Live-Nachweis für A1 und das Live-Prüfmuster; die generische Ausbaustufe von Browser-Worker (A5) und Tageslauf/CLI (A6) bleibt bei den bestehenden Aufgaben. Der `planner` legt die Schnittstellen abgestimmt fest.
- Entscheidungen: `moli` liegt unter `/root/.local/bin/moli` (nicht im Standard-PATH); `daten/roh/` und `daten/laeufe/` sind gitignored; Bezugsdatum ist standardmäßig der Vortag in `Europe/Berlin`; kein passender Artikel ergibt `nicht_gefunden`; Live-Szenario wird durch den `tester` begleitet.
- Lokale Befundaufnahme (rein lesend): `moli 1.1.32` unter `/root/.local/bin/moli`; `moli serve --lazy` liefert per CDP/WebDriver Seitenquelle, Screenshot und HTTP-Status (lokal verifiziert); ohne Layout-Option schlägt `Page.captureScreenshot` fehl. `opencode v2.5.1` ist vorhanden; `.opencode/agents/` enthält coder/documenter/planner/reviewer/tester, `news-browser.md` fehlt noch. `.gitignore` enthält `daten/roh/` und `daten/laeufe/`, aber noch nicht `.browser-profile/`.

# Betroffene Dateien

**Neu:**

- `aggregator/moli_browser.py` (`MOLI_BIN`, `STANDARD_PROFIL_DIR`, `MoliTransport`, `MoliServeTransport`/CDP-Client, Fehlerbehandlung)
- `aggregator/live_lauf.py` (`haupt`, CLI `python3 -m aggregator.live_lauf`, Exit-Codes)
- `aggregator/tests/test_moli_browser.py` (T21–T26, T31, T32)
- `aggregator/tests/test_live_lauf.py` (T28–T30)
- `.opencode/agents/news-browser.md` (dedizierter, fail-closed, nicht-interaktiver Agent)
- `wissen/projekt/live-pruefung.md` (Live-Prüfmuster für Folgeaufgaben inkl. S1/S2-Vorlage)

**Geändert:**

- `aggregator/beschaffung.py` (`MoliBrowser`-Stub durch echte Implementierung ersetzt, Standard-Bin/Profil/Transport; `Browser`-Protocol unverändert)
- `aggregator/tagesvorschau.py` (Erfolgs-Screenshot `artikel.png`/`artikel_screenshot` mit `screenshot_fehler`-Pfad; optionaler Parameter `uebersicht_url`)
- `aggregator/tests/test_beschaffung.py` (T3 von Stub-`NotImplementedError` auf echte Schnittstelle mit injiziertem Transport umstellen)
- `aggregator/tests/test_tagesvorschau.py` (T13/T14 um `artikel.png`/`artikel_screenshot` ergänzen; T27/T33, ggf. `uebersicht_url`)
- `.gitignore` (`.browser-profile/` ergänzen; `daten/roh/` und `daten/laeufe/` bleiben)
- `wissen/projekt/technische-spec.md` (Live-Einstieg, Profil/`--lazy`/CDP, Erfolgs-Screenshot, Exit-Codes, Verweis Live-Prüfmuster)
- `wissen/aufgaben/a9-moli-browser-live-tests.md` (`# Ergebnisse` durch `tester`/`documenter` nach P6)
- `wissen/features/agentischer-browser-worker.md`, `wissen/features.md`, `wissen/log.md`, ggf. `wissen/aufgaben/index.md` (OKF-Pflege durch `documenter` nach P6)

**Zur Laufzeit erzeugt (gitignored, nicht handgepflegt):**

- `daten/roh/<datum>/uebersicht.html`, `artikel.html`, `artikel.txt`, `artikel.png`
- `daten/roh/<datum>/blockade_uebersicht.png`, `blockade_artikel.png` (bei Blockade)
- `daten/laeufe/<datum>/lauf.json`
- `.browser-profile/` (persistentes Moli-Profil)

# Ergebnisse

### Tester-Lauf A9 — S1/S2 und Unit-Tests (2026-12-17, ~04:26–04:35 Europe/Berlin)

- **Rolle:** tester
- **Datum/Uhrzeit:** 2026-12-17, 04:26–04:35 Europe/Berlin (Systemzeit 03:26–03:35 UTC)
- **Unit-Tests (A9 gezielt):** `python3 -m pytest aggregator/tests/test_beschaffung.py aggregator/tests/test_tagesvorschau.py aggregator/tests/test_moli_browser.py aggregator/tests/test_live_lauf.py -q` → `38 passed in 2.68s` (Exit-Code 0).
- **Gitignore:** `git check-ignore` bestätigt `.gitignore:30:daten/roh/` für `daten/roh/2026-12-16/uebersicht.html`, `daten/roh/2026-12-15/uebersicht.html`, `daten/roh/2026-12-15/blockade_uebersicht.png`, `.gitignore:31:daten/laeufe/` für beide `lauf.json` und `.gitignore:29:.browser-profile/` für `.browser-profile/`.

#### S1 — Live-Erfolg (A9, 2026-12-16)

- **Datum:** 2026-12-17, 04:26 Europe/Berlin
- **Befehl:** `python3 -m aggregator.live_lauf --datum 2026-12-16`
- **Exit-Code:** 1 (Dauer ca. 5 s)
- **Bezugsdatum:** 2026-12-16 | **Status:** `nicht_gefunden` (nicht `erfolg`)
- **Artikel-URL:** — (`artikel_url=null`)
- **Belege:** `daten/roh/2026-12-16/uebersicht.html` (150.384 Bytes, real abgerufen, HTTP 200, keine Cloudflare-/Captcha-Seite), `daten/laeufe/2026-12-16/lauf.json` (634 Bytes). Kein `artikel.html`, kein `artikel.txt`, kein `artikel.png` (da kein Artikel gefunden wurde).
- **Screenshot:** keiner erzeugt (Erfolgspfad nicht erreicht).
- **Auszug `lauf.json`:** `"status": "nicht_gefunden"`, `"artikel_url": null`, `"abgerufen_am": "2026-12-17T04:26:00.221556+01:00"`, `"bezugsdatum": "2026-12-16"`, `"belege": ["daten/roh/2026-12-16/uebersicht.html"]`, `"fehler": "Kein TAGESVORSCHAU-Artikel für das Bezugsdatum 2026-12-16 gefunden"`, `"quellen_abrufe": [{"url": "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/", "status": 200}]`.
- **Auszug `uebersicht.html`:** Titel `Nachrichten & Presse | Börse Stuttgart - Börse Stuttgart`; gelistete Börsennachrichten vom 14.–16.12.2026 (u. a. „ZEW-Konjunkturerwartungen fallen stärker als erwartet“ 16/12/2026 16:30, „Micron erwartet mehr als viermal so viel Umsatz“ 16/12/2026 16:18). Weder im HTML noch im nachgeladenen, vollständig gerenderten DOM (inkl. nachgeladener dpa-AFX-Einträge bis 16.12.2026 23:32) kommt `TAGESVORSCHAU`, `Termine am` oder „Vorschau“ als Artikeltext vor.
- **Befund:** Die echte Börse-Stuttgart-Übersicht wurde über Moli erfolgreich geladen (HTTP 200, realer Inhalt), enthält zum Testzeitpunkt aber keinen `TAGESVORSCHAU:`-Artikel. Der Status `nicht_gefunden` mit Exit-Code 1 entspricht damit dem spezifizierten Verhalten bei fehlendem passendem Artikel; es wurde kein Codefehler in A9 festgestellt. Keine Umgehung/Versuche gegen eine Blockade (es lag keine Blockade vor).
- **Ergebnis:** **nicht bestanden** (Soll: Exit-Code 0, `status=erfolg`, Artikel-URL und vier Rohbelege inkl. `artikel.png`; Ist: Exit-Code 1, `status=nicht_gefunden`, nur `uebersicht.html`). Ursache ist der fehlende Live-Artikel, nicht ein Fehler des Live-Einstiegs/Adapters.

#### S2 — Blockade/Nachweis sauberer Abbruch (A9, 2026-12-15)

- **Datum:** 2026-12-17, 04:34 Europe/Berlin
- **Vorbereitung:** Lokaler Python-Standardbibliothek-Server auf `127.0.0.1:8765`, beantwortet jede Anfrage mit HTTP 403 und Fixture `aggregator/tests/fixtures/boerse_stuttgart/blockade_cloudflare.html`; nach dem Lauf sauber beendet (PID beendet, Port frei).
- **Befehl:** `python3 -m aggregator.live_lauf --datum 2026-12-15 --uebersicht-url http://127.0.0.1:8765/blockade`
- **Exit-Code:** 3
- **Bezugsdatum:** 2026-12-15 | **Status:** `blockiert` | **fehler_code:** `http_403`
- **Belege:** `daten/roh/2026-12-15/uebersicht.html` (195 Bytes, Cloudflare-Seite „Just a moment…“), `daten/roh/2026-12-15/blockade_uebersicht.png` (15.550 Bytes, gültiges PNG, Signatur `89 50 4E 47 0D 0A 1A 0A` geprüft), `daten/laeufe/2026-12-15/lauf.json` (620 Bytes). Kein `artikel.html`, kein `artikel.txt` vorhanden.
- **Auszug `lauf.json`:** `"status": "blockiert"`, `"artikel_url": null`, `"abgerufen_am": "2026-12-17T04:34:28.563038+01:00"`, `"bezugsdatum": "2026-12-15"`, `"belege": ["daten/roh/2026-12-15/uebersicht.html", "daten/roh/2026-12-15/blockade_uebersicht.png"]`, `"fehler": "Übersicht blockiert (http_403)"`, `"fehler_code": "http_403"`, `"quellen_abrufe": [{"url": "http://127.0.0.1:8765/blockade", "status": 403}]`.
- **Stdout:** `status=blockiert`, `artikel_url=-`, `laufbericht=daten/laeufe/2026-12-15/lauf.json`, `beleg_blockade_uebersicht=daten/roh/2026-12-15/blockade_uebersicht.png`, `beleg_uebersicht=daten/roh/2026-12-15/uebersicht.html`, `fehler_code=http_403`, `fehler=Übersicht blockiert (http_403)`.
- **Dauer/Beendigungsverhalten:** 584 ms (innerhalb des Timeouts, kein Retry, keine Wiederholungs-/Umgehungsschleife, genau ein Abruf der Übersicht laut `quellen_abrufe`); Prozess endet sauber mit Exit-Code 3.
- **Ergebnis:** **bestanden**

#### Offene Punkte

- S1 konnte gegen die echte Seite nicht erfolgreich abgeschlossen werden, weil die reale Börse-Stuttgart-Übersicht am 2026-12-17 keinen `TAGESVORSCHAU:`-Eintrag (auch nicht für 2026-12-16 oder benachbarte Tage im geladenen Bestand) enthält. Für einen erfolgreichen Live-Nachweis (AK2/AK3) muss entweder erneut zu einem Zeitpunkt mit veröffentlichtem `TAGESVORSCHAU:`-Artikel gelaufen werden oder die Projektleitung entscheidet über das weitere Vorgehen (z. B. anderes Bezugsdatum/Quelle). Kein A9-Codefehler festgestellt; keine Codeänderung durch `tester`.
- S2 ist bestanden; die Belege unter `daten/roh/2026-12-15/` und `daten/laeufe/2026-12-15/` bleiben bis zur Abnahme erhalten.

# Fragen an die Projektleitung

**Q1: Fehlender TAGESVORSCHAU-Artikel im echten Live-Lauf (S1)**

- **Kontext:** Der echte Moli-Live-Lauf gegen `https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/` am 2026-12-17 04:26 Europe/Berlin lieferte HTTP 200 und 150.384 Bytes reales HTML, aber keinen `TAGESVORSCHAU:`-Eintrag (auch nicht im vollständig nachgeladenen Bestand; gelistete Artikel 14.–16.12.2026). S1 endete daher mit Exit-Code 1 und `status: nicht_gefunden`; S2 (Blockade) bestand. AK2/AK3 verlangen einen erfolgreichen echten Live-Lauf mit extrahiertem Artikeltext und Belegen.
- **Offene Entscheidung:** Wie soll mit dem fehlenden Live-Artikel umgegangen werden? Optionen: (a) A9 vorläufig mit realem `nicht_gefunden`-Nachweis und S2-Beleg abschließen und den erfolgreichen S1-Lauf nach Veröffentlichung eines TAGESVORSCHAU-Artikels nachholen; (b) A9 bleibt im Test und wir starten S1 zu einem späteren Zeitpunkt (z. B. nach 09:00 Europe/Berlin) erneut; (c) Quelle/Bezugsdatum erweitern oder eine andere Börse-Stuttgart-Seite als Übersicht festlegen (Scope-Änderung, ggf. Rücklauf an `planner`).
- **Was bis zur Antwort weiterläuft:** Nichts Blockierendes; P1–P5 sind umgesetzt und reviewed, A9-Unit-Tests `38 passed`, S2 belegt. Kein Codefehler.
- **Default-Annahme (wenn keine Antwort):** (b) A9 bleibt `im Test`; S1 wird später erneut mit derselben echten Übersicht ausgeführt, sobald ein TAGESVORSCHAU-Artikel veröffentlicht ist; keine Umgehung, keine Fixture-Ersetzung.
