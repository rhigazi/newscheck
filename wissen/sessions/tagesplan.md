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
| 8 | Umsetzung A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | coder ses_d7e12ad77ffebMI3Zhtzcwngf5 | 7 | 9, 15, 21, 27, 33 | Aufgabe-Freigabe | läuft | A9 in Umsetzung (Phase 4); P1 (MoliBrowser) und P2 (Erfolgs-Screenshot/Live-Pfad) parallel in zwei coder-Subagenten |
| 9 | Feinplanung A2 (Termine parsen) | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | planner ses_d7e049f54ffe5GWUig1jnFXM8D | — | 8, 15, 21, 27, 33 | — | läuft | Session A2; Aufgabe freigegeben und geclaimt; planner arbeitet; Dateien: aggregator/parser.py + Tests |
| 10 | Umsetzung A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | coder ses_d7e049f54ffe5GWUig1jnFXM8D | 9 | — | Aufgabe-Freigabe | offen | — |
| 11 | Review A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | reviewer ses_d7e049f54ffe5GWUig1jnFXM8D | 10 | — | Review | offen | — |
| 12 | Test A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | tester ses_d7e049f54ffe5GWUig1jnFXM8D | 11 | — | — | offen | — |
| 13 | Dokumentation A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | documenter ses_d7e049f54ffe5GWUig1jnFXM8D | 12 | — | — | offen | — |
| 14 | Abschluss A2: Commit/Push | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | PM ses_d7e049f54ffe5GWUig1jnFXM8D | 13 | — | Push | offen | — |
| 15 | Feinplanung A3 (Ergebnisrecherche) | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | planner ses_d7e041577ffdrhtQqjFKQ8FLaw | — | 8, 9, 21, 27, 33 | — | läuft | Session A3; Aufgabe freigegeben und geclaimt; Dateien: aggregator/recherche.py + Tests; A9/A2-Dateien tabu |
| 16 | Umsetzung A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | coder ses_d7e041577ffdrhtQqjFKQ8FLaw | 15 | — | Aufgabe-Freigabe | offen | — |
| 17 | Review A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | reviewer ses_d7e041577ffdrhtQqjFKQ8FLaw | 16 | — | Review | offen | — |
| 18 | Test A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | tester ses_d7e041577ffdrhtQqjFKQ8FLaw | 17 | — | — | offen | — |
| 19 | Dokumentation A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | documenter ses_d7e041577ffdrhtQqjFKQ8FLaw | 18 | — | — | offen | — |
| 20 | Abschluss A3: Commit/Push | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | PM ses_d7e041577ffdrhtQqjFKQ8FLaw | 19 | — | Push | offen | — |
| 21 | Feinplanung A4 (Wochendateien) | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | planner ses_d7e046fe8ffeYoBfsvGxIMGyOX | — | 8, 9, 15, 27, 33 | — | läuft | Session A4; Aufgabe freigegeben und geclaimt; Dateien: aggregator/writer.py + Tests; Doppel-Session A4 ist zu schließen |
| 22 | Umsetzung A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | coder ses_d7e046fe8ffeYoBfsvGxIMGyOX | 21 | — | Aufgabe-Freigabe | offen | — |
| 23 | Review A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | reviewer ses_d7e046fe8ffeYoBfsvGxIMGyOX | 22 | — | Review | offen | — |
| 24 | Test A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | tester ses_d7e046fe8ffeYoBfsvGxIMGyOX | 23 | — | — | offen | — |
| 25 | Dokumentation A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | documenter ses_d7e046fe8ffeYoBfsvGxIMGyOX | 24 | — | — | offen | — |
| 26 | Abschluss A4: Commit/Push | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | PM ses_d7e046fe8ffeYoBfsvGxIMGyOX | 25 | — | Push | offen | — |
| 27 | Feinplanung A5 (Browser-Worker) | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | planner ses_d7e03f858ffex4OY3xyBrNbZm7 | — | 8, 9, 15, 21, 33 | — | läuft | Session A5; Aufgabe freigegeben und geclaimt; planner arbeitet; Dateien: aggregator/browser.py + Tests; A9-Dateien tabu |
| 28 | Umsetzung A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | coder ses_d7e03f858ffex4OY3xyBrNbZm7 | 27 | — | Aufgabe-Freigabe | offen | — |
| 29 | Review A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | reviewer ses_d7e03f858ffex4OY3xyBrNbZm7 | 28 | — | Review | offen | — |
| 30 | Test A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | tester ses_d7e03f858ffex4OY3xyBrNbZm7 | 29 | — | — | offen | — |
| 31 | Dokumentation A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | documenter ses_d7e03f858ffex4OY3xyBrNbZm7 | 30 | — | — | offen | — |
| 32 | Abschluss A5: Commit/Push | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | PM ses_d7e03f858ffex4OY3xyBrNbZm7 | 31 | — | Push | offen | — |
| 33 | Feinplanung A6 (OpenCode-Tageslauf) | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | planner ses_d7e038e95ffe6D0h1PpD3znS9e | — | 8, 9, 15, 21, 27 | — | läuft | Session A6; Aufgabe freigegeben und geclaimt; planner arbeitet; Dateien: aggregator/opencode_runner.py, cli.py, lauf.py + Tests; A9-Dateien tabu |
| 34 | Umsetzung A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | coder ses_d7e038e95ffe6D0h1PpD3znS9e | 33 | — | Aufgabe-Freigabe | offen | — |
| 35 | Review A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | reviewer ses_d7e038e95ffe6D0h1PpD3znS9e | 34 | — | Review | offen | — |
| 36 | Test A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | tester ses_d7e038e95ffe6D0h1PpD3znS9e | 35 | — | — | offen | — |
| 37 | Dokumentation A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | documenter ses_d7e038e95ffe6D0h1PpD3znS9e | 36 | — | — | offen | — |
| 38 | Abschluss A6: Commit/Push | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | PM ses_d7e038e95ffe6D0h1PpD3znS9e | 37 | — | Push | offen | — |
| 39 | Review A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | reviewer ses_d7e12ad77ffebMI3Zhtzcwngf5 | 8 | — | Review | offen | — |
| 40 | Test A9 (echter Moli-Live-Lauf) | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | tester ses_d7e12ad77ffebMI3Zhtzcwngf5 | 39 | — | — | offen | Echter Lauf gegen Börse Stuttgart, Belege und Ergebnis für Projektleitung einsehbar |
| 41 | Dokumentation A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | documenter ses_d7e12ad77ffebMI3Zhtzcwngf5 | 40 | — | — | offen | Live-Prüfmuster und Ergebnis dokumentieren; OKF pflegen |
| 42 | Abschluss A9: Commit/Push, zur Abnahme | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | PM ses_d7e12ad77ffebMI3Zhtzcwngf5 | 41 | — | Push | offen | Master committet und pusht nach grünem Aufgaben-Gate |
| 43 | Abnahme A1 durch Projektleitung (nach Live-Nachweis) | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | — | 42 | — | Abnahme | offen | A1 bleibt `zur Abnahme`; Abnahme erst nach echtem Live-Ergebnis aus A9 |
| 44 | Feinplanung A8 (Laufnachweis und Fehlerbehandlung) | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | planner ses_d7e035003ffdytChr23lRx8tiz | extern: Freigabe A8 durch Projektleitung | — | — | blockiert | Session A8 hat geclaimt und plant bereits; Umsetzung erst nach `freigabe: true`; Tagesplan-Schritt bleibt bis zur Freigabe blockiert (Gate) |
