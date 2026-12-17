---
type: User Story
title: "US-02: Termine aus der Tagesvorschau strukturiert zerlegen"
description: Der Aggregator zerlegt den Artikeltext in die Kategorien Unternehmen, Konjunktur und Sonstige Termine und parst jeden Termin in strukturierte Felder.
story_status: abgeschlossen
priority: hoch
status: Geschlossen
---

# Story

Als Projektleitung möchte ich, dass jeder Termin aus der Tagesvorschau in Uhrzeit, Land, Subjekt, Beschreibung und Kategorie zerlegt wird, damit die Termine einzeln weiterverarbeitet und recherchiert werden können.

# Akzeptanzkriterien

- Die drei Abschnitte `TERMINE UNTERNEHMEN`, `TERMINE KONJUNKTUR` und `SONSTIGE TERMINE` werden erkannt und korrekt zugeordnet.
- Jeder Termin wird als strukturiertes Objekt mit deterministischer `termin_id` erzeugt.
- Mehrzeilige Einträge (z. B. BDEW-Pressegespräch) werden als ein Termin zusammengeführt.
- Termine ohne Uhrzeit (z. B. `EUR: EU-Gipfel…`) werden mit `uhrzeit = null` erhalten.
- Alle Termine des Beispieltexts aus der Anforderung werden vollständig erkannt; die Anzahl stimmt mit der Vorlage überein.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/parser.py`, Datenmodell `Termin`, Test-Fixture aus dem Anforderungsbeispiel.
