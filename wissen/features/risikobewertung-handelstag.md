---
type: Feature
title: Risikobewertung für den Handelstag
description: Bewertung marktrelevanter Termine aus Tages- und Wochenvorschau mit Uhrzeit, Marktrelevanz, Risiko und benannten OKF-Kausalregeln.
tags: [features, risiko, wochenvorschau, okf-regeln]
status: umgesetzt
priority: hoch
---

# Ziel

Für den aktuellen Handelstag und die Folgetage werden Termine aus der A11-Tagesvorschau und der echten Wochenvorschau mit Uhrzeit, Marktrelevanz, Risiko für eine offene Position und nachvollziehbarer Begründung bewertet. Die Bewertung nennt ausschließlich echte Quellen und vorhandene OKF-Regeln; ohne Beleg bleibt der Eintrag `nicht_gefunden`/`nicht_bewertbar`.

# Umfang

- Extraktion der Wochenvorschau aus dem echten Nachrichteneintrag inklusive Quervergleich vorhandener Wochendateien
- Read-only-Übernahme des A11-Blocks aus `donnerstag.txt` als zweite Grundlage
- Regelbasierte Bewertung mit Marktstimmung aus `okf-regeln/` und `erwartung.md` (Skill `market-causal-patterns`)
- Additive Abschnitte `WOCHENVORSCHAU`, `TAGESVORSCHAU` und `RISIKOBEWERTUNG` in `donnerstag.txt`, `schreiben=False` als Default

# Umsetzungsstand

- [A12: Risikobewertung aus Tages- und Wochenvorschau](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): `aggregator/risikobewertung_lauf.py` mit Runner, Writer und Lock; 32 fokussierte und 76 Nachbartests grün. Live-Probe gegen echte Rohdaten (115 Wochenvorschau- + 30 A11-Termine, 145 Bewertungen, alle mit echtem Beleg), Bestandsinhalt byte-identisch, Idempotenz pro `lauf_id` verifiziert, 441/441 Tests grün.

# User Stories

- [US-09](/projekt/user-stories/us-09-risikobewertung.md)
