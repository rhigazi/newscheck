---
type: User Story
title: "US-01: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren"
description: Der Aggregator findet täglich den passenden TAGESVORSCHAU-Artikel auf der Börse-Stuttgart-Übersicht und extrahiert den vollständigen Artikeltext.
story_status: abgeschlossen
priority: hoch
---

# Story

Als Projektleitung möchte ich, dass der Aggregator täglich die Börse-Stuttgart-Nachrichtenübersicht besucht, den passenden `TAGESVORSCHAU:`-Artikel findet und dessen Inhalt ausliest, damit die Termine des Tages systematisch und ohne manuelle Suche erfasst werden.

# Akzeptanzkriterien

- Die Übersicht `https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/` wird über den agentischen Browser-Worker geladen.
- Die Suche findet Artikel mit `TAGESVORSCHAU:` und wählt den Eintrag passend zum Bezugsdatum (Standard: Vortag) aus; die Artikel-URL wird dokumentiert.
- Der Artikeltext wird vollständig extrahiert und als Beleg unter `daten/roh/<datum>/` gespeichert.
- Eine Blockade/Cloudflare-Seite wird als `blockiert` erkannt und mit Screenshot belegt; der Lauf bricht sauber ab.
- Der Laufbericht enthält Artikel-URL, Abrufzeitpunkt und Belegpfade.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): Komponenten `opencode_runner`, `browser`, `quellen/boerse_stuttgart.py`, Agent `news-browser`.
- Browser-Worker: `moli serve` mit persistentem Profil und menschenähnlicher Navigation.
