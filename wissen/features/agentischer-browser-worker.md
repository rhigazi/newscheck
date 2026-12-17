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
- [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): echter Live-E2E mit `opencode-go/hy4-flash` über Moli/OpenCode (`e2e_lauf`/`news-browser`, 23 JSON-Events, Exit 0, `status=erfolg`); 25 reale Rückwärts-Klicks fanden den echten `TAGESVORSCHAU:`-Artikel „Termine am 16. Dezember 2026", Extraktion → A2/A3/A4 schrieb tagesgenau nach `donnerstag.txt` (`termin_datum=2026-12-17` = Bezug + 1; `mittwoch.txt` unangetastet). Belege: 27 Schritt-Screenshots (Hydration + 25 Blätterseiten + Artikel) samt HTML/Text und `lauf.json`/`e2e.json` unter `daten/roh|laeufe/2026-12-16/`; 335 Unit-Tests grün. S1 (kein echter Cloudflare-/Captcha-Befund) bestanden, S2 (lokaler 403-Fixture-Server) als sauberer Blockade-Abbruch bestanden — die Blockade-Screenshots vom 14./15.12. stammen aus dem Fixture-Server, nicht von echter Anbieter-Blockade. Offen, nicht A9: A2-Parser zählt 3 Video-Dauerzeilen als Termine (31 statt 29); keine Parser-/Code-Änderung.

# User Stories

- [US-05](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- [US-08](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
