---
type: User Story
title: "US-10: Morning-Briefing- und PRESSESPIEGEL-Artikel automatisch in den Tagestext einfügen"
description: Die täglichen Morning-Briefing- und PRESSESPIEGEL-Meldungen von Börse Stuttgart erkennen, vollständige Artikeltexte lesen und in die Tagesdatei einfügen.
story_status: abgeschlossen
priority: hoch
---

# Story
Als Projektleitung möchte ich, dass die Morning-Briefing- und PRESSESPIEGEL-Veröffentlichungen von Börse Stuttgart jeden Morgen automatisch gefunden und mit ihrem vollständigen Text in den Tages-Text eingefügt werden – ohne Links und ohne Videos.

# Akzeptanzkriterien
- Erkennung aller Einträge mit `MORNING BRIEFING`- oder `PRESSESPIEGEL/`-Präfix, auch bei führender Uhrzeit im Titel.
- Alle Teile in richtiger Reihenfolge (chronologisch, Basis → `-2-` → `-3-`), PRESSESPIEGEL-Varianten beider Quellen behalten.
- Vollständiger Artikeltext über die vorhandene Moli-Browser-Anbindung; keine Links in der Tagesdatei, keine Boilerplate/Video-Blöcke, fail-closed bei Blockade.
- Beschaffung ausschließlich für den aktuellen Tag; Abschnitt `MORNING BRIEFING` additiv in `donnerstag.txt`, bestehende Blöcke unverändert.

# Technische Hinweise
Siehe [A13](/aufgaben/a13-morning-briefing-in-tagentext.md) und den TDD-Plan im Ergebnisprotokoll. A11-Bausteine werden importiert, nicht kopiert.
