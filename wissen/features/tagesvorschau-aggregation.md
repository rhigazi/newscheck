---
type: Feature
title: Tagesvorschau-Aggregation
description: Tägliche Erfassung der Börse-Stuttgart-Tagesvorschau, Zerlegung in Termine, Ergebnisrecherche und Ablage in den Wochendateien.
tags: [features, aggregation, news]
status: in Umsetzung
priority: hoch
---

# Ziel

Die tägliche Börse-Stuttgart-`TAGESVORSCHAU` wird automatisch gefunden, in ihre Termine zerlegt, je Termin um recherchierte Ergebnisse ergänzt und kalendertagsbezogen in `montag.txt` bis `samstag.txt` abgelegt.

# Umfang

- Quellen-Adapter `boerse-stuttgart` für Übersicht und `TAGESVORSCHAU:`-Artikel
- Parser für Termine in drei Kategorien inkl. mehrzeiliger Einträge und Termine ohne Uhrzeit
- Recherche je Termin mit Status, Ergebnis und Quellenangabe
- Idempotenter Writer mit Altbestandsschutz und Mapping Montag–Samstag (Sonntag → `samstag.txt`)

# Umsetzungsstand

- [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) — zur Abnahme (Phase 9 Abnahme): deterministischer Kern in `aggregator/`, 30 Tests grün; Live-Anbindung über Moli/OpenCode folgt mit A5/A6.
- [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) — zur Abnahme (Phase 9 Abnahme): deterministischer Parser `aggregator/parser.py` mit Fixture und 13 Tests grün; Review und Test ohne Befunde zu A2.
- [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): eigenständiger Writer `aggregator/writer.py` (nur Standardbibliothek) mit Mapping Mo–Fr sowie So+Sa → `samstag.txt` samt Bezugsdatum-Fallback, exaktem Blockformat, Idempotenz über Laufmarker, Altbestand-Archivierung, atomarem Schreiben und `fcntl.flock`; 35 Tests in `aggregator/tests/test_writer.py` grün, 6 Nachbartests grün, Review ohne kritische Befunde, 7/7 Szenarien bestanden.
- [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): deterministische Recherche-Normalisierung in `aggregator/recherche.py` mit injizierbarem Runner, Quellenpriorität/Konfidenzregeln und Laufbericht-Zählern `recherchiert`/`nicht_gefunden`; `test_recherche.py` 26 passed, `test_laufbericht.py` 2 passed, Nachbarn 34 passed, Gesamtring ohne A6-Datei 199 passed, Smoke OK; Review-Blocker (malformed URL) nachgebessert (T61–T63).

# User Stories

- [US-01](/projekt/user-stories/us-01-tagesvorschau-erfassen.md)
- [US-02](/projekt/user-stories/us-02-termine-strukturieren.md)
- [US-03](/projekt/user-stories/us-03-ergebnisse-recherchieren.md)
- [US-04](/projekt/user-stories/us-04-wochendateien-befuellen.md)
