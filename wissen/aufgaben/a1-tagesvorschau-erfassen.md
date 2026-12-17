---
type: Task
title: 'A1: Tagesvorschau auf Börse Stuttgart finden und Artikel extrahieren'
description: Der Aggregator findet täglich den passenden TAGESVORSCHAU-Artikel auf
  der Börse-Stuttgart-Übersicht und extrahiert den vollständigen Artikeltext.
task_status: zur Abnahme
phase: 9 Abnahme
aktuell: ""
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-01-tagesvorschau-erfassen.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass der Aggregator täglich die Börse-Stuttgart-Nachrichtenübersicht besucht, den passenden `TAGESVORSCHAU:`-Artikel findet und dessen Inhalt ausliest, damit die Termine des Tages systematisch und ohne manuelle Suche erfasst werden.

# Akzeptanzkriterien

- Die Übersicht `https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/` wird über den agentischen Browser-Worker geladen.
- Die Suche findet Artikel mit `TAGESVORSCHAU:` und wählt den Eintrag passend zum Bezugsdatum (Standard: Vortag) aus; die Artikel-URL wird dokumentiert.
- Der Artikeltext wird vollständig extrahiert und als Beleg unter `daten/roh/<datum>/` gespeichert.
- Eine Blockade/Cloudflare-Seite wird als `blockiert` erkannt und mit Screenshot belegt; der Lauf bricht sauber ab.
- Der Laufbericht enthält Artikel-URL, Abrufzeitpunkt und Belegpfade.

# Planung (TDD)

## Leitentscheidungen

- **Eigenständigkeit:** `aggregator/` existiert noch nicht und A5/A6/A8 sind nicht freigegeben. A1 legt nur die Quellen-Domänenlogik, eine schmale injizierbare Browser-Schnittstelle, einen Fixture-Adapter für Tests und einen abgegrenzten Live-Stub an. Die echte Moli-Anbindung (A5) und die CLI/Verdrahtung (A6) bleiben außen vor.
- **Schmale Browser-Schnittstelle:** Ein `Browser`-Protocol (`aggregator/beschaffung.py`) mit den Operationen `lade(url) -> Seitenabruf`, `screenshot() -> bytes`, `schliesse()`. Die Orchestrierung nimmt den Browser, eine injizierbare Uhr (`Callable[[], datetime]`) sowie Wurzelpfade als Parameter entgegen. Kein globaler Zustand, kein Netzwerkzugriff in A1-Code.
- **Kein Fallback auf rohes HTTP:** Der einzige Live-Adapter ist ein Stub (`MoliBrowser`), der `NotImplementedError` wirft („Moli-Adapter wird in A5/A6 verdrahtet“). Es wird kein `requests`/`curl`-Rückfallpfad implementiert.
- **Abhängigkeiten:** Nur Python-Standardbibliothek (`zoneinfo`, `dataclasses`, `datetime`, `pathlib`, `json`, `urllib.parse`, `html`, `typing`) plus vorhandenes `beautifulsoup4` (Parser `html.parser`, kein `lxml`). Keine neuen Pakete.
- **Bezugsdatum:** Standard ist der kalendertägliche Vortag in `Europe/Berlin` (`datetime.now(ZoneInfo("Europe/Berlin")) - timedelta(days=1)`). Wochenend-/Feiertagslogik ist nicht Teil von A1; ein abweichendes Bezugsdatum ist explizit übergebbar.
- **Zeitstempel:** Alle Zeitpunkte werden als ISO-8601 mit Zeitzone (`+01:00`/`+02:00`) über die injizierte Uhr erzeugt. Tests nutzen eine feste Uhr.
- **Belegablage:** Relativ zum Projektroot:
  - `daten/roh/<bezugsdatum>/uebersicht.html`
  - `daten/roh/<bezugsdatum>/artikel.html`
  - `daten/roh/<bezugsdatum>/artikel.txt` (vollständiger extrahierter Text, UTF-8)
  - `daten/roh/<bezugsdatum>/blockade_uebersicht.png` bzw. `blockade_artikel.png` (Screenshot als PNG-Bytes aus `Browser.screenshot()`)
  - `daten/laeufe/<bezugsdatum>/lauf.json` (Laufbericht, schema-kompatibel zur technischen Spec)
- **Statuswerte A1:** `erfolg`, `blockiert`, `fehler`, `nicht_gefunden`. „Kein passender Artikel“ wird exakt als `status: nicht_gefunden` (ohne `fehler_code`) mit verständlicher `fehler`-Meldung (Bezugsdatum genannt) geführt, nicht als stille Ausnahme. Zusätzliche `fehler_code`-Werte für Blockaden: `http_403`, `http_429`, `http_503`, `cloudflare_marker`, `captcha_marker`, `leerer_inhalt`, `abruf_fehler`. **Offener Doku-Punkt:** Die technische Spec nennt `nicht_gefunden` bisher nicht unter den Laufbericht-Statuswerten; Ergänzung in Spec/Entscheidungslog durch PM/Master vorgesehen.
- **Abstraktion:** Die Börse-Stuttgart-Spezifika (Übersicht-URL, Link/Datum-Selektoren, Artikelcontainer) liegen ausschließlich in `aggregator/quellen/boerse_stuttgart.py`. Die Orchestrierung `aggregator/tagesvorschau.py` kennt nur Adapterfunktionen und ein generisches Ergebnis; ein Einzelfall-Fix auf konkrete Titel, Personen oder Datumsstände unterbleibt.

## Modul- und Funktionsschnittstellen

### `aggregator/beschaffung.py`

- `@dataclass(frozen=True) Seitenabruf`: `url: str`, `html: str`, `status_code: int`, `abgerufen_am: datetime`.
- `class AbrufFehler(Exception)`: Transport-/Navigationsfehler (nicht HTTP-Status).
- `class Browser(Protocol)`:
  - `lade(url: str) -> Seitenabruf` (liefert auch bei HTTP 403/429/503 einen `Seitenabruf`; wirft nur `AbrufFehler`)
  - `screenshot() -> bytes` (PNG-Bytes der aktuellen Seite; Fehler dürfen als `AbrufFehler` kommen)
  - `schliesse() -> None`
- `class FixtureBrowser`: deterministischer Testadapter; nimmt `dict[str, Seitenabruf]` (oder Fixture-Ordner + Statuszuordnung), protokolliert geladene URLs, liefert konfigurierte Screenshot-Bytes (Default: kleines gültiges PNG-Signaturbyte-Sample).
- `class MoliBrowser`: Stub, wirft in `lade`/`screenshot` `NotImplementedError` mit Verweis auf A5/A6; wird von A5/A6 durch einen echten Adapter ersetzt.
- `def uhr_jetzt() -> datetime`: Default-Uhr in `Europe/Berlin` (injizierbar in Orchestrierung).

### `aggregator/quellen/boerse_stuttgart.py`

- Konstanten: `QUELLE_ID = "boerse-stuttgart"`, `UEBERSICHT_URL = "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/"`, `TITEL_PRAEFIX = "TAGESVORSCHAU:"`.
- `@dataclass(frozen=True) TagesvorschauEintrag`: `titel: str`, `url: str`, `veroeffentlicht_am: datetime | None`.
- `@dataclass(frozen=True) ArtikelRoh`: `titel: str`, `url: str`, `text: str`, `veroeffentlicht_am: datetime | None`.
- `def bezugsdatum_standard(jetzt: datetime) -> date`: Vortag in Europe/Berlin (Kalendertag).
- `def finde_tagesvorschau(html: str, basis_url: str, bezugsdatum: date) -> TagesvorschauEintrag | None`: parst `TAGESVORSCHAU:`-Links, löst relative URLs per `urljoin` auf, liest Datum `DD.MM.YYYY` (und optional Uhrzeit) aus dem Eintrag, filtert auf `bezugsdatum`; bei mehreren Treffern gewinnt der späteste Zeitstempel (ohne Zeitangabe: stabiler erster Treffer in Dokumentreihenfolge).
- `def extrahiere_artikeltext(html: str, url: str) -> ArtikelRoh`: entfernt `script`/`style`/`nav`/`footer`/`header`, liest den Hauptinhalt (`article` bzw. `main`), normalisiert Leerraum zeilenweise (Absätze/Zeilenumbrüche erhalten), ermittelt Titel und optionales Veröffentlichungsdatum; gibt `ArtikelRoh` zurück. Bei fehlendem Hauptinhalt → `LeererInhaltFehler` (wird als Blockade `leerer_inhalt` behandelt).
- `def erkenne_blockade(abruf: Seitenabruf) -> str | None`: liefert `fehler_code` oder `None`. Prüft (a) HTTP-Status 403/429/503, (b) Cloudflare-/Captcha-Marker im HTML/Seitentitel (`just a moment`, `cloudflare`, `cf-chl`, `captcha`, `access denied`, `sicherheitsüberprüfung`), (c) fehlenden erwarteten Hauptinhalt/leeren Body.

### `aggregator/laufbericht.py`

- `@dataclass Laufbericht`: `lauf_id: str`, `datum: str` (Bezugsdatum ISO), `quelle: str`, `status: str`, `artikel_url: str | None`, `abgerufen_am: str`, `bezugsdatum: str`, `belege: list[str]`, `fehler: str | None`, `fehler_code: str | None`, `quellen_abrufe: list[dict]` (`url`, `abgerufen_am`, `status`).
- `def schreibe_laufbericht(pfad: Path, bericht: Laufbericht) -> None`: atomarer Schreibvorgang (Temp-Datei im Zielverzeichnis + `os.replace`), UTF-8, `ensure_ascii=False`, Einrückung 2.
- Die Felder decken die Spec-Mindestmenge (`artikel_url`, `abgerufen_am`, `belege`, `status`) ab; A6/A8 dürfen weitere Spec-Felder (`session_id`, `dauer_sekunden`, `terminanzahl`, `schreibziele`) ergänzen, ohne bestehende Felder umzubenennen.

### `aggregator/tagesvorschau.py`

- `@dataclass ErfassungsErgebnis`: `status: str`, `artikel: ArtikelRoh | None`, `eintrag: TagesvorschauEintrag | None`, `bericht: Laufbericht`, `belege: dict[str, Path]`.
- `def erfasse_tagesvorschau(browser: Browser, bezugsdatum: date, projekt_root: Path, uhr: Callable[[], datetime] = uhr_jetzt, quelle: str = "boerse-stuttgart", lauf_id: str | None = None) -> ErfassungsErgebnis`:
  1. Übersicht laden (`browser.lade(UEBERSICHT_URL)`), Beleg `uebersicht.html` speichern, Abruf protokollieren.
  2. Blockade prüfen → Screenshot `blockade_uebersicht.png` speichern, Laufbericht `blockiert` schreiben, sauber zurückkehren (keine Ausnahme).
  3. Eintrag für Bezugsdatum suchen; keiner → `nicht_gefunden` (ohne `fehler_code`, `artikel_url = None`), Laufbericht schreiben, zurückkehren.
  4. Artikel-URL laden, Beleg `artikel.html`, Blockade prüfen → ggf. `blockade_artikel.png`, Laufbericht `blockiert`, zurückkehren.
  5. Artikeltext extrahieren, `artikel.txt` (UTF-8) schreiben, Laufbericht `erfolg` mit `artikel_url`, `abgerufen_am`, Belegpfaden schreiben.
  6. In jedem Pfad `browser.schliesse()` in `finally` aufrufen; `AbrufFehler` und `LeererInhaltFehler` in einen `fehler`-Bericht mit Belegstatus übersetzen (kein ungefangener Abbruch).

## Umsetzungspakete (Reihenfolge, nicht parallelisierbar)

Alle Pakete ändern überlappende Dateien und Tests; sie werden **sequenziell** von `coder` abgearbeitet. Je Paket gilt Red-Green-Refactor: Testfälle zuerst schreiben und rot sehen, dann Minimum implementieren, dann refaktorisieren.

| Paket | Priorität | Inhalt (Ziel) | Betroffene Dateien (Paket) | Abhängigkeit |
|---|---|---|---|---|
| P1: Gerüst & Beschaffungs-Schnittstelle | hoch | `aggregator/`-Paket anlegen; `Seitenabruf`, `AbrufFehler`, `Browser`-Protocol, `FixtureBrowser`, `MoliBrowserStub`, Default-Uhr implementieren | `aggregator/__init__.py` (neu), `aggregator/beschaffung.py` (neu), `aggregator/tests/__init__.py` (neu), `aggregator/tests/test_beschaffung.py` (neu) | keine |
| P2: Quellen-Adapter Börse Stuttgart | hoch | Fixtures anlegen; `bezugsdatum_standard`, `finde_tagesvorschau`, `extrahiere_artikeltext`, `erkenne_blockade` implementieren | `aggregator/quellen/__init__.py` (neu), `aggregator/quellen/boerse_stuttgart.py` (neu), `aggregator/tests/fixtures/boerse_stuttgart/*` (neu), `aggregator/tests/test_boerse_stuttgart.py` (neu) | P1 (nutzt `Seitenabruf`) |
| P3: Orchestrierung & Belegablage | hoch | `erfasse_tagesvorschau` inkl. Dateischreiben `daten/roh/<datum>/…`, Belegpfade, `finally: schliesse()`, Fehlerpfade; `daten/roh/` und `daten/laeufe/` in `.gitignore` aufnehmen | `aggregator/tagesvorschau.py` (neu), `aggregator/tests/test_tagesvorschau.py` (neu), `aggregator/tests/conftest.py` (neu), `.gitignore` (geändert) | P1, P2 |
| P4: Laufbericht & Statuslogik | mittel | `Laufbericht`, atomarer Schreiber, `lauf.json`-Ausgabe für `erfolg`/`blockiert`/`fehler`, Abrufprotokoll; konsistente Pfade in Bericht | `aggregator/laufbericht.py` (neu), `aggregator/tagesvorschau.py` (geändert), `aggregator/tests/test_laufbericht.py` (neu), `aggregator/tests/test_tagesvorschau.py` (geändert) | P3 |

## Testfälle (TDD)

Alle Unit-/Integrationstests laufen ohne Live-Website, ohne Netzwerk und ohne Moli. Ausführung: `python3 -m pytest aggregator/tests/ -q`.

### Fixtures (`aggregator/tests/fixtures/boerse_stuttgart/`)

- `uebersicht.html`: synthetische Nachrichtenübersicht mit mehreren Einträgen, u. a. `TAGESVORSCHAU: Termine am 17. Dezember 2026` (Datum `16.12.2026`, 17:35) und weiteren `TAGESVORSCHAU:`-Einträgen anderer Daten sowie Nicht-TAGESVORSCHAU-Einträgen; relative und absolute Artikel-URLs.
- `uebersicht_mehrere.html`: zwei `TAGESVORSCHAU:`-Einträge am selben Tag mit unterschiedlichen Uhrzeiten.
- `uebersicht_ohne_tagesvorschau.html`: Übersicht ohne passenden TAGESVORSCHAU-Eintrag (nur andere Daten/Titel).
- `artikel_tagesvorschau.html`: Artikel mit `TAGESVORSCHAU:`-Titel, Abschnitten `TERMINE UNTERNEHMEN`, `TERMINE KONJUNKTUR`, `SONSTIGE TERMINE`, mehrzeiligen Einträgen, Terminen ohne Uhrzeit; Navigation/Footer-Rauschen enthalten.
- `blockade_cloudflare.html`: Cloudflare-Seite (`<title>Just a moment...</title>`, Marker `cf-chl`/`cloudflare`), kein Hauptinhalt.
- `artikel_leer.html`: Seite mit leerem `<main>`/`<article>` ohne verwertbaren Text.
- `screenshot_blockade.png`: minimales, gültiges PNG (Signatur `\x89PNG\r\n\x1a\n`) als Fixture-Screenshot.

### T1–T4: Beschaffungs-Schnittstelle (`aggregator/tests/test_beschaffung.py`)

| Nr. | Testfall | Eingabe/Fixture | Erwartetes Ergebnis |
|---|---|---|---|
| T1 | `FixtureBrowser` erfüllt das `Browser`-Protocol und liefert konfigurierte Seite | `FixtureBrowser` mit `UEBERSICHT_URL -> Seitenabruf(html="<html>ok</html>", status_code=200, abgerufen_am=fixed)` | `lade(UEBERSICHT_URL)` liefert genau diesen `Seitenabruf`; geladene URL wird protokolliert; `screenshot()` liefert die konfigurierten PNG-Bytes; `schliesse()` setzt `geschlossen=True` |
| T2 | `FixtureBrowser` wirft bei unbekannter URL `AbrufFehler` | `FixtureBrowser` ohne Eintrag für URL | `AbrufFehler` mit URL in der Meldung |
| T3 | `MoliBrowser`-Stub verhindert stillen Netzwerkzugriff | `MoliBrowser().lade(UEBERSICHT_URL)` bzw. `.screenshot()` | wirft `NotImplementedError` mit Hinweis auf A5/A6; kein HTTP-Aufruf (Test ohne Netzwerk möglich) |
| T4 | Default-Uhr liefert zeitzonenbehaftete Berlin-Zeit | `uhr_jetzt()` | `datetime` mit `tzinfo` `Europe/Berlin` (Offset `+01:00` oder `+02:00`) |

### T5–T12: Quellen-Adapter (`aggregator/tests/test_boerse_stuttgart.py`)

| Nr. | Testfall | Eingabe/Fixture | Erwartetes Ergebnis |
|---|---|---|---|
| T5 | Standard-Bezugsdatum ist Vortag (inkl. Monats-/Jahreswechsel) | `bezugsdatum_standard(datetime(2026, 1, 1, 8, 0, tzinfo=ZoneInfo("Europe/Berlin")))` und `datetime(2026, 3, 30, 8, 0, …)` | `date(2025, 12, 31)` bzw. `date(2026, 3, 29)` (kalendertäglicher Vortag, Zeitzone berücksichtigt) |
| T6 | Passender TAGESVORSCHAU-Eintrag wird nach Bezugsdatum ausgewählt und URL aufgelöst | `finde_tagesvorschau(uebersicht.html, UEBERSICHT_URL, date(2026, 12, 16))` | `TagesvorschauEintrag` mit Titel beginnend `TAGESVORSCHAU:`, absolut aufgelöster Artikel-URL (bei relativem `href` gegen `UEBERSICHT_URL`), `veroeffentlicht_am` = `2026-12-16 17:35` Berlin; kein Eintrag eines anderen Datums |
| T7 | Mehrere Treffer am selben Tag: spätester Zeitstempel gewinnt | `finde_tagesvorschau(uebersicht_mehrere.html, UEBERSICHT_URL, datum)` | URL des Eintrags mit der späteren Uhrzeit; deterministisch bei erneutem Aufruf |
| T8 | Kein passender Eintrag liefert `None` | `finde_tagesvorschau(uebersicht_ohne_tagesvorschau.html, UEBERSICHT_URL, datum)` | `None` (keine Ausnahme) |
| T9 | Artikeltext vollständig extrahiert, ohne Navigations-/Footer-Rauschen | `extrahiere_artikeltext(artikel_tagesvorschau.html, "https://example.test/artikel")` | `ArtikelRoh.text` enthält alle drei Kategorieüberschriften und sämtliche Terminzeilen inkl. mehrzeiliger Einträge und Termine ohne Uhrzeit in Originalreihenfolge; enthält weder Navigations- noch Footer-Texte; `titel` beginnt `TAGESVORSCHAU:`; `url` entspricht Eingabe |
| T10 | Leerer Artikelinhalt wird als Fehler erkannt | `extrahiere_artikeltext(artikel_leer.html, url)` | `LeererInhaltFehler`; `erkenne_blockade` liefert für denselben Abruf `leerer_inhalt` |
| T11 | Cloudflare-/Captcha-Seite wird als Blockade erkannt | `erkenne_blockade(Seitenabruf(html=blockade_cloudflare.html, status_code=200, …))` | `cloudflare_marker` bzw. `captcha_marker` (nicht `None`) |
| T12 | HTTP-Blockadestatus und normale Seite | `Seitenabruf(status_code=403)` / `429` / `503`; `Seitenabruf(status_code=200, html=uebersicht.html)` | `http_403`/`http_429`/`http_503`; für die normale Übersicht `None` |

### T13–T20: Orchestrierung & Laufbericht (`aggregator/tests/test_tagesvorschau.py`, `aggregator/tests/test_laufbericht.py`)

| Nr. | Testfall | Eingabe/Fixture | Erwartetes Ergebnis |
|---|---|---|---|
| T13 | Erfolgspfad: Belege und Artikeltext werden unter `daten/roh/<datum>/` geschrieben | `FixtureBrowser` mit Übersicht + Artikel; `tmp_path` als Projektroot; feste Uhr `2026-12-16T18:00:00+01:00`; `bezugsdatum=date(2026,12,16)` | Ergebnis `status == "erfolg"`; Dateien `daten/roh/2026-12-16/uebersicht.html` (Byte-Inhalt == Fixture-HTML), `artikel.html`, `artikel.txt` (UTF-8, Text == extrahierter Artikeltext); `belege`-Dict enthält alle drei Pfade; `browser.schliesse()` wurde aufgerufen |
| T14 | Laufbericht bei Erfolg enthält Artikel-URL, Abrufzeitpunkt und Belegpfade | wie T13; `ergebnis.bericht` und `daten/laeufe/2026-12-16/lauf.json` | JSON enthält `status: "erfolg"`, `datum: "2026-12-16"`, `quelle: "boerse-stuttgart"`, `artikel_url` == erwartete absolute URL, `abgerufen_am` == `2026-12-16T18:00:00+01:00`, `belege` mit den drei Rohpfaden; `quellen_abrufe` enthält Übersicht (und Artikel) mit URL/Zeitpunkt/Status; Datei ist gültiges UTF-8-JSON; `lauf_id` nicht leer |
| T15 | Blockade der Übersicht: Status `blockiert`, Screenshot-Beleg, sauberer Abbruch | `FixtureBrowser` liefert Übersicht `status_code=403`/Cloudflare-HTML, `screenshot()`-Bytes aus `screenshot_blockade.png` | Ergebnis `status == "blockiert"`, `fehler_code` gesetzt, `bericht.status == "blockiert"`; `daten/roh/2026-12-16/blockade_uebersicht.png` geschrieben (Bytes == Fixture); `uebersicht.html` als Beleg gespeichert; keine `artikel.html`/`artikel.txt`; `lauf.json` existiert mit Status `blockiert`; keine Ausnahme, `schliesse()` aufgerufen |
| T16 | Blockade des Artikels nach erfolgreicher Übersicht | Übersicht ok, Artikel-HTML `blockade_cloudflare.html`, Screenshot-Bytes vorhanden | `status == "blockiert"`; `uebersicht.html` und `blockade_artikel.png` vorhanden; **keine** `artikel.txt`; `lauf.json` mit `status: "blockiert"`; Artikel-URL im Bericht dokumentiert; `schliesse()` aufgerufen |
| T17 | Kein passender TAGESVORSCHAU-Artikel | Übersicht `uebersicht_ohne_tagesvorschau.html`, Bezugsdatum ohne Treffer | `status == "nicht_gefunden"`, `fehler_code is None`, `artikel_url is None`, `fehler`-Text nennt das Bezugsdatum; `uebersicht.html` gespeichert; `lauf.json` mit `status: "nicht_gefunden"`; keine Artikeldateien; keine Ausnahme |
| T18 | Transportfehler (`AbrufFehler`) bricht sauber in Bericht ab | `FixtureBrowser`, dessen `lade` `AbrufFehler` wirft | `status == "fehler"`, `fehler_code == "abruf_fehler"`; `lauf.json` geschrieben; `schliesse()` aufgerufen; keine Ausnahme nach außen |
| T19 | Screenshot-Fehler bei Blockade führt nicht zum unkontrollierten Absturz | Blockierte Seite, `screenshot()` wirft `AbrufFehler` | `status == "blockiert"`, `fehler_code` der Blockade bleibt erhalten; im Bericht `fehler` mit Hinweis „Screenshot nicht verfügbar“; `belege` enthält keinen Screenshot-Pfad; `lauf.json` geschrieben; keine Ausnahme |
| T20 | Laufbericht-Schreiber ist atomar und UTF-8-sicher | `schreibe_laufbericht(tmp_path / "lauf.json", bericht_mit_umlauten)` | Datei existiert, gültiges JSON, Umlaute unescaped (UTF-8), keine Temp-Datei im Zielverzeichnis zurückgeblieben |

### Szenario für `tester` (Moli-Browser)

- **Status: blockiert bis A5/A6.** In A1 ist kein Live-Browser-Adapter freigegeben; das Szenario wird von `tester` erst nach Verdrahtung des Moli-Adapters (A5) und der CLI (A6) ausgeführt und ist dort als Integrationsnachweis vorgesehen.
- **Szenario S1 (später):** `python3 -m aggregator run --datum <Vortag>` starten → Erwartung: Lauf endet mit Exit-Code `0`, `daten/roh/<Vortag>/{uebersicht.html,artikel.html,artikel.txt}` vorhanden, `daten/laeufe/<Vortag>/lauf.json` mit Status `erfolg`, Artikel-URL und Belegpfaden; Artikeltext enthält die Termine des Tages.
- **Szenario S2 (später, Blockade):** Zugriff künstlich blockieren oder echte Blockade provozieren → Erwartung: Status `blockiert`, Screenshot-Beleg unter `daten/roh/<Vortag>/blockade_*.png`, kein Artikeltext, Exit-Code des Runner-Pfads gemäß A6, sauberes Prozessende ohne Umgehungsschleife.

## Konflikt- und Abhängigkeitsprüfung

- **Innerhalb A1:** P1–P4 sind sequenziell; gemeinsame Dateien (`aggregator/tagesvorschau.py`, `aggregator/tests/…`) überschneiden sich, eine Parallelvergabe an mehrere `coder` ist ausgeschlossen.
- **Abgrenzung zu A5/A6/A8:**
  - A1 legt `aggregator/` neu an; wer später dort Dateien ergänzt, muss auf dem A1-Stand aufsetzen.
  - `aggregator/beschaffung.py` (Protocol `Browser`, `Seitenabruf`, `AbrufFehler`, `FixtureBrowser`, `MoliBrowserStub`) ist die Schnittstelle zu A5. A5 implementiert den echten Moli-Adapter (geplant `aggregator/browser.py`) und muss das `Browser`-Protocol erfüllen; A6 verdrahtet ihn.
  - `aggregator/laufbericht.py` und das `lauf.json`-Schema sind gemeinsame Vertragsfläche mit A6/A8. A1 schreibt die A1-relevanten Felder; A6/A8 dürfen additiv erweitern. Namens- oder Semantikänderungen an A1-Feldern wären ein Konflikt und würden eine Rückabstimmung mit A1 erfordern.
  - `aggregator/quellen/boerse_stuttgart.py` wird von A2 (`parser.py`) und ggf. A6 (CLI/Registry) gelesen; A2 darf die Extraktionsfunktion nutzen, aber nicht ohne Rückabstimmung umbenennen.
  - Keine Parallelität zwischen A1 und A6/A8 auf `aggregator/tagesvorschau.py` bzw. `laufbericht.py`; A5 kann `aggregator/browser.py` getrennt vorbereiten, sofern es das Protocol nicht ändert.
- **Testdateien:** `aggregator/tests/` ist neu; bestehende `tools/`- und App-Tests bleiben unberührt.

## Offene Punkte / Fragen an Projektleitung

- **Q1 (Default, nicht blockierend): Bezugsdatum an Wochenenden/Feiertagen.** Default-Annahme: „Vortag“ ist der kalendertägliche Vortag in `Europe/Berlin`; eine Börsen-/Feiertagslogik wird nicht in A1 eingebaut. Bis zur Antwort gilt diese Annahme; die Funktion `bezugsdatum_standard` bleibt als einzige Stelle änderbar.
- **Q2 (Default, nicht blockierend): Live-Selektoren.** Die HTML-Selektoren werden an synthetischen Fixtures entwickelt und getestet. Ob die echte Seite zum Testzeitpunkt dieselbe Struktur hat, wird erst im Live-Szenario unter A5/A6 geprüft; die Selektorlogik ist dafür in `boerse_stuttgart.py` gekapselt.
- **Q3 (Default, nicht blockierend): Screenshot-Format.** `Browser.screenshot()` liefert PNG-Bytes; A5 muss das erfüllen. Bis dahin liefert `FixtureBrowser` Fixture-Bytes.
- **Q4 (Default, nicht blockierend): `lauf.json`-Pfad.** A1 schreibt `daten/laeufe/<bezugsdatum>/lauf.json` gemäß technischer Spec. A6/A8 können das Schema additiv erweitern; ein abweichender Pfad würde eine Anpassung von A1 erfordern.
- **Q5 (Doku-Punkt, durch PM/Master): Statuswert `nicht_gefunden` in der technischen Spec.** Die Projektleitungs-Entscheidung führt `nicht_gefunden` als Laufbericht-Status ein; die Spec listet ihn derzeit nicht. Die Spec (und ggf. das Entscheidungslog) ist durch PM/Master zu ergänzen; A1 setzt die Entscheidung bereits um.

# Kontext

- User Story: [us-01-tagesvorschau-erfassen](/projekt/user-stories/us-01-tagesvorschau-erfassen.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Komponenten `opencode_runner`, `browser`, `quellen/boerse_stuttgart.py`, Agent `news-browser`.
- Browser-Worker: `moli serve` mit persistentem Profil und menschenähnlicher Navigation.

# Betroffene Dateien

**Neu (A1):**

- `aggregator/__init__.py`
- `aggregator/beschaffung.py` (Protocol `Browser`, `Seitenabruf`, `AbrufFehler`, `FixtureBrowser`, `MoliBrowser`, `uhr_jetzt`)
- `aggregator/quellen/__init__.py`
- `aggregator/quellen/boerse_stuttgart.py` (Quellen-Adapter: Konstanten, `bezugsdatum_standard`, `finde_tagesvorschau`, `extrahiere_artikeltext`, `erkenne_blockade`, Dataclasses)
- `aggregator/laufbericht.py` (`Laufbericht`, `schreibe_laufbericht`)
- `aggregator/tagesvorschau.py` (`erfasse_tagesvorschau`, `ErfassungsErgebnis`)
- `aggregator/tests/__init__.py`
- `aggregator/tests/conftest.py`
- `aggregator/tests/test_beschaffung.py`
- `aggregator/tests/test_boerse_stuttgart.py`
- `aggregator/tests/test_tagesvorschau.py`
- `aggregator/tests/test_laufbericht.py`
- `aggregator/tests/fixtures/boerse_stuttgart/uebersicht.html`
- `aggregator/tests/fixtures/boerse_stuttgart/uebersicht_mehrere.html`
- `aggregator/tests/fixtures/boerse_stuttgart/uebersicht_ohne_tagesvorschau.html`
- `aggregator/tests/fixtures/boerse_stuttgart/artikel_tagesvorschau.html`
- `aggregator/tests/fixtures/boerse_stuttgart/blockade_cloudflare.html`
- `aggregator/tests/fixtures/boerse_stuttgart/artikel_leer.html`
- `aggregator/tests/fixtures/boerse_stuttgart/screenshot_blockade.png`

**Zur Laufzeit erzeugt (nicht handgepflegt, nicht Teil der Codeänderung):**

- `daten/roh/<datum>/uebersicht.html`, `artikel.html`, `artikel.txt`, `blockade_*.png`
- `daten/laeufe/<datum>/lauf.json`

**Geändert:**

- `.gitignore`: neue Einträge `daten/roh/` und `daten/laeufe/` (nur Laufzeitdaten, nicht versioniert).
- keine weiteren bestehenden Code-/Doku-Dateien; keine neuen Abhängigkeiten.

# Ergebnisse

## 2026-12-17 — planner

- **Ergebnis:** TDD-Plan mit vier sequenziellen Paketen (P1 Gerüst & Beschaffungs-Schnittstelle, P2 Quellen-Adapter Börse Stuttgart, P3 Orchestrierung & Belegablage, P4 Laufbericht & Statuslogik), den Testfällen T1–T20, Modul-/Funktionsschnittstellen und Abhängigkeitsprüfung erstellt.
- **Befunde:** Plan-Nachbesserung auf Master-Entscheidungen: Status `nicht_gefunden` bei fehlendem Artikel aufgenommen; `daten/roh/` und `daten/laeufe/` in `.gitignore` aufgenommen; Browser-Worker/CLI bleiben bei A5/A6.
- **Offene Punkte:** Q1–Q4 als dokumentierte Default-Annahmen (Bezugsdatum an Wochenenden/Feiertagen, Live-Selektoren, PNG-Screenshot, `lauf.json`-Pfad); Q5 Spec-Ergänzung zu `nicht_gefunden` (in dieser Runde erledigt).
- **Belege:** Abschnitte „Planung (TDD)“, „Konflikt- und Abhängigkeitsprüfung“ und „Offene Punkte / Fragen an Projektleitung“ in dieser Datei.

## 2026-12-17 — coder

- **Ergebnis:** Pakete P1–P4 in `aggregator/` umgesetzt (`beschaffung.py`, `quellen/boerse_stuttgart.py`, `laufbericht.py`, `tagesvorschau.py` sowie Tests und Fixtures); 30 Tests grün. Nachbesserungsrunde zu den Review-Befunden durchgeführt.
- **Befunde:** Keine neuen Abhängigkeiten; Umsetzung nutzt Standardbibliothek und vorhandenes `beautifulsoup4`. Laufzeitdaten unter `daten/roh/` und `daten/laeufe/` sind gitignored.
- **Offene Punkte:** Live-Anbindung des Moli-Browsers erst mit A5/A6; A1 liefert nur die injizierbare `Browser`-Schnittstelle.
- **Belege:** `aggregator/` inkl. `aggregator/tests/`; Testlauf `python3 -m pytest aggregator/tests/ -q`.

## 2026-12-17 — reviewer

- **Ergebnis:** Review ohne kritische Befunde; Nachprüfung der Nachbesserung: weiterhin freigeben.
- **Befunde:** Nicht-kritische Hinweise: erstes nicht-leeres `<article>` bei mehreren Artikelcontainern; Textdatum im Titel als Fallback; Restrisiko der Marker-Erkennung bei veränderten Blockadeseiten.
- **Offene Punkte:** Keine blockierenden Punkte; Hinweise sind als bekannte Restrisiken dokumentiert und müssen sich im Live-Szenario (A5/A6) bestätigen.
- **Belege:** Review-Bericht des `reviewer` (Nachprüfung der Nachbesserung).

## 2026-12-17 — tester

- **Ergebnis:** `python3 -m pytest aggregator/tests/ -q` → 30 passed; Testfälle T1–T20 vollständig abgedeckt. `tools/tests/` → 562 passed, 47 skipped, 1 vorbestehender Fehler: `test_tagesplan_bestand.py::test_t1_blocker_und_parallelitaet_abgebildet` (nicht A1-bedingt).
- **Befunde:** Live-Szenarien S1/S2 (echter Moli-Browser/OpenCode-Lauf) sind bis A5/A6 blockiert; in A1 ist kein Live-Browser-Adapter freigegeben.
- **Offene Punkte:** Live-Nachweis über Moli/OpenCode (S1/S2) erst nach A5/A6 durch den `tester`; der vorbestehende `tools/tests/`-Fehler ist nicht A1-bedingt.
- **Belege:** Testläufe `python3 -m pytest aggregator/tests/ -q` und `python3 -m pytest tools/tests/ -q`; Abschnitt „Szenario für `tester` (Moli-Browser)“ in dieser Datei.

## 2026-12-17 — documenter

- **Ergebnis:** OKF/Doku aktualisiert: Laufbericht-Status `nicht_gefunden` in der technischen Spec ergänzt; Feature [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md) und [features.md](/features.md) auf `in Umsetzung` gesetzt; A1 in [aufgaben/index.md](/aufgaben/index.md) auf `zur Abnahme` (Phase 9 Abnahme) verschoben; Projekt-Log ergänzt. Der passende Entscheidungslog-Eintrag vom 2026-12-17 („A1 plant zuerst den deterministischen Kern; Browser-Worker und Runner bleiben A5/A6“) existiert bereits und wurde nicht gedoppelt.
- **Befunde:** Keine inhaltlichen Widersprüche zu den Berichten; 30 Tests bestätigt.
- **Offene Punkte:** Live-Nachweis über Moli/OpenCode (S1/S2) erst nach A5/A6; der vorbestehende `tools/tests/`-Fehler bleibt außerhalb von A1; keine neuen Abhängigkeiten.
- **Belege:** [technische Spec](/projekt/technische-spec.md), [Entscheidungslog](/entscheidungen/log.md), [features.md](/features.md), [Featureseite](/features/tagesvorschau-aggregation.md), [Aufgabenindex](/aufgaben/index.md), [Projekt-Log](/log.md).
