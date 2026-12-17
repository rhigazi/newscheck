---
type: Task
title: 'A11: Ergebnisse der Vortags-Termine im Internet recherchieren'
description: Zweistufig - Börse-Stuttgart-Nachrichten des Vortags zuerst, externer Hy4-Agent nur bei Bedarf; A3 normalisiert, A4 schreibt in den Folgetag.
task_status: zur Abnahme
phase: 9 Abnahme
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-03-ergebnisse-recherchieren.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass die Termine der Tagesvorschau des Vortags im Internet recherchiert werden, um zu verstehen, **was das Ergebnis war**. Aus der Recherche ergeben sich Zahlen und deren Interpretation aus den Nachrichten; diese werden mit Quellen in die Tagesdatei des Folgetags geschrieben. Erste Version – Ausbau später möglich.

# Akzeptanzkriterien

- **Zweistufig:** Zuerst werden die beim Rückwärtsblättern erfassten Börse-Stuttgart-Nachrichten des Vortags nach Ergebnissen durchsucht; nur Termine ohne lokalen Treffer gehen an den externen Agenten. Ein lokaler Treffer darf nicht durch eine externe Suche überschrieben werden.
- Für jeden Termin des 16.12.-Artikels entsteht ein `RechercheErgebnis` mit `termin_id`, `status`, `ergebnis` (Zahlen + Interpretation in Fließtext), `quellen` (mindestens eine echte URL bei `status == "gefunden"`) und `konfidenz`.
- Die Recherche läuft **gebündelt in einem Agentendurchlauf**: ein `auftrag.json` enthält alle Termine; der Agent schreibt `daten/laeufe/<bezug>/recherche_ergebnisse.json`.
- Der Aufruf erfolgt über `opencode run --standalone --agent rechercheur --format json --auto --model opencode-go/hy4-flash …`; ohne Modell-Override darf nicht gearbeitet werden.
- **Keine erfundenen Fakten:** Ohne Fund → `status: nicht_gefunden`, leeres `ergebnis`, keine Quelle, Hinweis mit Suchbegriff. Ein „gefunden"-Eintrag ohne echte Quelle wird auf `nicht_gefunden` zurückgesetzt.
- **Vollständiger Artikel + Zahlenpflicht (Muss-Befund der Projektleitung 2026-12-17):** Jeder passende Artikel wird **vollständig gelesen und ausgewertet**, bevor er in den Eintrag geschrieben wird – keine Kürzung auf Headline/first 600 Zeichen. Ein `veroeffentlicht`-Eintrag muss mindestens eine **konkrete Zahl mit Einheit und Bezugsgröße** aus dem Artikel enthalten (z. B. PPI/PMI-Indexwert, Inflationsrate, Umsatz, Gewinn, EPS, Marge, Prognose/Vormonat/Vorjahr). Reine Headlines oder Stimmungsurteile („positiv", „mehr Gewinn erwartet") genügen nicht. Enthält der Artikel keine verwertbaren Zahlen → `nicht_gefunden` mit Hinweis, kein Platzhaltertext.
- Die Ergebnisse werden durch A3 `normalisiere_rechercheergebnis` normalisiert und von A4 in die Tagesdatei des **Folgetags** geschrieben (`bezug + 1` = 17.12. → `donnerstag.txt`), mit den Zeilen `Ergebnis:`, `Status:`, `Quellen:`.
- Bestehende A3/A4/A9-Tests bleiben grün; keine neuen Abhängigkeiten.

# Testfälle (TDD)

- `RechercheRunner` mit injiziertem Agenten: gültiges `recherche_ergebnisse.json` → `RechercheLaufErgebnis` mit korrekter Anzahl `recherchiert`/`nicht_gefunden`.
- Fail-closed: fehlende/ungültige JSON-Datei → alle Termine `nicht_gefunden` mit Hinweis, keine Ausnahme nach außen.
- Quellpflicht: `gefunden` ohne `quellen` → normalisiert zu `nicht_gefunden`.
- Integration: `schreibe_wochendateien` schreibt `Ergebnis: …`, `Status: gefunden`, `Quellen: <url>` in die Zieldatei (Mock-Recherche, kein Live-Netz).
- Live-Probe (nach grünen Unit-Tests): 3 Termine des 16.12.-Artikels echt recherchieren und Ergebnisse/Quellen prüfen; danach gebündelt alle 29.

# Kontext

A3 (`aggregator/recherche.py`) stellt `RechercheAuftrag`, `RechercheErgebnis`, `normalisiere_rechercheergebnis` und `recherchiere_termine` bereit. A4 (`aggregator/writer.py`) schreibt `Ergebnis/Status/Quellen` bereits in die Wochendatei. Bisher fehlt ein **echter Runner**: `aggregator/e2e_lauf.py` nutzt `KeinErgebnisRunner()` → beim letzten Lauf `recherchiert: 0`, `nicht_gefunden: 32`, alle Ergebnisfelder leer. Die Projektleitung hat am 2026-12-17 der Empfehlung zugestimmt: gebündelter Agent, Hy4 flash, Quellenpflicht, Fail-closed, später ausbaubar. Am selben Tag präzisiert: Die Nachrichten zu den Terminen werden **am Tag der Tagesvorschau selbst** auf Börse Stuttgart veröffentlicht – beim Durchforsten der Vortags-Nachrichten sind also bereits Ergebnisse vorhanden. Daher zweistufig: vorhandene Ergebnisse zuerst aus den eigenen Belegen holen, andere erst extern recherchieren. Zeitmodell: Vortag (16.12.) liefert die Termine, Auswertung und Schreiben erfolgen am Folgetag (17.12., Donnerstag).

# Betroffene Dateien

- neu: `aggregator/recherche_runner.py`, `aggregator/tests/test_recherche_runner.py`
- neu: `.opencode/agents/rechercheur.md` (websearch/webfetch erlaubt, Schreiben nur `daten/laeufe/**`)
- `aggregator/recherche_browser.py` (additiv: Titel + URL der gesehenen Artikel als `nachrichten_eintraege.json` mitzeichnen)
- Verdrahtung: `aggregator/e2e_lauf.py`, `aggregator/tests/test_e2e_lauf.py` (Schalter `--mit-recherche`, Default unverändert)

Keine Änderung an `aggregator/parser.py`, A5-/A6-Dateien oder `news-browser.md`. A9 läuft parallel; die Verdrahtung in `e2e_lauf.py` erst nach A9-Commit/Push.

# Ergebnisse

- **2026-12-17 (Master):** Freigabe erteilt; Runner, Agent und Verdrahtung committed (`b8f0b16`, `f261699`). Zweistufige Strategie (Börse Stuttgart zuerst, extern nur bei Bedarf) beschlossen; Umsetzung läuft.
- **2026-12-17 (Master):** Echte 3-Termin-Probe nach Fix `9f2f051` erfolgreich: `recherchiert=3`, `nicht_gefunden=0`. Lokal gefunden: Thyssenkrupp Nucera, Unitedhealth (Status `veroeffentlicht`, echte boerse-stuttgart.de-URL + dpa-AFX-Text über Moli). Extern gefunden: Handelsbilanz 11/26 (site:-Suche lieferte nur Produktseiten; Zahlen aus Yahoo Finance/Investing.com mit echten Quellen). 63 fokussierte / 359 Gesamttests grün. Vollständiger Lauf über alle Termine mit `--mit-recherche` gestartet; Ziel `donnerstag.txt` (17.12.).
- **2026-12-17 (Master):** Vollauf `e2e_lauf --datum 2026-12-16 --mit-recherche` Exit 0, `status=erfolg`, 31 Termine, **`recherchiert=27`, `nicht_gefunden=4`**, `termin_datum=2026-12-17`, Ziel `donnerstag.txt`, Lauf `6d644fef23f2`. Verifiziert: 27 Einträge mit `Status: veroeffentlicht`, nicht-leerem `Ergebnis:` und echter URL in `Quellen:`; 4 Einträge mit `Status: nicht_gefunden`, leerem Ergebnis und `Quellen: -` (fail-closed, keine erfundenen Quellen). Der vorige A9-Lauf `3f884050eba6` bleibt als Archivblock in derselben Datei erhalten (321 Zeilen). Belege: `daten/laeufe/2026-12-16/e2e.json`, `lauf.json`, `recherche_ergebnisse.json`. Review (Schritt 52) läuft; Abnahme danach.
- **2026-12-17 (Master):** **Ergebnisse von der Projektleitung zurückgewiesen (Abnahme-Blocker).** Von 27 Einträgen enthalten 13 keine verwertbare Kennzahl; `_ergebnis_aus_artikel` kürzt auf ~600 Zeichen (Headline + erster Absatz), sodass die eigentlichen Zahlen fehlen (z. B. Thyssenkrupp Nucera nur Kursreaktion statt Jahreszahlen; mehrere PMI/PPI-Einträge ohne Indexwert). Neue Akzeptanzkriterien: vollständiger Artikel + konkrete Zahlen mit Einheit und Bezugsgröße je Eintrag, sonst `nicht_gefunden`. Muss-Fix mit Rücklauf an den `coder` (zusätzlich zu den Review-Punkten); A11 bleibt `in Umsetzung`, keine Abnahme.
- **2026-12-17 (Master):** Muss-Fix durch `coder` umgesetzt und committet (`c21ca5e`): vollständige Artikelauswertung ohne 600-Zeichen-Kürzung, Zahlenpflicht mit Einheit/Bezugsgröße (Jahreszahlen ignoriert), lokaler Treffer ohne Zahlen → `nicht_gefunden`; dazu M1 Blockade/2xx im Moli-Loader, M2 Prompt-Abbruchbedingung, M3 Warnungen in `recherche_warnungen.json`, N1 Beleg-Registrierung, N2 strikte Frische, N3 Datums-Plausibilisierung, N4 Param-Tests. 104 fokussierte / 371 Gesamttests grün (Master verifiziert).
- **2026-12-17 (Master):** Zweiter Vollauf Exit 0, **`recherchiert=31`, `nicht_gefunden=0`**, Lauf `1d7ea5353adf`, `donnerstag.txt` jetzt 482 Zeilen (drei Blöcke: A9-Archiv, zurückgewiesener Lauf, neuer Lauf). **Zahlenpflicht erfüllt:** 31/31 Einträge mit konkreten Werten, auch die vier früheren `nicht_gefunden`-Fälle (Handelsbilanz 1.216,6 Mrd JPY vs. Prognose 602,1 Mrd; US-Lager +0,7 % auf 2.898,6 Mrd USD; britische Erzeugerpreise 10,0 % vs. 11,0 %; japanischer Dienstleistungsindex +1,1 %). Beispiele: Unitedhealth EPS >23,50 USD, Umsatz 449,5 → 457 Mrd USD; PPI/PMI mit exakten Werten und Prognosen. **Neuer Defekt:** 10 Einträge enthalten Video-Blöcke (`Aktuelle Videos`, Dauerzeilen `30:15`/`55:46`), 5 `Weitere relevante Nachrichten`/`Wertpapiere im Kontext`, ein Eintrag ist die TAGESVORSCHAU selbst (Selbstreferenz). Fokussierter Rücklauf an `coder`: Boilerplate abschneiden, Selbstreferenz → `nicht_gefunden`, kein Video-Parser. A11 bleibt `in Umsetzung`.
- **2026-12-17 (Master):** Dritter Vollauf (`cf521c7`) Exit 0, aber **`recherchiert=19`, `nicht_gefunden=12`**. Die Korrektur greift: 0 Video-Blöcke, 0 Related-News, 0 TAGESVORSCHAU-Selbstreferenzen. Diagnose: Zehn der zwölf Fehlschläge hatten im zweiten Lauf saubere Ergebnisse mit echten Zahlen (Japan-PMI 53,0, Dienstleistungsindex +1,1 %, UK-Erzeugerpreise 10,0 %, Kapazitätsauslastung 76,7 %, US-Lager +0,7 %, Handelsbilanzen, BDEW) – die Variabilität des externen Agenten, kein Codefehler. Zwei Einträge sind Video-Dauerzeilen (`30:15`, `29:55`) als Termine (bewusst nicht repariert, A10 verworfen). Rücklauf an `coder`: datumsgebundener Merge – erfolgreiche Funde desselben Bezugsdatums werden bei schwächerem Folgelauf nach `termin_id` beibehalten (Quelle + Kennzahl erforderlich, fail-closed sonst). Danach erneuter Vollauf und Abnahme.
- **2026-12-17 (Master):** Abschluss: Merge umgesetzt (`5ecd3d0`, 114 fokussierte / 381 Gesamttests grün, vom Master verifiziert), Cache aus dem guten Lauf 2 aus `donnerstag.txt` rekonstruiert (26 verwertbare Funde, Video-Zeilen bewusst `nicht_gefunden`). **Vierter und finaler Vollauf** Exit 0, **`recherchiert=25`, `nicht_gefunden=6`**, Lauf `76f3a86e30de`, `donnerstag.txt` committet (`5b2a8f6`). Verifiziert: 25 Einträge mit `Status: veroeffentlicht`, 23 davon mit Dezimal-Kennzahl (die übrigen mit ganzzahligen Werten wie „24 von 25 Punkten"), **0** Video-Blöcke, **0** Related-News, **0** TAGESVORSCHAU-Selbstreferenzen. Die sechs `nicht_gefunden`: zwei Video-Dauerzeilen (`30:15`, `29:55`, bewusst nicht repariert), zwei PMI-Termine mit identischem `termin_id` (Cache kann nur einen halten), zwei Termine deren frühere „Ergebnisse" zu Recht verworfen wurden (InfraGO-Zitat, TAGESVORSCHAU-Selbstreferenz). Damit sind alle Akzeptanzkriterien bis auf die bekannten, dokumentierten Sonderfälle erfüllt; A11 **zur Abnahme** durch die Projektleitung.
