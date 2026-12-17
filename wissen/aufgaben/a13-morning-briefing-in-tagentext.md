---
type: Task
title: 'A13: Morning-Briefing- und PRESSESPIEGEL-Artikel automatisch in den Tagestext einfügen'
description: Die täglichen Morning-Briefing- und PRESSESPIEGEL-Meldungen von Börse Stuttgart automatisch in der Nachrichtenliste erkennen, ihre Artikeltexte auslesen und in die Tagesdatei einfügen.
task_status: zur Abnahme
phase: 9 Abnahme
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-10-morning-briefing-und-pressespiegel.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass die **Morning-Briefing- und PRESSESPIEGEL-Veröffentlichungen** von Börse Stuttgart jeden Morgen automatisch gefunden und in den **Tages-Text** eingefügt werden. Die Artikel beginnen immer mit der Bezeichnung `MORNING BRIEFING` – einmal für **Deutschland/Europa**, einmal für **USA/Asien** – bzw. mit `PRESSESPIEGEL/` (u. a. `Unternehmen` sowie `Zinsen, Konjunktur, Kapitalmärkte, Branchen`). Die Projektleitung hat dazu zwei Screenshot-Beispiele geliefert: `07:31 MORNING BRIEFING - Deutschland/Europa -2-` und `06:34 PRESSESPIEGEL/Unternehmen` (jeweils `Marktberichte/Unternehmensnachrichten / Dow Jones Newswires`).

 Es reicht nicht, nur die Schlagzeilen zu übernehmen – der **Artikeltext** soll in die Tagesdatei aufgenommen werden (analog zur vollständigen Artikelauswertung aus A11).

# Akzeptanzkriterien

- Die Erkennung findet in der Nachrichtenliste von Börse Stuttgart alle Einträge, deren Titel mit `MORNING BRIEFING` **oder** `PRESSESPIEGEL/` beginnt; die Zuordnung zu **Deutschland/Europa** und **USA/Asien** bzw. zu den PRESSESPIEGEL-Ressorts erfolgt anhand des Titels.
- Fortsetzungsausgaben (z. B. `-2-`, `-3-`) und gleichlautende Meldungen unterschiedlicher Quellen (dpa-AFX vs. Dow Jones Newswires) werden als eigene Einträge erkannt und nicht überschrieben oder fälschlich zusammengeführt.
- Die Einträge erscheinen in **richtiger Reihenfolge** (Antwort Q2): chronologisch aufsteigend nach Uhrzeit, innerhalb einer Ausgabe Basis → `-2-` → `-3-`.
- Die Artikel werden für den **aktuellen Tag (17.12.)** beschafft (Antwort Q4); Einträge des Vortags (16.12.) dienen ausschließlich als Beleg, **nicht** als Inhaltsquelle oder Fallback.
- Für jeden erkannten Eintrag wird der **vollständige Artikeltext** über die vorhandene Moli-Browser-Anbindung gelesen (wie in A11, inklusive Blockade-Erkennung, ohne HTTP-Fallback, ohne Boilerplate/Video-Blöcke).
- Die Quelle wird **intern geprüft** (echte URL erforderlich), aber **nicht in die Tagesdatei geschrieben** – die Projektleitung will den Text, **keine Links** (Antwort Q3). Ohne echten Fund bleibt der Eintrag leer mit Hinweis (`nicht_gefunden`); es werden keine Texte erfunden.
- Die Texte werden als neuer Abschnitt `MORNING BRIEFING` in die **Tagesdatei des aktuellen Tages** (`donnerstag.txt`, 17.12.) geschrieben – additiv, ohne bestehende Abschnitte (`[TERMINE …]`, A11-Ergebnisse, Archivblöcke) zu verändern.
- Der neue Schalter ist **opt-in**; das Default-Verhalten des Aggregators und der A9-/A11-Läufe bleibt unverändert.
- Bestehende Tests bleiben grün; keine neuen Abhängigkeiten ohne Ansage; kein Video-Parser (A10 verworfen).

# Testfälle (TDD)

- Erkennung: Titel `MORNING BRIEFING - Deutschland/Europa`, `…-2-`, `…USA/Asien` → drei Einträge mit korrekter Kategorie und Reihenfolge.
- Erkennung: `PRESSESPIEGEL/Unternehmen` und `PRESSESPIEGEL/Zinsen, Konjunktur, Kapitalmärkte, Branchen` → Einträge mit korrektem Ressort; beide Quellenvarianten bleiben erhalten.
- Negativ: Titel ohne `MORNING BRIEFING`- bzw. `PRESSESPIEGEL/`-Präfix → kein Treffer; `Video`-Einträge → kein Treffer.
- Extraktion: vollständiger Artikeltext mitten im Text (jenseits 600 Zeichen) landet im Eintrag; Boilerplate (`Wertpapiere im Kontext`, `Weitere relevante Nachrichten`, `Videos`) wird abgeschnitten; Quelle ist die echte Artikel-URL.
- Fail-closed: Blockade/403 oder fehlender Artikel → `nicht_gefunden` mit Hinweis, keine Quelle, kein erfundener Text.
- Writer: `MORNING BRIEFING`-Abschnitt erscheint in `donnerstag.txt`, bestehende Blöcke bleiben byte-identisch erhalten; ohne Schalter kein Abschnitt; **keine URLs im Abschnitt** (nur Text).
- Live-Probe: echte Börse-Stuttgart-Nachrichtenliste des aktuellen Tages, Morning-Briefing-Treffer mit Text und Quelle prüfen.

# Kontext

Im Projekt liegen bereits strukturierte Belege vor: `daten/roh/2026-12-16/nachrichten_eintraege.json` enthält **fünf** Morning-Briefing-Einträge (07:30 `MORNING BRIEFING - Deutschland/Europa` samt `-2-`/`-3-`, 07:45 `MORNING BRIEFING - USA/Asien` samt `-2-`) und **vier** PRESSESPIEGEL-Einträge (06:22/06:37 `PRESSESPIEGEL/Zinsen, Konjunktur, Kapitalmärkte, Branchen`, 06:24/06:34 `PRESSESPIEGEL/Unternehmen` – je einmal dpa-AFX und Dow Jones Newswires), jeweils mit Titel und URL. Die Wochendateien `montag.txt`, `freitag.txt` enthalten bereits Abschnitte `# MORNING BRIEFING - Deutschland/Europa` und `# MORNING BRIEFING - USA/Asien` – diese Formatkonvention ist zu übernehmen. A11 stellt den Moli-Artikel-Lader, die Blockade-Erkennung, die vollständige Artikelauswertung und den Boilerplate-Schnitt bereit; diese Logik ist wiederzuverwenden, nicht zu duplizieren. A4 schreibt die Wochendateien; der neue Abschnitt wird additiv ergänzt.

Zeitmodell: Die Morning Briefings und PRESSESPIEGEL-Meldungen erscheinen **am Morgen des aktuellen Handelstags**; die Tagesvorschau des Vortags liefert die Termine. Ziel ist die Tagesdatei des aktuellen Tages (17.12. → `donnerstag.txt`). Die bereits erfassten Einträge vom 16.12. dienen ausschließlich als Beleg; Inhalte kommen aus dem aktuellen Tag (17.12.). Q1–Q4 sind von der Projektleitung beantwortet und in den Akzeptanzkriterien berücksichtigt; Q5 (Duplikatstrategie) bleibt offen.

# Betroffene Dateien

- `aggregator/nachrichten_texte.py`
- `aggregator/tests/test_nachrichten_texte.py`
- `aggregator/writer.py`
- `aggregator/e2e_lauf.py`

# Abgrenzung

Keine Änderung an `aggregator/parser.py`, A9-/A11-Logik selbst oder `donnerstag.txt` von Hand. Wiederverwendung aus A11 per Import aus `aggregator/recherche_runner.py` (Moli-Loader, Blockade, Artikelauswertung, Boilerplate-Schnitt), keine inhaltliche Änderung dort. Kein Video-Parser (A10 verworfen, Kennung nicht wiederverwenden).

Der Abschnitt `# Betroffene Dateien` enthält ausschließlich tatsächlich zu ändernde Pfade: `session.py claim` liest dort alle Backtick-Pfade als Dateisperren; Ausschlüsse und Erwähnungen gehören in `# Abgrenzung`, sonst entstehen Scheinkonflikte (2026-12-17).

# Fragen an die Projektleitung

- Q1 – Zieldatei und Abschnitt: Ist mit „Tages Text" die aktuelle Tagesdatei `donnerstag.txt` (17.12.) gemeint und soll der Abschnitt `MORNING BRIEFING` dort additiv ergänzt werden? Offene Entscheidung: Ziel und Position. Bis zur Antwort prüfe ich die bestehenden `MORNING BRIEFING`-Abschnitte in den Wochendateien. **Default-Annahme:** ja, `donnerstag.txt`, eigener Abschnitt am Ende, bestehende Blöcke unverändert.
> **Antwort (Mensch, 2026-12-17):** ja – `donnerstag.txt`, eigener Abschnitt, additiv.
> **Verarbeitet (Worker, 2026-12-17):** übernommen; Ziel und Abschnitt stehen fest.

- Q2 – Fortsetzungen: Die Liste enthält `MORNING BRIEFING - Deutschland/Europa`, `-2-`, `-3-` und `USA/Asien`, `-2-`. Sollen **alle Teile** übernommen werden oder nur die Basisausgabe je Region? Offene Entscheidung: Umfang. Bis zur Antwort inventarisiere ich die fünf vorhandenen Einträge. **Default-Annahme:** alle gefundenen Teile, in der Reihenfolge der Nachrichtenliste, mit Teil-Kennzeichnung im Titel.
> **Antwort (Mensch, 2026-12-17):** richtige Reihenfolge – alle Teile, chronologisch aufsteigend; innerhalb einer Ausgabe Basis → `-2-` → `-3-`.
> **Verarbeitet (Worker, 2026-12-17):** übernommen; Sortierung nach Uhrzeit und Teilnummer in die Akzeptanzkriterien aufgenommen.

- Q3 – Textumfang: Soll der **vollständige Artikeltext** (wie bei A11) übernommen werden – oder genügt ein Auszug? Offene Entscheidung: Umfang pro Eintrag. Bis zur Antwort prüfe ich die Wiederverwendbarkeit des A11-Extraktors. **Default-Annahme:** vollständiger Artikeltext, echte Quelle, keine Boilerplate/Video-Blöcke.
> **Antwort (Mensch, 2026-12-17):** den Text, **keine Links** – die Quellen-URL wird intern geprüft, aber nicht in die Tagesdatei geschrieben.
> **Verarbeitet (Worker, 2026-12-17):** übernommen; Akzeptanzkriterium „echte Quellen-URL im Text" entsprechend korrigiert.

- Q4 – Zeitmodell/Quelle: Die Morning Briefings erscheinen am Morgen des **17.12.**, die vorhandenen 250 Einträge stammen vom **16.12.**. Soll A13 einen eigenen Börse-Stuttgart-Browse für den 17.12. machen und die 16.12.-Einträge nur als Fallback nutzen? Offene Entscheidung: Beschaffungsweg. Bis zur Antwort prüfe ich, wie `recherche_lauf`/`recherche_browser` datumsgesteuert arbeiten. **Default-Annahme:** eigener Browse für den aktuellen Tag, vorhandene Einträge als Fallback und Beleg.
> **Antwort (Mensch, 2026-12-17):** den aktuellen Tag – im konkreten Fall **17.12.**, nicht den Vortag 16.12. als Inhaltsquelle.
> **Verarbeitet (Worker, 2026-12-17):** übernommen; Vortags-Einträge sind nur noch Beleg, nicht mehr Fallback für Inhalte.

- Q5 – PRESSESPIEGEL-Doppelungen: Von beiden PRESSESPIEGEL-Ressorts gibt es je zwei Einträge (06:22 Dow Jones und 06:37 dpa-AFX für `Zinsen, Konjunktur, Kapitalmärkte, Branchen`; 06:24 Dow Jones und 06:34 dpa-AFX für `Unternehmen`). Sollen beide Versionen übernommen oder nach Ressort dedupliziert werden? Offene Entscheidung: Duplikatstrategie. Bis zur Antwort vergleiche ich die vier Einträge inklusive URLs. **Default-Annahme:** beide Versionen chronologisch übernehmen, jeweils mit eigener Quelle – die Erkennung darf keine Meldung stillschweigend verwerfen.
> **Verarbeitet (Worker, 2026-12-17):** Da die Antwort der Projektleitung noch aussteht, wird die dokumentierte Default-Annahme umgesetzt: beide PRESSESPIEGEL-Versionen bleiben als eigene Einträge chronologisch erhalten, jeweils mit eigener (intern geprüfter) Quelle, keine Dedup. Die Akzeptanzkriterien enthalten diese Regel bereits; der Umsetzung steht damit nichts im Weg. Eine spätere Antwort kann die Strategie jederzeit ändern.

# Ergebnisse

- **2026-12-17 (Master):** Aufgabe angenommen (`1850045`), PRESSESPIEGEL ergänzt (`a5ee45e`). Projektleitung hat **Q1–Q4 beantwortet**: (1) `donnerstag.txt`, eigener Abschnitt additiv; (2) alle Teile in richtiger Reihenfolge (chronologisch, Basis → `-2-` → `-3-`); (3) vollständiger Text, **keine Links** in der Tagesdatei (Quelle nur intern geprüft); (4) **aktueller Tag 17.12.**, nicht der 16.12. als Inhaltsquelle. Antworten und Verarbeitung direkt unter den Fragen dokumentiert; Akzeptanzkriterien, Testfälle und Kontext entsprechend korrigiert. **Q5** (PRESSESPIEGEL-Duplikatstrategie) bleibt offen; die dokumentierte Default-Annahme (beide Varianten behalten) ist verbindlich. Die Projektleitung hat A13 inzwischen **freigegeben**; Planung und Umsetzung laufen.
- **2026-12-17 (Master):** TDD-Plan des `planner` eingegangen: **T01–T04** Erkennung (Titel beginnt mit Uhrzeit `HH:MM ` – naives `startswith` würde 0 Treffer liefern!), Kategorien/Fortsetzungen, PRESSESPIEGEL-Ressorts und stabile chronologische Sortierung `(uhrzeit, teil, index)`; **T05–T07** Bezug 17.12. strikt, vollständiger Artikeltext ohne A11-Zahlenfilter, Boilerplate-Schnitt, fail-closed; **T08** additiver Writer ohne URLs; **T09** opt-in-Schalter `--mit-nachrichtentexten`, Default byte-identisch; **T10** Integration, **T11** Live-Probe, **G12** Regressionsgate. Neues Modul `aggregator/nachrichten_texte.py`; A11-Bausteine werden importiert, nicht kopiert. Ein `coder` für P1+P2+P4, keiner weiteren gleichzeitig in `nachrichten_texte.py`/`writer.py`/`e2e_lauf.py`. Umsetzung vergeben.
- **2026-12-17 (Master, PM-Neustart):** Status von `abgeschlossen` auf `in Umsetzung`/Phase 4 korrigiert — Tagesplan Nr. 58 läuft, ein falsch gesetzter Status hatte die Aufgabe aus den Startprompts entfernt. Die Session-Registry war nach Container-Neustart leer; `aggregator/nachrichten_texte.py` und zugehörige Tests liegen noch nicht vor. Die Umsetzung muss von einem neu gestarteten `coder` aufgenommen werden; Q5 läuft weiter nach dokumentiertem Default.
- **2026-12-17 (Master):** A13 vom neu gestarteten `coder` umgesetzt: `aggregator/nachrichten_texte.py` (20 Tests), additives `aggregator/writer.py` (Abschnitt `# MORNING BRIEFING`, keine URLs) und opt-in `--mit-nachrichtentexten` in `aggregator/e2e_lauf.py`. Master-Verifikation: 125/125 Tests grün (20 fokussiert + 105 Nachbarn aus writer/e2e_lauf/cli/recherche_runner). Kein Live-Schreiben auf `donnerstag.txt`; T11 bleibt tester/master. Status auf `im Review`/Phase 5; Review an `reviewer` vergeben. Rohdaten 17.12. sind nach dem Crash verschwunden und werden per Moli neu beschafft.
- **2026-12-17 (Master, Review-Rücklauf):** Review ohne Blocker (424/424 Tests grün), aber drei低成本-Fixes: (1) `e2e_lauf.py:809` muss `sammle_nachrichtentexte(..., projekt_root=root)` übergeben, sonst kommt das Moli-Profil aus `cwd`; (2) `writer.py:441` schreibt die Uhrzeit doppelt (`## HH:MM HH:MM Titel`) und weicht von der Wochendatei-Konvention ab — Zeitprefix im Titel entfernen bzw. kategoriebasierte Zwischenüberschrift; (3) `e2e_lauf.py:808` ignoriert `--termin-datum` (Ziel immer `bezug+1`) — effektives Termindatum verwenden. Fund (4) „HH:MM zwingend" bleibt bewusst so: der planner-Plan T01 legt genau dieses Format fest. Status zurück auf `in Umsetzung`/Phase 4; Scope nur A13-Dateien. T11 folgt nach Rohdaten-Neubeschaffung.
- **2026-12-17 (Master):** Review-Fixes umgesetzt und master-seitig mit 128/128 Tests verifiziert (`projekt_root=root`, keine doppelte Uhrzeit in der Überschrift, `--termin-datum`-Override wirkt). Trocken-Test gegen die echten 70 Einträge vom 17.12. fand 5 Treffer ohne Schreiben. **Neuer Befund aus dem Trocken-Test:** Die echten Titel tragen einen Quellen-Suffix (`Marktberichte/Unternehmensnachrichten / Dow Jones Newswires`). Dadurch wird die PRESSESPIEGEL-Kategorie mit Suffix gebildet und das Fortsetzungs-Suffix `-2-` nicht erkannt; die Sortierung Basis/`-2-` ist vertauscht. Master entscheidet Folge-Fix: Quellen-Suffix vor Kategorie-/Fortsetzungs-Erkennung abtrennen (generisch, nicht auf einen einzelnen Anbieter fixieren), Regressionstests mit den echten Titeln. Erkennung bleibt weiterhin `HH:MM `-pflichtig. T11 danach.
- **2026-12-17 (Master, Live-Probe T11):** Folge-Fix umgesetzt, master-seitig 132/132 Tests grün; Trockenprobe beider Tage je 5 Treffer, Kategorien exakt, `-2-` als `teil=2`, Sortierung Basis vor `-2-`. **Echter Lauf** `python3 -m aggregator.e2e_lauf --datum 2026-12-16 --mit-nachrichtentexten` → `status=erfolg`, `termin_datum=2026-12-17`, 31 Termine, `schreibziele=donnerstag.txt`, kein Fehler. Verifizierung: Bestandsinhalt byte-identisch (Prefix 136.991 Bytes unverändert), Anhang 35.110 Bytes mit Marker `<!-- NEWSCHECK-NACHRICHTENTEXTE lauf=0be7dae1944c -->`; Überschriften in chronologischer Reihenfolge 06:34 PRESSESPIEGEL/Unternehmen, 06:37 PRESSESPIEGEL/Zinsen…, 07:31 Deutschland/Europa (Basis), 07:31 -2-, 07:45 USA/Asien; keine URLs im Anhang. Status `zur Abnahme`/Phase 9. Hinweis (niedrig): Die Überschriften enthalten noch den Quellen-Suffix aus dem Originaltitel; akzeptiert, da keine URL und Volltext vorhanden.
