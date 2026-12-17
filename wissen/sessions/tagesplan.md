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
| 1 | Feinplanung A1 (TDD-Pakete) | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | planner ses_d7e4e945cffeORX2dN31c3BshX | — | — | — | erledigt | TDD-Plan P1–P4, Testfälle T1–T20; Master-Entscheidungen übernommen |
| 2 | Umsetzung A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | coder ses_d7e4e945cffeORX2dN31c3BshX | 1 | — | Aufgabe-Freigabe | erledigt | Pakete P1–P4 in `aggregator/` umgesetzt; 30 Tests grün |
| 3 | Review A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | reviewer ses_d7e4e945cffeORX2dN31c3BshX | 2 | — | Review | erledigt | Review ohne kritische Befunde; Nachbesserung nachgeprüft |
| 4 | Test A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | tester ses_d7e4e945cffeORX2dN31c3BshX | 3 | — | — | erledigt | `pytest aggregator/tests/ -q` → 30 passed; Live-Szenarien S1/S2 bis A5/A6 blockiert |
| 5 | Dokumentation A1 | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | documenter ses_d7e4e945cffeORX2dN31c3BshX | 4 | — | — | erledigt | OKF/Doku aktualisiert; Feature auf `in Umsetzung`, Index auf `zur Abnahme` |
| 6 | Abschluss A1: Commit/Push, zur Abnahme | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | PM ses_d7e4e945cffeORX2dN31c3BshX | 5 | — | Push | erledigt | Commit 47e2720 auf main gepusht; Claim freigegeben |
| 7 | Feinplanung A9 (Moli-Integration & Live-Nachweis) | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | planner ses_d7e12ad77ffebMI3Zhtzcwngf5 | — | — | — | erledigt | TDD-Plan T21–T36, Pakete P1–P7, Q1–Q4 dokumentiert; Freigabe A9 true bestätigt |
| 8 | Umsetzung A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | coder ses_d7e12ad77ffebMI3Zhtzcwngf5 | 7 | — | Aufgabe-Freigabe | läuft | A9 in Umsetzung (Phase 4); P1 (MoliBrowser) und P2 (Erfolgs-Screenshot/Live-Pfad) laufen parallel in zwei coder-Subagenten |
| 9 | Review A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | reviewer | 8 | — | Review | offen | — |
| 10 | Test A9 (echter Moli-Live-Lauf) | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | tester | 9 | — | — | offen | Echter Lauf gegen Börse Stuttgart, Belege und Ergebnis für Projektleitung einsehbar |
| 11 | Dokumentation A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | documenter | 10 | — | — | offen | Live-Prüfmuster und Ergebnis dokumentieren; OKF pflegen |
| 12 | Abschluss A9: Commit/Push, zur Abnahme | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | PM | 11 | — | Push | offen | Master committet und pusht nach grünem Aufgaben-Gate |
| 13 | Abnahme A1 durch Projektleitung (nach Live-Nachweis) | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | — | 12 | — | Abnahme | offen | A1 bleibt `zur Abnahme`; Abnahme erst nach echtem Live-Ergebnis aus A9 |
