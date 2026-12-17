---
type: Task
title: 'A8: Laufnachweis, Fehlerbehandlung und manueller Fallback'
description: Jeder Tageslauf ist vollständig nachvollziehbar, meldet Blockaden und
  Teilresultate transparent und erlaubt einen kontrollierten manuellen Nachlauf.
task_status: offen
phase: 2 Planung
priority: mittel
assigned_to: coder
user_story: /projekt/user-stories/us-08-laufnachweis-und-fallback.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich jeden Lauf anhand von Belegen und Statusmeldungen prüfen und bei Blockaden oder Fehlern gezielt nacharbeiten können, damit der Aggregator verlässlich und transparent betrieben werden kann.

# Akzeptanzkriterien

- Jeder Lauf erzeugt einen Laufbericht mit Status, Zeitstempeln, Belegpfaden und Fehlergründen.
- Blockaden oder Captchas werden deutlich gemeldet und führen nicht zu stillen Fehlresultaten.
- Teilresultate (z. B. Artikel gelesen, aber Recherche unvollständig) werden als `teilweise` dokumentiert.
- Ein erneuter Lauf mit `--force` oder neuer `lauf_id` kann gezielt nacharbeiten, ohne bestehende Einträge zu duplizieren.
- Belege unter `daten/roh/<datum>/` bleiben für Nachprüfungen erhalten.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-08-laufnachweis-und-fallback](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
- Feature: [Agentischer Browser-Worker](/features/agentischer-browser-worker.md)
- Feature: [OpenCode-Tageslauf](/features/opencode-tageslauf.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Laufbericht, Fehlerbehandlung, Exit-Codes, Belegpfade, Idempotenz.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
