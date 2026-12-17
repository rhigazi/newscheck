---
type: User Story
title: "US-03: Ergebnis je Termin im Internet recherchieren"
description: Für jeden geparsten Termin recherchiert der Aggregator das tatsächliche Ergebnis im Internet und dokumentiert es mit Status und Quellenangabe.
story_status: abgeschlossen
priority: hoch
---

# Story

Als Projektleitung möchte ich, dass zu jedem Termin recherchiert wird, was inzwischen zum Ergebnis bekannt ist, damit die Tagesdateien nicht nur Erwartungen, sondern auch die eingetretenen Fakten als Analysegrundlage enthalten.

# Akzeptanzkriterien

- Jeder Termin erhält ein Rechercheergebnis mit Status, Ergebnistext, Quelle(n), Abrufzeitpunkt und Konfidenz.
- Bevorzugt werden offizielle Quellen und seriöse Nachrichtenagenturen; keine Quelle bedeutet Status `nicht_gefunden`.
- Verschiebung, Absage und kein auffindbares Ergebnis werden als eigene Statuswerte dokumentiert statt stillschweigend ignoriert.
- Ergebnisse werden nicht erfunden; jede Aussage im Ergebnistext stützt sich auf eine angegebene Quelle.
- Der Laufbericht weist Anzahl recherchierter und nicht gefundener Termine aus.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): Datenmodell `RechercheErgebnis`, Recherche über Agent `news-browser` (websearch/webfetch und Browser-Fallback), Normalisierung in `aggregator/recherche.py`.
