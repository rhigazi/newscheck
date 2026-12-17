---
type: Task
title: 'A2: Termine aus der Tagesvorschau strukturiert zerlegen'
description: Der Aggregator zerlegt den Artikeltext in die Kategorien Unternehmen,
  Konjunktur und Sonstige Termine und parst jeden Termin in strukturierte Felder.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-02-termine-strukturieren.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich, dass jeder Termin aus der Tagesvorschau in Uhrzeit, Land, Subjekt, Beschreibung und Kategorie zerlegt wird, damit die Termine einzeln weiterverarbeitet und recherchiert werden können.

# Akzeptanzkriterien

- Die drei Abschnitte `TERMINE UNTERNEHMEN`, `TERMINE KONJUNKTUR` und `SONSTIGE TERMINE` werden erkannt und korrekt zugeordnet.
- Jeder Termin wird als strukturiertes Objekt mit deterministischer `termin_id` erzeugt.
- Mehrzeilige Einträge (z. B. BDEW-Pressegespräch) werden als ein Termin zusammengeführt.
- Termine ohne Uhrzeit (z. B. `EUR: EU-Gipfel…`) werden mit `uhrzeit = null` erhalten.
- Alle Termine des Beispieltexts aus der Anforderung werden vollständig erkannt; die Anzahl stimmt mit der Vorlage überein.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-02-termine-strukturieren](/projekt/user-stories/us-02-termine-strukturieren.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/parser.py`, Datenmodell `Termin`, Test-Fixture aus dem Anforderungsbeispiel.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
