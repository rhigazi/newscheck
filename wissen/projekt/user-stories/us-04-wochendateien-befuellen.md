---
type: User Story
title: "US-04: Informationen tagesgenau in Wochendateien ablegen"
description: Der Aggregator schreibt die gefundenen Termine und Ergebnisse kalendertagsbezogen und idempotent in die Wochendateien montag.txt bis samstag.txt.
story_status: abgeschlossen
priority: hoch
---

# Story

Als Projektleitung möchte ich, dass die gefundenen Informationen passend zum Kalendertag in `montag.txt` bis `samstag.txt` geschrieben werden, damit die bestehende Analyse-Pipeline sie später als Rohdatenbasis weiterverarbeiten kann.

# Akzeptanzkriterien

- Die Zieldatei wird nach dem Kalendertag des Termins bestimmt; Samstag und Sonntag fallen auf `samstag.txt` zurück.
- Jeder Termin wird als maschinenfreundlicher Klartextblock mit Datum, Kategorie, Termin, Ergebnis, Status und Quellen geschrieben.
- Vor dem ersten Schreiben wird der Altbestand gemäß dokumentierter Entscheidung gesichert/archiviert; der Lauf bricht bei Schreibfehlern sicher ab.
- Ein erneuter Lauf mit derselben `lauf_id` erzeugt keine doppelten Einträge (Idempotenz über Laufmarker).
- Schreibvorgänge sind atomar und gegen parallele Läufe abgesichert.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/writer.py`, Blockformat, Mapping-Regeln, bestehender Altcode-Fallback Sonntag→`samstag.txt`.
