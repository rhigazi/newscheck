---
type: Task
title: 'A2: Termine aus der Tagesvorschau strukturiert zerlegen'
description: Der Aggregator zerlegt den Artikeltext in die Kategorien Unternehmen,
  Konjunktur und Sonstige Termine und parst jeden Termin in strukturierte Felder.
task_status: zur Abnahme
phase: 9 Abnahme
aktuell: ""
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-02-termine-strukturieren.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass jeder Termin aus der Tagesvorschau in Uhrzeit, Land, Subjekt, Beschreibung und Kategorie zerlegt wird, damit die Termine einzeln weiterverarbeitet und recherchiert werden können.

# Akzeptanzkriterien

- Die drei Abschnitte `TERMINE UNTERNEHMEN`, `TERMINE KONJUNKTUR` und `SONSTIGE TERMINE` werden erkannt und korrekt zugeordnet.
- Jeder Termin wird als strukturiertes Objekt mit deterministischer `termin_id` erzeugt.
- Mehrzeilige Einträge (z. B. BDEW-Pressegespräch) werden als ein Termin zusammengeführt.
- Termine ohne Uhrzeit (z. B. `EUR: EU-Gipfel…`) werden mit `uhrzeit = null` erhalten.
- Alle Termine des Beispieltexts aus der Anforderung werden vollständig erkannt; die Anzahl stimmt mit der Vorlage überein.

# Planung (TDD)

## Leitentscheidungen

- **Abgrenzung:** A2 umfasst ausschließlich den deterministischen Parser (`aggregator/parser.py`), eine Text-Fixture und Unit-Tests. Kein CLI, kein Writer, keine Recherche, kein Netzwerk, kein Browser, kein HTML-Parsing. Der Parser arbeitet auf dem extrahierten Artikeltext (UTF-8, Klartext), wie ihn A1 in `ArtikelRoh.text` bzw. `daten/roh/<datum>/artikel.txt` liefert.
- **Datenmodell:** `Termin` orientiert sich exakt an der technischen Spec (`quelle`, `bezugsdatum`, `termin_datum`, `kategorie`, `uhrzeit`, `land`, `subjekt`, `beschreibung`, `quelle_url`, `rohdaten_pfad`, `termin_id`). Alle Werte sind JSON-kompatibel (`str` oder `None`), Datumsangaben im Format `YYYY-MM-DD`, Uhrzeiten `HH:MM` oder `None`.
- **Deterministische `termin_id`:** SHA-256 (64 Hex-Zeichen, klein) über die UTF-8-Kodierung eines kanonischen JSON-Objekts mit genau den Schlüsseln `quelle`, `termin_datum`, `kategorie`, `uhrzeit`, `subjekt`, `beschreibung`, erzeugt mit `json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))`. Maßgeblich ist das effektive `termin_datum` (entspricht ohne explizite Datumsangabe dem `bezugsdatum`).
- **Abschnitte:** Zeilen werden vor der Erkennung von Leerraum befreit (`" ".join(line.split())`). Abschnittsüberschriften werden case-insensitiv und exakt erkannt:
  - `TERMINE UNTERNEHMEN` → `kategorie = "unternehmen"`
  - `TERMINE UNTERNEHMEN OHNE ZEITANGABE` → `kategorie = "unternehmen"`
  - `TERMINE KONJUNKTUR` → `kategorie = "konjunktur"`
  - `SONSTIGE TERMINE` → `kategorie = "sonstiges"`
- **Termineintrag vs. Fortsetzung:** Eine Terminzeile beginnt mit optionaler Uhrzeit (`H:MM` oder `HH:MM`, normalisiert auf `HH:MM`) und optionalem Länderkürzel (`[A-Z]{2,4}:`). Rest nach dem Präfix ist der Inhalt der ersten Zeile. Zeilen vor der ersten erkannten Abschnittsüberschrift (Vorspann/Titel/Datum) werden ignoriert. Eine Leerzeile beendet den aktuellen Eintrag. Jede neue Terminzeile beendet den vorherigen Eintrag und beginnt einen neuen. Nicht als Terminzeile erkannte, nicht-leere Zeilen innerhalb eines Abschnitts werden als Fortsetzungszeile an den aktuellen Eintrag angehängt (mit genau einem Leerzeichen verbunden).
- **Feldableitung:**
  - `land` = erkanntes Länderkürzel (z. B. `DEU`, `EUR`, `USA`) oder `None`, wenn kein Präfix vorhanden.
  - `subjekt` = Text vor dem ersten Komma der ersten Terminzeile (getrimmt); enthält die erste Zeile kein Komma, ist `subjekt` der gesamte Rest der ersten Zeile.
  - `beschreibung` = Rest der ersten Zeile plus alle Fortsetzungszeilen, mit einzelnen Leerzeichen verbunden; das Zeit-/Länderpräfix ist nicht Teil der Beschreibung.
  - Einträge ohne Uhrzeit behalten `uhrzeit = None`; ein leeres Ergebnis ist eine leere Liste (keine Ausnahme).
- **Kontextfelder:** `bezugsdatum` ist Pflichtargument; `termin_datum` ist optional und fällt auf `bezugsdatum` zurück. `quelle` defaultet auf `"boerse-stuttgart"`. `quelle_url` und `rohdaten_pfad` werden unverändert in jeden `Termin` übernommen (Default `None`). `bezugsdatum` und `termin_datum` werden intern als ISO-Strings (`date.isoformat()`) gespeichert.
- **Abhängigkeiten:** Nur Python-Standardbibliothek (`dataclasses`, `datetime`, `hashlib`, `json`, `re`). Keine neuen Pakete.
- **Fixture:** Der Originaltext aus der Anforderung liegt nicht im Repo. Die Fixture `tagesvorschau_beispiel.txt` wird synthetisch, aber realitätsnah am Format echter Börse-Stuttgart-Tagesvorschauen (`termine.md`, `dienstag.txt`, `mittwoch.txt`) erstellt: Vorspann, Abschnitte inkl. `TERMINE UNTERNEHMEN OHNE ZEITANGABE`, BDEW-Zeile mit Fortsetzung, `Titel:`-Fortsetzung, `EUR: EU-Gipfel…` ohne Uhrzeit. Erwartete Anzahl: **12 Termine** (5 × `unternehmen`, 4 × `konjunktur`, 3 × `sonstiges`; 8 mit Uhrzeit, 4 ohne Uhrzeit).

## Modul- und Funktionsschnittstellen

### `aggregator/parser.py` (neu)

- `QUELLE_STANDARD = "boerse-stuttgart"`
- `@dataclass(frozen=True) class Termin` mit Feldern in dieser Reihenfolge:
  - `termin_id: str`
  - `quelle: str`
  - `bezugsdatum: str`
  - `termin_datum: str`
  - `kategorie: str`
  - `uhrzeit: str | None`
  - `land: str | None`
  - `subjekt: str`
  - `beschreibung: str`
  - `quelle_url: str | None`
  - `rohdaten_pfad: str | None`
  - Methode `als_dict(self) -> dict[str, str | None]`: liefert genau die elf Spec-Felder in obiger Reihenfolge als JSON-fähiges Dict.
- `def berechne_termin_id(quelle: str, termin_datum: str, kategorie: str, uhrzeit: str | None, subjekt: str, beschreibung: str) -> str`
  - Deterministischer SHA-256-Hexdigest (64 Zeichen, klein) über kanonisches JSON wie unter Leitentscheidungen beschrieben.
- `def parse_tagesvorschau(text: str, bezugsdatum: date, *, quelle: str = QUELLE_STANDARD, termin_datum: date | None = None, quelle_url: str | None = None, rohdaten_pfad: str | None = None) -> list[Termin]`
  - Zerlegt den Artikeltext in `Termin`-Objekte in Dokumentreihenfolge.
  - `bezugsdatum` wird als `bezugsdatum.isoformat()` gespeichert; `termin_datum` ist `termin_datum.isoformat()`, wenn übergeben, sonst `bezugsdatum.isoformat()`.
  - `quelle_url` und `rohdaten_pfad` werden durchgereicht.
  - Leerer Text oder Text ohne erkannten Termineintrag liefert `[]`.

## Fixture-Text (`aggregator/tests/fixtures/tagesvorschau_beispiel.txt`)

Die Datei wird UTF-8 mit LF-Zeilenenden und abschließendem Zeilenumbruch angelegt:

```text
Nachricht - Börse Stuttgart

17.12.2026 / 17:35:00

# TAGESVORSCHAU: Termine am 18. Dezember 2026

(dpa-AFX) FRANKFURT (dpa-AFX) - Wirtschafts- und Finanztermine am Freitag, den 18. Dezember

TERMINE UNTERNEHMEN
07:00 DEU: Thyssenkrupp Nucera, Jahreszahlen (endgültig)
10:00 DEU: Metro, Jahres-Pressekonferenz, Düsseldorf
22:15 USA: Nike, Q2-Zahlen

TERMINE UNTERNEHMEN OHNE ZEITANGABE
DEU: Hensoldt AG, Capital Markets Day
GBR: Marks & Spencer, Capital Markets Day

TERMINE KONJUNKTUR
08:00 DEU: Verarbeitendes Gewerbe (Auftragsbestand) 10/26
10:00 EUR: S&P Global PMI Verarbeitendes Gewerbe und Dienste 12/26 (1. Veröffentlichung)
14:30 USA: Verbraucherpreise 10/26
CHN: Handelsbilanz 10/26

SONSTIGE TERMINE
10:00 DEU: Hybrid-Pressegespräch Bundesverband der Energie- und Wasserwirtschaft e.V. (BDEW) zu aktuellen energiepolitischen Entwicklungen
und zu einem energiepolitischen Ausblick auf das Jahr 2027

12:00 DEU: Bundesbank veröffentlicht Aufsatz aus Monatsbericht Dezember zur Kapitalrente
Titel: «Eine Kapitalrente für Deutschland nach schwedischem Vorbild: Zusammenhänge und Modellszenarien»

EUR: EU-Gipfel: Mit Vertagung der Haushaltsberatungen wurde der für zwei Tage geplante Gipfel (17.+18.12.26) auf ein Treffen am Abend des 16. Dezember verkürzt.
```

## Erwartete Termine für die Fixture

Aufrufkontext für T11:

- `bezugsdatum = date(2026, 12, 17)`
- `quelle = "boerse-stuttgart"`
- `termin_datum = date(2026, 12, 18)`
- `quelle_url = "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/tagesvorschau-termine-am-18-dezember-2026"`
- `rohdaten_pfad = "daten/roh/2026-12-17/artikel.txt"`

Für alle 12 Termine gelten gemeinsam: `quelle == "boerse-stuttgart"`, `bezugsdatum == "2026-12-17"`, `termin_datum == "2026-12-18"`, `quelle_url` und `rohdaten_pfad` wie im Aufrufkontext; `termin_id == berechne_termin_id(quelle, termin_datum, kategorie, uhrzeit, subjekt, beschreibung)` (Beispiel Termin 1: `b9ad10f8589b2ca819d98c5cfe39c5eceff53cf908d00075476d13566c14030f`).

| Nr. | kategorie | uhrzeit | land | subjekt | beschreibung |
|---|---|---|---|---|---|
| 1 | `unternehmen` | `"07:00"` | `"DEU"` | `Thyssenkrupp Nucera` | `Thyssenkrupp Nucera, Jahreszahlen (endgültig)` |
| 2 | `unternehmen` | `"10:00"` | `"DEU"` | `Metro` | `Metro, Jahres-Pressekonferenz, Düsseldorf` |
| 3 | `unternehmen` | `"22:15"` | `"USA"` | `Nike` | `Nike, Q2-Zahlen` |
| 4 | `unternehmen` | `None` | `"DEU"` | `Hensoldt AG` | `Hensoldt AG, Capital Markets Day` |
| 5 | `unternehmen` | `None` | `"GBR"` | `Marks & Spencer` | `Marks & Spencer, Capital Markets Day` |
| 6 | `konjunktur` | `"08:00"` | `"DEU"` | `Verarbeitendes Gewerbe (Auftragsbestand) 10/26` | `Verarbeitendes Gewerbe (Auftragsbestand) 10/26` |
| 7 | `konjunktur` | `"10:00"` | `"EUR"` | `S&P Global PMI Verarbeitendes Gewerbe und Dienste 12/26 (1. Veröffentlichung)` | `S&P Global PMI Verarbeitendes Gewerbe und Dienste 12/26 (1. Veröffentlichung)` |
| 8 | `konjunktur` | `"14:30"` | `"USA"` | `Verbraucherpreise 10/26` | `Verbraucherpreise 10/26` |
| 9 | `konjunktur` | `None` | `"CHN"` | `Handelsbilanz 10/26` | `Handelsbilanz 10/26` |
| 10 | `sonstiges` | `"10:00"` | `"DEU"` | `Hybrid-Pressegespräch Bundesverband der Energie- und Wasserwirtschaft e.V. (BDEW) zu aktuellen energiepolitischen Entwicklungen` | `Hybrid-Pressegespräch Bundesverband der Energie- und Wasserwirtschaft e.V. (BDEW) zu aktuellen energiepolitischen Entwicklungen und zu einem energiepolitischen Ausblick auf das Jahr 2027` |
| 11 | `sonstiges` | `"12:00"` | `"DEU"` | `Bundesbank veröffentlicht Aufsatz aus Monatsbericht Dezember zur Kapitalrente` | `Bundesbank veröffentlicht Aufsatz aus Monatsbericht Dezember zur Kapitalrente Titel: «Eine Kapitalrente für Deutschland nach schwedischem Vorbild: Zusammenhänge und Modellszenarien»` |
| 12 | `sonstiges` | `None` | `"EUR"` | `EU-Gipfel: Mit Vertagung der Haushaltsberatungen wurde der für zwei Tage geplante Gipfel (17.+18.12.26) auf ein Treffen am Abend des 16. Dezember verkürzt.` | `EU-Gipfel: Mit Vertagung der Haushaltsberatungen wurde der für zwei Tage geplante Gipfel (17.+18.12.26) auf ein Treffen am Abend des 16. Dezember verkürzt.` |

Abgeleitete Erwartungen: Gesamtzahl `12`; Zählung je Kategorie `unternehmen=5`, `konjunktur=4`, `sonstiges=3`; Termine mit `uhrzeit is None` = `4` (Nr. 4, 5, 9, 12); Nr. 10 und Nr. 11 entstehen durch Zusammenführung von je zwei Zeilen (keine separaten Termine für `und zu …` bzw. `Titel: …`).

## Umsetzungspakete (Reihenfolge, nicht parallelisierbar)

Alle Pakete bearbeiten dieselben drei Dateien und werden **sequenziell** von `coder` abgearbeitet. Je Paket gilt Red-Green-Refactor: Testfälle zuerst schreiben und rot sehen, dann Minimum implementieren, dann refaktorisieren.

| Paket | Priorität | Inhalt (Ziel) | Betroffene Dateien (Paket) | Abhängigkeit |
|---|---|---|---|---|
| P1: Fixture, Terminmodell & ID-API | hoch | Fixture-Datei anlegen; `Termin` inkl. `als_dict`, `berechne_termin_id`, `QUELLE_STANDARD` sowie die öffentliche Signatur `parse_tagesvorschau` als leeres Gerüst (`[]`) implementieren | `aggregator/tests/fixtures/tagesvorschau_beispiel.txt` (neu), `aggregator/parser.py` (neu), `aggregator/tests/test_parser.py` (neu) | keine |
| P2: Abschnitts- und Einzeilenparser | hoch | Abschnittsüberschriften und Kategorien, Terminzeilen mit/ohne Uhrzeit und Länderkürzel, Subjekt-/Beschreibungsableitung, Vorspann ignorieren, Kontextfelder (`bezugsdatum`, `termin_datum`, `quelle`, `quelle_url`, `rohdaten_pfad`) umsetzen | `aggregator/parser.py` (geändert), `aggregator/tests/test_parser.py` (geändert) | P1 |
| P3: Mehrzeilige Einträge & Fixture-Integration | hoch | Fortsetzungszeilen zusammenführen, Leerzeilen-/Eintragsabgrenzung, `TERMINE UNTERNEHMEN OHNE ZEITANGABE`, vollständige Fixture-Erwartung (12 Termine), Determinismus und Whitespace-/CRLF-Robustheit; abschließender fokussierter Testlauf | `aggregator/parser.py` (geändert), `aggregator/tests/test_parser.py` (geändert) | P2 |

## Konflikt- und Abhängigkeitsprüfung

- **Innerhalb A2:** P1–P3 sind sequenziell; alle drei Pakete teilen `aggregator/parser.py` und `aggregator/tests/test_parser.py` (P1 zudem die Fixture). Eine Parallelvergabe an mehrere `coder` ist ausgeschlossen.
- **Keine Überschneidung mit A9:** A9 bearbeitet `aggregator/beschaffung.py`, `aggregator/moli_browser.py`, `aggregator/tagesvorschau.py`, `aggregator/live_lauf.py`, `aggregator/tests/test_beschaffung.py`, `aggregator/tests/test_tagesvorschau.py`, `aggregator/tests/test_moli_browser.py`, `aggregator/tests/test_live_lauf.py`, `.gitignore`, `wissen/projekt/technische-spec.md`, `wissen/projekt/live-pruefung.md`, `.opencode/agents/news-browser.md`. A2 fasst keine dieser Dateien an.
- **Keine Überschneidung mit A1-Bestand:** `aggregator/parser.py`, `aggregator/tests/test_parser.py` und `aggregator/tests/fixtures/tagesvorschau_beispiel.txt` existieren noch nicht; bestehende A1-Module und Fixtures unter `aggregator/tests/fixtures/boerse_stuttgart/` bleiben unverändert.
- **Spätere Nutzung:** Andere Aufgaben können `parse_tagesvorschau`/`Termin` lesen; Namens- oder Feldänderungen an der hier festgelegten API wären abzustimmen.

## Offene Punkte / Default-Annahmen

- **Q1 (Default, nicht blockierend): Bezugsdatum vs. `termin_datum` in der `termin_id`.** Die Spec nennt „Datum“ allgemein; die Planung verwendet das effektive `termin_datum`. Ohne explizit übergebenes `termin_datum` ist es identisch mit `bezugsdatum`. Bei Bedarf später zentral in `berechne_termin_id`/`parse_tagesvorschau` anpassbar.
- **Q2 (Default, nicht blockierend): Subjekt-Heuristik.** `subjekt` ist der Text vor dem ersten Komma der ersten Terminzeile; ohne Komma die gesamte erste Zeile. Für Zeilen wie das BDEW-Pressegespräch ist das Subjekt daher der vollständige erste Zeilenrest. Eine feinere Institutionsextraktion ist nicht Teil von A2.
- **Q3 (Default, nicht blockierend): Synthetische Fixture.** Da der Originaltext der Anforderung nicht im Repo liegt, gilt die hier festgelegte Fixture mit 12 erwarteten Terminen als verbindliche Prüfgrundlage für „Anzahl stimmt mit der Vorlage überein“; sie ist am echten Börse-Stuttgart-Format orientiert.

# Testfälle (TDD)

Alle Unit-Tests laufen ohne Live-Website, ohne Netzwerk und ohne Moli in `aggregator/tests/test_parser.py`. Ausführung: `python3 -m pytest aggregator/tests/test_parser.py -q` (bzw. `python3 -m pytest aggregator/tests/ -q`).

| Nr. | Paket | Testfall | Eingabe/Fixture | Erwartetes Ergebnis |
|---|---|---|---|---|
| T1 | P1 | `Termin`-Datenmodell und `als_dict()` | Konstruierter `Termin` mit allen elf Feldern, einmal mit `uhrzeit="07:00"`, einmal mit `uhrzeit=None` | `als_dict()` liefert genau die elf Spec-Schlüssel (`termin_id`, `quelle`, `bezugsdatum`, `termin_datum`, `kategorie`, `uhrzeit`, `land`, `subjekt`, `beschreibung`, `quelle_url`, `rohdaten_pfad`) mit unveränderten Werten; `None` bleibt `None`; `Termin` ist unveränderlich (frozen) |
| T2 | P1 | `berechne_termin_id` ist deterministisch und feldabhängig | Fixe Eingaben (`quelle="boerse-stuttgart"`, `termin_datum="2026-12-18"`, `kategorie="unternehmen"`, `uhrzeit="07:00"`, `subjekt="Thyssenkrupp Nucera"`, `beschreibung="Thyssenkrupp Nucera, Jahreszahlen (endgültig)"`); je ein Lauf mit geändertem Wert pro Feld; Lauf mit `uhrzeit=None` | Zwei Aufrufe mit gleichen Eingaben liefern denselben 64-stelligen Hex-String; der feste Beispielwert ist `b9ad10f8589b2ca819d98c5cfe39c5eceff53cf908d00075476d13566c14030f`; Änderung an genau einem der sechs Felder (inkl. `termin_datum` oder `uhrzeit`) ändert die ID; `uhrzeit=None` kollidiert nicht mit `"00:00"` |
| T3 | P1 | Leerer Text bzw. Text ohne Abschnitt liefert leere Liste | `parse_tagesvorschau("", date(2026, 12, 17))` und ein Text nur mit Titel-/Datumszeilen ohne erkennbare Abschnittsüberschrift | Rückgabe `[]`, keine Ausnahme |
| T4 | P2 | Alle Abschnittsüberschriften werden korrekt auf Kategorien abgebildet | Inline-Text mit Vorspann und je einer Terminzeile unter `TERMINE UNTERNEHMEN`, `TERMINE UNTERNEHMEN OHNE ZEITANGABE`, `TERMINE KONJUNKTUR`, `SONSTIGE TERMINE` | Vier `Termin`-Objekte in Dokumentreihenfolge mit `kategorie` `unternehmen`, `unternehmen`, `konjunktur`, `sonstiges`; Groß-/Kleinschreibung der Überschrift ist unerheblich |
| T5 | P2 | Einzeilige Termine: Uhrzeit, Land, Subjekt und Beschreibung | Inline-Abschnitt mit `09:30 DEU: Bundesbank, Monatsbericht` und `08:00 DEU: Ifo-Geschäftsklima 12/26` | Erster Termin: `uhrzeit="09:30"`, `land="DEU"`, `subjekt="Bundesbank"`, `beschreibung="Bundesbank, Monatsbericht"`; zweiter Termin ohne Komma: `subjekt == beschreibung == "Ifo-Geschäftsklima 12/26"` |
| T6 | P2 | Termine ohne Uhrzeit und Uhrzeit-Normalisierung | Inline-Abschnitt mit `EUR: EU-Gipfel: Treffen der Staats- und Regierungschefs` und `9:30 DEU: Bundesbank, Monatsbericht` | Erster Termin: `uhrzeit is None`, `land="EUR"`, `subjekt` = vollständiger Rest nach `EUR: `, `beschreibung` = derselbe Rest; zweiter Termin: `uhrzeit == "09:30"` (auf `HH:MM` normalisiert) |
| T7 | P2 | Kontextfelder und Defaults werden korrekt gesetzt | Je ein Aufruf: (a) nur `bezugsdatum=date(2026, 12, 17)`; (b) `quelle="test-quelle"`, `termin_datum=date(2026, 12, 18)`, `quelle_url="https://example.test/artikel"`, `rohdaten_pfad="daten/roh/2026-12-17/artikel.txt"` auf Inline-Text mit einem Termin | (a) `quelle == "boerse-stuttgart"`, `bezugsdatum == "2026-12-17"`, `termin_datum == "2026-12-17"`, `quelle_url is None`, `rohdaten_pfad is None`; (b) `quelle == "test-quelle"`, `bezugsdatum == "2026-12-17"`, `termin_datum == "2026-12-18"`, `quelle_url == "https://example.test/artikel"`, `rohdaten_pfad == "daten/roh/2026-12-17/artikel.txt"`; alle Termine desselben Aufrufs erhalten dieselben Kontextwerte |
| T8 | P2 | Vorspann und Titelzeilen vor dem ersten Abschnitt werden ignoriert | Inline-Text mit `Nachricht - Börse Stuttgart`, Datumszeile, `# TAGESVORSCHAU: …`, `(dpa-AFX) FRANKFURT …` und erst danach `TERMINE UNTERNEHMEN` mit einem Termin | Genau ein `Termin`; kein Termin aus den Vorspannzeilen; dessen `beschreibung` entspricht nur der Terminzeile |
| T9 | P3 | Mehrzeilige Einträge (BDEW und `Titel:`-Fortsetzung) werden als je ein Termin zusammengeführt | Fixture `tagesvorschau_beispiel.txt` (oder identischer Inline-Ausschnitt) | Abschnitt `sonstiges` enthält genau drei Termine (10, 11, 12); BDEW-Eintrag hat `beschreibung == "Hybrid-Pressegespräch … Entwicklungen und zu einem energiepolitischen Ausblick auf das Jahr 2027"` und `subjekt` = erster Zeilenrest vor dem ersten Komma; Bundesbank-Eintrag enthält `Titel: «Eine Kapitalrente … Modellszenarien»` in der `beschreibung`; weder `und zu …` noch `Titel: …` erzeugt einen eigenen Termin |
| T10 | P3 | Leerzeilen und direkt aufeinanderfolgende Terminzeilen trennen Einträge sauber | Inline-Text: zwei Termine ohne Leerzeile untereinander, danach Leerzeile und ein Termin ohne Uhrzeit (`EUR: …`), danach erneut Leerzeile und ein weiterer Termin | Genau vier getrennte `Termin`-Objekte; keine Fortsetzungszeilen werden fälschlich angehängt; der `EUR`-Termin hat `uhrzeit is None` und ist ein eigener Eintrag |
| T11 | P3 | Vollständige Fixture: Anzahl, Kategorien, Reihenfolge und alle Objekte stimmen mit der Vorlage überein | `parse_tagesvorschau(fixture_text, bezugsdatum=date(2026, 12, 17), quelle="boerse-stuttgart", termin_datum=date(2026, 12, 18), quelle_url="https://www.boerse-stuttgart.de/de-de/nachrichten/detail/tagesvorschau-termine-am-18-dezember-2026", rohdaten_pfad="daten/roh/2026-12-17/artikel.txt")` | Genau 12 `Termin`-Objekte in der Reihenfolge der Tabelle „Erwartete Termine für die Fixture“; jeder `als_dict()` entspricht exakt Tabelle und gemeinsamem Kontext (inkl. `uhrzeit` `None` bei Nr. 4, 5, 9, 12); Zählung `unternehmen=5`, `konjunktur=4`, `sonstiges=3`; 8 Termine mit Uhrzeit, 4 ohne; jede `termin_id` ist 64-stelliger Hex-String und gleich `berechne_termin_id(...)`; Termin 1 hat `termin_id == "b9ad10f8589b2ca819d98c5cfe39c5eceff53cf908d00075476d13566c14030f"` |
| T12 | P3 | Deterministischer Parser: wiederholter Aufruf liefert identische Daten | Zweimaliger Aufruf von `parse_tagesvorschau` auf der Fixture mit identischem Kontext; zusätzlich Aufruf mit anderem `termin_datum` | Beide Läufe liefern identische Listen von `als_dict()`-Ergebnissen (inkl. `termin_id`); der Lauf mit abweichendem `termin_datum` hat ein geändertes `termin_datum` in allen Terminen und andere `termin_id`-Werte; keine geteilten veränderlichen Zustände |
| T13 | P3 | Whitespace-, CRLF- und Leerzeilen-Robustheit | Fixture-Text mit `\r\n`-Zeilenenden, führenden/abschließenden Leerzeichen, Tabulatoren innerhalb von Zeilen und mehreren aufeinanderfolgenden Leerzeilen zwischen Abschnitten/Einträgen | Ergebnis entspricht nach `als_dict()` exakt dem Fixture-Ergebnis aus T11 (gleiche 12 Termine, normalisierte Beschreibungen mit einzelnen Leerzeichen, keine leeren Fortsetzungen) |

**Szenario für `tester` (Moli-Browser):** entfällt — A2 ist eine reine, deterministische Unit-Test-Aufgabe ohne UI, Browser oder Netzwerk. Der `tester` führt die fokussierten Parser-Tests aus.

# Kontext

- User Story: [us-02-termine-strukturieren](/projekt/user-stories/us-02-termine-strukturieren.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/parser.py`, Datenmodell `Termin`, Test-Fixture aus dem Anforderungsbeispiel.

# Betroffene Dateien

**Neu (A2):**

- `aggregator/parser.py` (öffentliche API: `QUELLE_STANDARD`, `Termin`, `berechne_termin_id`, `parse_tagesvorschau`)
- `aggregator/tests/test_parser.py` (Unit-Tests T1–T13)
- `aggregator/tests/fixtures/tagesvorschau_beispiel.txt` (Fixture-Text mit 12 erwarteten Terminen gemäß Abschnitt „Fixture-Text“)

**Nicht geändert:**

- Keine bestehenden Code-, Konfigurations-, Doku- oder Fixture-Dateien.
- Insbesondere keine Überschneidung mit den A9-Dateien (`aggregator/beschaffung.py`, `aggregator/moli_browser.py`, `aggregator/tagesvorschau.py`, `aggregator/live_lauf.py`, `aggregator/tests/test_beschaffung.py`, `aggregator/tests/test_tagesvorschau.py`, `aggregator/tests/test_moli_browser.py`, `aggregator/tests/test_live_lauf.py`, `.gitignore`, `wissen/projekt/technische-spec.md`, `wissen/projekt/live-pruefung.md`, `.opencode/agents/news-browser.md`).
- Keine neuen Abhängigkeiten (nur Python-Standardbibliothek).

# Ergebnisse

## 2026-12-17 — planner

- **Ergebnis:** TDD-Plan mit drei sequenziellen Paketen (P1 Fixture/Terminmodell & ID-API, P2 Abschnitts- und Einzeilenparser, P3 Mehrzeilige Einträge & Fixture-Integration), Testfällen T1–T13, öffentlicher API (`QUELLE_STANDARD`, `Termin`, `berechne_termin_id`, `parse_tagesvorschau`) und Fixture-Erwartung (12 Termine) erstellt.
- **Befunde:** Originaltext der Anforderung liegt nicht im Repo; Fixture synthetisch am echten Börse-Stuttgart-Tagesvorschauformat (`termine.md`, `dienstag.txt`, `mittwoch.txt`) ausgerichtet. Keine Dateiüberschneidung mit A9.
- **Offene Punkte:** Default-Annahmen Q1–Q3 dokumentiert (`termin_datum` in der `termin_id`, Subjekt-Heuristik am ersten Komma, synthetische Fixture mit 12 erwarteten Terminen).
- **Belege:** Abschnitte „Planung (TDD)“, „Testfälle (TDD)“ und „Betroffene Dateien“ in dieser Datei.

## 2026-12-17 — coder

- **Ergebnis:** Pakete P1–P3 nach TDD umgesetzt. Neu angelegt: `aggregator/parser.py` (API `QUELLE_STANDARD`, `Termin` frozen mit `als_dict`, `berechne_termin_id`, `parse_tagesvorschau`), `aggregator/tests/test_parser.py` (T1–T13) und `aggregator/tests/fixtures/tagesvorschau_beispiel.txt` (12 erwartete Termine). Keine bestehenden Dateien geändert, nur Python-Standardbibliothek.
- **Konsequenz:** Tagesvorschau-Text wird deterministisch in strukturierte `Termin`-Objekte zerlegt (Abschnitte, Einzeilen-, Mehrzeilen- und Einträge ohne Uhrzeit, Kontextfelder, CRLF-/Whitespace-Robustheit); Parser ist für Folgeaufgaben nutzbar.
- **Belege:** `python3 -m pytest aggregator/tests/test_parser.py -q` → 13 passed; `python3 -m pytest aggregator/tests/ -q` → 65 passed.
## 2026-12-17 — tester
- **Ergebnis:** Fokussierte TDD-Tests `python3 -m pytest aggregator/tests/test_parser.py -q` → 13 passed (T1–T13). Nachbartests ohne fremde Collection-Fehler (`test_writer.py`, `test_browser.py` aus laufenden A4/A5-Arbeitsständen ausgeschlossen) → 81 passed; Kern-Nachbarn `test_parser.py`, `test_tagesvorschau.py`, `test_beschaffung.py` → 32 passed.
- **Stichprobe Fixture:** 12 Termine, Kategorien `unternehmen=5`, `konjunktur=4`, `sonstiges=3`, 8 mit / 4 ohne Uhrzeit; BDEW-Eintrag als ein Termin mit zweizeiliger Beschreibung, Bundesbank-Titel integriert; EU-Gipfel ohne Uhrzeit als eigener Termin; `termin_id` 64-stelliger Hex-String, Termin 1 = `b9ad10f8589b2ca819d98c5cfe39c5eceff53cf908d00075476d13566c14030f`; wiederholter Aufruf liefert identische `als_dict()`-Daten.
- **Befunde:** Keine Fehler in A2. `python3 -m pytest aggregator/tests/ -q` bricht derzeit bei der Collection an `test_writer.py` (`ModuleNotFoundError: No module named 'aggregator.writer'`) und `test_browser.py` (`ImportError: erkenne_blockade`) ab — verursacht durch uncommittete Dateien anderer Aufgaben, nicht durch A2. Moli-/Browser-Szenario entfällt laut Planung.
- **Belege:** Pytest-Ausgaben (13 passed; 81 passed ohne fremde Collection-Fehler; 32 passed Kern-Nachbarn) und Python-Stichprobenlauf gegen `aggregator/tests/fixtures/tagesvorschau_beispiel.txt`.

## 2026-12-17 — documenter

- **Ergebnis:** Aufgabe dokumentiert und OKF gepflegt. Gesicherter Ist-Stand: `aggregator/parser.py`, `aggregator/tests/test_parser.py` (13 Tests) und `aggregator/tests/fixtures/tagesvorschau_beispiel.txt`; `python3 -m pytest aggregator/tests/test_parser.py -q` → 13 passed. Feature [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md) und [features.md](/features.md) weisen A2 als zur Abnahme aus (A1 zur Abnahme, A3/A4 offen); [aufgaben/index.md](/aufgaben/index.md) führt A2 unter „Laufende Aufgaben“; [log.md](/log.md) und [Entscheidungslog](/entscheidungen/log.md) ergänzt (Q1–Q3).
- **Befunde:** In dieser Datei liegt kein eigener `reviewer`-Abschnitt vor; der Tagesplan führt Schritt 11 „Review A2“ als erledigt („Review abgeschlossen“), der `tester` meldet keine Fehler in A2. Der Gesamtlauf `python3 -m pytest aggregator/tests/ -q` scheitert weiterhin an Collection-Fehlern fremder Arbeitsstände (`test_writer.py`, `test_browser.py`), nicht an A2.
- **Offene Punkte:** Default-Annahmen Q1–Q3 (effektives `termin_datum` in der `termin_id`, Subjekt-Heuristik am ersten Komma, synthetische Fixture mit 12 Terminen als Prüfgrundlage) sind im Entscheidungslog festgehalten und bleiben bis zur Projektleitungs-Antwort gültig. Status-/Phasenwechsel (`zur Abnahme`, Phase 9 Abnahme) und Commit/Push liegen beim Projektmanager.
- **Belege:** `python3 -m pytest aggregator/tests/test_parser.py -q` → 13 passed (eigener Lauf); Einträge planner/coder/tester in dieser Datei; [Entscheidungslog 2026-12-17 zu A2-Q1–Q3](/entscheidungen/log.md); [Projekt-Log 2026-12-17](/log.md).
