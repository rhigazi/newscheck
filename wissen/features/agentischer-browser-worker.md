---
type: Feature
title: Agentischer Browser-Worker
description: Menschenähnliche Browser-Navigation über Moli und OpenCode zum Umgehen von Bot-Blockaden mit Beleg- und Blockadeerkennung.
tags: [features, browser, moli, opencode]
status: in Umsetzung
priority: hoch
---

# Ziel

Zielseiten, die einfache automatisierte Abrufe blockieren, werden über einen agentischen Browser-Worker mit persistentem Profil und menschenähnlicher Navigation erreichbar; Blockaden werden sauber erkannt und belegt.

# Umfang

- `moli serve` mit CDP/WebDriver und persistentem Profil
- Menschenähnliche Warte-, Scroll-, Maus- und Klickmuster
- Blockade-/Captcha-Erkennung mit Status und Screenshot
- Dedizierter OpenCode-Agent `news-browser` mit eng begrenzten Rechten
- `aggregator/browser.py`: `ZeitKonfig`/`Zeitsteuerung` (Aktionspausen 0,4–1,5 s, Lesepausen 2–5 s, Obergrenze 30 s, injizierbare Uhr/Sleep/RNG), `MenschlicheNavigation` (schrittweises Scrollen, Mausbewegung/Hover, Klick nur auf sichtbare Ziele, Warten mit Timeout, max. eine Rückwärtsbewegung), Quellen-Sperre je Quelle/Host
- Quellunabhängige Blockadeerkennung (HTTP 403/429/503, Cloudflare-/Captcha-Marker, leerer Inhalt, fehlendes erwartetes Element) ohne Retry-Loop
- Belege unter `daten/roh/<datum>/` nach Schema `browser_<slug>_<hash>` (`.html`, `.md`, `.png`, `.beleg.json` plus Index `beleg.json`), atomar geschrieben
- CLI `python3 -m aggregator.browser --url <url> [--bezugsdatum YYYY-MM-DD] [--erwartetes-element <selektor>] [--projekt-root <pfad>]` mit Exit-Codes 0/3/1
- `MoliNavigationsTransport` für die Moli-Anbindung über CDP (nach A9-Commit); Agentenrecht `python3 -m aggregator.browser *` additiv in `.opencode/agents/news-browser.md`

# Umsetzungsstand

- [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): `aggregator/browser.py` (P1–P6) samt `aggregator/tests/test_browser.py` (35 Tests grün) und 23 Referenztests grün; Tester-Szenarien S-A5-1 (Exit 0), S-A5-2 (Exit 3), S-A5-3 (Exit 1) bestanden.
- [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme).
- [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) — offen.

# User Stories

- [US-05](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- [US-08](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
