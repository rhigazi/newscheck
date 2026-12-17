---
type: User Story
title: "US-09: Risikobewertung aus Tages- und Wochenvorschau für den Handelstag"
description: Für den aktuellen Tag und die nächsten Tage aus Tagesvorschau und Wochenvorschau marktrelevante Termine mit Uhrzeit und Marktstimmung bewerten und in die Tagesdatei schreiben.
story_status: abgeschlossen
priority: hoch
---

# Story
Als Projektleitung möchte ich für den aktuellen Handelstag und die nächsten Tage eine Risikobewertung, damit ich auf die Uhrzeit beim Handeln achten und meine Position nicht „kaputt machen" kann. Grundlage sind Tagesvorschau und Wochenvorschau; Haltung und Stimmung am Markt fließen ein.

# Akzeptanzkriterien
- Tagesvorschau (Vortag 16.12.) und Wochenvorschau werden als Quellen herangezogen und zusätzlich in `donnerstag.txt` geschrieben (Abschnitte `WOCHENVORSCHAU` und `RISIKOBEWERTUNG`).
- Für relevante Termine werden Uhrzeit, Marktrelevanz, Risiko und eine nachvollziehbare Begründung ausgewiesen.
- Die Bewertung nutzt die vorhandenen OKF-Kausalregeln und Vortags-Nachrichten; keine erfundenen Zahlen, jede Bewertung mit Beleg.
- Bestehende A9/A11-Blöcke in `donnerstag.txt` bleiben byte-identisch; Default-Verhalten des Aggregators unverändert.

# Technische Hinweise
Siehe [A12](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md) und den TDD-Plan im Ergebnisprotokoll. Skill `market-causal-patterns` ist bei Regelarbeit maßgeblich.
