---
type: Feature
title: OpenCode-Tageslauf
description: Nicht-interaktive Automatisierung des täglichen Aggregationslaufs über opencode run mit JSON-Eventstream, Timeout und Laufbericht.
tags: [features, opencode, automation, cli]
status: offen
priority: hoch
---

# Ziel

Ein täglicher CLI-Befehl orchestriert den gesamten Aggregationslauf, steuert OpenCode nicht-interaktiv über `opencode run --standalone --agent news-browser --format json --auto` und liefert einen reproduzierbaren Laufbericht.

# Umfang

- CLI `python3 -m aggregator run [--datum] [--quelle] [--dry-run]`
- OpenCode-Runner mit Timeout, Session-ID, JSON-Auswertung und Fehlerbehandlung
- Laufbericht `daten/laeufe/<datum>/lauf.json` und definierte Exit-Codes

# User Stories

- [US-06](/projekt/user-stories/us-06-opencode-tageslauf.md)
- [US-08](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
