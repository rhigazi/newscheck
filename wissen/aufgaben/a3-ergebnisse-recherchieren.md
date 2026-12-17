---
type: Task
title: 'A3: Ergebnis je Termin im Internet recherchieren'
description: Für jeden geparsten Termin recherchiert der Aggregator das tatsächliche
  Ergebnis im Internet und dokumentiert es mit Status und Quellenangabe.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-03-ergebnisse-recherchieren.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich, dass zu jedem Termin recherchiert wird, was inzwischen zum Ergebnis bekannt ist, damit die Tagesdateien nicht nur Erwartungen, sondern auch die eingetretenen Fakten als Analysegrundlage enthalten.

# Akzeptanzkriterien

- Jeder Termin erhält ein Rechercheergebnis mit Status, Ergebnistext, Quelle(n), Abrufzeitpunkt und Konfidenz.
- Bevorzugt werden offizielle Quellen und seriöse Nachrichtenagenturen; keine Quelle bedeutet Status `nicht_gefunden`.
- Verschiebung, Absage und kein auffindbares Ergebnis werden als eigene Statuswerte dokumentiert statt stillschweigend ignoriert.
- Ergebnisse werden nicht erfunden; jede Aussage im Ergebnistext stützt sich auf eine angegebene Quelle.
- Der Laufbericht weist Anzahl recherchierter und nicht gefundener Termine aus.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-03-ergebnisse-recherchieren](/projekt/user-stories/us-03-ergebnisse-recherchieren.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Datenmodell `RechercheErgebnis`, Recherche über Agent `news-browser` (websearch/webfetch und Browser-Fallback), Normalisierung in `aggregator/recherche.py`.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
