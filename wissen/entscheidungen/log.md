# Entscheidungslog

Alle Projektentscheidungen, neueste zuerst. `tools/log_schema.py` prüft dieses Schema maschinell (`pruefe_eintrag`, `pruefe_revision`); der Tagesstart ruft die Prüfung nicht auf.

**Überschrift:** exakt `## YYYY-MM-DD: <Kernsatz>` — ISO-Datum und ein nicht leerer Kernsatz, der die Entscheidung in einer Zeile benennt.

**Pflichtfelder** (in beliebiger Reihenfolge, je Zeile mit `- **Feld:** Wert`):

- **Aufgabe:** Link auf die Aufgabe, z. B. `[A58: Log-Archivierung](/aufgaben/a58-log-archivierung.md)` — oder exakt `keine Aufgabe (Projektleitung)`, wenn die Entscheidung keine Aufgabe betrifft.
- **Kontext:** Ausgangslage und Anlass der Entscheidung.
- **Entscheidung:** Was gilt.
- **Begründung:** Warum es so entschieden wurde (`Begruendung` wird ebenfalls akzeptiert).
- **Auswirkung:** Was sich ändert, welche Dateien und Aufgaben betroffen sind.

**Revision:** Ein Eintrag wird nicht umgeschrieben, sondern ersetzt. Der neue Eintrag trägt den Rückverweis `- **Ersetzt:** [YYYY-MM-DD: <Kernsatz>](#<anker>)` auf den Vorgänger. Der alte Eintrag bleibt als Historie stehen: Sein Kerntext bleibt byte-identisch und er endet mit genau einer Statuszeile `- **Ersetzt durch:** [YYYY-MM-DD: <Kernsatz>](#<anker>)` auf den neuen Eintrag. `<anker>` ist der A38-Anker der jeweiligen Überschrift (`erstelle_anker` in `tools/log_rotation.py`).

**Regeln:** Genau ein Eintrag je Entscheidung (kein Sammelabschnitt; Codezäune zählen nicht mit). Der Bestand wird nicht nachträglich umgeschrieben — Korrekturen laufen über eine Revision. Werte dürfen umbrochen werden (Fortsetzungszeilen ohne Feldnamen). Fragment-Links können nach Split/Archiv ins Leere zeigen; stabil bleiben Datum und Kernsatz (QMD).

## 2026-12-17: Rohdaten nach Absturz per Moli neu beschafft statt Fixtures zu übernehmen

- **Aufgabe:** [A12: Risikobewertung aus Tages- und Wochenvorschau](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md) und [A13: Morning-Briefing- und PRESSESPIEGEL-Artikel](/aufgaben/a13-morning-briefing-in-tagentext.md)
- **Kontext:** Der Absturz löschte die gitignorierten echten Belege `daten/roh/2026-12-16/nachrichten_eintraege.json` und `daten/roh/2026-12-17/nachrichten_eintraege.json`. Die A12-Fixture bildet die WOCHENVORSCHAU-Nachricht nur nach; die Entscheidung vom 17.12. verlangt für die Abnahme ein echtes Live-Testergebnis.
- **Entscheidung:** Der `news-browser` beschafft beide Dateien über `python3 -m aggregator.recherche_lauf` im echten Moli-Standardmodus neu (16.12.: 262 Einträge, 26 Klicks; 17.12.: 70 Einträge, 7 Klicks), inklusive Belege und Laufberichte unter `daten/roh/**` und `daten/laeufe/**`. Fixtures bleiben nur für TDD; Live-Proben laufen gegen die echten Dateien.
- **Begründung:** Nur echte Quellen erfüllen die Abnahmebedingung und das Gebot „keine erfundenen Fakten"; der Moli-Lauf liefert nachvollziehbare Belege ohne HTTP-Fallback und ohne Umgehung einer Blockade.
- **Auswirkung:** Live-Proben A13 (17.12.) und A12 (16.12.) können nach den Review-Fixes sequentiell gegen die echten JSON-Dateien laufen; `donnerstag.txt` wird dabei nur additiv vom Master/tester beschrieben.

## 2026-12-17: Nach Absturz A12/A13 parallel neu beauftragt; Dateibereiche getrennt

- **Aufgabe:** [A12: Risikobewertung aus Tages- und Wochenvorschau](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md) und [A13: Morning-Briefing- und PRESSESPIEGEL-Artikel](/aufgaben/a13-morning-briefing-in-tagentext.md)
- **Kontext:** Das System stürzte während der Bearbeitung von A12/A13 ab. Die Session-Registry war danach leer, beide Coder-Sperren und ihre uncommittete Arbeit sind verloren; `aggregator/risikobewertung_lauf.py` und `aggregator/nachrichten_texte.py` existieren nicht. A13 trug zusätzlich fälschlich `task_status: abgeschlossen`, obwohl der Tagesplan Nr. 58 `läuft` meldete; dadurch fehlte sie in den Startprompts.
- **Entscheidung:** Beide Aufgaben werden sofort an je einen frischen `coder` parallel vergeben. A12 besitzt nur `risikobewertung_lauf.py` samt Tests/Fixtures, A13 besitzt `nachrichten_texte.py`, `writer.py` und `e2e_lauf.py`. Kein Coder schreibt live in `donnerstag.txt`; die Live-Proben laufen anschließend sequentiell (A12 nach A13). Coder committen/pushen nicht — der Master committed nach beiden Läufen. Status A12/A13 auf `in Umsetzung`/Phase 4 korrigiert.
- **Begründung:** Die getrennten Dateibereiche erhalten die Parallelität ohne Konflikte; die stratifizierten Live-Proben vermeiden doppelte Writes auf die Zieldatei. Die zentral verwalteten Commits verhindern, dass ein Absturz erneut nachweislich grünen Stand verliert.
- **Auswirkung:** `wissen/sessions/tagesplan.md` (Nr. 57/58 mit neuen Session-IDs), Frontmatter und Ergebnis-Einträge beider Aufgaben; Tagesplan/Gate bleiben bei Nr. 59–61.

## 2026-12-17: A5-Planung akzeptiert; Q1–Q7 als Defaults festgelegt

- **Aufgabe:** [A5: Agentischer Browser-Worker mit menschenähnlicher Navigation](/aufgaben/a5-agentischer-browser-worker.md)
- **Kontext:** Der `planner` hat die TDD-Feinplanung für A5 mit T37–T61 und den Paketen P1–P6 geliefert. Sieben Punkte waren als nicht blockierende Default-Annahmen (Q1–Q7) markiert.
- **Entscheidung:** Die Defaults gelten: Q1 eigene, quellunabhängige generische Blockadeerkennung in `aggregator/browser.py` (inkl. `element_fehlt`), keine Änderung an Quellen-Adaptern und A1 bleibt unberührt; Q2 globale Obergrenze `obergrenze_s=30.0` pro Navigation/Worker-Lauf, konfigurierbar, Aktionspausen 0,4–1,5 s, Lesepausen 2–5 s; Q3 Quellen-Sperre seriell je Quelle/Host über `threading.Lock`, unterschiedliche Quellen dürfen parallel laufen, keine dauerhafte Prozesssperre; Q4 `moli serve`-Prozess und Profilpfad bleiben in A9 (`MoliServeTransport`, `.browser-profile/`), A5 definiert nur die injizierbare Transport-/Navigationsschnittstelle und integriert P6 additiv nach A9-Commit; Q5 `.opencode/agents/news-browser.md` legt A9 an, A5 ergänzt nach A9-Commit nur additiv `python3 -m aggregator.browser *` (keine Neuanlage); Q6 Belegschema `browser_<slug>_<hash>.html/.md/.png` plus `beleg.json` unter `daten/roh/<datum>/`, kein Überschreiben der A9-Belege `uebersicht.html`/`artikel.html`; Q7 Rückwärtsbewegung mit Wahrscheinlichkeit 0,15 (konfigurierbar), maximal eine Rückwärtsbewegung pro Navigation, nur bei vorhandenem Verlauf, keine Schleife.
- **Begründung:** Die Defaults halten A5 von A1/A9 entkoppelt, machen das Zeitverhalten endlich und belegbar und verhindern Kollisionen der Belegpfade; die Schnittstellen bleiben injizierbar und testbar.
- **Auswirkung:** Umsetzung P1–P6 erfolgte auf dieser Grundlage (`aggregator/browser.py`, `aggregator/tests/test_browser.py`, additives Agentenrecht); die Planung bleibt in der A5-Aufgabe dokumentiert. Aufgabe [A5](/aufgaben/a5-agentischer-browser-worker.md) steht auf `zur Abnahme`.

## 2026-12-17: A6 nutzt eigenen Laufbericht, optionalen Writer-Port und Exit-Codes 0–3

- **Aufgabe:** [A6: Täglichen Gesamtlauf über OpenCode automatisieren](/aufgaben/a6-opencode-tageslauf.md)
- **Kontext:** A6 automatisiert den täglichen Gesamtlauf über `opencode run` und darf die gesperrten Dateien von A2/A3/A4/A9 nicht ändern; die Planung hatte die offenen Punkte Q1–Q9 als Default-Annahmen festgehalten.
- **Entscheidung:** A6 definiert in `aggregator/lauf.py` eine eigene `TageslaufBericht`-Struktur (statt der gesperrten A3-Datei `laufbericht.py`) und einen optionalen Writer-Port mit Fallback auf die A4-API `schreibe_wochendateien`; Exit-Codes sind 0 (Erfolg, übersprungen oder Dry-Run), 1 (teilweise, nicht_gefunden, Fehler), 2 (Aufruf-/CLI-Fehler) und 3 (blockiert). `--dry-run` läuft ohne Seiteneffekte, Idempotenz überspringt vorhandene erfolgreiche Läufe, `--force` erzwingt sie, eine Lock-Datei sperrt parallele Läufe, und der OpenCode-Timeout beträgt standardmäßig 1200 s (`--timeout` überschreibbar).
- **Begründung:** Parallelaufgaben bleiben unberührt, die Schnittstellen sind injizierbar und testbar, und deterministische Exit-Codes sowie ein atomar geschriebener Laufbericht machen Läufe nachvollziehbar und sicher wiederholbar.
- **Auswirkung:** Neue Dateien `aggregator/opencode_runner.py`, `aggregator/lauf.py`, `aggregator/cli.py`, `aggregator/__main__.py` samt Tests; Laufbericht und Protokolle unter `daten/laeufe/<datum>/`. Feature [OpenCode-Tageslauf](/features/opencode-tageslauf.md) steht auf `umgesetzt`, A6 auf `zur Abnahme`.

## 2026-12-17: A2-Planung akzeptiert; Q1–Q3 als Defaults festgelegt

- **Aufgabe:** [A2: Termine aus der Tagesvorschau strukturiert zerlegen](/aufgaben/a2-termine-strukturieren.md)
- **Kontext:** Der `planner` hat die TDD-Feinplanung für den Parser geliefert. Drei Punkte waren als nicht blockierende Default-Annahmen (Q1–Q3) markiert; eine Antwort der Projektleitung liegt noch nicht vor.
- **Entscheidung:** Die Defaults gelten: Q1 Die `termin_id` nutzt das effektive `termin_datum` (ohne explizites `termin_datum` identisch mit `bezugsdatum`); Q2 `subjekt` ist der Text vor dem ersten Komma der ersten Terminzeile, ohne Komma die gesamte erste Zeile; Q3 Da der Originaltext der Anforderung nicht im Repo liegt, ist die synthetische Fixture `aggregator/tests/fixtures/tagesvorschau_beispiel.txt` mit 12 erwarteten Terminen die verbindliche Prüfgrundlage für „Anzahl stimmt mit der Vorlage überein“.
- **Begründung:** Alle drei Punkte sind fachlich tragfähig und zentral anpassbar (`berechne_termin_id`, `parse_tagesvorschau`); die Fixture ist am echten Börse-Stuttgart-Tagesvorschauformat orientiert und macht die Anforderung ohne Originaltext reproduzierbar prüfbar.
- **Auswirkung:** Umsetzung P1–P3 und die Unit-Tests T1–T13 bauen auf diesen Festlegungen auf; die Planung bleibt in der A2-Aufgabe dokumentiert. Andere Aufgaben, die `Termin`/`termin_id` nutzen, müssen diese Heuristiken berücksichtigen.

## 2026-12-17: A8 durch die Projektleitung freigegeben

- **Aufgabe:** [A8: Laufnachweis, Fehlerbehandlung und manueller Fallback](/aufgaben/a8-laufnachweis-und-fallback.md)
- **Kontext:** Die Projektleitung hat A8 ausdrücklich im Chat mit „freigegeben“ freigegeben; in der Aufgabe steht `freigabe: true`.
- **Entscheidung:** A8 ist mit `freigabe: true` freigegeben; Planung und anschließende Umsetzung durch die Session A8 dürfen laufen. Die Freigabe wurde von der Projektleitung erteilt.
- **Begründung:** Ohne Freigabe ist die Umsetzung fail-closed gesperrt; die Freigabe ist ein Menschen-Recht.
- **Auswirkung:** Der `planner` schließt die TDD-Feinplanung ab; danach werden Umsetzung, Review, Test und Dokumentation nach dem Aufgaben-Gate gestartet.

## 2026-12-17: A9-Planung akzeptiert; Q1–Q4 als Defaults festgelegt

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Der `planner` hat die TDD-Feinplanung mit T21–T36 und den Paketen P1–P7 geliefert. Vier Punkte waren als nicht blockierende Default-Annahmen markiert.
- **Entscheidung:** Die Defaults gelten: Q1 S2-Blockade über lokalen Fixture-Server mit `--uebersicht-url` und eigenem Bezugsdatum; Q2 `nicht_gefunden` endet mit Exit `1` und vorhandenem `lauf.json`; Q3 `.opencode/agents/news-browser.md` wird in A9 angelegt, A6 verdrahtet `opencode run`; Q4 fehlender Erfolgs-Screenshot führt zu `fehler`/`screenshot_fehler`.
- **Begründung:** Alle vier Punkte sind fachlich tragfähig, reversibel und halten den Live-Nachweis für die Projektleitung prüfbar; Q1 bewahrt die S1-Belege, Q4 verhindert stille Erfolgsmeldungen ohne Beleg.
- **Auswirkung:** Umsetzung P1–P5 startet; die Planung bleibt in der A9-Aufgabe dokumentiert, S1/S2 werden durch den `tester` ausgeführt.

## 2026-12-17: Erledigte User Stories geschlossen; US-09/US-10 für neue Aufgaben

- **Aufgabe:** [US-03: Ergebnis je Termin im Internet recherchieren](/projekt/user-stories/us-03-ergebnisse-recherchieren.md)
- **Kontext:** Die Projektleitung hat verlangt, alle erledigten US-Einträge zu schließen. Alle acht Stories standen auf `story_status: offen`, obwohl die zugehörigen Aufgaben A1–A6, A8, A9 und A11 inzwischen `abgeschlossen` sind; nur A7 (US-07) ist noch offen. A12 und A13 verwiesen formal auf US-03, obwohl sie fachlich neue Anforderungen (Risikobewertung bzw. Morning Briefing/PRESSESPIEGEL) sind.
- **Entscheidung:** `story_status: abgeschlossen` für **US-01, US-02, US-03, US-04, US-05, US-06 und US-08**; **US-07** bleibt offen (A7 offen). Für die neuen Aufgaben wurden eigene Stories angelegt: **US-09** (Risikobewertung, `in Umsetzung`, A12) und **US-10** (Morning Briefing/PRESSESPIEGEL, `abgeschlossen`, A13); die `user_story`-Felder von A12/A13 wurden entsprechend umgestellt. Der Story-Index wurde entsprechend neu gefasst.
- **Begründung:** Eine geschlossene Story darf keine offene Aufgabe halten; die fachliche Zuordnung muss zur Story passen. Die Statuswerte folgen dem Phasenmodell (`abgeschlossen` als Endzustand).
- **Auswirkung:** Kein Produktivcode, keine Änderung an Aufgaben-Status oder Freigaben. Die laufenden A12/A13-Coder arbeiten weiter; ihre Aufgaben behalten ihre eigenen Status.

## 2026-12-17: A12 und A13 von der Projektleitung freigegeben

- **Aufgabe:** [A12: Risikobewertung aus Tages- und Wochenvorschau](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md)
- **Kontext:** Die Projektleitung hat mitgeteilt: „A2 und A13 sind angelegt und freigegeben siehe Sessions". In den Aufgaben-Dateien – [A12](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md) und [A13](/aufgaben/a13-morning-briefing-in-tagentext.md) – steht jetzt exakt `freigabe: true` (A13 bereits committet, A12 im Arbeitsbaum und hier nachgezogen). Keine Wellen-Zuordnung vorhanden, daher genügt die Aufgaben-Freigabe (UND-Regel erfüllt). A2 selbst ist bereits abgeschlossen und `zur Abnahme` – die Formulierung bezog sich auf A12.
- **Entscheidung:** Freigaben committen und die **Planung beider Aufgaben parallel** an je einen `planner`-Subagenten (Hy4 flash) vergeben. A12: fünf offene Fragen (Q1–Q5) – Umsetzung nach den dokumentierten Default-Annahmen, solange keine anderen Antworten kommen. A13: Q1–Q4 beantwortet, Q5 offen – Default „beide PRESSESPIEGEL-Varianten chronologisch übernehmen". Nach den Plänen erfolgt die Umsetzung durch `coder`, Review und Tests wie gewohnt.
- **Begründung:** Das Freigabe-Gate ist erfüllt; nach dem TDD-Prinzip stehen Testfälle und Akzeptanzkriterien vor der Implementierung. Die Aufgaben sind fachlich unabhängig und können parallel geplant werden.
- **Auswirkung:** Kein Produktivcode durch den Master. A11 bleibt zur Abnahme, A7 offen. Die Default-Annahmen sind verbindlich, bis die Projektleitung anderes vorgibt.

## 2026-12-17: A13 – Projektleitung beantwortet Q1–Q4 (keine Links, aktueller Tag)

- **Aufgabe:** [A13: Morning-Briefing- und PRESSESPIEGEL-Artikel automatisch in den Tagestext einfügen](/aufgaben/a13-morning-briefing-in-tagentext.md)
- **Kontext:** Die Projektleitung hat im Chat geantwortet: „Q1 ja, Q2 richtige Reihenfolge, Q3 den text, keine links, Q4 den aktuellen Tag, nicht den Tag vorher als in diesem Fall 17.12." Zwei Antworten weichen von meinen Defaults ab: Q3 verlangt den Artikeltext **ohne Links** im Tagesfile (die Quelle wird nur intern geprüft), Q4 verlangt ausschließlich den **17.12.** als Inhaltsquelle – der 16.12. bleibt nur Beleg, kein Fallback.
- **Entscheidung:** Antworten und `Verarbeitet`-Vermerke direkt unter den Fragen in der Aufgaben-Datei dokumentiert. Akzeptanzkriterien geschärft: chronologische Reihenfolge (Basis → `-2-` → `-3-`), Quelle intern prüfen aber nicht schreiben, Beschaffung für den aktuellen Tag; Testfall „keine URLs im Abschnitt" ergänzt, Kontext und `# Ergebnisse` fortgeschrieben. **Q5** (zwei PRESSESPIEGEL-Varianten pro Ressort – beide behalten oder deduplizieren) bleibt offen.
- **Begründung:** Die Antworten sind fachliche Vorgaben der Projektleitung und damit verbindlich. Die Abweichungen von den Defaults betreffen genau die Verwendung des Ziels (Text statt Links) und das Zeitmodell (aktueller Tag) – beides zentral für A13.
- **Auswirkung:** Kein Produktivcode, keine Beauftragung. `freigabe` bleibt `false`; Planung und Umsetzung starten erst nach ausdrücklicher Freigabe. Die Fragen-Meldung wird mit dem neuen Stand (1 offene Frage) aktualisiert.

## 2026-12-17: A13 erweitert – PRESSESPIEGEL-Meldungen zusätzlich

- **Aufgabe:** [A13: Morning-Briefing- und PRESSESPIEGEL-Artikel automatisch in den Tagestext einfügen](/aufgaben/a13-morning-briefing-in-tagentext.md)
- **Kontext:** Die Projektleitung hat direkt im Chat eine zweite Screenshot-Vorgabe geliefert: `06:34 PRESSESPIEGEL/Unternehmen` (`Marktberichte/Unternehmensnachrichten / Dow Jones Newswires`) – „auch benötigt werden die Presse Spiegel Nachrichten". In `daten/roh/2026-12-16/nachrichten_eintraege.json` finden sich vier passende Einträge: `PRESSESPIEGEL/Unternehmen` (06:24 Dow Jones, 06:34 dpa-AFX) und `PRESSESPIEGEL/Zinsen, Konjunktur, Kapitalmärkte, Branchen` (06:22 Dow Jones, 06:37 dpa-AFX).
- **Entscheidung:** A13-Titel, Ziel, Akzeptanzkriterien, Testfälle, Kontext und betroffene Dateien um `PRESSESPIEGEL/` erweitert; Modul neutral `aggregator/nachrichten_texte.py` genannt (statt nur Morning Briefing). Neue Frage **Q5**: beide Quellenvarianten chronologisch übernehmen (Default) oder nach Ressort deduplizieren? Index-Eintrag und Titel angepasst. `freigabe` bleibt `false`, keine Beauftragung.
- **Begründung:** Beide Präfixe sind gleichartige tägliche Nachrichtengattungen im selben Kanal und gehören in dieselbe Automatisierung; die Duplikatfrage ist eine fachliche Entscheidung der Projektleitung.
- **Auswirkung:** Kein Produktivcode, keine Beauftragung. A12 bleibt offen, A11 zur Abnahme. Die vier PRESSESPIEGEL-Einträge und beide Screenshots bleiben als Belege erhalten.

## 2026-12-17: A13 angenommen – Morning Briefings automatisch in den Tagestext

- **Aufgabe:** [A13: Morning-Briefing-Artikel automatisch finden und in den Tagestext einfügen](/aufgaben/a13-morning-briefing-in-tagentext.md)
- **Kontext:** Die Projektleitung hat direkt im Chat eine weitere Aufgabe beauftragt: Jeden Morgen erscheinen in der Börse-Stuttgart-Nachrichtenliste mehrere Artikel, die mit `MORNING BRIEFING` beginnen – einmal für Deutschland/Europa, einmal für USA/Asien. Diese Texte sollen automatisch gefunden und in den Tages-Text eingefügt werden. Ein Screenshot-Beispiel zeigt `07:31 MORNING BRIEFING - Deutschland/Europa -2-` und `…- Deutschland/Europa` (Quelle `Marktberichte/Unternehmensnachrichten / Dow Jones Newswires`). QMD-Suche nach „Morning Briefing" lieferte keine Treffer; `rg` fand jedoch fünf passende Einträge in `daten/roh/2026-12-16/nachrichten_eintraege.json` und `# MORNING BRIEFING`-Abschnitte in `montag.txt`/`freitag.txt`.
- **Entscheidung:** Kennung **A13** sofort bei Annahme vergeben, Datei `a13-morning-briefing-in-tagentext.md` mit Ziel, Akzeptanzkriterien, TDD-Testfällen und Kontext angelegt, Index-Eintrag ergänzt und sofort gepusht (Sofort-Push, vor Planung und Beauftragung). `freigabe: false` – keine Umsetzung ohne ausdrückliche Freigabe. Vier offene Fragen (Zieldatei/Abschnitt, Fortsetzungen, Textumfang, Beschaffungsweg) mit dokumentierten Default-Annahmen; Beantwortung im Chat durch die Projektleitung.
- **Begründung:** Mehrere fachliche Details sind ohne die Projektleitung nicht verantwortbar (Ziel `donnerstag.txt`, alle Teile oder nur Basis, Volltext oder Auszug, eigener Browse oder Fallback). Die Default-Annahmen erlauben unabhängige Vorarbeit. Die A11-Bausteine (Moli-Loader, Blockade-Erkennung, vollständige Artikelauswertung, Boilerplate-Schnitt) sind wiederzuverwenden; kein Video-Parser (A10 verworfen).
- **Auswirkung:** Kein Produktivcode, keine Beauftragung. A11 bleibt zur Abnahme, A12 weiter offen. Die 16.12.-Einträge und die Screenshot-Info bleiben als Belege erhalten.

## 2026-12-17: A11 abgeschlossen – zur Abnahme

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Nach vier Volläufen und den Rückläufen (Zahlenpflicht, Boilerplate, Merge) liefert der finale Lauf Exit 0, `recherchiert=25`, `nicht_gefunden=6`, Ziel `donnerstag.txt` (Lauf `76f3a86e30de`, Commit `5b2a8f6`). Verifiziert: 25 Einträge mit `Status: veroeffentlicht`, 23 mit Dezimal-Kennzahl, 0 Video-Blöcke, 0 Related-News, 0 TAGESVORSCHAU-Selbstreferenzen. Tests: 114 fokussierte / 381 Gesamttests grün.
- **Entscheidung:** A11 auf `zur Abnahme` (Phase 9) gesetzt, Index und Tagesplan (Schritte 51–54) abgeschlossen. Die sechs `nicht_gefunden` sind dokumentierte Sonderfälle: zwei Video-Dauerzeilen als Termine (bewusst nicht repariert, A10 verworfen), zwei PMI-Termine mit identischem `termin_id` (der datumsgebundene Cache kann nur einen halten), zwei Termine deren frühere „Ergebnisse" zu Recht verworfen wurden (InfraGO-Zitat ohne marktrelevante Zahl, TAGESVORSCHAU-Selbstreferenz).
- **Begründung:** Alle fachlichen Akzeptanzkriterien sind erfüllt; die verbleibenden Fälle sind entweder bewusst ausgeschlossen oder fair fail-closed. Die Abnahme selbst ist ein Menschen-Recht und steht der Projektleitung zu.
- **Auswirkung:** `donnerstag.txt` enthält jetzt fünf Laufblöcke (A9-Archiv, zurückgewiesener Lauf, drei weitere Läufe); der letzte Block ist maßgeblich. A11 erfordert keine weitere Implementierung; A12 bleibt offen und wartet auf Freigabe/Antworten.

## 2026-12-17: A11 – datumsgebundener Merge gegen Agenten-Variabilität

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Der zweite Vollauf lieferte 31/31 Ergebnisse mit echten Zahlen, der dritte nach der Boilerplate-Korrektur nur 19/31 – obwohl zehn der zwölf fehlgeschlagenen Termine im vorigen Lauf saubere Werte mit Quellen hatten (Japan-PMI 53,0, UK-Erzeugerpreise 10,0 %, Kapazitätsauslastung 76,7 %, US-Lager +0,7 %, BDEW-Zahlen). Ursache ist die Variabilität des externen Agenten bei gleicher Suche und gleichem Datum, nicht ein Codefehler; die Boilerplate-/Video-/Selbstreferenz-Korrektur ist sauber (0 Treffer). Zwei Einträge sind Video-Dauerzeilen als Termine und bleiben bewusst unrepariert (A10 verworfen).
- **Entscheidung:** Erfolgreiche Ergebnisse früherer Läufe **desselben Bezugsdatums** werden nach `termin_id` beibehalten, wenn ein späterer Lauf für denselben Termin kein belastbares Ergebnis findet. Übernahme nur bei `status` gefunden/veroeffentlicht, echter URL und mindestens einer Kennzahl; sonst fail-closed `nicht_gefunden`. Neue Funde gewinnen. Cache strikt datumsgebunden. Rücklauf an den `coder`, danach erneuter Vollauf und Abnahme.
- **Begründung:** Ohne Merge schwankt die Ergebnisqualität zwischen Läufen und die gelieferten Zahlen wären vom Zufall abhängig – das widerspricht dem Zweck der Recherche. Das Beibehalten nur für denselben Bezugszeitraum verhindert veraltete Daten aus anderen Tagen.
- **Auswirkung:** Kein Produktivcode durch den Master; A11 bleibt `in Umsetzung`. `donnerstag.txt` wird nach dem erneuten Vollauf geschrieben und erst dann zur Abnahme gebracht.

## 2026-12-17: A11 Ergebnisse zurückgewiesen – vollständiger Artikel und echte Zahlen gefordert

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Die Projektleitung hat die gelieferten Ergebnisse geprüft und die Ergebnisse **nicht akzeptiert**: Von 27 `veroeffentlicht`-Einträgen enthalten 13 keine verwertbaren Kennzahlen. Ursache: `_ergebnis_aus_artikel` (`aggregator/recherche_runner.py`) bricht nach ~600 Zeichen ab, damit stehen nur Headline und erster Absatz im Eintrag; die Zahlen weiter unten im Artikel fehlen. Beispiele: Thyssenkrupp Nucera nur Kursreaktion (+3,1 % / 7,16 Euro) statt der Jahreszahlen; mehrere PMI-/PPI-Termine ohne Indexwert; der Agent vermerkt teils selbst „ein konkreter Indexwert steht in der gefundenen Schlagzeile nicht". Wörtlich: „Jeder gefundene Artikel, der zu einem Eintrag aus der Tagesvorschau passt, muss gelesen und ausgewertet werden, bevor er dort eingetragen wird. Sonst macht das keinen Sinn." Und: „Es reicht mir nicht einfach nur positiv/negativ, sondern die jeweiligen Zahlen."
- **Entscheidung:** **Abnahme-Blocker.** A11 bleibt `in Umsetzung`; neue verbindliche Akzeptanzkriterien: (1) vollständiger Artikel, keine 600-Zeichen-Kürzung, (2) je `veroeffentlicht`-Eintrag mindestens eine konkrete Zahl mit Einheit und Bezugsgröße (Indexwert, Inflationsrate, Umsatz, Gewinn, EPS, Prognose/Vormonat/Vorjahr), (3) ohne Zahlen im Artikel → `nicht_gefunden` mit Hinweis, kein Platzhalter oder Stimmungsurteil. Rücklauf an den `coder` mit höchster Priorität, zusätzlich zu den mittleren/niedrigen Review-Punkten. Danach erneute Live-Prüfung und Abnahme durch die Projektleitung.
- **Begründung:** Ohne die Zahlen aus dem vollständigen Artikel ist die Recherche fachlich wertlos – genau dafür wurde A11 beauftragt. Die 27 gefundenen Quellen und 4 fail-closed-Einträge bleiben als Belege erhalten; der Fehler ist Implementierungsdetail, keine fachliche Entscheidung.
- **Auswirkung:** Kein Produktivcode durch den Master; `donnerstag.txt` bleibt zunächst im Zustand des zurückgewiesenen Laufs (`18d47af`) und wird nach dem Fix neu geschrieben. Tagesplan-Schritt 51 zurück auf `läuft`, Schritt 52 auf `offen` (erneutes Review nach Fix).

## 2026-12-17: A11 Vollauf erfolgreich – 27 von 31 Terminen recherchiert

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Nach der erfolgreichen 3-Termin-Probe wurde der vollständige Lauf `e2e_lauf --datum 2026-12-16 --mit-recherche` als Master-Verifikation gefahren: Exit 0, `status=erfolg`, 31 Termine, `recherchiert=27`, `nicht_gefunden=4`, `termin_datum=2026-12-17`. In `donnerstag.txt` (Lauf `6d644fef23f2`) stehen 27 Einträge mit `Status: veroeffentlicht`, Ergebnis + echter Quelle; 4 mit `Status: nicht_gefunden`, leerem Ergebnis und `Quellen: -`. Der A9-Archivblock `3f884050eba6` blieb erhalten.
- **Entscheidung:** A11 wird nach dem noch laufenden Code-Review (Tagesplan-Schritt 52) zur Abnahme gebracht. Der Review dient der Absicherung von Fail-closed, Quellenpflicht und Default-Verhalten; bei kritischen Befunden gibt es Rücklauf an den `coder`, sonst Abnahme durch die Projektleitung.
- **Begründung:** Die fachliche Funktionalität ist an echten Daten nachgewiesen; die Abnahme ist ein Menschen-Recht und folgt dem dokumentierten Review. Keine Änderung durch den Master am Produktivcode.
- **Auswirkung:** `donnerstag.txt` enthält jetzt zwei Laufblöcke (Archiv A9 + Ergebnis A11). Für die nächste Aufgabe A12 ist genau diese Datei das Ziel für Tages-/Wochenvorschau und Risikobewertung.

## 2026-12-17: A12 angenommen – Risikobewertung aus Tages- und Wochenvorschau

- **Aufgabe:** [A12: Risikobewertung aus Tages- und Wochenvorschau für den Handelstag](/aufgaben/a12-risikobewertung-tages-und-wochenvorschau.md)
- **Kontext:** Die Projektleitung hat die nächste Aufgabe direkt im Chat beauftragt: Für den aktuellen Tag und die nächsten Tage soll recherchiert werden, welche Termine/Ereignisse hohe Marktrelevanz haben, damit beim Handeln auf die Uhrzeit geachtet und die Position nicht „kaputt gemacht" wird. Dafür sind Tagesvorschau **und** Wochenvorschau heranzuziehen und zusätzlich in `donnerstag.txt` (17.12.) aufzunehmen; Haltung und Stimmung am Markt sind Teil der Bewertung. QMD-Suche nach „Risikobewertung"/„Wochenvorschau" lieferte keine Treffer – das Konzept ist neu. `rg` fand jedoch bereits WOCHENVORSCHAU-Abschnitte in `termine.md`, `montag.txt`, `dienstag.txt`, `mittwoch.txt`, `freitag.txt`; `donnerstag.txt` hat bisher keinen solchen Abschnitt.
- **Entscheidung:** Kennung **A12** sofort bei Annahme vergeben, Titel und Datei `a12-risikobewertung-tages-und-wochenvorschau.md` angelegt, Index-Eintrag ergänzt und sofort gepusht (Sofort-Push, vor Planung und Beauftragung). `freigabe: false` – die Umsetzung bleibt fail-closed, bis die Projektleitung freigibt. Fünf offene Fragen (Scope „nach Gericht", Zeitfenster, Wochenvorschau-Quelle, Stimmungs-Methodik, Ausgabeformat) mit dokumentierten Default-Annahmen in der Aufgaben-Datei; Beantwortung im Chat durch die Projektleitung.
- **Begründung:** Mehrere fachliche Entscheidungen sind ohne die Projektleitung nicht verantwortbar. Planung und Beauftragung erfolgen erst nach Klärung; die Default-Annahmen erlauben aber schon jetzt unabhängige Vorarbeit (Quelleninventar, Methodik-Prüfung). Der Skill `market-causal-patterns` bleibt für Regel-/Erwartungsarbeit maßgeblich.
- **Auswirkung:** Keine Produktivcode-Änderung und keine Beauftragung. Der laufende A11-Vollauf wird nicht unterbrochen. A11 im Index von „offen" auf „in Umsetzung" korrigiert.

## 2026-12-17: A11 – 3-Termin-Probe erfolgreich; zweistufige Strategie verifiziert

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Nach dem Korrektur-Commit `9f2f051` (Moli-Loader statt `urllib`, Exit-Code nur als Warnung bei frischer Ergebnisdatei, Prompt „früh schreiben und beenden") wurde dieselbe echte 3-Termin-Probe erneut gefahren (Master-Verifikation, Temporary-Skript in `/tmp/opencode/`, kein Projektcode). Ergebnis: **`recherchiert=3`, `nicht_gefunden=0`**. Thyssenkrupp Nucera und Unitedhealth wurden **lokal** über die 250 Börse-Stuttgart-Einträge gefunden (Status `veroeffentlicht`, echte Artikel-URL als Quelle, dpa-AFX-Artikeltext über Moli geladen). Handelsbilanz 11/26 wurde **extern** recherchiert: `site:boerse-stuttgart.de` lieferte nur Produktseiten, die allgemeine Suche fand Yahoo Finance/Reuters und Investing.com mit echten Zahlen (Defizit 1,216 Billionen Yen vs. Prognose 602,1 Mrd. Yen). 63 fokussierte / 359 Gesamttests grün.
- **Entscheidung:** Die zweistufige Strategie ist funktional bestätigt. Der vollständige Lauf über alle Termine des 16.12. mit `--mit-recherche` wird als Master-Verifikation gestartet; das Ergebnis fließt in die Zieldatei `donnerstag.txt` (17.12.). A11 bleibt bis dahin `in Umsetzung`, danach zur Abnahme.
- **Begründung:** Beide Stufen sind jetzt an echten Daten nachgewiesen; die Such-Reihenfolge (lokal zuerst, extern nur bei Bedarf) und die Quellenpflicht greifen. Der vollständige Lauf ist Abnahme-Prüfung der Umsetzung, keine neue fachliche Entscheidung und kein Code-Eingriff des Masters.
- **Auswirkung:** Kein Produktivcode durch den Master. Die 250 Einträge und die Agenten-Probe-Ergebnisse bleiben als Belege unter `daten/roh/2026-12-16/` und `daten/laeufe/2026-12-16/` erhalten. Alte Belege zusätzlich unter `/tmp/opencode/roh_backup/`.

## 2026-12-17: A11 – Live-Probe deckt zwei Fehler auf; Rücklauf an coder

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Die Master-Session hat nach dem Commit `8167678` eine echte Live-Probe gefahren (Temporary-Skript in `/tmp/opencode/`, kein Projektcode): `recherche_lauf --datum 2026-12-16` speicherte **250 echte Nachrichten-Einträge** mit URLs; die anschließende 3-Termin-Recherche (Thyssenkrupp Nucera, Unitedhealth, Handelsbilanz) ergab jedoch `recherchiert=0`, `nicht_gefunden=3`. Diagnose: (1) `_standard_artikel_lader` nutzt `urllib.request.urlopen` gegen boerse-stuttgart.de → **HTTP 403** auch mit User-Agent, deshalb verwarf Stufe 1 alle lokalen Treffer, obwohl `_passt_eintrag` korrekt matcht. (2) Der Agent lieferte `recherche_ergebnisse.json` mit drei vollständigen, gut belegten Ergebnissen (Zahlen + Interpretation + echte Quellen), der Runner wertete den Exit-Code 1 aber als Totalfehler und setzte alles auf `nicht_gefunden`.
- **Entscheidung:** Rücklauf an den `coder`: Stufe 1 muss den Artikeltext über die vorhandene **Moli-Browser-Anbindung** holen (kein HTTP-Fallback); bei Exit-Code 1 sind eine vorhandene, frische und gültige Ergebnisdatei zu übernehmen und der Exit-Code nur als Hinweis zu vermerken – nur ohne gültige/frische Datei bleibt es bei fail-closed. Der Agent soll die Ergebnisdatei früh schreiben und danach beenden. Ergänzende Tests und grüne Testläufe sind Bedingung. Kein Parser-Eingriff, keine neuen Abhängigkeiten.
- **Begründung:** Die lokale Quelle ist mit 250 Einträgen vorhanden und die externe Suche liefert qualitative Ergebnisse; beide Fehler sind Implementierungsdetails, keine fachliche Entscheidung und gehören in den Rücklauf, nicht in die Master-Session.
- **Auswirkung:** Keine Produktivcode-Änderung durch den Master. Die Korrektur läuft im `coder`-Subagenten; die bereits gespeicherten 250 Einträge und die bereits geschriebene `recherche_ergebnisse.json` bleiben als Belege erhalten. Alte Belege zusätzlich unter `/tmp/opencode/roh_backup/` gesichert.

## 2026-12-17: A11 zweistufig – Börse-Stuttgart-Ergebnisse zuerst, extern nur bei Bedarf

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Die Projektleitung hat die Recherche-Strategie präzisiert: Die Nachrichten zu den Terminen werden **an demselben Tag veröffentlicht, an dem die Tagesvorschau stattgefunden hat**. Wenn wir die Nachrichten des Vortags auf Börse Stuttgart durchforsten, finden sich die Ergebnisse dort bereits. Externe Suchen sollen nur für Termine nötig werden, bei denen wir dort nichts finden. Bisher speichert der Browser pro Seite nur Screenshots und kurze Textauszüge; die Einträge liegen nur als Anzahl/Signatur vor (`_eintraege_info`).
- **Entscheidung:** A11 wird zweistufig umgesetzt: (1) Beim Rückwärtsblättern werden zusätzlich **Titel + URL jedes gesehenen Artikels** in `daten/roh/<bezug>/nachrichten_eintraege.json` mitgezeichnet (additiv, Live-Verhalten unverändert). Der Runner matched Termine anhand von `subjekt`/`beschreibung` mit diesen Einträgen, holt den Artikeltext, übernimmt Zahlen + Interpretation als `ergebnis` und die URL als `quellen`. (2) Nur Termine **ohne lokalen Treffer** gehen gebündelt an den `rechercheur`-Agenten (Hy4 flash), der zuerst mit `site:boerse-stuttgart.de` und dem Vortagsdatum sucht und erst bei keinem Treffer allgemein im Internet. Beide Mengen werden über A3 normalisiert und von A4 nach `donnerstag.txt` geschrieben. Der Schalter `--mit-recherche` bleibt opt-in; der Default unverändert. A9 wird dafür nicht reaktiviert; die Änderung an `recherche_browser.py` ist additiv und im Log dokumentiert.
- **Begründung:** Die eigene, bereits durchsuchte Quelle ist konsistenter und schneller als externe Suche; sie vermeidet Anomalie-Seiten von Suchdiensten und nutzt die vorhandenen Belege. Externe Recherche bleibt als Fallback erhalten, ohne Ergebnisse zu erfinden.
- **Auswirkung:** Geändert: A11-Aufgaben-Datei, Tagesplan (Schritte 50–54 ergänzt, A9 40–42 erledigt). Umsetzung durch den laufenden `coder`; Verdrahtung in `e2e_lauf.py` ist bereits committed (`f261699`). Keine Änderung an A3/A4/A5/A6-Dateien, kein Parser-Eingriff.

## 2026-12-17: A11 – gebündelte Internet-Recherche der Termine mit Quellenpflicht

- **Aufgabe:** [A11: Ergebnisse der Vortags-Termine im Internet recherchieren](/aufgaben/a11-ergebnisrecherche-im-internet.md)
- **Kontext:** Die Termine der Vorschau vom Vortag sollen im Internet recherchiert werden, um das Ergebnis (Zahlen + Interpretation aus Nachrichten) zu verstehen und in die Tagesdatei des Folgetags zu schreiben. A3 stellt das Datenmodell und die Normalisierung bereit, A4 schreibt `Ergebnis/Status/Quellen` bereits; es fehlt aber ein echter Runner – `e2e_lauf.py` nutzt `KeinErgebnisRunner()`, daher waren beim letzten Lauf alle 32 Ergebnisfelder leer. Die Projektleitung hat der Empfehlung zugestimmt: gebündelter Agentendurchlauf (ein `auftrag.json` mit allen Terminen), Hy4 flash, Quellenpflicht, Fail-closed, später ausbaubar.
- **Entscheidung:** Neue Aufgabe **A11** (A10 bleibt verworfen und wird nicht wiederverwendet) mit `freigabe: true` aufgrund der ausdrücklichen Zustimmung. Umsetzung: neuer `RechercheRunner` plus neuer Agent `rechercheur` (`websearch`/`webfetch` erlaubt, Schreiben nur `daten/laeufe/**`), der Ergebnisse als `recherche_ergebnisse.json` ablegt; A3 normalisiert, A4 schreibt in `donnerstag.txt`. Jeder „gefunden"-Eintrag braucht mindestens eine echte URL; ohne Fund → `nicht_gefunden` mit Hinweis, niemals erfundene Zahlen. Erst 3 Termine live validieren, dann alle 29. Verdrahtung in `e2e_lauf.py` erst nach dem A9-Finallauf, um Dateikonflikte zu vermeiden.
- **Begründung:** Gebündelt ist effizienter als 29 Einzelsuchen und nutzt die vorhandene opencode-Infrastruktur; die Quellenpflicht und Fail-closed-Regel sichern die Projektregel „keine erfundenen Fakten". Ein eigener Agent hält die Rechte fail-closed und berührt A5/A6-Dateien nicht.
- **Auswirkung:** Neu: `wissen/aufgaben/a11-ergebnisrecherche-im-internet.md`; angepasst: `wissen/aufgaben/index.md`. Keine sofortige Änderung an `aggregator/e2e_lauf.py` (A9 läuft). Keine neuen Abhängigkeiten.

## 2026-12-17: Zieltag ist der Folgetag (Donnerstag), nicht der Artikeltag

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Die Master-Session hatte A9 angewiesen, den korrekten `16.12.`-Artikel in `mittwoch.txt` zu schreiben (Ableitung aus dem Titel-Datum des Artikels). Die Projektleitung hat das korrigiert und das zeitliche Modell erläutert: Die TAGESVORSCHAU des **Vortags** (16.12.) enthält die Termine, die innerhalb dieses Tages geliefert wurden; verarbeitet werden können sie **frühestens am Folgetag** (17.12., Donnerstag). Der Bezugstag für die Ergebnisse ist der Donnerstag, die Ergebnisse gehören nach `donnerstag.txt`. Ziel ist es, aus der Vergangenheit abzuleiten, was am jeweiligen_tag passieren wird.
- **Entscheidung:** Der Code-Parameter `--datum` bzw. `bezugsdatum` bleibt der Tag der ausgewerteten Vorschau (Vortag, 16.12.) – das entspricht der bestehenden Dokumentation („Bezugsdatum = Vortag in Europe/Berlin"). Das **Schreibziel** ist jedoch der Folgetag: `bezug + 1 Tag` = 17.12. = `donnerstag.txt`. In `aggregator/e2e_lauf.py` ist `effektives_termin_datum` bzw. das Writer-Ziel entsprechend auf `bezug + 1` zu setzen (nutzt den vorhandenen `--termin-datum`-Override-Mechanismus). Die Artikel-Verifikation bleibt: Titel-Datum muss exakt dem Quelldatum 2026-12-16 entsprechen (A9-Fix `cbc059a`, T67/T67b/T67c bleibt gültig). Regressionstest: `--datum 2026-12-16` + Artikel „Termine am 16. Dezember 2026" → `schreibziele == ['donnerstag.txt']`, `termin_datum == '2026-12-17'`. Danach echter Hy4-Neulauf; `donnerstag.txt` wird vom korrigierten Writer beschrieben, nicht manuell gelöscht.
- **Begründung:** Termine des Vortags sind vergangene Ereignisse; ihre Auswertung fließt in den Folgetag ein, an dem Entscheidungen getroffen werden. Ein Schreiben in `mittwoch.txt` würde die Ergebnisse dem Ereignistag statt dem Auswertungstag zuordnen und die Kausalkette um einen Tag verschieben.
- **Auswirkung:** A9-Session per Postfach und nativem Anstoß korrigiert; Tagesplan-Schritt 40 entsprechend angepasst. Betroffen: `aggregator/e2e_lauf.py` (Writer-Zieldefault), A9-Tests und der echte Hy4-Neulauf. Keine Änderung an `aggregator/parser.py`, A5- oder A6-Dateien; keine Video-/Parser-Baustelle.

## 2026-12-17: A10 verworfen – Fokus auf Vortagsregel, keine Video-Verarbeitung

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Die Master-Session hatte die drei zusätzlichen Termine des 17.12.-Artikels (Video-Dauerzeilen `30:15`, `55:46`, `29:55`) als eigenes Problem interpretiert und dafür Aufgabe A10 angelegt sowie einen `coder` beauftragt. Die Projektleitung hat klargestellt: **Videos sind völlig irrelevant, es braucht keine Video-Verarbeitung**; die Master-Session soll sich auf den eigentlichen Fehler konzentrieren. Mit dem korrekten 16.12.-Artikel (Vortagsregel) enthält der Artikel gar keinen Video-Abschnitt, sodass sich die Terminanzahl von selbst auf 29 korrigiert. Ein Parser-Fix wäre damit ein Scheinproblem.
- **Entscheidung:** A10 wird verworfen; die Aufgaben-Datei wird entfernt und der Index-Eintrag zurückgenommen. Die vom `coder` bereits angelegten drei Tests in `aggregator/tests/test_parser.py` wurden zurückgesetzt (`git checkout --`), `aggregator/parser.py` blieb unverändert. Die Kennung A10 wird nicht wiederverwendet (Lücken werden nicht aufgefüllt). Der einzige offene Fehlerpfad bleibt die Vortagsregel in A9 (`+1`-Fallback in `finde_tagesvorschau` entfernen, exakten Datumsabgleich und Verifikation nach dem Laden, Ziel `mittwoch.txt`, echter Hy4-Neulauf mit `--datum 2026-12-16`). Die Wiederherstellung von `donnerstag.txt` bleibt bestehen.
- **Begründung:** Kein Aufwand für ein nicht existentes Problem; die Terminanzahl 32 war eine Folge der falschen Datumsauswahl, keine eigenständige Parser-Schwäche. Fokus auf die eine Ursache.
- **Auswirkung:** Gelöscht: `wissen/aufgaben/a10-video-dauerzeilen-filtern.md`; zurückgesetzt: `aggregator/tests/test_parser.py`; angepasst: `wissen/aufgaben/index.md`. Keine Änderung an `aggregator/parser.py`, A5- oder A6-Dateien. A9-Session bleibt mit der Vortagsregel-Korrektur beauftragt.

## 2026-12-17: A10 für Video-Dauerzeilen anlegen und donnerstag.txt wiederherstellen

- **Aufgabe:** [A10: Video-Dauerzeilen im A2-Parser filtern](/aufgaben/a10-video-dauerzeilen-filtern.md)
- **Kontext:** Der A9-Live-Lauf schrieb 32 statt 29 Termine nach `donnerstag.txt`; die drei Zusatztermine stammen aus „Aktuelle Videos" (`30:15`, `55:46`, `29:55`) und sind Dauerangaben, keine Uhrzeiten. A9 darf A2-Dateien wegen der Dateigrenzen nicht ändern. Die Projektleitung hat auf die Frage zur Wiederherstellung von `donnerstag.txt` und zur separaten Parser-Baustelle mit „Mach, was nötig ist" geantwortet.
- **Entscheidung:** `donnerstag.txt` wurde aus Git wiederhergestellt (`git checkout -- donnerstag.txt`), damit der falsche 17.12.-Inhalt des Testlaufs entfernt ist. Für den Parser-Fehler wird die neue Aufgabe **A10** mit eindeutiger, fortlaufender Kennung angelegt, mit `freigabe: true` freigegeben (ausdrücklicher Chat-Auftrag der Projektleitung) und an einen `coder` delegiert. Der Index wurde nachgezogen (A4/A9-Status korrigiert, A10 als offen/freigegeben eingetragen). A9 bleibt bei der Vortagsregel-Korrektur; Dateigrenzen bleiben gewahrt.
- **Begründung:** Die Datei enthielt nachweislich falsche Testdaten; die Wiederherstellung ist mit Git sauber und ohne Datenverlust möglich. Ein eigener Auftrag hält die Dateigrenzen zwischen A9 und A2 ein und macht den Parser-Fix testbar statt ihn in eine bereits abgenommene Aufgabe hineinzudrücken.
- **Auswirkung:** Geändert: `donnerstag.txt` (wiederhergestellt), `wissen/aufgaben/a10-video-dauerzeilen-filtern.md` (neu), `wissen/aufgaben/index.md`. Betroffene Dateien der Umsetzung: `aggregator/parser.py`, `aggregator/tests/test_parser.py`. Keine neue Abhängigkeit.

## 2026-12-17: Immer die TAGESVORSCHAU des Vortags – +1-Fallback ist ein Fehler

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Der erfolgreiche Hy4-Live-Lauf mit `bezugsdatum=2026-12-16` lieferte den Artikel „TAGESVORSCHAU: Termine am 17. Dezember 2026" (`termin_datum=2026-12-17`), schrieb 32 Termine nach `donnerstag.txt` – darunter fälschlich ausgelesene Video-Dauerangaben. Die Projektleitung legte den korrekten Artikel „16.12.2026 / 06:05:04 – TAGESVORSCHAU: Termine am 16. Dezember 2026" (Thyssenkrupp Nucera, Unitedhealth, Handelsbilanz 11/26, …) vor und bestätigte die Regel: **immer die TAGESVORSCHAU des letzten Tages (Vortag), nicht die des aktuellen Tages**. Diese Regel ist bereits in der A1-Entscheidung und in der technischen Spec (`bezugsdatum_standard` = Vortag in Europe/Berlin) dokumentiert. Der Code hingegen akzeptiert in `finde_tagesvorschau` (`aggregator/quellen/boerse_stuttgart.py`) im Fallback-Zweig einen Titel mit `bezugsdatum + 1` als Treffer und verletzt damit die Regel.
- **Entscheidung:** Der `+1`-Fallback wird vollständig entfernt. Ein TAGESVORSCHAU-Treffer muss im Titel exakt das `bezugsdatum` tragen. Nach dem Laden des Artikels wird `extrahiere_termin_datum` gegen das Bezugsdatum verifiziert; bei Abweichung wird nicht geschrieben, sondern weitergeblättert oder sauber `nicht_gefunden` beendet. Die Ziel-Wochendatei ergibt sich aus dem verifizierten Terminsdatum (16.12. → `mittwoch.txt`). A9 ergänzt Regressionstests und führt einen echten Hy4-Neulauf mit `--datum 2026-12-16` aus. `donnerstag.txt` wird vom Master nicht eigenmächtig zurückgesetzt; die Wiederherstellung klärt die Master-Session mit der Projektleitung.
- **Begründung:** Die Vortagsregel ist eine bewusste Projektentscheidung und verhindert, dass die Tagesvorschau des laufenden Tages (dessen Termine noch nicht vollständig bekannt sind) verarbeitet wird. Ein falsch datierter Artikel in der Wochendatei würde die Kausalkette und die Abnahme entwerten.
- **Auswirkung:** A9-Session per Postfach und nativem Anstoß beauftragt; Tagesplan-Schritt 40 wieder offen. Betroffen: `aggregator/quellen/boerse_stuttgart.py` (`finde_tagesvorschau`) und A9-Tests. Keine Änderung an A5/A6-Dateien. Korrektur (siehe nächster Eintrag): Die 32 statt 29 Termine waren eine Folge der falschen Datumsauswahl; mit dem korrekten 16.12.-Artikel ergibt sich von selbst 29. Es gibt keine separate Video-/Parser-Baustelle; A10 wurde verworfen.

## 2026-12-17: P15 mit echten Screenshots und Bot-Detection-Prüfung dokumentieren

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Der Nutzer hat das Ergebnis im Chat gesehen, kann aber nicht nachvollziehen, was die KI konkret auf der Seite sieht und warum die Liste nicht gefunden wird. Er äußerte die Hypothese, der Anbieter könne eine KI erkennen und den Zugriff automatisiert verhindern. **Korrektur der Master-Session:** Die bis dahin als Beleg herangezogenen `blockade_uebersicht.png` (14./15.12.) stammen aus dem lokalen S2-Blockade-Server (Test-Fixture `aggregator/tests/fixtures/boerse_stuttgart/blockade_cloudflare.html`, HTTP 403) und belegen gerade *keine* echte Cloudflare-Blockade. Der echte Live-Lauf lieferte HTTP 200 mit echtem Inhalt; im P15-Lauf wurde kein echter Cloudflare-/Captcha-Block beobachtet. Die Master-Session hatte die Fixtures initially falsch als echten Bot-Schutz eingeordnet und korrigiert das hier ausdrücklich. Im laufenden P15-Test (Hy4 flash) läuft nach dem Klick-Fix `5859f7f` der dritte Live-Lauf.
- **Entscheidung:** A9 sichert im echten Live-Lauf an jedem entscheidenden Schritt Screenshots: Finanznachrichten-Liste nach der Hydration, jeden Rückwärtsblätter-Schritt, den gefundenen `TAGESVORSCHAU:`-Artikel und jede Blockade-/Captcha-Seite. Ablegeort ist `daten/roh/<datum>/`. Pro Schritt werden zusätzlich Seitentitel, URL und ein kurzer sichtbarer Textauszug in einem Beleg-JSON festgehalten, um eine Bot-/KI-Erkennung oder Sperrseite zu diagnostizieren. Die genauen Pfade und die Bot-Detection-Feststellung gehören in A9-# Ergebnisse und in die Statusmeldung an den Master. Die Screenshots müssen echt aus dem Moli-Browser stammen (`browser.screenshot()` / `moli fetch --lazy`), keine Mocks oder Fixtures; ein Screenshot-Fehler bleibt als Beleg/`fehler_code` dokumentiert und maskiert den Lauf nicht.
- **Begründung:** Der Nutzer soll sich die Bilder direkt ansehen können, um die Kausalkette „Liste nicht gefunden" gegen „Anbieter blockiert automatisierten Zugriff" zu prüfen; die Screenshot-Infrastruktur ist in `aggregator/tagesvorschau.py` und `aggregator/recherche_browser.py` bereits vorhanden, es braucht keine neue Abhängigkeit.
- **Auswirkung:** A9-Session wurde per Postfach und nativem Anstoß beauftragt. Das eigentliche P15-Ziel (Artikel finden, Belege, `lauf.json: erfolg`, Schreiben in die Wochendatei) bleibt unverändert. Keine Änderung an A5/A6-Dateien.

## 2026-12-17: Review-Befund K2 in A9 ohne A6-Änderung lösen

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Der Review-Befund K2 verlangt `--model opencode-go/hy4-flash` für den echten Live-Lauf. Der gemeinsame `opencode_runner` aus A6 übergibt bisher kein `--model`; A6 ist abgeschlossen (`zur Abnahme`) und reagierte auf die Anfrage von A9 nicht.
- **Entscheidung:** A9 ergänzt die Modell-Option im **eigenen** `e2e_lauf`-Wrapper (`opencode run … --model opencode-go/hy4-flash`). A6-Dateien bleiben unverändert; A6 wird nicht reaktiviert. Damit ist K2 ohne Rücklauf in A6 zu beheben.
- **Begründung:** Einhaltung der Dateigrenzen (A9 darf A6-Dateien nicht eigenmächtig ändern) und der Modellvorgabe der Projektleitung bei gleichzeitiger Vermeidung eines Rücklaufs in eine bereits abgenommene Aufgabe.
- **Auswirkung:** A6-Session wurde über die Entscheidung informiert; A9 setzt K2 im eigenen Wrapper um und führt P15 (echter Hy4-Live-E2E mit Belegen und `lauf.json`) aus. Beide Sessions wurden per Postfach/nativem Anstoß benachrichtigt.

## 2026-12-17: A9-OpenCode-Umsetzung und Live-Lauf auf Hy4 flash

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Die Projektleitung hat general alle Subagenten auf Hy4 flash umgestellt und nun explizit verlangt, dass auch die OpenCode-Umsetzung und der echte Live-Lauf von A9 mit Hy4 flash erfolgen. `news-browser.md` und `opencode.jsonc` sind bereits auf `opencode-go/hy4-flash`; `opencode run` unterstützt zusätzlich `--model`.
- **Entscheidung:** Für A9 werden alle neu gestarteten Subagenten (planner, coder, tester, reviewer, documenter, news-browser) ohne Modell-Override auf `opencode-go/hy4-flash` ausgeführt. Der echte Live-Lauf erfolgt über `opencode run --standalone --agent news-browser --format json --auto --model opencode-go/hy4-flash …`. Falls der gemeinsame Runner in `aggregator/opencode_runner.py` dafür eine explizite Modell-Übergabe braucht, ist das mit A6 abzustimmen; A9 ändert A6-Dateien nicht eigenmächtig. Kein DeepSeek V4.1 Flash mehr in A9.
- **Begründung:** Einheitliches Modell für die KI-Ausführung nach ausdrücklichem Wunsch der Projektleitung; der Live-Nachweis soll mit demselben Modell erbracht werden, das auch die Umsetzung trägt.
- **Auswirkung:** A9-Session wurde per Postfach und nativem Anstoß angewiesen, den Live-Lauf mit `--model opencode-go/hy4-flash` zu starten und alle Subagenten ohne Override auf Hy4 flash laufen zu lassen. Tagesplan-Schritt 40 nennt das Modell.

## 2026-12-17: Alle Subagenten laufen ab jetzt auf Hy4 flash

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Bisher war in den Subagenten-Definitionen und in `opencode.jsonc` `opencode-go/deepseek-v4.1-flash` eingestellt; die Projektleitung hat verlangt, ab jetzt Hy4 flash für alle Subagenten zu nutzen. Die Master-Session läuft bereits auf Hy4 flash.
- **Entscheidung:** Alle Subagenten (`planner`, `coder`, `reviewer`, `tester`, `documenter`, `news-browser`) nutzen ab sofort `opencode-go/hy4-flash` (Frontmatter in `.opencode/agents/*.md`). Der globale Modellwert in `opencode.jsonc` wurde ebenfalls auf `opencode-go/hy4-flash` gesetzt, damit neu gestartete Sessions konsistent laufen. Bereits laufende Subagenten behalten ihr gestartetes Modell; alle neu gestarteten nutzen Hy4 flash.
- **Begründung:** Einheitliches Modell für Master und Subagenten nach ausdrücklichem Wunsch der Projektleitung; keine fachliche Änderung an Aufgaben oder Code.
- **Auswirkung:** Geändert: `.opencode/agents/coder.md`, `documenter.md`, `planner.md`, `reviewer.md`, `tester.md`, `news-browser.md` und `opencode.jsonc`. Keine neuen Abhängigkeiten; keine Aufgaben- oder Tagesplan-Änderung.

## 2026-12-17: Tagesvorschau-Agent blättert selbstständig rückwärts; Q1 in A9 mit Option (c) beantwortet

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Der erste echte Moli-Live-Lauf (S1) lud die Börse-Stuttgart-Übersicht real, fand dort aber keinen `TAGESVORSCHAU:`-Artikel (nur Einträge 14.–16.12.). A9 steht deshalb auf `im Test`; Q1 fragte, wie weiter verfahren werden soll. Die Projektleitung hat klargestellt: Derselbe Ablauf wie bei manueller Arbeit wird erwartet – die KI soll selbstständig durch die Nachrichten blättern, bis sie die passende Tagesvorschau findet, sie abrufen und in die zugehörige Textdatei schreiben.
- **Entscheidung:** Q1 wird mit **Option (c)** beantwortet. Der Scope von A9 wird erweitert: Der OpenCode-Agent `news-browser` (Modell DeepSeek V4.1 Flash) soll auf Börse Stuttgart die Nachrichten selbstständig rückwärts durchblättern (weitere Seiten/Archiv/Scrollen), bis er den passenden `TAGESVORSCHAU:`-Artikel findet, ihn öffnet, den vollständigen Inhalt extrahiert und Belege unter `daten/roh/<datum>/` ablegt. Der echte Live-Lauf muss über `opencode run --standalone --agent news-browser --format json --auto` belegt werden; die gefundenen Informationen müssen über die bestehende Pipeline (A2 Parser → A3 Recherche → A4 Writer) tagesgenau in die passende Wochendatei (`montag.txt` … `samstag.txt`) geschrieben werden. Kein Mock-/Fixture-Ersatz für den Live-Nachweis und kein Umgehungs-Loop.
- **Begründung:** Der manuelle Arbeitsablauf ist der Maßstab; die KI muss die Beschaffung autonom erledigen. Die einmalige Übersichtsseite reicht dafür nicht, da passende Artikel auch auf älteren Seiten/Archivbeständen liegen können.
- **Auswirkung:** A9 geht aus dem Test zurück in die Umplanung (Rücklauf an `planner`) und erhält neue TDD-Pakete für autonomes Rückwärtsblättern, echten OpenCode/DeepSeek-Live-Lauf und End-to-End-Nachweis bis zur Wochendatei. Tagesplan-Schritt 40 wird wieder `offen`; Schreibzugriffe auf `.opencode/agents/news-browser.md`/Moli-Dateien sind mit A5 (P5/P6) zu sequenzieren.

## 2026-12-17: Statusprüfung alle 15 Minuten als Automation eingerichtet

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Die Projektleitung möchte, dass der Master den Status regelmäßig prüft und bei Handlungsbedarf per Telegram meldet.
- **Entscheidung:** Eine Automation (`Newscheck Statusprüfung (alle 15 Minuten)`) ruft die Master-Session alle 15 Minuten mit einer Statusprüfung auf (Session-Registry, Postfach, Aufgaben, Tagesplan, Git). Bei Handlungsbedarf oder Abschluss wird per Telegram gemeldet (Projektname `Newscheck` und betroffene Session zuerst); ohne Handlungsbedarf bleibt die Prüfung still.
- **Begründung:** Regelmäßige Prüfung ohne manuelles Nachfragen; Telegram bleibt auf Handlungsbedarf beschränkt.
- **Auswirkung:** Automation `aut_281f9e515001ssXY2SXFuxiUh1` ist aktiv (Intervall 15 Minuten). Der Tagesplan wird bei Änderungen vom Master nachgeführt.

## 2026-12-17: A9 durch die Projektleitung freigegeben

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** Die Projektleitung hat über die App (`POST /api/freigabe`, 03:01:54) und anschließend ausdrücklich im Chat („freigegeben“ als Antwort auf die Telegram-Meldung) die Freigabe für A9 erteilt.
- **Entscheidung:** A9 ist mit `freigabe: true` freigegeben; Planung und anschließende Umsetzung durch die Session A9 dürfen laufen. Die Freigabe wurde nicht von der KI gesetzt, sondern von der Projektleitung über die App und im Chat bestätigt.
- **Begründung:** Ohne Freigabe ist die Umsetzung fail-closed gesperrt; die Freigabe ist ein Menschen-Recht. Mit der Freigabe kann die Session A9 die Moli-Browser-Integration und den echten Live-Nachweis umsetzen.
- **Auswirkung:** Tagesplan-Schritt 7 steht auf `läuft`; die Session A9 wurde per Postfach informiert. A1 bleibt bis zum realen Live-Nachweis auf `zur Abnahme`.

## 2026-12-17: Handlungsbedarf an die Projektleitung per Telegram mit Projektname und Session

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Die Projektleitung möchte eine Telegram-Nachricht, wenn der Master eine Entscheidung braucht oder nichts mehr zu tun ist; die Nachricht soll sofort erkennen lassen, um welches Projekt und welche Session es geht.
- **Entscheidung:** Bei Handlungsbedarf sendet der Master eine fokussierte Telegram-Nachricht über `python3 tools/telegram_send.py --config /content/config.json --projekt Newscheck --session "<Session>" …`. Jede Nachricht beginnt mit dem Projektnamen `Newscheck` und nennt die betroffene Session (z. B. `A9 – Moli-Browser`) sowie die gewünschte Aktion. Ohne Handlungsbedarf wird nichts gesendet.
- **Begründung:** Eindeutige Zuordnung von Projekt und Session in der Benachrichtigung; die Regel „Telegram nur bei Handlungsbedarf, einzelne fokussierte Nachricht“ bleibt erhalten.
- **Auswirkung:** Alle künftigen Telegram-Meldungen des Masters nutzen `--projekt Newscheck` und eine sprechende Session-Angabe. Testnachricht zu A9 (Freigabe fehlt) wurde erfolgreich gesendet.

## 2026-12-17: Abnahme nur mit echtem Live-Testergebnis; A9 integriert den Moli-Browser und macht Ergebnisse sichtbar

- **Aufgabe:** [A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen](/aufgaben/a9-moli-browser-live-tests.md)
- **Kontext:** A1 ist zur Abnahme gemeldet, wurde aber nur mit Fixtures und Mock-Browser getestet; der `MoliBrowser` ist ein Stub, und ein echter Lauf gegen die Börse-Stuttgart-Seite hat noch nicht stattgefunden. Die Projektleitung verlangt, dass Aufgaben mit einem echten, einsehbaren Ergebnis getestet werden, bevor sie abgenommen werden.
- **Entscheidung:** A1 wird ohne echten Live-Test nicht abgenommen. Als nächste Aufgabe wird A9 angelegt (Priorität hoch): echte Moli-Browser-Anbindung über `/root/.local/bin/moli` und `moli serve` mit persistentem Profil, ausführbarer Live-Lauf für A1 mit Belegen und Laufbericht unter `daten/`, für die Projektleitung einsehbares Ergebnis sowie ein dokumentiertes Live-Prüfmuster, sodass jedes `tester`-Szenario einer Aufgabe ein konkretes reales Ergebnis vorweist. Mock-/Fixture-Tests allein gelten künftig nicht als Abnahme-Nachweis.
- **Begründung:** Fixture-Tests belegen die Logik, nicht das Zusammenspiel mit der blockierenden Zielseite und dem Browser; ohne realen Lauf ist die Funktion für die Projektleitung nicht überprüfbar.
- **Auswirkung:** A9 ist als Aufgabe `a9-moli-browser-live-tests.md` angelegt, in Index und Features verlinkt und noch nicht freigegeben. A1 bleibt auf `zur Abnahme`; seine Abnahme ist im Tagesplan bis zum Live-Nachweis aus A9 zurückgestellt. A5 und A6 bleiben für die generische Ausbaustufe bestehen; der `planner` grenzt die Schnittstelle von A9 ab.

## 2026-12-17: A1 plant zuerst den deterministischen Kern; Browser-Worker und Runner bleiben A5/A6

- **Aufgabe:** [A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren](/aufgaben/a1-tagesvorschau-erfassen.md)
- **Kontext:** Vor der TDD-Planung von A1 wurden Scope und Randbedingungen zwischen Master und Projektleitung abgestimmt; die Projektleitung folgt den vorgeschlagenen Defaults und hat A1 in der App freigegeben.
- **Entscheidung:** A1 wird als deterministischer Kern geplant (Quellen-Adapter `boerse-stuttgart`, Artikelauswahl mit exaktem Bezugsdatum = Vortag in Europe/Berlin, Beleg- und Rohdatenablage unter `daten/roh/<datum>/`, Blockadeerkennung mit Beleg, Laufberichts-Ausschnitt), getestet mit Fixtures und Mock-Agent ohne Live-Website. Browser-Worker (`aggregator/browser.py`, `.opencode/agents/news-browser.md`) und OpenCode-Runner/CLI bleiben bei A5/A6; A1 definiert nur die Schnittstellen. Kein passender Artikel ergibt Status `nicht_gefunden`. `daten/roh/` und `daten/laeufe/` sind gitignored; `moli` liegt unter `/root/.local/bin/moli` und wird über absoluten Pfad bzw. PATH-Erweiterung aufgerufen. Das Live-Szenario testet der `tester`.
- **Begründung:** Der deterministische Kern ist sofort testbar und vermeidet dreifache Implementierung von Browser-Worker und Runner; die Projektleitung hat die Defaults bestätigt. Exakter Datumsabgleich verhindert die Verarbeitung eines falschen Artikels; gitignored Laufdaten halten das Repo sauber; der absolute Moli-Pfad funktioniert ohne PATH-Anpassung.
- **Auswirkung:** Der `planner` plant A1 in TDD-Paketen mit Fixtures/Mock und offenen Schnittstellen zu A5/A6; die Live-Integration von A1 folgt nach deren Schnittstellen. Die Session A1 ist aktiv; A2–A8 bleiben ohne Freigabe.

## 2026-12-17: Erste Aufgaben A1–A8 entsprechen je einer User Story

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Zum Projektstart unter `wissen/aufgaben/` gab es noch keine Aufgaben-Dateien; die Projektleitung bat um Zuweisung von A-Nummern. Die Anforderungen liegen als acht User Stories US-01 bis US-08 und vier offene Features vor.
- **Entscheidung:** Aus jeder User Story wird genau eine Aufgabe als Startpaket angelegt und fortlaufend nummeriert: A1 (US-01) bis A8 (US-08). Ziel, Akzeptanzkriterien und technische Hinweise werden unverändert aus der jeweiligen User Story übernommen; Testfälle und betroffene Dateien ergänzt später der `planner`. Alle Aufgaben sind mit Feature-Links in `wissen/features.md` verknüpft, stehen auf `task_status: offen`, `phase: 2 Planung` und sind nicht freigegeben (`freigabe: false`).
- **Begründung:** Die 1:1-Abbildung macht jede Anforderung eindeutig mit einer A-Nummer referenzierbar und hält die Aufgaben klein genug für die anschließende TDD-Planung. Eine andere Aufteilung kann der `planner` beim Planen über Unter-Aufgaben oder neue Aufgaben vornehmen.
- **Auswirkung:** `wissen/aufgaben/a1-…md` bis `a8-…md`, `wissen/aufgaben/index.md` und die Aufgaben-Links in `wissen/features.md` sind angelegt. Es wird noch nichts umgesetzt; die Freigabe bleibt bei der Projektleitung.

## 2026-12-17: Aufgaben erhalten eindeutige, fortlaufende A-Nummern ohne Wiederverwendung

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Zur Feinplanung der vier offenen Features entstehen die ersten Aufgaben; die Projektleitung verlangt, dass jede Aufgabe eine A-Nummer trägt und keine Nummer doppelt vergeben wird.
- **Entscheidung:** Jede neu angelegte Aufgabe erhält bei der Annahme eine eindeutige Kennung: Hauptaufgaben `A<N>` (Titel `A<N>: …`, Datei `a<N>-<slug>.md`), Unter-Aufgaben `A{xxx}.{uuu}` (Datei `a{xxx}.{uuu}-<slug>.md`). Die nächste freie Top-Level-Nummer ist das Maximum aller vorhandenen Aufgabenkennungen + 1 (Werkzeug `naechste_kennung`); Lücken werden nicht wiederverwendet. Vor der Vergabe wird der Bestand unter `wissen/aufgaben/` geprüft; eine bereits belegte Nummer wird nie erneut vergeben.
- **Begründung:** Eindeutige, fortlaufende Kennungen machen Aufgaben dauerhaft referenzierbar in Index, Tagesplan, Entscheidungslog und Git-Historie. Das Maximum+1-Verfahren ist bereits im Bestandswerkzeug umgesetzt und verhindert Doppelvergaben.
- **Auswirkung:** Aufgabenanlage und Index-Eintrag in `wissen/aufgaben/index.md` sowie Tagesplan führen dieselben Kennungen. Der Planner liefert Aufgaben ohne Nummer; die Nummer vergibt der Master bei der Annahme. Eine Aufgabe mit doppelter oder fehlender Kennung wird nicht angenommen, sondern korrigiert.

## 2026-12-16: Neues Projekt auf leerer OKF-Wissensvorlage begonnen

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Das Projekt soll als neues Projekt mit dem PM-Tool starten; das bisherige Wissen unter `wissen/` stammt aus dem Vorgängerstand.
- **Entscheidung:** `wissen/` wurde per `tools/neues_projekt.py --ja` auf die OKF-Vorlage zurückgesetzt; das alte Wissen liegt im Backup `wissen-backup-20261216-170531.tar.gz`.
- **Begründung:** Sauberer Projektstart auf der geprüften Vorlage ohne Vermischung mit altem Projektwissen; das Backup bleibt unverändert erhalten.
- **Auswirkung:** `wissen/` enthält nur noch die Pflichtvorlage; Aufgaben, Features und Entscheidungen starten leer. Die Wissenssuche (QMD) und der Code-Graph wurden neu aufgebaut.

## 2026-12-16: Aggregator nutzt OpenCode-Runner und agentischen Moli-Browser-Worker

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Die Zielseite Börse Stuttgart blockiert direkte Abrufe (HTTP 403 durch Cloudflare); zugleich sollen einfache Scraper vermieden und tägliche Läufe automatisierbar sein.
- **Entscheidung:** Der deterministische Python-Orchestrator ruft OpenCode nicht-interaktiv über `opencode run --standalone --agent news-browser --format json --auto` auf. Der Agent steuert `moli serve` mit persistentem Profil und menschenähnlicher Navigation, liefert strukturiertes JSON und Belege; der Orchestrator validiert und schreibt die Wochendateien.
- **Begründung:** Trennung von zuverlässiger Dateiverarbeitung und nicht-deterministischer Web-Beschaffung; OpenCode-Automatisierung ist lokal über den JSON-Eventstream verifiziert; direkte Abrufe sind nachweislich blockiert.
- **Auswirkung:** Neue Komponenten `aggregator/`, `.opencode/agents/news-browser.md`, Lauf- und Rohdatenverzeichnisse; User Stories US-01 bis US-08 und technische Spec beschreiben die Architektur.

## 2026-12-16: Wochendateien erhalten tagesgenaue, idempotente Klartextblöcke

- **Aufgabe:** keine Aufgabe (Projektleitung)
- **Kontext:** Die bestehenden Wochendateien `montag.txt` bis `samstag.txt` sind Eingabe der späteren Analyse und enthalten noch Altbestand aus dem Vorgängerprojekt.
- **Entscheidung:** Der Aggregator schreibt je Kalendertag der Termine einen markierten Klartextblock in die passende Wochendatei; Samstag und Sonntag fallen auf `samstag.txt` zurück. Wiederholte Läufe desselben Datums werden über Laufmarker erkannt und nicht doppelt geschrieben. Altbestand wird vor dem ersten Schreiben archiviert (dokumentierter Default, bis die Projektleitung anders entscheidet).
- **Begründung:** Die spätere Analyse liest die Dateien als Text; stabile Marker und Idempotenz verhindern Duplikate und machen Läufe nachvollziehbar. Der Wochenend-Fallback entspricht dem vorhandenen Altcode.
- **Auswirkung:** `aggregator/writer.py` mit Lock und Markerprüfung; Archivierung des Altbestands als erster Laufschritt; Formatregeln in der technischen Spec.
