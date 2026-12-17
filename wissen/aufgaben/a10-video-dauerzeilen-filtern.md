---
type: Task
title: 'A10: Video-Dauerzeilen im A2-Parser filtern'
description: Dauerangaben aus „Aktuelle Videos" dürfen nicht als Termin-Uhrzeiten interpretiert werden.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-02-termine-strukturieren.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass der A2-Parser Zeilen mit Video-Dauerangaben (z. B. `30:15`, `55:46`, `29:55`) nicht als Termine mit Uhrzeit ausgibt, damit die gezählte Terminanzahl mit der echten Tagesvorschau übereinstimmt.

# Akzeptanzkriterien

- Zeilen mit einer Dauerangabe, deren Stundenanteil außerhalb von `00`–`23` liegt, werden verworfen oder als Fortsetzung dem vorherigen Termin zugeordnet – nie als eigener Termin.
- Gültige Uhrzeiten (`00:00`–`23:59`) werden unverändert als Termine erkannt (Regression, z. B. `22:15 USA: Nike, Q2-Zahlen`).
- Mit dem echten `TAGESVORSCHAU: Termine am 16. Dezember 2026`-Artikel ergeben sich **29** statt 32 Termine; das Terminsdatum bleibt `2026-12-16`.
- Alle bestehenden A2-Tests bleiben grün; keine neuen Abhängigkeiten.

# Testfälle (TDD)

- `parse_tagesvorschau` mit einem Block `Aktuelle Videos` und den Zeilen `30:15 …`, `55:46 …`, `29:55 …` → diese drei Zeilen erzeugen keine eigenen Termine.
- Regression: eine gültige Uhrzeit `22:15` mit Land und Beschreibung erzeugt genau einen Termin mit `uhrzeit == "22:15"`.
- Regression: der vorhandene Fixture-Test mit 12 erwarteten Terminen bleibt unverändert grün.

# Kontext

Beim echten Hy4-Live-Lauf 2026-12-16 wurden 32 Termine in `donnerstag.txt` geschrieben, obwohl der Artikel nur 29 echte Termine enthält. Die drei zusätzlichen Einträge stammen aus dem Abschnitt „Aktuelle Videos" des Börse-Stuttgart-Artikels und wurden vom Regex `_TERMINZEILE` in `aggregator/parser.py` als Uhrzeiten fehlinterpretiert (Stundenanteile 30/55/29). A9 hat den Befund dokumentiert; A9 darf A2-Dateien nicht ändern (Dateigrenzen), daher dieser eigene Auftrag. Die Projektleitung hat mit „Mach, was nötig ist" die Umsetzung freigegeben.

# Betroffene Dateien

- `aggregator/parser.py` (`_normalisiere_uhrzeit`, `_parse_terminzeile`, `parse_tagesvorschau`)
- `aggregator/tests/test_parser.py`

Keine Überschneidung mit A9 (`aggregator/quellen/boerse_stuttgart.py`, `aggregator/recherche_browser.py`, `aggregator/e2e_lauf.py`) oder A5/A6-Dateien.

# Ergebnisse

*Noch keine.*
