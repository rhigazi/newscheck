---
type: User Story
title: "US-05: Agentischer Browser-Worker mit menschenähnlicher Navigation"
description: Ein spezieller Browser-Worker navigiert über Moli wie ein Mensch durch blockierte Zielseiten und erkennt Blockaden zuverlässig.
story_status: abgeschlossen
priority: hoch
---

# Story

Als Projektleitung möchte ich, dass die Seitenbeschaffung über einen agentischen Browser-Worker mit menschenähnlicher Navigation läuft, weil die Zielseiten einfache automatisierte Abrufe erkennen und blockieren.

# Akzeptanzkriterien

- Der Worker nutzt `moli serve` mit persistentem Browserprofil und isolierter Session.
- Navigation erfolgt mit Warteseiten, schrittweisem Scrollen, Mausbewegungen/Hover, Klicks auf sichtbare Elemente und unregelmäßigen Pausen statt hektischem Direktabruf.
- Blockaden (HTTP 403/429/503, Cloudflare/Captcha, leere Inhalte) werden erkannt, mit Screenshot belegt und als Status gemeldet; es gibt keine Umgehungsschleife.
- Jeder Lauf hinterlässt Belege (Screenshot, Roh-HTML/Markdown, URL, Zeitstempel).
- Der Worker ist als dedizierter OpenCode-Agent mit eng begrenzten Rechten definiert.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): Abschnitt „Agentischer Browser-Worker (Moli)“, `.opencode/agents/news-browser.md`, `aggregator/browser.py`.
- Bestätigter Befund: direkter `moli fetch` auf die Börsen-Stuttgart-Übersicht liefert HTTP 403 (Cloudflare).
