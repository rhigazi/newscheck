---
type: Task
title: 'A4: Informationen tagesgenau in Wochendateien ablegen'
description: Der Aggregator schreibt die gefundenen Termine und Ergebnisse kalendertagsbezogen
  und idempotent in die Wochendateien montag.txt bis samstag.txt.
task_status: zur Abnahme
phase: 9 Abnahme
aktuell: ""
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-04-wochendateien-befuellen.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass die gefundenen Informationen passend zum Kalendertag in `montag.txt` bis `samstag.txt` geschrieben werden, damit die bestehende Analyse-Pipeline sie später als Rohdatenbasis weiterverarbeiten kann.

# Akzeptanzkriterien

- Die Zieldatei wird nach dem Kalendertag des Termins bestimmt; Samstag und Sonntag fallen auf `samstag.txt` zurück.
- Jeder Termin wird als maschinenfreundlicher Klartextblock mit Datum, Kategorie, Termin, Ergebnis, Status und Quellen geschrieben.
- Vor dem ersten Schreiben wird der Altbestand gemäß dokumentierter Entscheidung gesichert/archiviert; der Lauf bricht bei Schreibfehlern sicher ab.
- Ein erneuter Lauf mit derselben `lauf_id` erzeugt keine doppelten Einträge (Idempotenz über Laufmarker).
- Schreibvorgänge sind atomar und gegen parallele Läufe abgesichert.

# Planung (TDD)

## Leitentscheidungen

- **Eigenständigkeit:** `aggregator/writer.py` ist ein neues, eigenständiges Modul und importiert ausschließlich die Python-Standardbibliothek (`collections.abc`, `dataclasses`, `datetime`, `fcntl`, `os`, `pathlib`, `re`, `tempfile`, `typing`). Es gibt keine Imports aus A1 (`aggregator/tagesvorschau.py`), A2 (`aggregator/parser.py`) oder A3 (`aggregator/recherche.py`) und keine Kopplung an deren noch nicht fertige Datenklassen. Kein CLI, kein Netzwerk, kein Moli.
- **Tolerante Datenannahme:** Termine und Rechercheergebnisse werden als `Mapping` oder als Objekt/Dataclass mit Attributen akzeptiert. Ein Helfer `_feld(obj, name, default=None)` liest beides (Mapping-Key bzw. `getattr`). Fehlende Felder, `None` und leere Strings werden mit dokumentierten Defaults behandelt; ein fehlendes oder nicht zuordenbares Rechercheergebnis führt zu `Status: kein_ergebnis`.
- **Datenmodell gemäß technischer Spec:**
  - Termin: `termin_id`, `quelle`, `bezugsdatum`, `termin_datum`, `kategorie`, `uhrzeit`, `land`, `subjekt`, `beschreibung`.
  - RechercheErgebnis: `termin_id`, `status`, `ergebnis`, `quellen` (Liste von `{url, titel, abgerufen_am}`), `konfidenz`, `hinweis`. Zuordnung über `termin_id`; `ergebnisse` darf als `Mapping[termin_id, Ergebnis]` oder als Iterable von Ergebnissen übergeben werden.
- **Kalendertag-Mapping:** `wochendatei_fuer(datum, bezugsdatum)` akzeptiert `date`, `datetime` oder ISO-String (`YYYY-MM-DD`). Montag→`montag.txt`, Dienstag→`dienstag.txt`, Mittwoch→`mittwoch.txt`, Donnerstag→`donnerstag.txt`, Freitag→`freitag.txt`, Samstag und Sonntag→`samstag.txt`. Fehlt das Terminsdatum (`None`, leer, unparsebar), gilt das `bezugsdatum` des Laufs.
- **Blockformat:** Pro Kalendertag und Lauf genau ein Block; Abschnitte stehen immer in fester Reihenfolge `[TERMINE UNTERNEHMEN]`, `[TERMINE KONJUNKTUR]`, `[SONSTIGE TERMINE]`, auch wenn ein Abschnitt leer ist. Innerhalb eines Abschnitts bleibt die Eingabereihenfolge der Termine erhalten; unbekannte oder fehlende `kategorie` fällt auf `sonstiges`. Pro Termin genau fünf Zeilen: `Termin:`, `Beschreibung:`, `Ergebnis:`, `Status:`, `Quellen:`. Header und Footer enthalten `lauf=<lauf_id>` exakt.
- **Normalisierung:** Alle Feldwerte werden auf eine Zeile normalisiert (Zeilenumbrüche und mehrfacher Leerraum werden zu einem Leerzeichen), Umlaute und Sonderzeichen bleiben unverändert in UTF-8. Fehlende Werte für `uhrzeit`, `land`, `subjekt`, `beschreibung` und leere Quellen werden als `-` ausgegeben; ein leeres `ergebnis` (z. B. bei `nicht_gefunden`) ergibt die Zeile `Ergebnis:` ohne Text. `status` fehlt/leer → `kein_ergebnis`; `quelle` fehlt/leer → `unbekannt` (Default-Parameter ist `boerse-stuttgart`). Quellen werden als `url (abgerufen <ISO>)` formatiert, mehrere durch `; ` getrennt; fehlt `abgerufen_am`, nur `url`; keine Quellen → `Quellen: -`.
- **Idempotenz über Laufmarker:** Vor dem Schreiben wird unter Lock geprüft, ob die exakte Footerzeile `===== ENDE NEWSCHECK-AGGREGAT | lauf=<lauf_id> =====` oder eine Headerzeile mit exaktem `| lauf=<lauf_id> =====` bereits in der Zieldatei steht. Vergleich als ganze Zeile bzw. exaktes Token, damit `L1` nicht fälschlich auf `L10` passt. Ist der Marker vorhanden, wird weder geschrieben noch archiviert; die Datei bleibt byte-identisch und erscheint in `uebersprungen`. Eine andere `lauf_id` hängt einen weiteren Block an.
- **Altbestand:** Als Altbestand gilt eine existierende Zieldatei mit nicht-leerem (nicht nur Whitespace-)Inhalt, die noch keinen `NEWSCHECK-AGGREGAT`-Marker enthält. Vor dem ersten Schreiben wird der Originalinhalt byte-genau und atomar nach `daten/archiv/wochendateien/<lauf_id>/<dateiname>` archiviert (`lauf_id` für Pfade sicher bereinigt); danach besteht die Zieldatei nur aus dem neuen Block. Enthält die Datei bereits einen Aggregat-Marker, wird angehängt (ein Leerzeilentrenner zwischen Blöcken) und nie erneut archiviert. Eine fehlende oder leere Datei wird ohne Archivierung beschrieben.
- **Atomarität & Lock:** Je Zieldatei wird unter `daten/locks/wochendateien/<dateiname>.lock` per `fcntl.flock(LOCK_EX)` ein exklusives Lock gehalten, das die gesamte Sequenz Lesen → Markerprüfung → ggf. Archivieren → Schreiben umschließt. Bei mehreren Zieldateien werden die Locks in sortierter Dateinamen-Reihenfolge erworben (Deadlock-Vermeidung). Geschrieben wird über eine Temp-Datei im selben Verzeichnis (`tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp")`) mit `flush`, `os.fsync` und `os.replace`. Bei Fehlern wird die Temp-Datei entfernt, die Zieldatei bleibt unverändert und es wird `SchreibFehler` (mit Originalursache) ausgelöst.
- **Validierung und leere Terminliste:** `lauf_id` muss nicht leer sein, `bezugsdatum` parsebar; alle Blöcke werden vor dem ersten Schreibvorgang gerendert. Eine leere Terminliste erzeugt keine Dateien, keine Archive und ein leeres `SchreibErgebnis`.
- **Keine weiteren Module:** `aggregator/laufbericht.py` bleibt unverändert; `SchreibErgebnis` liefert die Pfade für die spätere Verdrahtung durch A6/A8. Kein UI-/Moli-Szenario für `tester` (reine Dateilogik).

## Modul- und Funktionsschnittstellen

### `aggregator/writer.py`

- Konstanten:
  - `WOCHENDATEIEN = ("montag.txt", "dienstag.txt", "mittwoch.txt", "donnerstag.txt", "freitag.txt", "samstag.txt")`
  - `KATEGORIE_ABSCHNITTE = (("unternehmen", "[TERMINE UNTERNEHMEN]"), ("konjunktur", "[TERMINE KONJUNKTUR]"), ("sonstiges", "[SONSTIGE TERMINE]"))`
  - `ARCHIV_UNTERPFAD = Path("daten/archiv/wochendateien")`, `LOCK_UNTERPFAD = Path("daten/locks/wochendateien")`, `DEFAULT_QUELLE = "boerse-stuttgart"`.
- `class SchreibFehler(Exception)`: Schreib-/Archiv-/Lockfehler mit ursprünglicher Ausnahme als `__cause__`.
- `@dataclass(frozen=True) SchreibErgebnis`: `geschrieben: tuple[Path, ...]`, `uebersprungen: tuple[Path, ...]`, `archiviert: tuple[Path, ...]`.
- `def wochendatei_fuer(datum: date | datetime | str | None, bezugsdatum: date | datetime | str) -> str`: liefert den Dateinamen (`montag.txt` … `samstag.txt`); fehlendes/ungültiges `datum` fällt auf `bezugsdatum` zurück; auch `bezugsdatum` ungültig → `ValueError`.
- `def formatiere_block(termine: Sequence[object], ergebnisse: Mapping[str, object] | Iterable[object] | None, *, datum: date, quelle: str, lauf_id: str) -> str`: rendert einen Block inkl. Header, drei Abschnitten und Footer (endet mit `\n`). Feldzugriff tolerant; Kategorie-Normalisierung (`casefold`/Whitespace) auf `unternehmen`/`konjunktur`/`sonstiges`, sonst `sonstiges`.
- `def schreibe_wochendateien(termine: Iterable[object], ergebnisse: Mapping[str, object] | Iterable[object] | None = None, *, lauf_id: str, quelle: str = DEFAULT_QUELLE, bezugsdatum: date | datetime | str, projekt_root: Path = Path(".")) -> SchreibErgebnis`: gruppiert Termine nach Zieldatei (Datum aus `termin_datum`, sonst `bezugsdatum`), rendert je Datei einen Block und schreibt unter Lock atomar; idempotent, archiviert Altbestand einmalig, bricht bei Fehlern mit `SchreibFehler` ab.
- Interne Helfer: `_feld`, `_normalisiere_text`, `_ermittle_datum`, `_quellen_text`, `_enthaelt_laufmarker(inhalt: str, lauf_id: str) -> bool`, `_archiviere_altbestand(...)`, `_schreibe_bytes_atomar(ziel: Path, inhalt: bytes) -> None`, `_datei_locks(ziele, projekt_root)` als Contextmanager, `_sichere_lauf_id(lauf_id) -> str`.

## Umsetzungspakete (Reihenfolge, nicht parallelisierbar)

Alle Pakete ändern dieselben Dateien; sie werden **sequenziell** von `coder` abgearbeitet. Je Paket gilt Red-Green-Refactor: Testfälle zuerst schreiben und rot sehen, dann Minimum implementieren, dann refaktorisieren.

| Paket | Priorität | Inhalt (Ziel) | Betroffene Dateien (Paket) | Abhängigkeit |
|---|---|---|---|---|
| P1: Datums-Mapping & Feldzugriff | hoch | Konstanten, `wochendatei_fuer`, tolerante Feld-/Datumsnormalisierung, leere Terminliste als No-op | `aggregator/writer.py` (neu), `aggregator/tests/test_writer.py` (neu) | keine |
| P2: Blockrenderer | hoch | `formatiere_block` mit exaktem Header/Footer, drei festen Abschnitten, fünf Zeilen je Termin, Quellenformat, Sonderfällen (leeres Ergebnis, Umlaute, fehlende Werte) | `aggregator/writer.py`, `aggregator/tests/test_writer.py` | P1 |
| P3: Atomarer Writer, Lock, Idempotenz | hoch | Lok-geschützter Lese-Prüf-Schreib-Pfad, `_enthaelt_laufmarker`, Temp-Datei + `os.replace`, `SchreibFehler`, `SchreibErgebnis`, Mehrdatei-Gruppierung | `aggregator/writer.py`, `aggregator/tests/test_writer.py` | P2 |
| P4: Altbestand, Fehler- & Parallelitätstests, Laufzeitpfade | hoch | Archivierung nach `daten/archiv/wochendateien/<lauf_id>/<dateiname>` einmalig, Fehlerpfade, Thread-Serialisierung, `.gitignore` um `daten/archiv/` und `daten/locks/` ergänzen | `aggregator/writer.py`, `aggregator/tests/test_writer.py`, `.gitignore` (geändert) | P3 |

## Konflikt- und Abhängigkeitsprüfung

- **Innerhalb A4:** P1–P4 sind sequenziell und teilen `aggregator/writer.py` sowie `aggregator/tests/test_writer.py`; keine Parallelvergabe an mehrere `coder`.
- **Abgrenzung zu A2/A3/A9:** `aggregator/writer.py` importiert nichts aus `aggregator/parser.py` oder `aggregator/recherche.py`; A2/A3 können ihre Daten später ohne Anpassung des Writers übergeben. A9 arbeitet nur an Moli/Live-Tests und berührt diese Dateien nicht.
- **`.gitignore`:** Wird für die neuen Laufzeitpfade `daten/archiv/` und `daten/locks/` geändert; falls parallel eine andere Session `.gitignore` anfasst, gilt die Datei als Konflikt und ist nacheinander abzuarbeiten.

# Testfälle (TDD)

Alle Tests laufen ohne Netzwerk, ohne Moli und ohne CLI in `aggregator/tests/test_writer.py` mit `tmp_path` als `projekt_root`. Ausführung: `python3 -m pytest aggregator/tests/test_writer.py -q`.

| Nr. | Testfall | Eingabe/Fixture | Erwartetes Ergebnis |
|---|---|---|---|
| T1 | Wochentag-Mapping Montag–Freitag | `wochendatei_fuer(date(2026,12,14), date(2026,12,16))` bis `date(2026,12,18)` (Mo–Fr) | `montag.txt`, `dienstag.txt`, `mittwoch.txt`, `donnerstag.txt`, `freitag.txt` |
| T2 | Wochenend-Mapping auf `samstag.txt` | `date(2026,12,19)` (Sa) und `date(2026,12,20)` (So) | beide `samstag.txt` |
| T3 | Fehlendes Terminsdatum fällt auf Bezugsdatum zurück | Termin mit `termin_datum=None` bzw. `""`, `bezugsdatum=date(2026,12,16)` (Mittwoch) | Termin landet in `mittwoch.txt` |
| T4 | Tolerante Datumsformen | `termin_datum` als `date`, `datetime` und String `"2026-12-18"`; ungültiger String `"kaputt"` | alle gültigen Formen korrekt gemappt (Freitag); ungültiger String → Bezugsdatum; ungültiges Bezugsdatum → `ValueError` |
| T5 | Leere Terminliste ist ein No-op | `schreibe_wochendateien([], None, lauf_id="L1", bezugsdatum=date(2026,12,16), projekt_root=tmp_path)`; optional vorher Altbestand in `mittwoch.txt` | keine Wochendatei geändert/angelegt, kein Archiv, `SchreibErgebnis` mit leeren Tupeln `geschrieben`/`uebersprungen`/`archiviert` |
| T6 | Exaktes Blockformat | ein Termin (`uhrzeit="07:00"`, `land="DEU"`, `subjekt="Thyssenkrupp Nucera"`, `beschreibung="10.00 Bilanz-Pk, 8.00 Analystencall"`, `kategorie="unternehmen"`), Ergebnis `status="veroeffentlicht"`, `ergebnis="Umsatz bestätigt"`, eine Quelle `{url="https://example.test/q", abgerufen_am="2026-12-16T18:00:00+01:00"}`, `quelle="boerse-stuttgart"`, `lauf_id="L1"`, `datum=date(2026,12,16)` | `formatiere_block(...)` liefert exakt den Soll-Block unter der Tabelle (inkl. abschließendem `\n`) |
| T7 | Kategorien-Gruppierung und Fallback `sonstiges` | Termine in Reihenfolge `sonstiges`, `konjunktur`, `unternehmen`, unbekannter Kategorie `"spezial"` und ohne `kategorie` | Abschnitte in fester Reihenfolge `[TERMINE UNTERNEHMEN]`, `[TERMINE KONJUNKTUR]`, `[SONSTIGE TERMINE]`; `"spezial"` und fehlende Kategorie erscheinen unter `[SONSTIGE TERMINE]` |
| T8 | Mehrere Termine je Kategorie behalten Eingabereihenfolge | zwei Unternehmens-Termine A, B in dieser Reihenfolge | beide im Abschnitt `[TERMINE UNTERNEHMEN]` in Reihenfolge A dann B; jeder Termin genau fünf Zeilen `Termin:`, `Beschreibung:`, `Ergebnis:`, `Status:`, `Quellen:`; keine Leerzeilen innerhalb des Blocks |
| T9 | Fehlende optionale Terminfelder | Termin mit `uhrzeit=None`, `land=None`, `subjekt=""`, `beschreibung=None` | Zeile `Termin: - \| - \| -`, `Beschreibung: -`; keine `None`- oder `null`-Literale im Block |
| T10 | Leeres Ergebnis bei `nicht_gefunden` | Ergebnis `{termin_id: ..., status: "nicht_gefunden", ergebnis: "", quellen: [...]}` | Zeile `Status: nicht_gefunden` und Zeile `Ergebnis:` ohne Text (kein `-`, kein Leerzeichen am Zeilenende) |
| T11 | Quellenformat und fehlende/leere Quellen | (a) eine Quelle mit `abgerufen_am`; (b) zwei Quellen; (c) Quelle ohne `abgerufen_am`; (d) `quellen=[]`, `quellen=None`, fehlendes `quellen`-Feld | (a) `Quellen: url (abgerufen ISO)`; (b) beide durch `; ` getrennt, jede im Format `url (abgerufen ISO)`; (c) nur `url`; (d) jeweils `Quellen: -` |
| T12 | Umlaute, Sonderzeichen und Mehrzeiligkeit | `subjekt="Börse München & Söhne"`, `beschreibung="Zeile 1\nZeile 2\r\nZeile 3"`, `ergebnis="Größe: 1,5 Mrd. € – bestätigt"` | UTF-8-Erhalt: Umlaute/`€`/`&` unverändert; Zeilenumbrüche in `Beschreibung` und `Ergebnis` zu je einem Leerzeichen normalisiert; Block bleibt einzeilig pro Feld |
| T13 | Tolerante Ergebniszuordnung | `ergebnisse` einmal als `Mapping` mit `termin_id`-Schlüssel, einmal als Iterable von Dataclass-Objekten; zusätzlich Termin ohne passendes Ergebnis | Treffer liefern Status/Ergebnis/Quellen; fehlendes Ergebnis → `Status: kein_ergebnis`, `Ergebnis:`, `Quellen: -`; keine Ausnahme bei gemischten Mapping-/Dataclass-Feldern |
| T14 | Idempotenz bei gleicher `lauf_id` | zweimal `schreibe_wochendateien` mit identischem Termin, `lauf_id="L1"`, gleichem `projekt_root` | erster Lauf: `geschrieben` enthält `montag.txt`; zweiter Lauf: `geschrieben` leer, `uebersprungen` enthält `montag.txt`; Dateiinhalt byte-identisch, nur ein Block, `archiviert` leer |
| T15 | Neue `lauf_id` schreibt erneut; keine Substring-Kollision | Datei mit Block `lauf=L10`; Lauf mit `lauf_id="L1"` | neuer Block `lauf=L1` wird angehängt; beide Blöcke vorhanden; umgekehrt erkennt `L1` den `L10`-Marker nicht als eigenen Marker |
| T16 | Atomares Schreiben und Fehler ohne Teil-Schreiben | (a) normaler Schreibvorgang; (b) `os.replace` per Monkeypatch wirft `OSError("Schreibfehler")`; (c) Schreibfehler in Temp-Datei (Monkeypatch auf `os.fsync`) | (a) Zieldatei korrekt, keine `.tmp`-Dateien im Zielverzeichnis; (b) `SchreibFehler` wird ausgelöst, Zieldatei byte-identisch zum vorherigen Inhalt, keine `.tmp`-Datei zurück; (c) gleiches Verhalten |
| T17 | Parallele Läufe werden per Lock serialisiert | zwei Threads starten über `threading.Barrier` gleichzeitig; je 5 Läufe mit `lauf_id="T1-0"…"T1-4"` bzw. `"T2-0"…"T2-4"` gegen denselben Termin/dieselbe Zieldatei | nach `join`: alle 10 Blöcke genau einmal vorhanden, keine verlorenen/doppelten Blöcke, jede Blockstruktur vollständig (Header/Footer nicht ineinander verschachtelt), Datei endet mit Footer |
| T18 | Altbestand wird vor dem ersten Schreiben archiviert | `montag.txt` mit Altbestand `"alter Bestand\nZeile 2\n"` (UTF-8), Lauf `lauf_id="L7"` schreibt einen Montagstermin | Archiv `daten/archiv/wochendateien/L7/montag.txt` existiert mit byte-genauem Originalinhalt; Zieldatei enthält ausschließlich den neuen Block (kein Altbestand); `archiviert` enthält den Archivpfad |
| T19 | Mehrfaches Schreiben archiviert nicht erneut | wie T18, danach zweiter Lauf mit `lauf_id="L8"` (gleicher Termin/datumsgleiche Datei) sowie dritter Lauf mit `lauf_id="L8"` | zweiter Lauf archiviert nicht (`archiviert` leer), hängt Block an, Datei enthält zwei Blöcke; dritter Lauf wird übersprungen; Archiv aus T18 bleibt unverändert, kein weiteres Archivverzeichnis; neue/leere Datei ohne Altbestand erzeugt kein Archiv |
| T20 | Archivfehler bricht vor dem Schreiben ab | Altbestand in `montag.txt`; Archivierung lässt sich per Monkeypatch (`os.replace`/Schreibfehler im Archivpfad) zum Scheitern bringen | `SchreibFehler` wird ausgelöst; Zieldatei bleibt byte-identisch mit Altbestand; keine Temp-Datei; kein neuer Block |
| T21 | Ein Lauf verteilt Termine auf mehrere Wochendateien | Termine am Montag, Dienstag und Sonntag (Bezugsdatum Mittwoch), `lauf_id="L9"` | `montag.txt`, `dienstag.txt`, `samstag.txt` je mit eigenem Block (Header-Datum = Terminsdatum, Footer `lauf=L9`); `geschrieben` enthält alle drei Pfade; keine weiteren Wochendateien angelegt |
| T22 | Fehlende/leere `quelle` im Header | `schreibe_wochendateien` mit `quelle=""` bzw. fehlendem `quelle` | Header enthält `unbekannt` (bei leerem Wert) bzw. `boerse-stuttgart` (Default), Block bleibt syntaktisch gültig |

Soll-Block für T6 (exakt, UTF-8, `\n` am Ende):

```text
===== NEWSCHECK-AGGREGAT | 2026-12-16 | boerse-stuttgart | lauf=L1 =====
[TERMINE UNTERNEHMEN]
Termin: 07:00 | DEU | Thyssenkrupp Nucera
Beschreibung: 10.00 Bilanz-Pk, 8.00 Analystencall
Ergebnis: Umsatz bestätigt
Status: veroeffentlicht
Quellen: https://example.test/q (abgerufen 2026-12-16T18:00:00+01:00)
[TERMINE KONJUNKTUR]
[SONSTIGE TERMINE]
===== ENDE NEWSCHECK-AGGREGAT | lauf=L1 =====
```

# Kontext

- User Story: [us-04-wochendateien-befuellen](/projekt/user-stories/us-04-wochendateien-befuellen.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): `aggregator/writer.py`, Blockformat, Mapping-Regeln, bestehender Altcode-Fallback Sonntag→`samstag.txt`.

# Betroffene Dateien

- `aggregator/writer.py` (neu)
- `aggregator/tests/test_writer.py` (neu)
- `.gitignore` (geändert: Laufzeitpfade `daten/archiv/` und `daten/locks/`)

# Ergebnisse

## 2026-12-17 — planner

- **Ergebnis:** TDD-Feinplanung eingetragen: 22 Testfälle T1–T22, vier sequenzielle Umsetzungspakete P1–P4 (Datums-Mapping & Feldzugriff, Blockrenderer, atomarer Writer/Lock/Idempotenz, Altbestand/Fehler- & Parallelitätstests/Laufzeitpfade), Modul- und Funktionsschnittstellen in `aggregator/writer.py` sowie Konflikt- und Abhängigkeitsprüfung. Aufgabe auf `geplant` gesetzt.
- **Befunde:** `aggregator/writer.py` ist eigenständig und importiert nur die Standardbibliothek (keine Imports aus A1–A3); Pakete P1–P4 teilen dieselben Dateien und sind sequenziell abzuarbeiten; `.gitignore` wird um `daten/archiv/` und `daten/locks/` ergänzt (möglicher Konflikt mit parallelen Sessions).
- **Offene Punkte:** Keine; Umsetzung erst nach `freigabe: true` und Wellen-Gate.
- **Belege:** Abschnitte „Planung (TDD)“, „Testfälle (TDD)“ und „Betroffene Dateien“ in dieser Datei.

## 2026-12-17 — coder (R0)

- **Ergebnis:** P1–P4 umgesetzt. Neu: `aggregator/writer.py` (nur Standardbibliothek, eigenständig ohne Imports aus A1–A3) und `aggregator/tests/test_writer.py`. Enthalten: Mapping Mo–Fr sowie So+Sa → `samstag.txt` mit Bezugsdatum-Fallback, exaktes Blockformat laut Spec, Idempotenz über Laufmarker, Archivierung des Altbestands unter `daten/archiv/wochendateien/<lauf_id>/<dateiname>`, atomares Schreiben (Temp-Datei + `fsync` + `os.replace`), Lock über `fcntl.flock` unter `daten/locks/wochendateien/` und `SchreibFehler`. `.gitignore` um `daten/archiv/` und `daten/locks/` ergänzt.
- **Befunde:** 27 Tests in `aggregator/tests/test_writer.py` grün; Nachbartests `test_laufbericht.py` und `test_beschaffung.py` grün (zusammen 33 passed).
- **Offene Punkte:** Review ausstehend.
- **Belege:** `aggregator/writer.py`, `aggregator/tests/test_writer.py`, `.gitignore`; Testlauf `python3 -m pytest aggregator/tests/test_writer.py -q`; Commit/Push durch den PM im Anschluss, Aufgabe zur Abnahme.

## 2026-12-17 — reviewer (R0)

- **Ergebnis:** Review ohne kritische Befunde; Umsetzung ist im Kern freigabefähig.
- **Befunde:** Mittlere/niedrige Hinweise: fehlende Leerzeilentrennung zwischen mehreren Blöcken desselben Laufs für eine Datei (z. B. Sa+So), fehlende `lauf_id`-Validierung, T15 nicht in beide Richtungen geprüft, Zeilenlängen.
- **Offene Punkte:** Nachbesserung durch `coder` in R1.
- **Belege:** Review-Bericht des `reviewer` (R0).

## 2026-12-17 — coder (R1)

- **Ergebnis:** Alle Review-Befunde umgesetzt: `lauf_id` wird validiert und gestrimmt, mehrere Blöcke für dieselbe Datei werden mit `"\n\n"` getrennt, T15 in der Gegenrichtung korrigiert, Zeilenlängen bereinigt.
- **Befunde:** 41 passed inkl. Nachbartests.
- **Offene Punkte:** Nachprüfung durch `reviewer` und Testlauf durch `tester`.
- **Belege:** `aggregator/writer.py`, `aggregator/tests/test_writer.py`, `.gitignore`; Testlauf `python3 -m pytest` (41 passed); Commit/Push durch den PM im Anschluss, Aufgabe zur Abnahme.

## 2026-12-17 — reviewer (R1)

- **Ergebnis:** Nachprüfung: alle Befunde aus R0 behoben, keine neuen kritischen Befunde; 41 passed bestätigt.
- **Befunde:** Optionaler, nicht blockierender Rest-Hinweis: Unicode-Zeilentrenner werden nicht als Zeilenumbruch normalisiert. `.browser-profile/` in `.gitignore` stammt aus einer fremden Session und gehört nicht zu A4.
- **Offene Punkte:** Keine blockierenden Punkte.
- **Belege:** Review-Bericht des `reviewer` (R1).

## 2026-12-17 — tester

- **Ergebnis:** `python3 -m pytest aggregator/tests/test_writer.py -q` → 35 passed (T1–T22 vollständig abgedeckt); Nachbartests `test_laufbericht.py` + `test_beschaffung.py` → 6 passed. Zusätzlich 7/7 unabhängige Szenarien in `/tmp` bestanden (Mapping, gemischter Lauf inkl. Sa+So, Idempotenz/Archivierung, Schreibfehler ohne Temp-Reste, 8 parallele Threads, Sonderzeichen/Defaults).
- **Befunde:** Keine Fehler. Moli-/UI-Szenario entfällt, da reine Dateilogik.
- **Offene Punkte:** Keine; Aufgabe zur Abnahme (Phase 9 Abnahme), Commit/Push durch den PM im Anschluss.
- **Belege:** Pytest-Ausgaben (`test_writer.py` 35 passed; Nachbartests 6 passed) und Szenario-Läufe in `/tmp`; Abschnitt „Testfälle (TDD)“ in dieser Datei.
