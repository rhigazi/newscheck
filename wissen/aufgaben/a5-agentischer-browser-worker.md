---
type: Task
title: 'A5: Agentischer Browser-Worker mit menschenähnlicher Navigation'
description: Ein spezieller Browser-Worker navigiert über Moli wie ein Mensch durch
  blockierte Zielseiten und erkennt Blockaden zuverlässig.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-05-agentischer-browser-worker.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich, dass die Seitenbeschaffung über einen agentischen Browser-Worker mit menschenähnlicher Navigation läuft, weil die Zielseiten einfache automatisierte Abrufe erkennen und blockieren.

# Akzeptanzkriterien

- Der Worker nutzt `moli serve` mit persistentem Browserprofil und isolierter Session.
- Navigation erfolgt mit Warteseiten, schrittweisem Scrollen, Mausbewegungen/Hover, Klicks auf sichtbare Elemente und unregelmäßigen Pausen statt hektischem Direktabruf.
- Blockaden (HTTP 403/429/503, Cloudflare/Captcha, leere Inhalte) werden erkannt, mit Screenshot belegt und als Status gemeldet; es gibt keine Umgehungsschleife.
- Jeder Lauf hinterlässt Belege (Screenshot, Roh-HTML/Markdown, URL, Zeitstempel).
- Der Worker ist als dedizierter OpenCode-Agent mit eng begrenzten Rechten definiert.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-05-agentischer-browser-worker](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- Feature: [Agentischer Browser-Worker](/features/agentischer-browser-worker.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Abschnitt „Agentischer Browser-Worker (Moli)“, `.opencode/agents/news-browser.md`, `aggregator/browser.py`.
- Bestätigter Befund: direkter `moli fetch` auf die Börsen-Stuttgart-Übersicht liefert HTTP 403 (Cloudflare).

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
