---
type: Feature
title: Tagesvorschau-Aggregation
description: Tägliche Erfassung der Börse-Stuttgart-Tagesvorschau, Zerlegung in Termine, Ergebnisrecherche und Ablage in den Wochendateien.
tags: [features, aggregation, news]
status: offen
priority: hoch
---

# Ziel

Die tägliche Börse-Stuttgart-`TAGESVORSCHAU` wird automatisch gefunden, in ihre Termine zerlegt, je Termin um recherchierte Ergebnisse ergänzt und kalendertagsbezogen in `montag.txt` bis `samstag.txt` abgelegt.

# Umfang

- Quellen-Adapter `boerse-stuttgart` für Übersicht und `TAGESVORSCHAU:`-Artikel
- Parser für Termine in drei Kategorien inkl. mehrzeiliger Einträge und Termine ohne Uhrzeit
- Recherche je Termin mit Status, Ergebnis und Quellenangabe
- Idempotenter Writer mit Altbestandsschutz und Mapping Montag–Samstag (Sonntag → `samstag.txt`)

# User Stories

- [US-01](/projekt/user-stories/us-01-tagesvorschau-erfassen.md)
- [US-02](/projekt/user-stories/us-02-termine-strukturieren.md)
- [US-03](/projekt/user-stories/us-03-ergebnisse-recherchieren.md)
- [US-04](/projekt/user-stories/us-04-wochendateien-befuellen.md)
