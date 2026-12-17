---
type: Task
title: 'A12: Risikobewertung aus Tages- und Wochenvorschau für den Handelstag'
description: Für den aktuellen Tag und die nächsten Tage aus Tagesvorschau und Wochenvorschau die marktrelevanten Termine mit Uhrzeit und Marktstimmung bewerten und beides zusätzlich in die Zieldatei schreiben.
task_status: zur Abnahme
phase: 9 Abnahme
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-09-risikobewertung.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich für den **aktuellen Handelstag und die nächsten Tage** eine **Risikobewertung**: Es soll recherchiert werden, welche Termine/Ereignisse eine hohe Relevanz am Markt haben, damit beim Handeln auf die **Uhrzeit** geachtet wird und die Position nicht „kaputt gemacht" wird. Grundlage sind die **Tagesvorschau** (Vortag, 16.12. → 17.12.) und die **Wochenvorschau**. Für die Bewertung sind **Haltung und Stimmung am Markt** wichtig.

Beide Quellen – Tagesvorschau **und** Wochenvorschau – sollen **zusätzlich in dieselbe Datei** (`donnerstag.txt`, 17.12.) aufgenommen werden, in der bereits die Rechercheergebnisse aus A11 stehen.

# Akzeptanzkriterien

- Die Tagesvorschau des 16.12. (Termine für den 17.12.) ist in `donnerstag.txt` vorhanden (A9/A11-Lauf) und bleibt unverändert erhalten.
- Eine **Wochenvorschau** wird für den aktuellen Zeitraum beschafft und als eigener Abschnitt (`WOCHENVORSCHAU`) in `donnerstag.txt` ergänzt. Vorhandene Fassungen (`termine.md`, `montag.txt`, `dienstag.txt`, `mittwoch.txt`, `freitag.txt`) werden als Quervergleich genutzt.
- Für jeden als relevant eingestuften Termin/outcome werden **Uhrzeit**, **Marktrelevanz** und **Risiko für eine offene Position** ausgewiesen; die Bewertung ist nachvollziehbar begründet.
- **Marktstimmung/Haltung** geht als Faktor in die Bewertung ein; die verwendeten Regeln/Belege sind benannt (bestehende OKF-Kausalregeln unter `okf-regeln/` und `erwartung.md`, Skill `market-causal-patterns`).
- **Keine erfundenen Fakten:** Jede Bewertung nennt eine echte Quelle; ohne Beleg wird der Eintrag als `nicht_gefunden` bzw. „nicht bewertbar" markiert.
- Die Risikobewertung steht als eigener Abschnitt (`RISIKOBEWERTUNG`) in `donnerstag.txt`; A11-Ergebnisse und das Default-Verhalten des Aggregators bleiben unangetastet.
- Keine neuen Abhängigkeiten ohne Ansage; bestehende Tests bleiben grün.

# Testfälle (TDD)

- Parser/Extraktor liefert aus einer Wochenvorschau-Terminliste strukturierte Einträge mit Datum, Uhrzeit, Titel.
- Bewertungsfunktion ordnet einem Termin Relevanz/Risiko nach dokumentierter Regel zu und liefert eine Begründung + Quelle.
- Ohne Quelle → `nicht_gefunden` / „nicht bewertbar", niemals eine erfundene Zahl.
- Writer Ergänzung: `WOCHENVORSCHAU` und `RISIKOBEWERTUNG` erscheinen in `donnerstag.txt`, ohne bestehende Abschnitte zu überschreiben.
- Live-Probe: echte Wochenvorschau des aktuellen Zeitraums beschaffen, Bewertung stichprobenhaft gegen Quellen prüfen.

# Kontext

Im Projekt existiert bereits eine Wochenvorschau-Sektion in mehreren Wochendateien (`# WOCHENVORSCHAU: Termine bis … 2026`) und als `termine.md` (KW 46). In `donnerstag.txt` fehlt sie bisher; die Datei enthält fünf A9/A11-Laufblöcke (804 Zeilen), aktueller letzter Block `fb015b8f7f58` (25 `veroeffentlicht`, 6 `nicht_gefunden`). Der Append erfolgt am tatsächlichen Dateiende. Die Wochenvorschau wird als eigenständige Quelle des Börse-Stuttgart-Auftritts behandelt, analog zur Tagesvorschau aus A1/A9. Das Zeitmodell bleibt: Vortag liefert Termine, Auswertung und Schreiben am Folgetag (17.12. → `donnerstag.txt`).

Für die Stimmungsbewertung liegen bereits verhaltensökonomische Kausalregeln vor (`okf-regeln/pre-event-paralyse`, `zinsangst-good-news-bad-news`, `idiosynkratischer-schock-rotation`, `synthese-verhaltensregeln`) sowie `erwartung.md`. Bei Regel-/Expectation-Arbeit ist der Skill `market-causal-patterns` maßgeblich. Zusätzlich stehen 250 echte Börse-Stuttgart-Nachrichten des Vortags (`daten/roh/2026-12-16/nachrichten_eintraege.json`) als Stimmungsbasis bereit.

# Betroffene Dateien

- `donnerstag.txt`
- `aggregator/risikobewertung_lauf.py`
- `aggregator/tests/test_risikobewertung_lauf.py`
- `aggregator/tests/fixtures/risikobewertung/`

# Abgrenzung

Additive Abschnitte WOCHENVORSCHAU und RISIKOBEWERTUNG in `donnerstag.txt`; Wochenvorschau-Quelle, Bewertungslogik und Writer im eigenen Modul. Keine Änderung an A9-/A11-Läufen, `aggregator/parser.py`, `aggregator/e2e_lauf.py` oder `aggregator/writer.py`. `okf-regeln/` und `erwartung.md` nur bei Bedarf mit dem Skill market-causal-patterns. Kein Video-/Parser-Fix (A10 verworfen).

Der Abschnitt `# Betroffene Dateien` enthält ausschließlich tatsächlich zu ändernde Pfade: `session.py claim` liest dort alle Backtick-Pfade als Dateisperren; Ausschlüsse und Erwähnungen gehören in `# Abgrenzung`, sonst entstehen Scheinkonflikte (2026-12-17).

# Fragen an die Projektleitung

- Q1 – „nach Gericht": In deinem Satz „welche **nach Gericht** für heute und für die nächsten Tage eine hohe Relevanz am Markt hat" ist mir die genaue Bedeutung unklar. Sind damit **Gerichtsurteile / Gerichtstermine** (z. B. Kartell-, Zoll-, Regulierungsverfahren) gemeint, oder allgemein **Termine/Ereignisse mit Marktrelevanz**? Kontext: Die Risikobewertung soll die Uhrzeit-Sensitivität beim Handeln abdecken. Offene Entscheidung: Scope der Ereignisse. Bis zur Antwort prüfe ich Quellenlage und Methodik. **Default-Annahme:** alle Termine/Ereignisse aus Tages- und Wochenvorschau mit Marktrelevanz, Gerichtstermine eingeschlossen, aber nicht exklusiv.

- Q2 – Zeitfenster: „heute und die nächsten Tage" – wie weit reicht der Horizont konkret (nur 17.12., Restwoche bis 21.12., oder ganze Woche bis 25.12.)? Offene Entscheidung: Bewertungszeitraum. Bis zur Antwort inventarisiere ich die vorhandenen Wochenvorschau-Fassungen. **Default-Annahme:** 17.12.–21.12. (Restwoche), Wochenvorschau bis 25.12. als Kontext.

- Q3 – Wochenvorschau-Quelle: Soll die Wochenvorschau für den aktuellen Tag **neu auf Börse Stuttgart recherchiert** werden (analog `termine.md`) oder genügt die **Übernahme der vorhandenen Fassung** aus den Wochendateien? Offene Entscheidung: Beschaffungsweg. Bis zur Antwort vergleiche ich die vorhandenen Fassungen. **Default-Annahme:** eigene Recherche für den aktuellen Zeitraum, vorhandene Wochendateien als Quervergleich; `donnerstag.txt` erhält eine `WOCHENVORSCHAU`-Sektion.

- Q4 – Marktstimmung operationalisieren: Soll die Stimmung aus den **vorhandenen OKF-Kausalregeln** (`okf-regeln/`, `erwartung.md`) + den 250 Vortags-Nachrichten abgeleitet werden, oder ist eine **zusätzliche externe Sentiment-Recherche** gewünscht? Offene Entscheidung: Methodik. Bis zur Antwort prüfe ich die vorhandenen Regeln auf Eignung. **Default-Annahme:** vorhandene Regeln + Vortags-Nachrichten als Stimmungsbasis, kein neues externes Sentiment-Tool.

- Q5 – Ausgabeformat: Soll die Risikobewertung ein eigener Abschnitt `RISIKOBEWERTUNG` in `donnerstag.txt` sein (mit Uhrzeit, Relevanz, Risiko, Begründung, Quelle) – zusätzlich zur `WOCHENVORSCHAU`-Sektion? Offene Entscheidung: Zielstruktur. Bis zur Antwort dokumentiere ich die aktuelle Struktur von `donnerstag.txt`. **Default-Annahme:** ja, beide Abschnitte additiv, bestehende A11-Ergebnisse unverändert.

# Ergebnisse

- **2026-12-17 (Master):** Aufgabe angenommen (`06a9f89`), freigegeben (log `85d5d3d`). Der `planner` hat einen TDD-Plan geliefert: **A12.1** Fixtures/Datenvertrag → **A12.2** Wochenvorschau-Extraktor ∥ **A12.3** Beschaffung/Quervergleich → **A12.4** regelbasierte Bewertung ∥ **A12.5** additiver Writer → **A12.6** eigener Runner + Live-Probe → **A12.7** Verifikation → **A12.8** Dokumentation durch `documenter`. Zentraler Fund: `daten/roh/2026-12-16/nachrichten_eintraege.json` enthält die echte Nachricht `WOCHENVORSCHAU: Termine bis 30. Dezember 2026` (ID `6253425828455213106`) – Q3 damit ohne neues Tool erfüllbar. `parser.py` und `e2e_lauf.py` bleiben unverändert; eigenes Modul `aggregator/risikobewertung_lauf.py`. Q1–Q5 laufen nach dokumentierten Defaults. Aktueller letzter Block von `donnerstag.txt`: `fb015b8f7f58` (804 Zeilen). Umsetzung an `coder` vergeben.
- **2026-12-17 (Master, PM-Neustart):** Status auf `in Umsetzung`/Phase 4 korrigiert (Tagesplan Nr. 57 läuft). Die Session-Registry war nach Container-Neustart leer; das ehemalige Coder-Sperr- und Arbeits-Update ist nicht mehr belegt. `aggregator/risikobewertung_lauf.py` und zugehörige Tests liegen noch nicht vor — die Umsetzung muss von einem neu gestarteten `coder` aufgenommen werden.
- **2026-12-17 (Master):** A12 vom neu gestarteten `coder` umgesetzt: `aggregator/risikobewertung_lauf.py`, `aggregator/tests/test_risikobewertung_lauf.py` (23 Tests) und Fixtures. Master-Verifikation: 99/99 Tests grün (23 fokussiert + 76 Nachbarn `test_parser`, `test_writer`, `test_recherche_browser`). Kein Live-Schreiben auf `donnerstag.txt`. Status auf `im Review`/Phase 5; Review an `reviewer` vergeben. Das echte `daten/roh/2026-12-16/nachrichten_eintraege.json` ist nach dem Crash nicht mehr vorhanden (gitignored) — Live-Probe braucht neu beschaffte Rohdaten.
- **2026-12-17 (Master, Review-Rücklauf):** Review ergab keine kritischen Befunde, aber drei nachvollziehbare Lücken: (1) Writer liest Altbestand und prüft den Laufmarker vor `flock` (TOCTOU bei parallelen Läufen mit verschiedenen `lauf_id`); (2) nur Wochenvorschau-Termine werden bewertet, die A11-Tagesvorschau aus `donnerstag.txt` fehlt als zweite Grundlage; (3) `erwartung.md` wird entgegen AK4 nicht als Belegquelle genutzt. Master entscheidet Rücklauf an `coder` für diese drei Punkte (mit Tests); Tagesvorschau bleibt unverändert, A13-Dateien bleiben tabu. TDD-Fall 5 (Live-Probe) folgt nach Neubeschaffung der Rohdaten. Status zurück auf `in Umsetzung`/Phase 4.
- **2026-12-17 (Master, Rücklauf abgeschlossen):** Alle drei Fixes umgesetzt und master-seitig mit 108/108 Tests verifiziert (32 fokussiert + 76 Nachbarn): `read`/Marker/Inhaltsaufbau jetzt unter `fcntl.flock` (Thread-Test mit zwei `lauf_id`); `lies_tagesvorschau_aus_zieldatei()` übernimmt 31 echte A11-Termine lesend als `parser.Termin`; `lade_erwartung()` zitiert nur durch vorhandene `okf-regeln/` gedeckte Bezugsregeln und nutzt Richtung/Volumen als Stimmungsfaktor (Preisspanne bewusst nicht als Risiko). TDD-Fall 5 gegen die echten 262 Einträge: WOCHENVORSCHAU-ID 6253425828455213106 trotz Zeitstempel im Titel über URL erkannt. **Befund:** Die Moli-Einträge enthalten nur Titel/URL, keinen Body — daher `nicht_gefunden` statt erfundener Termine. Status `im Test`/Phase 6; der WOCHENVORSCHAU-Artikel-Body wird per Moli nachbeschafft, dann folgt die Live-Probe.
- **2026-12-17 (Master, Live-Probe):** Der WOCHENVORSCHAU-Body wurde per `aggregator.browser` (Moli, HTTP 200) aus dem echten Beleg `daten/roh/2026-12-16/browser_...ac38162810.html` (`<pre>`-Block, 243 Zeilen) extrahiert und als `text` an den echten Eintrag ID 6253425828455213106 in `daten/roh/2026-12-16/nachrichten_eintraege_mit_text.json` angehängt — keine erfundenen Daten. Trockenlauf: 115 Wochenvorschau- + 31 Tages-Termine = 146 Bewertungen. Echter Lauf `fuehre_risikobewertung(..., datum=2026-12-16, lauf_id=master-live-a12-20261216, schreiben=True, eintraege_pfad=<angereicherte Datei>)` → `status=erfolg`; `donnerstag.txt` prefix-identisch (172.101 Bytes A13-Stand unverändert), Anhang 135.702 Bytes mit Abschnitten `WOCHENVORSCHAU`, `TAGESVORSCHAU (A11-Block, nur lesend übernommen)` und `RISIKOBEWERTUNG`. Wochenvorschau-Termine tragen echte Quelle (ID/URL) und benannte OKF-Regeln (`pre-event-paralyse`, `zinsangst-good-news-bad-news`, `synthese-verhaltensregeln`); die 31 A11-Tages-Termine ohne eigenen Beleg bleiben `nicht_gefunden`/`nicht_bewertbar` — kein erfundener Fakt. Wiederholung mit gleicher `lauf_id` byte-identisch (Idempotenz). Status `zur Abnahme`/Phase 9.
- **2026-12-17 (Master, Korrektur nach Gesamtlauf):** Der erste Live-Lauf nutzte den von A13 ohne `--mit-recherche` neu geschriebenen A11-Block (`nicht_gefunden`) und lieferte 146 Bewertungen, davon 31 ohne Beleg. `lies_tagesvorschau_aus_zieldatei()` läuft jetzt über alle `NEWSCHECK-AGGREGAT`-Blöcke, dedupliziert pro Termin-ID und bevorzugt recherchierte Einträge mit echtem Beleg (kein Hardcode auf `lauf_id`/Anbieter). Zieldatei aus eigenem Snapshot (`ff1f916`, Stand nach A13) wiederhergestellt und mit gleicher `lauf_id` erneut beschrieben: **115 Wochenvorschau- + 30 A11-Termine = 145 Bewertungen, alle `Status: veroeffentlicht`**, `Verbraucherpreise 11/26` mit echter Reuters-URL und `regel-zinsangst-good-news-bad-news`. Bestand byte-identisch, Idempotenz erneut verifiziert, Gesamtlauf `441 passed, 0 failed`. endgültiger Commit/Push durch den Master.
