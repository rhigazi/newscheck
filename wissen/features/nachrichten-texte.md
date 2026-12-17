---
type: Feature
title: Morning-Briefing- und PRESSESPIEGEL-Texte im Tagestext
description: Erkennung der täglichen Morning-Briefing- und PRESSESPIEGEL-Meldungen inklusive vollständigem Artikeltext und additiver Aufnahme in die Tagesdatei.
tags: [features, nachrichten, morning-briefing, pressespiegel]
status: umgesetzt
priority: hoch
---

# Ziel

Die Meldungen `MORNING BRIEFING` (Deutschland/Europa, USA/Asien, inklusive Fortsetzungen `-2-`/`-3-`) und `PRESSESPIEGEL` (beide Ressortvarianten) werden automatisch erkannt, ihr vollständiger Artikeltext ausgelesen und chronologisch in die Tagesdatei übernommen — ohne URLs, ohne Zahlenfilter, ohne Änderung bestehender Blöcke.

# Umfang

- Erkennung trotz vorangestellter Uhrzeit `HH:MM ` und generische Abtrennung des Quellen-Suffixes
- Stabile Sortierung `(uhrzeit, teil, index)`, Fortsetzungen als `teil=2`/`teil=3`
- Wiederverwendung der A11-Bausteine per Import (Moli-Loader, Blockade-Erkennung, Boilerplate-Schnitt), kein Zahlenfilter
- Additiver Writer-Abschnitt `# MORNING BRIEFING` und opt-in-Schalter `--mit-nachrichtentexten` (Default byte-identisch)

# Umsetzungsstand

- [A13: Morning-Briefing- und PRESSESPIEGEL-Artikel automatisch in den Tagestext einfügen](/aufgaben/a13-morning-briefing-in-tagentext.md) — umgesetzt, zur Abnahme (Phase 9 Abnahme): `aggregator/nachrichten_texte.py` mit 27 TDD-Tests, additives `aggregator/writer.py` und `--mit-nachrichtentexten` in `aggregator/e2e_lauf.py`; 132/132 Tests grün. Live-Probe gegen echte Rohdaten vom 17.12. erfolgreich (fünf Abschnitte in korrekter Reihenfolge, keine URLs, Bestandsinhalt byte-identisch).

# User Stories

- [US-10](/projekt/user-stories/us-10-morning-briefing-und-pressespiegel.md)
