---
type: Feature
title: Agentischer Browser-Worker
description: Menschenähnliche Browser-Navigation über Moli und OpenCode zum Umgehen von Bot-Blockaden mit Beleg- und Blockadeerkennung.
tags: [features, browser, moli, opencode]
status: offen
priority: hoch
---

# Ziel

Zielseiten, die einfache automatisierte Abrufe blockieren, werden über einen agentischen Browser-Worker mit persistentem Profil und menschenähnlicher Navigation erreichbar; Blockaden werden sauber erkannt und belegt.

# Umfang

- `moli serve` mit CDP/WebDriver und persistentem Profil
- Menschenähnliche Warte-, Scroll-, Maus- und Klickmuster
- Blockade-/Captcha-Erkennung mit Status und Screenshot
- Dedizierter OpenCode-Agent `news-browser` mit eng begrenzten Rechten

# User Stories

- [US-05](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- [US-08](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
