---
type: Feature
title: OpenCode-Tageslauf
description: Nicht-interaktive Automatisierung des täglichen Aggregationslaufs über opencode run mit JSON-Eventstream, Timeout und Laufbericht.
tags: [features, opencode, automation, cli]
status: umgesetzt
priority: hoch
---

# Ziel

Ein täglicher CLI-Befehl orchestriert den gesamten Aggregationslauf, steuert OpenCode nicht-interaktiv über `opencode run --standalone --agent news-browser --format json --auto` und liefert einen reproduzierbaren Laufbericht.

# Umfang

- CLI `python3 -m aggregator run [--datum] [--quelle] [--dry-run]`
- OpenCode-Runner mit Timeout, Session-ID, JSON-Auswertung und Fehlerbehandlung
- Laufbericht `daten/laeufe/<datum>/lauf.json` und definierte Exit-Codes (0/1/2/3)

# Umsetzungsstand

- [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): `aggregator/opencode_runner.py` (OpenCode-Runner mit injizierbaren Prozess-/Uhr-Schnittstellen), `aggregator/lauf.py` (Validierung, eigener `TageslaufBericht`, Lock/Idempotenz, optionaler Writer-Port) und CLI/Modul-Einstieg `aggregator/cli.py`/`aggregator/__main__.py`; 65 fokussierte Tests und 122 Nachbartests grün.
- [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): `aggregator/nachweis.py` mit Status-/Exit-Mapping (`teilweise`/`nicht_gefunden`/`fehler`→1, `blockiert`→3, Aufruffehler→2), Blockade-/Fehler-Klassifikation, fail-closed `effektiver_status`, Teilresultaten, rein lesender Nachweis-CLI `python3 -m aggregator.nachweis pruefen` (eigene Exit-Codes 0/1/2), Idempotenz/Nachlauf (`--force`/neue `lauf_id`, Archiv `lauf_<alte_lauf_id>.json`, Belegaufbewahrung) sowie additive Laufbericht-Felder in `aggregator/laufbericht.py` (A3-Felder erhalten); 26 fokussierte Tests, Gesamtsuite 248 passed, Review freigegeben, Tester-Regression/K1/K2 bestanden; S3 extern blockiert (wartet auf A9-S1).

# User Stories

- [US-06](/projekt/user-stories/us-06-opencode-tageslauf.md)
- [US-08](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
