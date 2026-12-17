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
| 8 | Umsetzung A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | coder ses_d7e12ad77ffebMI3Zhtzcwngf5 | 7 | — | Aufgabe-Freigabe | erledigt | P1–P5 (Code, Tests, Live-Prüfmuster, Spec, news-browser-Agent) fertig; 52 Tests grün |
| 9 | Feinplanung A2 (Termine parsen) | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | planner ses_d7e049f54ffe5GWUig1jnFXM8D | — | — | — | erledigt | TDD-Plan und Testfälle Parser abgeschlossen |
| 10 | Umsetzung A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | coder ses_d7e049f54ffe5GWUig1jnFXM8D | 9 | — | Aufgabe-Freigabe | erledigt | `aggregator/parser.py` + Tests umgesetzt |
| 11 | Review A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | reviewer ses_d7e049f54ffe5GWUig1jnFXM8D | 10 | — | Review | erledigt | Review abgeschlossen |
| 12 | Test A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | tester ses_d7e049f54ffe5GWUig1jnFXM8D | 11 | 16, 28, 39, 45 | — | erledigt | Tests abgeschlossen; 13 Tests grün |
| 13 | Dokumentation A2 | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | documenter ses_d7e049f54ffe5GWUig1jnFXM8D | 12 | — | — | erledigt | OKF/Doku aktualisiert |
| 14 | Abschluss A2: Commit/Push | [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md) | PM ses_d7e049f54ffe5GWUig1jnFXM8D | 13 | — | Push | erledigt | Commit 9b987e5 auf main, zur Abnahme (Phase 9) |
| 15 | Feinplanung A3 (Ergebnisrecherche) | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | planner ses_d7e041577ffdrhtQqjFKQ8FLaw | — | — | — | erledigt | TDD-Plan abgeschlossen |
| 16 | Umsetzung A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | coder ses_d7e041577ffdrhtQqjFKQ8FLaw | 15 | 12, 28, 39, 45 | Aufgabe-Freigabe | erledigt | recherche.py + Tests umgesetzt |
| 17 | Review A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | reviewer ses_d7e041577ffdrhtQqjFKQ8FLaw | 16 | — | Review | erledigt | Review ohne kritische Befunde |
| 18 | Test A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | tester ses_d7e041577ffdrhtQqjFKQ8FLaw | 17 | — | — | erledigt | Tests grün (T1–T63) |
| 19 | Dokumentation A3 | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | documenter ses_d7e041577ffdrhtQqjFKQ8FLaw | 18 | — | — | erledigt | OKF/Doku aktualisiert |
| 20 | Abschluss A3: Commit/Push | [A3: Ergebnis je Termin im Internet recherchieren](/aufgaben/a3-ergebnisse-recherchieren.md) | PM ses_d7e041577ffdrhtQqjFKQ8FLaw | 19 | — | Push | erledigt | Commit f03094c auf main, zur Abnahme (Phase 9) |
| 21 | Feinplanung A4 (Wochendateien) | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | planner ses_d7e046fe8ffeYoBfsvGxIMGyOX | — | — | — | erledigt | TDD-Feinplanung abgeschlossen |
| 22 | Umsetzung A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | coder ses_d7e046fe8ffeYoBfsvGxIMGyOX | 21 | — | Aufgabe-Freigabe | erledigt | Writer + Tests umgesetzt |
| 23 | Review A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | reviewer ses_d7e046fe8ffeYoBfsvGxIMGyOX | 22 | — | Review | erledigt | Review ohne kritische Befunde |
| 24 | Test A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | tester ses_d7e046fe8ffeYoBfsvGxIMGyOX | 23 | — | — | erledigt | 35 Tests + 6 Nachbartests grün |
| 25 | Dokumentation A4 | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | documenter ses_d7e046fe8ffeYoBfsvGxIMGyOX | 24 | — | — | erledigt | OKF/Doku aktualisiert |
| 26 | Abschluss A4: Commit/Push | [A4: Informationen tagesgenau in Wochendateien ablegen](/aufgaben/a4-wochendateien-befuellen.md) | PM ses_d7e046fe8ffeYoBfsvGxIMGyOX | 25 | — | Push | erledigt | Commit 87834f5 auf main, zur Abnahme (Phase 9) |
| 27 | Feinplanung A5 (Browser-Worker) | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | planner ses_d7e03f858ffex4OY3xyBrNbZm7 | — | — | — | erledigt | TDD-Plan abgeschlossen |
| 28 | Umsetzung A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | coder ses_d7e03f858ffex4OY3xyBrNbZm7 | 27 | 12, 16, 39, 45 | Aufgabe-Freigabe | läuft | P1–P4 umgesetzt und gepusht (fb5ce9e, 30 Tests grün); A9-Commit 67ec336 vorhanden → P5/P6 können fortgesetzt werden |
| 29 | Review A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | reviewer ses_d7e03f858ffex4OY3xyBrNbZm7 | 28 | — | Review | offen | — |
| 30 | Test A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | tester ses_d7e03f858ffex4OY3xyBrNbZm7 | 29 | — | — | offen | — |
| 31 | Dokumentation A5 | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | documenter ses_d7e03f858ffex4OY3xyBrNbZm7 | 30 | — | — | offen | — |
| 32 | Abschluss A5: Commit/Push | [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) | PM ses_d7e03f858ffex4OY3xyBrNbZm7 | 31 | — | Push | offen | — |
| 33 | Feinplanung A6 (OpenCode-Tageslauf) | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | planner ses_d7e038e95ffe6D0h1PpD3znS9e | — | — | — | erledigt | TDD-Feinplanung abgeschlossen |
| 34 | Umsetzung A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | coder ses_d7e038e95ffe6D0h1PpD3znS9e | 33 | — | Aufgabe-Freigabe | erledigt | P1–P3 umgesetzt |
| 35 | Review A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | reviewer ses_d7e038e95ffe6D0h1PpD3znS9e | 34 | — | Review | erledigt | Review freigegeben |
| 36 | Test A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | tester ses_d7e038e95ffe6D0h1PpD3znS9e | 35 | — | — | erledigt | 65 fokussierte + 122 Nachbartests grün |
| 37 | Dokumentation A6 | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | documenter ses_d7e038e95ffe6D0h1PpD3znS9e | 36 | — | — | erledigt | OKF/Doku gepflegt |
| 38 | Abschluss A6: Commit/Push | [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md) | PM ses_d7e038e95ffe6D0h1PpD3znS9e | 37 | — | Push | erledigt | Commit 719308f auf main gepusht, zur Abnahme (Phase 9) |
| 39 | Review A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | reviewer ses_d7e12ad77ffebMI3Zhtzcwngf5 | 8 | 12, 16, 28, 45 | Review | erledigt | Review-Nachbesserung erledigt; Re-Review ohne kritische Befunde; 38 Tests grün |
| 40 | Test A9 (echter Moli-Live-Lauf) | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | tester ses_d7e12ad77ffebMI3Zhtzcwngf5 | extern: Antwort Projektleitung zu Q1 (S1 Live-Artikel) | — | — | blockiert | S2 bestanden; S1 lieferte keinen TAGESVORSCHAU-Artikel (nicht_gefunden); Q1 offen; Commit 67ec336 auf main |
| 41 | Dokumentation A9 | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | documenter ses_d7e12ad77ffebMI3Zhtzcwngf5 | 40 | — | — | offen | Live-Prüfmuster und Ergebnis dokumentieren; OKF pflegen |
| 42 | Abschluss A9: Commit/Push, zur Abnahme | [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) | PM ses_d7e12ad77ffebMI3Zhtzcwngf5 | 41 | — | Push | offen | Master committet und pusht nach grünem Aufgaben-Gate |
| 43 | Abnahme A1 durch Projektleitung (nach Live-Nachweis) | [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md) | — | 42 | — | Abnahme | offen | A1 bleibt `zur Abnahme`; Abnahme erst nach echtem Live-Ergebnis aus A9 |
| 44 | Feinplanung A8 (Laufnachweis und Fehlerbehandlung) | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | planner ses_d7e035003ffdytChr23lRx8tiz | — | — | — | erledigt | Freigabe erteilt; TDD-Feinplanung P1–P3 abgeschlossen |
| 45 | Umsetzung A8 | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | coder ses_d7e035003ffdytChr23lRx8tiz | 44 | 12, 16, 28, 39 | Aufgabe-Freigabe | läuft | coder setzt P1–P3 (Status-/Exit-Mapping, Nachweis) um |
| 46 | Review A8 | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | reviewer ses_d7e035003ffdytChr23lRx8tiz | 45 | — | Review | offen | — |
| 47 | Test A8 | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | tester ses_d7e035003ffdytChr23lRx8tiz | 46 | — | — | offen | — |
| 48 | Dokumentation A8 | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | documenter ses_d7e035003ffdytChr23lRx8tiz | 47 | — | — | offen | — |
| 49 | Abschluss A8: Commit/Push | [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) | PM ses_d7e035003ffdytChr23lRx8tiz | 48 | — | Push | offen | — |
