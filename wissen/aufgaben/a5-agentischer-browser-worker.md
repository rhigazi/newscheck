---
type: Task
title: 'A5: Agentischer Browser-Worker mit menschenähnlicher Navigation'
description: Ein spezieller Browser-Worker navigiert über Moli wie ein Mensch durch
  blockierte Zielseiten und erkennt Blockaden zuverlässig.
task_status: in Umsetzung
phase: 4 Umsetzung
aktuell: "coder: P1–P4 (Zeitverhalten, Navigation, Blockade/Belege, Worker/CLI)"
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-05-agentischer-browser-worker.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass die Seitenbeschaffung über einen agentischen Browser-Worker mit menschenähnlicher Navigation läuft, weil die Zielseiten einfache automatisierte Abrufe erkennen und blockieren.

# Akzeptanzkriterien

- Der Worker nutzt `moli serve` mit persistentem Browserprofil und isolierter Session.
- Navigation erfolgt mit Warteseiten, schrittweisem Scrollen, Mausbewegungen/Hover, Klicks auf sichtbare Elemente und unregelmäßigen Pausen statt hektischem Direktabruf.
- Blockaden (HTTP 403/429/503, Cloudflare/Captcha, leere Inhalte) werden erkannt, mit Screenshot belegt und als Status gemeldet; es gibt keine Umgehungsschleife.
- Jeder Lauf hinterlässt Belege (Screenshot, Roh-HTML/Markdown, URL, Zeitstempel).
- Der Worker ist als dedizierter OpenCode-Agent mit eng begrenzten Rechten definiert.

# Testfälle (TDD)

Nummerierung setzt A9 (T21–T36) fort. Alle Unit-/Fake-Tests laufen ohne Netzwerk, ohne echten Moli-Prozess und ohne echtes `time.sleep`; Uhr, Sleep, RNG und Transport werden injiziert. Ausführung: `python3 -m pytest aggregator/tests/test_browser.py -q`.

| ID | Testname | Eingabe / Aktion | Erwartetes Ergebnis | Ebene | Paket |
|---|---|---|---|---|---|
| T37 | `test_t37_zeitkonfig_defaults_und_validierung` | `ZeitKonfig()` mit Defaults; ungültige Werte (`min > max`, negativ, `obergrenze_s <= 0`) | Defaults: Aktionspause 0,4–1,5 s, Lesepause 2–5 s, positive Obergrenze; ungültige Konfiguration wirft `ValueError` | unit | P1 |
| T38 | `test_t38_aktionspausen_im_bereich_und_reproduzierbar` | `Zeitsteuerung` mit `random.Random(42)`; 200 Ziehungen Aktionspause; zweiter Lauf mit gleichem Seed | Alle Werte in `[0.4, 1.5]`; nicht alle gleich; identische Sequenz bei gleichem Seed | unit | P1 |
| T39 | `test_t39_lesepausen_2_bis_5_sekunden_konfigurierbar` | `Zeitsteuerung` mit Default und mit eigener Konfiguration (`0.5–1.0` / `3–4`); Seed | Default-Lesepausen in `[2.0, 5.0]`; eigene Grenzen werden respektiert; reproduzierbar | unit | P1 |
| T40 | `test_t40_pausen_respektieren_obergrenze` | `Zeitsteuerung(obergrenze_s=5.0)`, mehrere `schlafe`/Pausenaufrufe | Summe der tatsächlich geschlafenen Sekunden `<= 5.0`; danach keine weitere Wartezeit (Rückgabe `0.0`), keine Endlosschleife | unit | P1 |
| T41 | `test_t41_injizierter_schlaf_statt_time_sleep` | Fake-Sleep protokolliert Sekunden; `time.sleep` per Monkeypatch verboten | Ausschließlich der injizierte Sleep wird mit Werten aus der Konfiguration aufgerufen; `time.sleep` nie | unit | P1 |
| T42 | `test_t42_schrittweises_scrollen_mit_pausen` | Fake-Transport protokolliert `rad(richtung, delta)`; `MenschlicheNavigation.schrittweise_scrollen("unten", schritte=4)` | Mehrere kleine Scroll-Inkremente (je `<= max_delta_px`), Richtung unten, zwischen den Schritten Pausen aus der Zeitsteuerung; keine Direkt-Sprünge ans Seitenende | unit | P2 |
| T43 | `test_t43_mausbewegung_vor_klick_auf_sichtbares_ziel` | Fake-Transport liefert sichtbares Element-Rechteck; `klicke_sichtbares_element("#link")` | Mindestens zwei `maus_bewegen`-Schritte, letzter Punkt innerhalb des Rechtecks, danach genau ein `klick(x, y)` innerhalb des Rechtecks; Pause zwischen Bewegung und Klick | unit | P2 |
| T44 | `test_t44_klick_nur_auf_sichtbares_element` | Element fehlt / unsichtbar / Größe 0×0; danach sichtbares Element | Bei fehlend/unsichtbar Rückgabe `False`, kein `klick` und keine Mausbewegung; bei sichtbar `True` und Klick | unit | P2 |
| T45 | `test_t45_warten_auf_element_mit_timeout` | Fake-Transport liefert Element erst nach 3 Abfragen bzw. nie; injizierte steigende Uhr/Sleep; `warten_auf_element("#main", timeout_s=...)` | Erster Fall findet Element und wartet mit Pausen; zweiter Fall endet nach Timeout mit `False`/Fehler, keine Endlosschleife, keine unbegrenzten Sleeps | unit | P2 |
| T46 | `test_t46_gelegentliche_rueckbewegung_reproduzierbar` | Seed + Verlauf `[url_a, url_b]`; Wahrscheinlichkeit 0 bzw. hoch; mehrere Aufrufe `vielleicht_rueckwaerts(verlauf)` | Bei 0 nie Rückwärtsbewegung; bei hoher Wahrscheinlichkeit gelegentlich, reproduzierbar mit Seed; maximal eine Rückwärtsbewegung pro Navigation, keine Rückwärts-Schleife | unit | P2 |
| T47 | `test_t47_keine_parallelen_abrufe_derselben_quelle` | Zwei Threads rufen `BrowserWorker.navigiere_wie_mensch` für dieselbe Quelle/Host; Fake-Transport blockiert ersten Abruf bis Event | `oeffne`-Aufrufe derselben Quelle überlappen nie (streng sequenziell); zweite Quelle wird nicht durch die Sperre der ersten blockiert | unit/fake | P2 |
| T48 | `test_t48_http_blockade_403_429_503` | `erkenne_blockade` mit Seitenstatus 403, 429, 503 | Status `blockiert`, Codes `http_403`/`http_429`/`http_503` | unit | P3 |
| T49 | `test_t49_cloudflare_und_captcha_marker_bei_http_200` | HTML mit Cloudflare-/Captcha-Markern bei Status 200; normale Seite mit `main`-Inhalt | Blockade-Codes `cloudflare_marker` bzw. `captcha_marker`; normale Seite `None` | unit | P3 |
| T50 | `test_t50_leerer_inhalt_und_fehlendes_element` | Leere/fehlende Hauptinhalte; erwartete Selektoren nicht vorhanden | `blockiert` mit `leerer_inhalt` bzw. `element_fehlt` | unit | P3 |
| T51 | `test_t51_blockade_beleg_screenshot_ohne_umgehungsschleife` | `BrowserWorker.navigiere_wie_mensch` auf 403/Cloudflare-Seite, Fake-Transport zählt `oeffne` und Screenshot | Ergebnis `blockiert`, Screenshot-Beleg geschrieben, `oeffne` genau einmal, keine Retry-/Umgehungsschleife, Session beendet | unit/fake | P3 |
| T52 | `test_t52_belege_vollstaendig_und_atomar` | Festsitzende Uhr, `tmp_path`, Seitenabruf mit HTML/Status/URL/Screenshot-Bytes; `schreibe_belege` | Unter `daten/roh/<datum>/`: HTML, Markdown/Text, PNG (exakte Bytes), Manifest mit URL, ISO-Zeitstempel mit Zeitzone, Status und relativen Pfaden; keine `.tmp`-Reste | unit | P3 |
| T53 | `test_t53_screenshot_fehler_bei_blockade` | Fake-Transport wirft beim Screenshot `BrowserFehler`; Seite ist 403-blockiert | Kein Absturz; Ergebnis bleibt `blockiert` mit `fehler_code` und Hinweis auf Screenshot-Fehler; HTML/Markdown-Belege vorhanden | unit/fake | P3 |
| T54 | `test_t54_worker_navigiert_wie_mensch_sequenz` | Fake-Transport + Worker mit Seed/Fake-Sleep; `navigiere_wie_mensch(url, erwartete_elemente=("main",))` | Genau eine Navigation; Warten, mehrere Scrollschritte, Mausbewegung/Hover, Klick auf sichtbares Ziel, Pausen in korrekter Reihenfolge; Ergebnis `erfolg` mit Beleg | unit/fake | P4 |
| T55 | `test_t55_eine_session_pro_lauf_und_idempotenter_abschluss` | Zwei Navigationen, danach `schliesse()` zweimal; Profilpfad konfiguriert; Navigation nach Abschluss | Transport startet genau einmal; `beende` genau einmal; Profilpfad bleibt erhalten; Navigation nach Abschluss wirft `BrowserFehler` ohne stillen Neustart | unit/fake | P4 |
| T56 | `test_t56_moli_start_und_navigationsfehler_ohne_http_fallback` | Transport-Start bzw. Navigation wirft Fehler; Spies auf `requests`, `urllib.request.urlopen`, `subprocess`/`curl` | `BrowserFehler` mit Hinweis auf `moli serve` bzw. URL; kein direkter HTTP-/curl-Aufruf (Spies nie aufgerufen); Session aufgeräumt | unit/fake | P4 |
| T57 | `test_t57_worker_blockade_ergebnis_und_session` | Worker navigiert auf blockierte Seite (403 + Screenshot); `schliesse` | Ergebnis `blockiert`, Beleg geschrieben, `oeffne` genau einmal, Session beendet, keine ungefangene Exception | unit/fake | P4 |
| T58 | `test_t58_worker_serielle_abrufe_derselben_quelle` | Zwei verschiedene URLs derselben Quelle nacheinander über denselben Worker | Gleiche Session (Start einmal), Reihenfolge eingehalten, zwei getrennte Belegsätze, keine parallelen Aufrufe | unit/fake | P4 |
| T59 | `test_t59_browser_cli_status_exitcodes_und_belege` | `aggregator.browser.haupt(["--url", ..., "--bezugsdatum", ...], transport_fabrik=Fake, projekt_root=tmp_path, uhr=fest)`: Erfolg, Blockade, Fehler | Erfolg → Exit `0` mit Status/Belegpfad auf stdout; Blockade → Exit `3` mit Screenshot-Beleg; Fehler → Exit `1` mit klarer Meldung; jeweils Dateien unter `tmp_path`, keine Netzwerkaufrufe | unit/fake | P4 |
| T60 | Agentendatei-Prüfung (Akzeptanzbedingung, nach A9-Commit) | `.opencode/agents/news-browser.md` lesen (A9 legt sie an); prüfen, ob Shell-Recht `python3 -m aggregator.browser *` erlaubt ist | Datei existiert, fail-closed (Schreiben nur `daten/roh/**`/`daten/laeufe/**`, kein Git/Subagent); falls Recht fehlt, additive Ergänzung nach A9-Commit; keine Neuanlage/parallele Änderung durch A5 | Prüfung | P5 |
| T61 | `test_t61_integration_moli_browser_protocols_unverändert` (nach A9-Commit) | `Browser`-Protocol (`lade`/`screenshot`/`schliesse`) und `MoliTransport` (`starte`/`navigiere`/`screenshot`/`beende`) prüfen; `MoliBrowser(transport=Fake)` nutzen; optionale menschenähnliche Navigation über injizierte Primitives | Signaturen unverändert; bestehende A9-Tests T21–T36 bleiben grün; `MoliServeTransport.navigiere` liefert weiter `(finale_url, html, status_code)`; konfigurierte menschliche Sequenz wird ohne Protokollbruch ausgeführt | integration/fake | P6 |

# Kontext

- User Story: [us-05-agentischer-browser-worker](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- Feature: [Agentischer Browser-Worker](/features/agentischer-browser-worker.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Abschnitt „Agentischer Browser-Worker (Moli)“, `.opencode/agents/news-browser.md`, `aggregator/browser.py`.
- Bestätigter Befund: direkter `moli fetch` auf die Börsen-Stuttgart-Übersicht liefert HTTP 403 (Cloudflare).

# Betroffene Dateien

**A5-eigen (neu, sofort bearbeitbar, keine Überschneidung mit laufendem A9):**
- `aggregator/browser.py` (neu: `ZeitKonfig`/`Zeitsteuerung`, `BrowserTransport`-Protocol, `MenschlicheNavigation`, Blockadeerkennung, `Beleg`/`schreibe_belege`, `BrowserWorker`, CLI `python3 -m aggregator.browser`)
- `aggregator/tests/test_browser.py` (neu: T37–T59)

**Abhängiger Integrationsschritt – erst nach A9-Commit (A9-Dateien, aktuell uncommitted, nicht parallel bearbeiten):**
- `.opencode/agents/news-browser.md` (nur Prüfung; ggf. additive Ergänzung `python3 -m aggregator.browser *` nach A9-Commit, P5)
- `aggregator/moli_browser.py` und ggf. `aggregator/beschaffung.py` (optionale Nutzung der Navigationsprimitive ohne Änderung von `Browser`-Protocol und `MoliTransport`, P6)
- `aggregator/tests/test_moli_browser.py` (nur falls P6 bestehende Fakes additiv erweitert; A9-Tests bleiben grün)

# Planung

## Umsetzungspakete (TDD)

| Paket | Priorität | Inhalt (Test-first) | Abhängigkeit | Betroffene Dateien | Konflikt / Parallelität |
|---|---|---|---|---|---|
| P1: Zeitverhalten | hoch | T37–T41 schreiben (rot); `ZeitKonfig`/`Zeitsteuerung` mit validierten Grenzen, injizierbarem RNG/Sleep/Uhr und Obergrenze implementieren; grün | — | `aggregator/browser.py`, `aggregator/tests/test_browser.py` | **Konflikt** mit P2–P4 (gleiche Dateien): strikt sequenziell, nicht parallel vergeben. Keine Überschneidung mit A9. |
| P2: Navigationsprimitive | hoch | T42–T47 schreiben (rot); `BrowserTransport`-Protocol, `MenschlicheNavigation` (Scrollen, Maus/Hover, sichtbarer Klick, Warten mit Timeout, gelegentliche Rückwärtsbewegung, Quellen-Sperre) implementieren; grün | P1 | `aggregator/browser.py`, `aggregator/tests/test_browser.py` | **Konflikt** mit P1/P3/P4 (gleiche Dateien); sequenziell nach P1. Keine Überschneidung mit A9. |
| P3: Blockade & Belege | hoch | T48–T53 schreiben (rot); quellunabhängige Blockadeerkennung (403/429/503, Cloudflare/Captcha, leerer Inhalt/fehlendes Element), Belegschreiben atomar (HTML/Markdown/PNG/Manifest), Screenshot-Fehlerpfad implementieren; grün | P1 | `aggregator/browser.py`, `aggregator/tests/test_browser.py` | **Konflikt** mit P1/P2/P4 (gleiche Dateien); sequenziell nach P2 (oder fachlich nach P1, aber gleiche Datei → nicht parallel). Keine Überschneidung mit A9. |
| P4: Worker, Fallback & CLI | hoch | T54–T59 schreiben (rot); `BrowserWorker` (Session einmal, idempotenter Abschluss, Sequenz, Quellen-Sperre, kein HTTP-Fallback), `aggregator.browser`-CLI mit Exit-Codes 0/3/1 implementieren; grün | P2, P3 | `aggregator/browser.py`, `aggregator/tests/test_browser.py` | **Konflikt** mit P1–P3 (gleiche Dateien); sequenziell. Keine Überschneidung mit A9. |
| P5: Agenten-Prüfung | mittel | T60: nach A9-Commit `.opencode/agents/news-browser.md` prüfen; fehlt `python3 -m aggregator.browser *`, nur additiv ergänzen; keine Neuanlage | A9-Commit | `.opencode/agents/news-browser.md` (A9-owned) | **Konflikt mit A9**, solange A9 läuft: Datei nicht anfassen; erst nach A9-Commit. Parallel zu P6 möglich (getrennte Dateien). |
| P6: Moli-Integration (optional) | mittel | T61 schreiben (rot); `MoliServeTransport`/`MoliBrowser` nutzen `MenschlicheNavigation` additiv über injizierbare Konfiguration, Protokolle `Browser`/`MoliTransport` unverändert; A9-Tests T21–T36 grün halten; `pytest aggregator/tests/ -q` fokussiert prüfen | P4, A9-Commit | `aggregator/moli_browser.py`, ggf. `aggregator/beschaffung.py`, `aggregator/tests/test_browser.py` (ggf. `aggregator/tests/test_moli_browser.py` additiv) | **Konflikt mit A9**, solange A9 läuft: erst nach A9-Commit. Parallel zu P5 möglich, sofern P5 nur Agentendatei prüft. |

**Reihenfolge:** P1 → P2 → P3 → P4 (TDD, je Paket erst Tests rot, dann Minimum implementieren, dann refactorisieren). P5 und P6 sind abhängige Schritte nach A9-Commit; ohne A9-Commit bleibt A5 mit P1–P4 eigenständig lieferbar.

## Kernschnittstellen (Vorgabe für `coder`)

- **`ZeitKonfig`**: `aktion_min_s=0.4`, `aktion_max_s=1.5`, `lesepause_min_s=2.0`, `lesepause_max_s=5.0`, `obergrenze_s=30.0`; `random.Random` injizierbar; `Zeitsteuerung.schlafe` nutzt injizierte `sleep`-Funktion und kappt an der Obergrenze.
- **`BrowserTransport` (Protocol, A5-intern)**: `starte()`, `oeffne(url) -> (finale_url, html, status_code)`, `finde_element(selektor) -> rechteck | None`, `rad(richtung, delta_px)`, `maus_bewegen(x, y)`, `klick(x, y)`, `screenshot() -> bytes`, `beende()`. Keine Netzwerkaufrufe im Worker selbst.
- **Blockade**: eigene, quellunabhängige Erkennung in `browser.py` mit Codes `http_403`, `http_429`, `http_503`, `cloudflare_marker`, `captcha_marker`, `leerer_inhalt`, `element_fehlt`; eine Navigation, kein Retry-Loop.
- **Belege**: `daten/roh/<datum>/browser_<slug>_<hash>.html`, `.md`, `.png` plus `beleg.json` (URL, `abgerufen_am` mit Zeitzone, Status, relative Pfade); atomar über Temp-Datei + `os.replace`; Namensschema kollidiert nicht mit A9-`uebersicht.html`/`artikel.html`.
- **`BrowserWorker`**: kapselt Transport, `ZeitKonfig`, Quellen-Sperre (`threading.Lock` je Quelle/Host für serielle Abrufe derselben Quelle), Session-Lebenszyklus; Start-/Navigationsfehler → `BrowserFehler` mit klarer Meldung, kein `requests`/`urllib`/`curl`-Fallback.
- **CLI**: `python3 -m aggregator.browser --url <url> [--bezugsdatum YYYY-MM-DD] [--erwartetes-element <selektor>] [--projekt-root <pfad>]`; Exit `0` Erfolg, `3` blockiert, `1` Fehler.

## Szenarien für `tester` (Moli-Browser, nach P4/P5)

- **Szenario S-A5-1 (Erfolgspfad, lokal):** Lokaler Fixture-Server liefert scrollbare Seite mit sichtbarem Link/Element; Aufruf der CLI gegen lokale URL. Erwartung: Exit `0`, Belege (Screenshot, HTML, Markdown, Manifest mit URL/Zeitstempel) unter `daten/roh/<datum>/`, im Server-Log keine überlappenden Abrufe derselben Quelle, sichtbare Warte-/Scroll-/Maussequenz in den Logs/Fake-/CDP-Spuren.
- **Szenario S-A5-2 (Blockade, lokal):** Lokaler Fixture-Server antwortet mit HTTP 403 + Cloudflare-Marker; CLI-Aufruf. Erwartung: Exit `3`, Status `blockiert`, Screenshot + HTML/Markdown-Beleg vorhanden, genau ein Seitenabruf (keine Retry-Schleife), Session sauber beendet.
- **Szenario S-A5-3 (Fallback, lokal):** `moli serve`-Start absichtlich nicht möglich (falscher Binärpfad/Port belegt); CLI-Aufruf. Erwartung: Exit `1` mit klarer Meldung, kein `curl`/`requests`-Zugriff auf die Ziel-URL im Server-Log.

## Fragen an die Projektleitung (mit Default-Annahmen)

- **Q1: Quellunabhängige Blockadeerkennung vs. Wiederverwendung aus A1.** Soll `browser.py` die bestehende `erkenne_blockade` aus `aggregator/quellen/boerse_stuttgart.py` importieren oder eine eigene generische Erkennung enthalten? **Default:** eigene generische Erkennung in `browser.py` (inkl. `element_fehlt`), keine Änderung an Quellen-Adaptern; A1 bleibt unberührt.
- **Q2: Obergrenze des Zeitverhaltens.** Welche globale Obergrenze gilt für Wartezeiten? **Default:** `obergrenze_s=30.0` pro Navigation/Worker-Lauf, konfigurierbar; Aktionspausen 0,4–1,5 s, Lesepausen 2–5 s gemäß Spec.
- **Q3: Granularität der Quellen-Sperre.** **Default:** seriell je Quelle/Host über `threading.Lock`; unterschiedliche Quellen dürfen parallel laufen. Keine dauerhafte Prozesssperre.
- **Q4: Verantwortung für `moli serve`-Prozess/Profil.** **Default:** Prozessstart und Profilpfad bleiben in A9 (`MoliServeTransport`, `.browser-profile/`); A5 definiert nur die injizierbare Transport-/Navigationsschnittstelle, P6 integriert additiv nach A9-Commit.
- **Q5: Agentendatei `.opencode/agents/news-browser.md`.** **Default:** A9 legt sie an; A5 nimmt nach A9-Commit nur eine Prüfung/Akzeptanzbedingung vor und ergänzt `python3 -m aggregator.browser *` nur additiv, falls das Recht fehlt (keine parallele Neuanlage).
- **Q6: Beleg-Namensschema.** **Default:** `browser_<slug>_<hash>.html/.md/.png` plus `beleg.json` unter `daten/roh/<datum>/`; kein Überschreiben der A9-Belege `uebersicht.html`/`artikel.html`.
- **Q7: Rückwärtsbewegung.** **Default:** Wahrscheinlichkeit 0,15 (konfigurierbar), maximal eine Rückwärtsbewegung pro Navigation, nur bei vorhandenem Verlauf, keine Schleife.

# Ergebnisse

- **2026-12-17 · coder · P1–P4 umgesetzt (TDD):** `aggregator/browser.py` neu angelegt (`ZeitKonfig`/`Zeitsteuerung`, `BrowserTransport`-Protocol, `MenschlicheNavigation` inkl. `QuellenSperre`, quellunabhängige Blockadeerkennung, atomare Belege, `BrowserWorker`, CLI `python3 -m aggregator.browser` mit Exit-Codes 0/3/1) und `aggregator/tests/test_browser.py` (T37–T59) ergänzt. Testergebnis: `python3 -m pytest aggregator/tests/test_browser.py -q` → **23 passed** (ohne Netzwerk/Moli; Uhr, Sleep, RNG und Transport injiziert). Offen: P5 (Agentendatei-Prüfung T60) und P6 (Moli-Integration T61) erst nach A9-Commit; keine A9-Dateien angefasst.
- **2026-12-17 · coder · Review-Nachbesserung P1–P4 (TDD):** Bezugsdatum wird strikt per `date.fromisoformat` validiert (Pfadausbruch abgewiesen); Selektorprüfung nur noch einfache Compound-Selektoren mit Komma-ODER, Kombinatoren/Pseudos fail-closed; fatale Navigations-/Sequenzfehler schließen den Worker ohne stillen Neustart; `zurueck()`/`hover()` im Transport-Protocol ergänzt und tatsächlich ausgeführt; Klick nur auf nicht navigierende Elemente (Screenshot passt zur ausgelesenen Seite); Zeitbudget wird pro Navigation zurückgesetzt; Typangaben und Manifest-Doku präzisiert. Testergebnis: `python3 -m pytest aggregator/tests/test_browser.py -q` → **30 passed**; Referenz `python3 -m pytest aggregator/tests/test_moli_browser.py aggregator/tests/test_beschaffung.py -q` → **15 passed**. P5/P6 bleiben bis nach A9-Commit offen.
