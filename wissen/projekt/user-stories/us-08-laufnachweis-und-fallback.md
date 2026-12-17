---
type: User Story
title: "US-08: Laufnachweis, Fehlerbehandlung und manueller Fallback"
description: Jeder Tageslauf ist vollständig nachvollziehbar, meldet Blockaden und Teilresultate transparent und erlaubt einen kontrollierten manuellen Nachlauf.
story_status: abgeschlossen
priority: mittel
status: Geschlossen
---

# Story

Als Projektleitung möchte ich jeden Lauf anhand von Belegen und Statusmeldungen prüfen und bei Blockaden oder Fehlern gezielt nacharbeiten können, damit der Aggregator verlässlich und transparent betrieben werden kann.

# Akzeptanzkriterien

- Jeder Lauf erzeugt einen Laufbericht mit Status, Zeitstempeln, Belegpfaden und Fehlergründen.
- Blockaden oder Captchas werden deutlich gemeldet und führen nicht zu stillen Fehlresultaten.
- Teilresultate (z. B. Artikel gelesen, aber Recherche unvollständig) werden als `teilweise` dokumentiert.
- Ein erneuter Lauf mit `--force` oder neuer `lauf_id` kann gezielt nacharbeiten, ohne bestehende Einträge zu duplizieren.
- Belege unter `daten/roh/<datum>/` bleiben für Nachprüfungen erhalten.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): Laufbericht, Fehlerbehandlung, Exit-Codes, Belegpfade, Idempotenz.
