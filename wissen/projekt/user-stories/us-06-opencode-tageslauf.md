---
type: User Story
title: "US-06: Täglichen Gesamtlauf über OpenCode automatisieren"
description: Ein CLI-Befehl startet den vollständigen Tageslauf, der OpenCode nicht-interaktiv ansteuert und den Bericht sowie Exit-Code liefert.
story_status: abgeschlossen
priority: hoch
---

# Story

Als Projektleitung möchte ich den gesamten Aggregationsablauf täglich über einen einzigen Befehl starten können, der OpenCode automatisch ansteuert und mir ein klares Ergebnis meldet, damit der Workflow reproduzierbar und ohne manuelle Klicks läuft.

# Akzeptanzkriterien

- `python3 -m aggregator run [--datum YYYY-MM-DD]` führt den Tageslauf nicht-interaktiv aus.
- OpenCode wird über `opencode run --standalone --agent news-browser --format json --auto` aufgerufen; Session-ID und JSON-Ereignisse werden protokolliert.
- Der Runner erzwingt einen Timeout und behandelt Fehler/ungültige Agentenausgaben ohne ungeprüftes Schreiben.
- Der Laufbericht `daten/laeufe/<datum>/lauf.json` dokumentiert Status, Dauer, Session-ID, Terminanzahl, Schreibziele und Fehler.
- `--dry-run` zeigt den geplanten Lauf ohne Seiteneffekte; Exit-Codes unterscheiden Erfolg, Teilfehler und Blockade.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/opencode_runner.py`, `aggregator/lauf.py`, CLI-Schnittstelle; `opencode run --format json` ist lokal verifiziert.
