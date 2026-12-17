---
type: Task
title: 'A6: Täglichen Gesamtlauf über OpenCode automatisieren'
description: Ein CLI-Befehl startet den vollständigen Tageslauf, der OpenCode nicht-interaktiv
  ansteuert und den Bericht sowie Exit-Code liefert.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-06-opencode-tageslauf.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich den gesamten Aggregationsablauf täglich über einen einzigen Befehl starten können, der OpenCode automatisch ansteuert und mir ein klares Ergebnis meldet, damit der Workflow reproduzierbar und ohne manuelle Klicks läuft.

# Akzeptanzkriterien

- `python3 -m aggregator run [--datum YYYY-MM-DD]` führt den Tageslauf nicht-interaktiv aus.
- OpenCode wird über `opencode run --standalone --agent news-browser --format json --auto` aufgerufen; Session-ID und JSON-Ereignisse werden protokolliert.
- Der Runner erzwingt einen Timeout und behandelt Fehler/ungültige Agentenausgaben ohne ungeprüftes Schreiben.
- Der Laufbericht `daten/laeufe/<datum>/lauf.json` dokumentiert Status, Dauer, Session-ID, Terminanzahl, Schreibziele und Fehler.
- `--dry-run` zeigt den geplanten Lauf ohne Seiteneffekte; Exit-Codes unterscheiden Erfolg, Teilfehler und Blockade.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-06-opencode-tageslauf](/projekt/user-stories/us-06-opencode-tageslauf.md)
- Feature: [OpenCode-Tageslauf](/features/opencode-tageslauf.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/opencode_runner.py`, `aggregator/lauf.py`, CLI-Schnittstelle; `opencode run --format json` ist lokal verifiziert.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
