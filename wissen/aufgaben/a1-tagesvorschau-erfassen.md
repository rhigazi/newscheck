---
type: Task
title: 'A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren'
description: Der Aggregator findet täglich den passenden TAGESVORSCHAU-Artikel auf
  der Börse-Stuttgart-Übersicht und extrahiert den vollständigen Artikeltext.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-01-tagesvorschau-erfassen.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich, dass der Aggregator täglich die Börse-Stuttgart-Nachrichtenübersicht besucht, den passenden `TAGESVORSCHAU:`-Artikel findet und dessen Inhalt ausliest, damit die Termine des Tages systematisch und ohne manuelle Suche erfasst werden.

# Akzeptanzkriterien

- Die Übersicht `https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/` wird über den agentischen Browser-Worker geladen.
- Die Suche findet Artikel mit `TAGESVORSCHAU:` und wählt den Eintrag passend zum Bezugsdatum (Standard: Vortag) aus; die Artikel-URL wird dokumentiert.
- Der Artikeltext wird vollständig extrahiert und als Beleg unter `daten/roh/<datum>/` gespeichert.
- Eine Blockade/Cloudflare-Seite wird als `blockiert` erkannt und mit Screenshot belegt; der Lauf bricht sauber ab.
- Der Laufbericht enthält Artikel-URL, Abrufzeitpunkt und Belegpfade.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-01-tagesvorschau-erfassen](/projekt/user-stories/us-01-tagesvorschau-erfassen.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Komponenten `opencode_runner`, `browser`, `quellen/boerse_stuttgart.py`, Agent `news-browser`.
- Browser-Worker: `moli serve` mit persistentem Profil und menschenähnlicher Navigation.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
