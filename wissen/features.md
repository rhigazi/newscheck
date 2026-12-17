---
type: Feature Overview
title: Features-Überblick
description: Zeigt für jedes Feature, ob es umgesetzt ist oder noch offen, mit Verweis auf die zugehörigen Aufgaben.
tags: [features, steuerung]
---

# Statuswerte

`offen` · `in Umsetzung` · `umgesetzt` · `pausiert`

# Regeln

* Jeder Eintrag verlinkt auf seine Feature-Datei unter `/features/` und auf die zugehörigen Aufgaben unter `/aufgaben/`.
* Jeder Feature-Eintrag trägt eine Priorität (`hoch`/`mittel`/`niedrig`); die Planung leitet daraus Reihenfolge und Meilensteine ab.
* Zu jedem offenen Punkt müssen die Aufgaben so dokumentiert sein, dass ein `coder` sie eigenständig abarbeiten kann (siehe [Phasenmodell](/projekt/phasen.md)).
* Jede Umsetzung wird hier eingetragen und ins [Projekt-Log](/log.md) protokolliert.

# Offene Features

- [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md) — Börse-Stuttgart-TAGESVORSCHAU finden, Termine zerlegen, Ergebnisse recherchieren, Wochendateien befüllen. **Priorität hoch** **Status in Umsetzung** (A1, A2, A3, A4 und A9 zur Abnahme)
  - [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md)
  - [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md)
  - [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md)
  - [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md)
  - [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme)
- [Agentischer Browser-Worker](/features/agentischer-browser-worker.md) — Menschenähnliche Moli-Navigation über OpenCode mit Blockade- und Beleg-Erkennung. **Priorität hoch** **Status in Umsetzung** (A5, A8 und A9 zur Abnahme)
  - [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme)
  - [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme)
  - [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme)
- [Erweiterbare Informationsquellen](/features/erweiterbare-quellen.md) — Quellen-Registry und gemeinsames Modell für zehn weitere Aggregationsaufgaben. **Priorität mittel** **Status offen**
  - [A7: Erweiterbare Quellenarchitektur für zehn weitere Aggregationsaufgaben](/aufgaben/a7-erweiterbare-quellen.md)

# Umgesetzte Features

- [Risikobewertung für den Handelstag](/features/risikobewertung-handelstag.md) — Bewertung von Tages- und Wochenvorschau mit OKF-Kausalregeln. **Priorität hoch** **Status umgesetzt** (A12 zur Abnahme)
  - [A12: Risikobewertung aus Tages- und Wochenvorschau für den Handelstag](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md)
- [Morning-Briefing- und PRESSESPIEGEL-Texte im Tagestext](/features/nachrichten-texte.md) — Vollständige Artikeltexte additiv in `donnerstag.txt`. **Priorität hoch** **Status umgesetzt** (A13 zur Abnahme)
  - [A13: Morning-Briefing- und PRESSESPIEGEL-Artikel automatisch in den Tagestext einfügen](/aufgaben/a13-morning-briefing-in-tagentext.md)
- [OpenCode-Tageslauf](/features/opencode-tageslauf.md) — Täglicher nicht-interaktiver Gesamtlauf mit CLI, Timeout und Laufbericht. **Priorität hoch** **Status umgesetzt** (A6 zur Abnahme)
  - [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md)
  - [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme)
