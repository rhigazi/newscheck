---
type: Tagesplan
title: Tagesplan
description: Operativer Tagesplan des Masters — Reihenfolge, Abhängigkeiten, Parallelität und Gates.
stand: 2026-12-17
---

# Tagesplan

## 2026-12-17

| # | Schritt | Aufgabe | Rolle/Session | Abhängig von | Parallel mit | Gate | Status | Notiz |
|---|---|---|---|---|---|---|---|---|
| 1 | Feinplanung A1 (TDD-Pakete) | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | planner ses_d7e4e945cffeORX2dN31c3BshX | — | — | — | läuft | Option A: deterministischer Kern mit Fixtures/Mock; Decisions im Entscheidungslog 2026-12-17 |
| 2 | Umsetzung A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | coder ses_d7e4e945cffeORX2dN31c3BshX | 1 | — | Aufgabe-Freigabe | offen | Freigabe A1 liegt vor (App, 2026-12-17) |
| 3 | Review A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | reviewer ses_d7e4e945cffeORX2dN31c3BshX | 2 | — | Review | offen | — |
| 4 | Test A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | tester ses_d7e4e945cffeORX2dN31c3BshX | 3 | — | — | offen | Fokussierte Tests + Live-Szenario über Moli |
| 5 | Dokumentation A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | documenter ses_d7e4e945cffeORX2dN31c3BshX | 4 | — | — | offen | Ergebnisse im OKF; features.md und log.md |
| 6 | Abschluss A1: Commit/Push, zur Abnahme | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | PM ses_d7e4e945cffeORX2dN31c3BshX | 5 | — | Push | offen | Master committet und pusht nach grünem Aufgaben-Gate |
