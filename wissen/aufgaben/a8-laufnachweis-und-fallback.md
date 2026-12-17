---
type: Task
title: 'A8: Laufnachweis, Fehlerbehandlung und manueller Fallback'
description: Jeder Tageslauf ist vollständig nachvollziehbar, meldet Blockaden und
  Teilresultate transparent und erlaubt einen kontrollierten manuellen Nachlauf.
task_status: zur Abnahme
phase: 9 Abnahme
aktuell: ""
priority: mittel
assigned_to: coder
user_story: /projekt/user-stories/us-08-laufnachweis-und-fallback.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich jeden Lauf anhand von Belegen und Statusmeldungen prüfen und bei Blockaden oder Fehlern gezielt nacharbeiten können, damit der Aggregator verlässlich und transparent betrieben werden kann.

# Akzeptanzkriterien

- Jeder Lauf erzeugt einen Laufbericht mit Status, Zeitstempeln, Belegpfaden und Fehlergründen.
- Blockaden oder Captchas werden deutlich gemeldet und führen nicht zu stillen Fehlresultaten.
- Teilresultate (z. B. Artikel gelesen, aber Recherche unvollständig) werden als `teilweise` dokumentiert.
- Ein erneuter Lauf mit `--force` oder neuer `lauf_id` kann gezielt nacharbeiten, ohne bestehende Einträge zu duplizieren.
- Belege unter `daten/roh/<datum>/` bleiben für Nachprüfungen erhalten.

# Testfälle (TDD)

Alle Unit-/Integrationstests laufen ohne Live-Website, ohne Netzwerk und ohne laufenden Moli-Prozess. Ausführung: `python3 -m pytest aggregator/tests/ -q`. Die Nummerierung setzt A1 (T1–T20) und A9 (T21–T36) fort.

| Nr. | Testfall | Eingabe/Setup | Erwartetes Ergebnis | AK-Bezug | Paket |
|---|---|---|---|---|---|
| T37 | Status-zu-Exit-Code-Mapping ist vollständig und konsistent | `exit_code`/`STATUS_EXIT_CODES` für alle fünf Status aufrufen; unbekannter Status; Vergleich mit `live_lauf._STATUS_EXIT_CODES` (nur lesend) | `erfolg`→`0`, `teilweise`→`1`, `fehler`→`1`, `nicht_gefunden`→`1`, `blockiert`→`3`; unbekannter Status wirft `ValueError`; für die vier in `live_lauf` geführten Status stimmt das Mapping mit den A9-`EXIT_*`-Konstanten überein | AK1, AK2 | P1 |
| T38 | `effektiver_status` verhindert stille Fehlresultate (fail-closed) | Aufrufe mit Status-/`fehler_code`-Paaren: `("erfolg", None)`, `("erfolg", "cloudflare_marker")`, `("erfolg", "abruf_fehler")`, `("nicht_gefunden", "http_403")`, `("nicht_gefunden", "abruf_fehler")`, `("teilweise", "abruf_fehler")`, `("teilweise", "captcha_marker")`, `("blockiert", "abruf_fehler")`, `("quatsch", None)` | `erfolg`; `blockiert`; `fehler`; `blockiert`; `fehler`; `teilweise`; `blockiert`; `blockiert`; `fehler` — jeweils wie aufgeführt; eine Blockade-Kennung kann nie zu `erfolg`/`nicht_gefunden`/`teilweise` heruntergestuft werden | AK1, AK2, AK3 | P1 |
| T39 | Fehler-/Blockade-Klassifikation über `fehler_code` | `klassifiziere_fehler` mit `None`, `""`, allen Blockade-Codes (`http_403`, `http_429`, `http_503`, `cloudflare_marker`, `captcha_marker`, `leerer_inhalt`), `abruf_fehler`, `screenshot_fehler`, `unbekannter_code` | `None`/`""`→`None`; alle Blockade-Codes→`"blockade"`; `abruf_fehler`, `screenshot_fehler` und unbekannter Code→`"fehler"` (unbekannt ist fail-closed ein Fehler) | AK2 | P1 |
| T40 | Teilresultate werden deterministisch zum Gesamtstatus aggregiert | `status_aus_teilschritten` mit `["erfolg","erfolg"]`, `["erfolg","fehler"]`, `["erfolg","nicht_gefunden"]`, `["erfolg","blockiert"]`, `["blockiert","fehler"]`, `["fehler","fehler"]`, `["fehler","nicht_gefunden"]`, `["nicht_gefunden","nicht_gefunden"]`, `["teilweise","fehler"]`, `[]`, `["quatsch"]` | `erfolg`; `teilweise`; `teilweise`; `blockiert`; `blockiert`; `fehler`; `fehler`; `nicht_gefunden`; `teilweise`; leere Liste wirft `ValueError`; unbekannter Teilschrittstatus wirft `ValueError` | AK3 | P1 |
| T41 | Gültige Laufberichte bestehen die Nachweisprüfung | `pruefe_laufbericht` mit je einem gültigen `Laufbericht` für `erfolg` (mit Belegen), `blockiert` (Blockade-Code, `fehler`, Belegen), `fehler` (`fehler` gesetzt), `teilweise` (`fehler` als Begründung), `nicht_gefunden` | Jeder Aufruf liefert eine leere Problemliste `[]` | AK1 | P2 |
| T42 | Verletzte Laufbericht-Invarianten werden gemeldet | `pruefe_laufbericht` mit: `erfolg` ohne Belege; `blockiert` ohne `fehler_code`; `blockiert` mit `fehler_code="abruf_fehler"`; `blockiert` ohne Belege; `fehler` ohne `fehler`-Text; `teilweise` ohne `fehler`-Text; Status `"unbekannt"`; leerer `lauf_id`/`datum`; ungültiges `datum` (`2026-13-99`); nicht parsebares `abgerufen_am`; doppelter Belegpfad in `belege` | Jede Eingabe liefert mindestens eine Meldung, die das betroffene Feld nennt (`status`, `belege`, `fehler_code`, `fehler`, `lauf_id`, `datum`, `abgerufen_am`); eine doppelte Belegliste wird als Duplikat gemeldet; gültige Felder derselben Eingabe werden nicht fälschlich beanstandet | AK1, AK2, AK3, AK4 | P2 |
| T43 | Belegprüfung verlangt existierende, nicht-leere Belege unter `daten/roh/<datum>/` | `tmp_path` mit `daten/roh/2026-12-16/uebersicht.html` (Inhalt) und `lauf.json`-Referenz; dann Varianten: Datei fehlt; Datei ist leer; Pfad `daten/roh/2026-12-15/uebersicht.html` (falsches Datum); Pfad `daten/roh/2026-12-16/../2026-12-15/uebersicht.html`; absoluter Pfad außerhalb | Gültiger Fall `[]`; fehlende Datei→Meldung mit `fehlt`; leere Datei→Meldung mit `leer`; Pfade außerhalb `daten/roh/<datum>/`→Meldung mit `außerhalb`; die Prüfung verändert keine Datei | AK1, AK5 | P2 |
| T44 | CLI `python3 -m aggregator.nachweis pruefen` liefert Exit-Codes und Ausgabe | `haupt(["pruefen","--datum","2026-12-16","--projekt-root",str(tmp_path)], ausgabe=…, fehler_ausgabe=…)` gegen: (a) gültigen Lauf, (b) Lauf mit fehlendem Beleg, (c) Verzeichnis ohne `lauf.json`, (d) `--datum ungueltig` bzw. fehlendes `--datum`, (e) `--json` auf (a) | (a) Exit `0`, Stdout enthält `vorhanden=ja`, `status=erfolg`, `exit_code=0`, `belege_geprueft=<n>`, `pruefung=ok`; (b) Exit `1`, Stdout enthält `problem=` mit fehlendem Pfad; (c) Exit `1`, `vorhanden=nein`; (d) Exit `2`, stderr-Meldung, keine Dateien angelegt; (e) Stdout ist gültiges JSON mit Schlüsseln `datum`, `laufbericht`, `vorhanden`, `status`, `exit_code`, `belege_geprueft`, `beleg_bestand`, `bericht_probleme`, `beleg_probleme`, `ok` | AK1, AK2 | P2 |
| T45 | Nachlauf-Entscheidung ohne vorhandenen Laufbericht | `entscheide_nachlauf(tmp_path, "2026-12-16")` in leerem Projektroot | `aktion == "ausfuehren"`, `vorheriger_status is None`, `vorherige_lauf_id is None`; es wurden keine Verzeichnisse oder Dateien angelegt (reine Leseentscheidung) | AK4 | P3 |
| T46 | Idempotenz: `--force` und neue `lauf_id` steuern den Nachlauf | Projektroot mit `daten/laeufe/2026-12-16/lauf.json` (`status: erfolg`, `lauf_id: alt1`, `quelle: boerse-stuttgart`); Aufrufe: ohne Optionen; gleiche `lauf_id="alt1"`; `force=True`; `lauf_id="neu2"`; `force=True, lauf_id="alt1"`; `quelle="andere-quelle"` | Entscheidungen: `ueberspringen`; `ueberspringen`; `nacharbeiten`; `nacharbeiten`; `nacharbeiten`; `nacharbeiten`; `vorherige_lauf_id == "alt1"` und `vorheriger_status == "erfolg"` werden mitgeführt; die vorhandene `lauf.json` bleibt byte-identisch (keine Schreibwirkung) | AK4 | P3 |
| T47 | Nachlauf bei nicht erfolgreichem oder unlesbarem Alt-Lauf | Projektroot mit `lauf.json`-Varianten: `status` jeweils `fehler`, `blockiert`, `teilweise`, `nicht_gefunden`; kaputtes JSON (`{ungueltig`); JSON ohne `lauf_id`/`status`; jeweils `entscheide_nachlauf` ohne Optionen und mit `force=True` | Alle Varianten liefern `aktion == "nacharbeiten"` (auch ohne `force`), `vorherige_lauf_id` ist gesetzt bzw. `None`; bei unlesbarem Bericht ist `vorheriger_bericht_unlesbar is True`; die Datei wird nicht verändert | AK4 | P3 |
| T48 | Beleglisten werden beim Nachlauf ohne Duplikate zusammengeführt | `belege_zusammenfuehren(["a","b"], ["b","c"])`; `([], ["a"])`; `(["a"], [])`; `(["a","a"], ["a"])`; `(["b","a"], ["c","b","d"])` | `["a","b","c"]`; `["a"]`; `["a"]`; `["a"]`; `["b","a","c","d"]` — Reihenfolge alt zuerst, neue Einträge angehängt, keine Duplikate | AK4 | P3 |
| T49 | Nachlauf bereitet Archivierung vor und erhält alle Rohbelege | Projektroot mit `daten/roh/2026-12-16/{uebersicht.html,artikel.txt,extra.txt}` (bekannte Bytes) und `daten/laeufe/2026-12-16/lauf.json` (`erfolg`, `lauf_id: alt1`); `vorbereiten_nachlauf(root, "2026-12-16", force=True)`; zweiter identischer Aufruf; danach Aufruf mit `force=False, lauf_id=None` | Entscheidung `nacharbeiten`; Archiv `daten/laeufe/2026-12-16/lauf_alt1.json` existiert und hat exakt die alten `lauf.json`-Bytes; `archiv_pfad` zeigt darauf; alle drei Rohbelege sind byte-identisch erhalten; `beleg_bestand` listet alle drei Pfade sortiert; zweiter Aufruf ändert weder Archiv noch Rohbelege und legt kein zweites Archiv an; der dritte Aufruf liefert `ueberspringen` und legt kein Archiv an; es wurde keine Datei gelöscht | AK4, AK5 | P3 |
| T50 | Integrationskette: Erstlauf → Nachweisprüfung → Force-Nachlauf → keine Duplikate | Projektroot mit simuliertem Erstlauf (`schreibe_laufbericht` mit `erfolg`, `lauf_id=alt1`, 4 Belegdateien unter `daten/roh/2026-12-16/`); `pruefe_nachweis`; `vorbereiten_nachlauf(force=True)`; simulierter Zweitlauf schreibt neue Belege, `belege_zusammenfuehren(alt.belege, neu.belege)` und `schreibe_laufbericht` mit `lauf_id=neu2`; erneut `pruefe_nachweis` und `entscheide_nachlauf` | Vor dem Nachlauf `ok == True`; nach Force sind altes `lauf.json` archiviert und Rohbelege unverändert; neue `lauf.json` hat `lauf_id=neu2`, alle Belegpfade sind eindeutig (kein Duplikat), alte und neue Belege existieren; `pruefe_nachweis` bleibt `ok == True`; ohne erneutes `force` liefert `entscheide_nachlauf` `ueberspringen` | AK1, AK4, AK5 | P3 |
| T51 | Additive Laufbericht-Felder bleiben rückwärtskompatibel und werden serialisiert | `Laufbericht` nur mit A1-Argumenten konstruieren; `Laufbericht` mit allen Zusatzfeldern (`gestartet_am`, `beendet_am`, `dauer_sekunden`, `session_id`, `terminanzahl`, `recherchiert`, `nicht_gefunden`, `schreibziele`, `teilresultate`, `vorlauf_lauf_id`) konstruieren; `schreibe_laufbericht`; JSON laden; bestehender A1-Test T20 bleibt unverändert grün | A1-Konstruktion funktioniert ohne neue Pflichtargumente; Defaults sind `""`/`None`/`0`/leere Listen; JSON enthält alle neuen Schlüssel neben allen unveränderten A1-Schlüsseln; Werte werden unverändert geschrieben; kein A1-Feld wurde umbenannt | AK1, AK3 | P4 |
| T52 | Erweiterte Felder und `teilresultate` werden validiert/serialisiert | `pruefe_laufbericht` mit gültigen Zeitstempeln (`beendet_am >= gestartet_am`), `dauer_sekunden >= 0`, `teilresultate=[Teilresultat("recherche","teilweise","Quelle nicht erreichbar",["daten/roh/2026-12-16/uebersicht.html"]).als_dict()]`; dann Varianten: `beendet_am < gestartet_am`; `dauer_sekunden = -1`; Teilresultat ohne `schritt`; Teilresultat mit Status `"quatsch"`; nicht parsebare Zeitstempel | Gültiger Fall `[]`; jede Verletzung liefert Meldung mit Feldbezug (`gestartet_am`/`beendet_am`, `dauer_sekunden`, `teilresultate`); `Teilresultat.als_dict()` liefert die Schlüssel `schritt`, `status`, `hinweis`, `belege` und ist direkt in `Laufbericht.teilresultate` verwendbar | AK1, AK3 | P4 |
| T53 | Regression und Abhängigkeiten | `python3 -m pytest aggregator/tests/ -q`; `python3 -m aggregator.nachweis --help`; Diff auf Abhängigkeitsdateien und `.gitignore` | Alle Tests grün (A1 T1–T20, A9 T21–T36 und A8 T37–T52); `--help` endet mit Exit `0`; keine neuen Abhängigkeiten; `.gitignore` ignoriert `daten/roh/`, `daten/laeufe/` unverändert | AK1–AK5 | P1–P4 |
| T54 | Spec beschreibt Nachweis, Exit-Mapping und Fallback-Vertrag | `wissen/projekt/technische-spec.md` prüfen (Akzeptanzprüfung reviewer/documenter) | Spec nennt Status-zu-Exit-Mapping inkl. `teilweise`→`1`, Blockade-Codes vs. Fehler-Codes, `aggregator/nachweis.py` und CLI `python3 -m aggregator.nachweis pruefen`, Semantik `--force`/neue `lauf_id`, Archivname `lauf_<alte_lauf_id>.json`, Erhalt der Belege unter `daten/roh/<datum>/`, additive Laufbericht-Felder und die `teilweise`-Definition | AK1–AK5 | P5 |

### Manuelle/CLI-Szenarien

**K1 — Nachweisprüfung eines echten Laufs (nach A9-S1):**
- **Befehl:** `python3 -m aggregator.nachweis pruefen --datum <S1-Datum>` im Projektroot.
- **Erwartetes Ergebnis:** Exit-Code `0`; Ausgabe enthält `vorhanden=ja`, `status=erfolg`, `exit_code=0`, `belege_geprueft=<Anzahl der S1-Belege>`, `pruefung=ok`; der Befehl verändert keine Datei unter `daten/`.
- **Ablageort:** keine neuen Dateien; Nachweis im `# Ergebnisse` dieser Aufgabe.

**K2 — Nachweisprüfung erkennt fehlende Belege (isoliert):**
- **Vorbereitung:** Ein temporäres Projektverzeichnis (`tmp`) mit `daten/laeufe/<datum>/lauf.json` und nur einem Teil der in `belege` genannten Dateien unter `daten/roh/<datum>/`; das echte `daten/` bleibt unberührt.
- **Befehl:** `python3 -m aggregator.nachweis pruefen --datum <datum> --projekt-root <tmp>`.
- **Erwartetes Ergebnis:** Exit-Code `1`; Ausgabe enthält `pruefung=fehlerhaft` und mindestens eine Zeile `problem=…` mit dem fehlenden Belegpfad; die Originaldateien bleiben unverändert.

**K3 — Manueller Nachlauf-Vertrag (für A6):**
- **Ablauf:** Bei vorhandenem `erfolg`-Lauf liefert `entscheide_nachlauf` ohne Optionen `ueberspringen`; mit `--force` oder neuer `lauf_id` `nacharbeiten`. `vorbereiten_nachlauf` archiviert den alten Bericht als `daten/laeufe/<datum>/lauf_<alte_lauf_id>.json`, lässt `daten/roh/<datum>/` unverändert und der Nachlauf führt Belege ohne Duplikate zusammen.
- **Grenze:** Die CLI-Verdrahtung von `--force`/`--lauf-id` in `python3 -m aggregator run` gehört zu A6; A8 deckt die Logik über T45–T50 ab.

### Live-Szenario für `tester`

**S3 — Nachweisprüfung nach Live-Lauf (A9-S1):**
- **Vorbereitung:** A9-S1 wurde ausgeführt; `daten/laeufe/<S1-Datum>/lauf.json` und die vier Belege unter `daten/roh/<S1-Datum>/` sind vorhanden.
- **Befehl:** K1 (`python3 -m aggregator.nachweis pruefen --datum <S1-Datum>`).
- **Erwartetes Ergebnis:** Exit-Code `0`; `status=erfolg`, `exit_code=0`, `pruefung=ok`; `belege_geprueft` entspricht der Belegliste in `lauf.json`; keine Datei geändert. Zusätzlich `--json` ausführen und prüfen, dass `beleg_probleme` leer ist.
- **Dokumentation im `# Ergebnisse`:** Datum, Befehl, Exit-Code, ausgegebene Felder, bestanden/nicht bestanden.

# Planung (TDD)

## Leitentscheidungen

- **Modulzuschnitt und Konfliktvermeidung:** Die gesamte A8-Logik liegt in neuem Modul `aggregator/nachweis.py` mit neuem Testmodul `aggregator/tests/test_nachweis.py`. Bestehende Dateien anderer Aufgaben (`aggregator/cli.py`, `lauf.py`, `opencode_runner.py`, `__main__.py`, `writer.py`, `parser.py`, `browser.py`, `moli_browser.py`, `live_lauf.py`, `tagesvorschau.py`, `beschaffung.py`, `recherche.py`) werden nicht geändert. `aggregator/laufbericht.py` und `aggregator/tests/test_laufbericht.py` werden ausschließlich in P4 **additiv** erweitert (alle neuen Felder mit Defaults am Ende); wegen des A3-Claims erst nach A3-Release oder Rückabstimmung. `nachweis.py` importiert `Laufbericht` und `schreibe_laufbericht` nur lesend/nutzend und ändert deren Signaturen nicht.
- **Status-/Exit-Code-Mapping:** Verbindliche Quelle wird `aggregator/nachweis.py` (`STATUS_EXIT_CODES`, `exit_code(status)`): `erfolg`→`0`, `teilweise`→`1`, `fehler`→`1`, `nicht_gefunden`→`1`, `blockiert`→`3`. Aufruffehler bleibt `2` (führt die aufrufende CLI, z. B. A6). Unbekannte Status führen zu `ValueError`. Das bestehende Mapping in `aggregator/live_lauf.py` (A9) bleibt unverändert und wird nur per Test auf Übereinstimmung geprüft; A6 verdrahtet `nachweis.exit_code` für `python3 -m aggregator run`.
- **Fehler-/Blockade-Klassifikation:** Blockade-Codes sind `http_403`, `http_429`, `http_503`, `cloudflare_marker`, `captcha_marker`, `leerer_inhalt`. Alle anderen gesetzten Codes (u. a. `abruf_fehler`, `screenshot_fehler`) und unbekannte Codes gelten fail-closed als Fehler. `effektiver_status` stuft keinen Lauf mit Blockade-Code zu `erfolg`/`nicht_gefunden`/`teilweise` herunter, sondern hebt auf `blockiert`; ein Fehler-Code auf `erfolg`/`nicht_gefunden` hebt auf `fehler`; ein unbekannter Status wird zu `fehler`. Damit gibt es keine stillen Fehlresultate.
- **Teilresultate:** `Teilresultat` (`schritt`, `status`, `hinweis`, `belege`) und `status_aus_teilschritten` aggregieren Teilschritte: `blockiert` dominiert; alles `erfolg` → `erfolg`; `erfolg` gemischt mit anderen → `teilweise`; sonst `teilweise` vor `fehler` vor `nicht_gefunden`. Ein `Laufbericht` mit Status `teilweise` muss eine nicht-leere `fehler`-Begründung tragen (spätestens in P4 zusätzlich `teilresultate`). `teilweise` wird immer mit Exit `1` abgebildet.
- **Idempotenz/Force/lauf_id:** `entscheide_nachlauf` ist eine reine Leseentscheidung ohne Schreibwirkung. Regeln: kein `lauf.json` → `ausfuehren`; `lauf.json` unlesbar oder Status nicht `erfolg` oder abweichende `quelle` → `nacharbeiten`; `status == erfolg` und `force=True` → `nacharbeiten`; `status == erfolg` und abweichende angefragte `lauf_id` → `nacharbeiten`; sonst `ueberspringen`. `vorbereiten_nachlauf` archiviert bei `nacharbeiten` das vorhandene `lauf.json` nach `daten/laeufe/<datum>/lauf_<alte_lauf_id>.json` (nur anlegen, nie überschreiben) und liefert den Belegbestand; die neue `lauf.json` ersetzt die alte atomar. Belege werden über `belege_zusammenfuehren` als reihenfolgetreue, duplikatfreie Vereinigung geführt.
- **Belegaufbewahrung:** Keine A8-Funktion löscht, kürzt oder überschreibt Dateien unter `daten/roh/<datum>/`; `vorbereiten_nachlauf` liest dort nur. `pruefe_belege` verlangt für jeden in `lauf.json` genannten Pfad, dass er unter `daten/roh/<datum>/` liegt, existiert und nicht leer ist. Alte Archive unter `daten/laeufe/<datum>/` werden nicht aufgeräumt. `daten/roh/` und `daten/laeufe/` bleiben gitignored (unverändert).
- **Nachweisprüfung als manueller Fallback:** `aggregator/nachweis.py` stellt die rein lesende CLI `python3 -m aggregator.nachweis pruefen --datum YYYY-MM-DD [--projekt-root PFAD] [--json]` bereit. Eigene Exit-Codes dieser Prüfung: `0` = Bericht vorhanden und konsistent, `1` = Bericht fehlt oder inkonsistent, `2` = Aufruffehler. Das ist ausdrücklich nicht die Lauf-CLI (`python3 -m aggregator run` bleibt A6).
- **Kompatibilität mit A1/A9:** Vorhandene `fehler_code`-Werte werden nicht umbenannt; vorhandene A1-Laufbericht-Felder bleiben unverändert. Die neuen Spec-Felder (`session_id`, `dauer_sekunden`, `terminanzahl`, `recherchiert`, `nicht_gefunden`, `schreibziele`) plus `gestartet_am`, `beendet_am`, `teilresultate`, `vorlauf_lauf_id` kommen nur in P4 mit Defaults hinzu.
- **Abhängigkeiten:** Nur Python-Standardbibliothek (`dataclasses`, `datetime`, `json`, `pathlib`, `argparse`, `sys`, `typing`). Keine neuen Pakete.

## Module und Schnittstellen

### `aggregator/nachweis.py` (neu)

- **Konstanten:** `STATUS_ERFOLG = "erfolg"`, `STATUS_TEILWEISE = "teilweise"`, `STATUS_BLOCKIERT = "blockiert"`, `STATUS_FEHLER = "fehler"`, `STATUS_NICHT_GEFUNDEN = "nicht_gefunden"`, `GUELTIGE_STATUS`, `STATUS_EXIT_CODES = {"erfolg": 0, "teilweise": 1, "fehler": 1, "nicht_gefunden": 1, "blockiert": 3}`, `EXIT_ERFOLG = 0`, `EXIT_FEHLER = 1`, `EXIT_AUFRUFFEHLER = 2`, `EXIT_BLOCKIERT = 3`, `BLOCKADE_FEHLER_CODES = frozenset({"http_403", "http_429", "http_503", "cloudflare_marker", "captcha_marker", "leerer_inhalt"})`.
- **`def exit_code(status: str) -> int`:** liefert `STATUS_EXIT_CODES[status]`; unbekannter Status wirft `ValueError` mit Status in der Meldung.
- **`def klassifiziere_fehler(fehler_code: str | None) -> str | None`:** `None`/`""` → `None`; Code in `BLOCKADE_FEHLER_CODES` → `"blockade"`; sonst → `"fehler"`.
- **`def effektiver_status(status: str, fehler_code: str | None = None) -> str`:** Regeln aus Leitentscheidungen; gibt ausschließlich einen `GUELTIGE_STATUS`-Wert zurück.
- **`@dataclass(frozen=True) Teilresultat`:** `schritt: str`, `status: str`, `hinweis: str | None = None`, `belege: list[str] = field(default_factory=list)`; `def als_dict(self) -> dict` liefert `{"schritt", "status", "hinweis", "belege"}` (Belege als Liste kopiert).
- **`def status_aus_teilschritten(statusliste: Sequence[str]) -> str`:** leere Liste oder unbekannter Status → `ValueError`; sonst Regelwerk aus Leitentscheidungen.
- **`def pruefe_laufbericht(bericht: Laufbericht) -> list[str]`:** prüft Pflichtfelder (`lauf_id`, `datum` ISO, `quelle`, `abgerufen_am` ISO), gültigen `status`, statusabhängige Pflichten (`erfolg`→Belege; `blockiert`→Blockade-`fehler_code`, `fehler`-Text, Belege; `fehler`→`fehler`-Text; `teilweise`→`fehler`-Text), doppelte Belegpfade sowie – falls vorhanden/nicht leer – `gestartet_am`/`beendet_am` (parsebar, `beendet_am >= gestartet_am`), `dauer_sekunden >= 0`, `teilresultate` (Liste von Dicts mit `schritt` und gültigem `status`). Liefert deutsche Meldungen mit Feldbezug; `[]` = in Ordnung.
- **`def pruefe_belege(bericht: Laufbericht, projekt_root: Path) -> list[str]`:** prüft jeden Pfad in `bericht.belege`: relativ, beginnt mit `daten/roh/<bericht.datum>/`, existiert als Datei, Größe > 0. Meldungen mit `fehlt`/`leer`/`außerhalb`. Rein lesend.
- **`@dataclass NachweisPruefung`:** `datum: str`, `laufbericht_pfad: Path`, `vorhanden: bool`, `status: str | None`, `exit_code: int | None`, `belege_geprueft: int`, `beleg_bestand: list[str]`, `bericht_probleme: list[str]`, `beleg_probleme: list[str]`; Property `ok -> bool` (`vorhanden` und beide Problemlisten leer).
- **`def pruefe_nachweis(projekt_root: Path, datum: date | str) -> NachweisPruefung`:** liest `daten/laeufe/<datum>/lauf.json` (JSON-Fehler/fehlende Pflichtfelder → `bericht_probleme`), baut `Laufbericht` aus bekannten Feldern, ruft `pruefe_laufbericht` und `pruefe_belege`, setzt `exit_code` über `STATUS_EXIT_CODES.get(status)` und `beleg_bestand` über `roh_beleg_bestand`.
- **`@dataclass(frozen=True) NachlaufEntscheidung`:** `aktion: str` (`"ausfuehren" | "ueberspringen" | "nacharbeiten"`), `force: bool`, `angefragte_lauf_id: str | None`, `vorherige_lauf_id: str | None`, `vorheriger_status: str | None`, `vorheriger_bericht_unlesbar: bool = False`.
- **`def entscheide_nachlauf(projekt_root: Path, datum: date | str, *, lauf_id: str | None = None, force: bool = False, quelle: str = "boerse-stuttgart") -> NachlaufEntscheidung`:** reine Leseentscheidung nach den Regeln in Leitentscheidungen; legt keine Verzeichnisse/Dateien an.
- **`def belege_zusammenfuehren(alt: Sequence[str], neu: Sequence[str]) -> list[str]`:** reihenfolgetreue Vereinigung ohne Duplikate (alt zuerst, dann neue Einträge).
- **`def roh_beleg_bestand(projekt_root: Path, datum: date | str) -> list[str]`:** sortierte relative POSIX-Pfade aller Dateien unter `daten/roh/<datum>/`; leere Liste, wenn das Verzeichnis fehlt.
- **`@dataclass NachlaufVorbereitung`:** `entscheidung: NachlaufEntscheidung`, `archiv_pfad: Path | None`, `beleg_bestand: list[str]`.
- **`def vorbereiten_nachlauf(projekt_root: Path, datum: date | str, *, lauf_id: str | None = None, force: bool = False, quelle: str = "boerse-stuttgart") -> NachlaufVorbereitung`:** ruft `entscheide_nachlauf`; bei `nacharbeiten` und vorhandenem `lauf.json` kopiert es dessen Bytes nach `daten/laeufe/<datum>/lauf_<vorherige_lauf_id oder "unbekannt">.json`, falls das Archivziel noch nicht existiert (nie überschreiben); bei `ueberspringen`/`ausfuehren` kein Archiv; liefert `beleg_bestand`. Löscht und verändert nie Dateien unter `daten/roh/`.
- **`def haupt(argv: Sequence[str] | None = None, *, ausgabe: TextIO = sys.stdout, fehler_ausgabe: TextIO = sys.stderr, projekt_root: Path | None = None) -> int`:** Subkommando `pruefen` mit `--datum YYYY-MM-DD` (Pflicht, strikt validiert), `--projekt-root PFAD` (Default: `projekt_root`-Argument bzw. cwd), `--json`. Gibt Felder `datum`, `laufbericht` (relativ), `vorhanden`, `status`, `exit_code`, `belege_geprueft`, `beleg_bestand`, `pruefung=ok|fehlerhaft`, `problem=…` aus; `--json` gibt ein JSON-Objekt mit den Schlüsseln aus T44 aus. Prozess-Exit: `0` ok, `1` nicht ok, `2` Aufruffehler (ungültige/fehlende Argumente, stderr-Meldung). Modul ist mit `if __name__ == "__main__": raise SystemExit(haupt())` ausführbar.

### `aggregator/laufbericht.py` (P4, additiv; Konflikt A3)

- `Laufbericht` erhält am Ende neue Felder mit Defaults, ohne bestehende Felder umzubenennen oder umzuordnen:
  `gestartet_am: str = ""`, `beendet_am: str = ""`, `dauer_sekunden: float | None = None`, `session_id: str | None = None`, `terminanzahl: int = 0`, `recherchiert: int = 0`, `nicht_gefunden: int = 0`, `schreibziele: list[str] = field(default_factory=list)`, `teilresultate: list[dict] = field(default_factory=list)`, `vorlauf_lauf_id: str | None = None`.
- `schreibe_laufbericht` bleibt unverändert (atomar, UTF-8, `ensure_ascii=False`).

### Vertrag für A6 (`python3 -m aggregator run`)

- A6 ruft vor dem Lauf `vorbereiten_nachlauf(root, datum, lauf_id=…, force=…)`; bei `ueberspringen` beendet A6 ohne Schreibzugriff und meldet den vorhandenen Status; bei `nacharbeiten`/`ausfuehren` läuft die Pipeline.
- A6 aggregate Teilschritte mit `status_aus_teilschritten`, bereinigt den Rohstatus mit `effektiver_status`, schreibt Belege über `belege_zusammenfuehren` (alt + neu), setzt `vorlauf_lauf_id` aus der Vorbereitung und bildet den Exit-Code über `exit_code(status)`; Aufruffehler → `2`.
- Die eigentliche CLI-/Runner-Verdrahtung, Session-ID/Dauer/Timeout und `--force`-Argumentparsing bleiben A6; A8 liefert nur diese Bausteine.

## Granulare Umsetzungspakete

Die Pakete P1–P3 bearbeiten dieselben neuen Dateien und laufen daher **streng sequenziell** (je Paket Red: Tests zuerst schreiben und rot sehen → Green: Minimum implementieren → Refactor: aufräumen). P4 und P5 sind wegen externer Claws/Locks gesondert markiert; parallelisierbare Pakete sind unten ausgewiesen.

| Paket | Priorität | Ziel und TDD-Schritte | Abhängigkeiten | Betroffene Dateien | Konfliktmarkierung |
|---|---|---|---|---|---|
| P1: Status-/Exit-Mapping, Fehler- und Blockade-Klassifikation, Teilresultate | hoch | 1. T37–T40 in `aggregator/tests/test_nachweis.py` schreiben; rot. 2. `aggregator/nachweis.py` mit Konstanten, `exit_code`, `klassifiziere_fehler`, `effektiver_status`, `Teilresultat`, `status_aus_teilschritten` implementieren. 3. Fokussierte Tests grün. | — | `aggregator/nachweis.py` (neu), `aggregator/tests/test_nachweis.py` (neu) | Keine Überschneidung mit anderen Aufgaben (nur neue Dateien); **Startpunkt, nicht parallel zu P2/P3** (gleiche Dateien). |
| P2: Laufbericht-Validierung, Belegprüfung, Nachweis-CLI | hoch | 1. T41–T44 in `aggregator/tests/test_nachweis.py` ergänzen; rot. 2. `pruefe_laufbericht`, `pruefe_belege`, `pruefe_nachweis`, `NachweisPruefung`, `haupt`/CLI `pruefen` implementieren. 3. Tests grün, `python3 -m aggregator.nachweis pruefen --help` prüfen. | P1 (nutzt Status-/Exit-Konstanten) | `aggregator/nachweis.py`, `aggregator/tests/test_nachweis.py` | **Sequenziell nach P1** (gleiche Dateien). Keine Überschneidung mit A3/A4/A6/A9-Dateien. |
| P3: Idempotenz/Force/lauf_id, Archivierung, Belegaufbewahrung | hoch | 1. T45–T50 in `aggregator/tests/test_nachweis.py` ergänzen; rot. 2. `entscheide_nachlauf`, `NachlaufEntscheidung`, `belege_zusammenfuehren`, `roh_beleg_bestand`, `vorbereiten_nachlauf`, `NachlaufVorbereitung` implementieren. 3. Tests grün; prüfen, dass Rohbelege und Archive unverändert bleiben. | P1 (Statuswerte); sinnvoll nach P2 | `aggregator/nachweis.py`, `aggregator/tests/test_nachweis.py` | **Sequenziell nach P2** (gleiche Dateien). Keine Überschneidung mit A4-`writer.py` (nur Vertrag, siehe Q2). |
| P4: Additive Laufbericht-Felder und erweiterte Validierung | mittel | 1. T51 in `aggregator/tests/test_laufbericht.py` und T52 in `aggregator/tests/test_nachweis.py` schreiben; rot. 2. Felder am Ende von `Laufbericht` ergänzen; Validierung um Zeitstempel/`dauer_sekunden`/`teilresultate` erweitern. 3. Tests grün, A1-T13–T20 und T20 unverändert grün. | P1, P2; **A3-Release** (Lock auf `laufbericht.py`/`test_laufbericht.py`) | `aggregator/laufbericht.py` (additiv), `aggregator/tests/test_laufbericht.py` (additiv), `aggregator/tests/test_nachweis.py` | **Konflikt mit A3** (Claim auf `aggregator/laufbericht.py`, `aggregator/tests/test_laufbericht.py`): nicht parallel zu A3; erst nach A3-Release oder Rückabstimmung durch PM. Inhaltlich additiv (Defaults, keine Umbenennung); A9-Felder unberührt. |
| P5: Spec-/Doku-Ergänzung (`documenter`) | mittel | 1. T54 gegenlesen. 2. `wissen/projekt/technische-spec.md` um Status-/Exit-Mapping inkl. `teilweise`, Blockade- vs. Fehler-Codes, `aggregator/nachweis.py`/CLI `pruefen`, `--force`/`lauf_id`-Semantik, Archivname, Belegaufbewahrung, additive Laufbericht-Felder und `teilweise`-Definition ergänzen. | P1–P3 (exakte Namen/Felder); P4 (Feldliste) | `wissen/projekt/technische-spec.md` | **Konflikt mit A9-P4** (gleiche Spec-Datei): nur seriell/nacheinander durch `documenter`, nach A9-P4 oder abgestimmt mit PM; **parallel zu P4 möglich** (P4 ist Code). |
| P6: Nachweis-Szenario & Regression (`tester`) | hoch | 1. T53 (`python3 -m pytest aggregator/tests/ -q`, `--help`) bestätigen. 2. K1/S3 nach A9-S1 und K2 in temporärem Projektroot ausführen; Ausgaben/Exit-Codes dokumentieren. 3. Keine Änderungen an `daten/` bestehender Läufe. | P1–P4 (Code); A9-S1 für K1/S3 | `daten/roh/<datum>/**`, `daten/laeufe/<datum>/**` (gitignored, nur lesen bzw. temporäre Pfade außerhalb); `wissen/aufgaben/a8-laufnachweis-und-fallback.md` (`# Ergebnisse`) | Keine Überschneidung mit Coder-Dateien; **sequenziell nach P1–P4**. Nicht parallel zu P7. |
| P7: OKF-Abschluss (`documenter`) | niedrig | Nach P6 Feature-/Index-/Log-Einträge zu A8 aktualisieren. | P6 | `wissen/features/opencode-tageslauf.md`, `wissen/features/tagesvorschau-aggregation.md`, `wissen/features.md`, `wissen/log.md`, ggf. `wissen/aufgaben/index.md` | Sequenziell nach P6; kein Konflikt mit Code-Paketen. |

## Konflikt- und Abhängigkeitsprüfung

- **A3-Claim auf `aggregator/laufbericht.py` und `aggregator/tests/test_laufbericht.py`:** P1–P3 fassen beide Dateien nicht an; sie importieren `Laufbericht`/`schreibe_laufbericht` nur unverändert. P4 ist der einzige A8-Berührungspunkt und **Konflikt**: `laufbericht.py` bleibt bis A3-Release gesperrt; P4 wird erst danach (oder nach ausdrücklicher Rückabstimmung durch den PM) beauftragt. Änderungen bleiben strikt additiv (neue Felder mit Defaults am Ende), damit A1/A3/A9-Konstruktionen gültig bleiben.
- **A6-CLI-Grenze:** A6 hält `aggregator/cli.py`, `lauf.py`, `opencode_runner.py`, `__main__.py` sowie `test_cli.py`, `test_lauf.py`, `test_opencode_runner.py`. A8 ändert keine dieser Dateien und liefert lediglich die importierbaren Bausteine aus `aggregator/nachweis.py` plus den Vertrag im Abschnitt „Vertrag für A6“. A8 definiert keine `run`-CLI-Optionen und kein Argumentparsing für `--force` in `python3 -m aggregator run`.
- **A4-Writer-Grenze:** `aggregator/writer.py` und `tests/test_writer.py` werden von A8 nicht geändert. A8 liefert die Nachweis-/Duplikatlogik für Belege und Laufbericht; die Wochendateien-Idempotenz (Laufmarker / Tagesblock) bleibt A4. Vertragliche Anforderung (Q2): Die Duplikaterkennung in A4 muss sich auf `(datum, quelle)` beziehen, damit ein Nachlauf mit neuer `lauf_id` keinen zweiten Tagesblock erzeugt. Das ist eine Abstimmung zwischen A4/A6, keine Code-Änderung in A8.
- **A9-Additivität:** `lauf.json` wird nur in P4 additiv erweitert; A9-Felder und -Belegpfade (`uebersicht.html`, `artikel.html`, `artikel.txt`, `artikel.png`, `blockade_*.png`) bleiben unverändert. `aggregator/live_lauf.py`, `tagesvorschau.py`, `beschaffung.py`, `moli_browser.py` werden nicht geändert; das `Browser`-Protocol bleibt unberührt. T37 prüft die Mapping-Parität zu `live_lauf` nur lesend.
- **A1-Kompatibilität:** A1-Felder und -Tests bleiben grün; T51/T52 und P4 testen die Verträglichkeit. Keine Umbenennung von `fehler_code`-Werten aus A1/A9.
- **A2/A5/A7:** Keine gemeinsamen Dateien (`parser.py`, `browser.py`, `quellen/` bleiben unberührt).
- **Spec-Datei:** `wissen/projekt/technische-spec.md` wird bereits von A9-P4 bearbeitet; A8-P5 ist **Konflikt** und wird nur seriell/nach Abstimmung durch den `documenter` ergänzt.
- **Laufzeitdaten:** `daten/roh/` und `daten/laeufe/` sind bereits in `.gitignore`; das neue Archiv `daten/laeufe/<datum>/lauf_<alte_lauf_id>.json` liegt darunter und bleibt unversioniert. Kein `.gitignore`-Eintrag in A8 nötig.
- **Reihenfolge Kurzfassung:** P1 → P2 → P3 → (P4 nach A3-Release; P5 parallel zu P4 möglich, Spec-Konflikt mit A9 beachten) → P6 → P7.

## Offene Punkte / Default-Annahmen (nicht blockierend)

- **Q1 (Default): Exit-Code für `teilweise`.** Die Spec nennt `1` für „Teil-/Fehler mit Bericht“; `teilweise` wird daher auf Exit `1` abgebildet. `nicht_gefunden` bleibt wie in A9 (Default Q2) Exit `1`.
- **Q2 (Default): Writer-Idempotenz auf Tagesebene.** Damit ein Nachlauf mit neuer `lauf_id` keine doppelten Einträge in den Wochendateien erzeugt, muss die Duplikaterkennung von A4 auf `(datum, quelle)` bzw. Termin-`termin_id` basieren, nicht allein auf der `lauf_id` im Laufmarker. A8 verlangt dies vertraglich; die Umsetzung liegt bei A4 und wird mit A6 abgestimmt. Bis dahin gilt: A8-Tests prüfen Beleg- und Laufbericht-Duplikatfreiheit, nicht den Writer.
- **Q3 (Default): Archivbenennung.** Alte `lauf.json` wird nach `daten/laeufe/<datum>/lauf_<alte_lauf_id>.json` kopiert; existiert das Ziel bereits, wird es nicht überschrieben. Fehlt eine lesbare `lauf_id`, heißt das Archiv `lauf_unbekannt.json`. Es gibt keine automatische Löschung alter Archive.
- **Q4 (Default): Eigene Exit-Codes der Prüf-CLI.** `python3 -m aggregator.nachweis pruefen` nutzt `0`/`1`/`2` für Prüfergebnis/Aufruffehler und ist rein lesend; diese Codes sind unabhängig von den Lauf-Exit-Codes (`0/1/2/3`), die A6 setzt.
- **Q5 (Default): Fail-closed-Statusnormalisierung.** Unbekannte Rohstatus werden zu `fehler`; unbekannte `fehler_code`-Werte gelten als Fehler (nicht als Blockade). `nicht_gefunden` ohne `fehler_code` bleibt `nicht_gefunden`.
- **Q6 (Default): Additive Laufbericht-Felder in P4.** Aufnahme der Spec-Felder `session_id`, `dauer_sekunden`, `terminanzahl`, `recherchiert`, `nicht_gefunden`, `schreibziele` sowie `gestartet_am`, `beendet_am`, `teilresultate`, `vorlauf_lauf_id`; alle mit Defaults, keine Pflichtfelder. P4 wartet auf A3-Release (Konflikt). Falls A3 dieselben Felder bereits ergänzt, übernimmt A8 sie und ergänzt nur noch fehlende Felder (Abstimmung im Review).
- **Q7 (Default): `Teilresultat.status` nutzt dieselben fünf Statuswerte.** Leere Statusliste in `status_aus_teilschritten` ist ein Programmierfehler (`ValueError`); die aufrufende Orchestrierung (A6) fängt das ab.

# Kontext

- User Story: [us-08-laufnachweis-und-fallback](/projekt/user-stories/us-08-laufnachweis-und-fallback.md)
- Feature: [Agentischer Browser-Worker](/features/agentischer-browser-worker.md)
- Feature: [OpenCode-Tageslauf](/features/opencode-tageslauf.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Laufbericht, Fehlerbehandlung, Exit-Codes, Belegpfade, Idempotenz.

# Betroffene Dateien

**Neu:**

- `aggregator/nachweis.py` (`STATUS_EXIT_CODES`, `exit_code`, `klassifiziere_fehler`, `effektiver_status`, `Teilresultat`, `status_aus_teilschritten`, `pruefe_laufbericht`, `pruefe_belege`, `pruefe_nachweis`, `NachweisPruefung`, `entscheide_nachlauf`, `NachlaufEntscheidung`, `belege_zusammenfuehren`, `roh_beleg_bestand`, `vorbereiten_nachlauf`, `NachlaufVorbereitung`, CLI `python3 -m aggregator.nachweis pruefen`)
- `aggregator/tests/test_nachweis.py` (T37–T50, T52, T53)

**Geändert:**

- `aggregator/laufbericht.py` (P4, additiv: neue Felder mit Defaults am Ende; **Konflikt mit A3-Claim**)
- `aggregator/tests/test_laufbericht.py` (P4, T51 additiv; **Konflikt mit A3-Claim**)
- `wissen/projekt/technische-spec.md` (P5, additive Ergänzung durch `documenter`; **Konflikt mit A9-P4**, nur seriell)
- `wissen/aufgaben/a8-laufnachweis-und-fallback.md` (Planung durch `planner`; `# Ergebnisse` je Übergabe durch `coder`/`reviewer`/`tester`/`documenter`)
- `wissen/features/opencode-tageslauf.md`, `wissen/features/tagesvorschau-aggregation.md`, `wissen/features.md`, `wissen/log.md`, ggf. `wissen/aufgaben/index.md` (P7, OKF-Pflege durch `documenter`)

**Nicht geändert (bewusste Abgrenzung):**

- `aggregator/live_lauf.py`, `aggregator/tagesvorschau.py`, `aggregator/beschaffung.py`, `aggregator/moli_browser.py` (A9/A1 bleiben unberührt)
- `aggregator/cli.py`, `aggregator/lauf.py`, `aggregator/opencode_runner.py`, `aggregator/__main__.py` und `aggregator/tests/test_cli.py`, `test_lauf.py`, `test_opencode_runner.py` (A6-CLI-Verdrahtung)
- `aggregator/writer.py`, `aggregator/tests/test_writer.py` (A4-Writer/Idempotenz)
- `aggregator/parser.py`, `aggregator/browser.py`, `aggregator/quellen/` (A2/A5/A7)

**Zur Laufzeit erzeugt (gitignored, nicht handgepflegt):**

- `daten/laeufe/<datum>/lauf.json` (Laufbericht, wird bei Nachlauf atomar ersetzt)
- `daten/laeufe/<datum>/lauf_<alte_lauf_id>.json` (Archiv des vorherigen Laufberichts bei Nachlauf)
- `daten/roh/<datum>/**` (Belege; bleiben bei Nachlauf erhalten und werden nicht gelöscht)
- `.browser-profile/` (bestehend, unberührt)

# Ergebnisse

## 2026-12-17 — documenter (P5: Spec-Ergänzung, P7: OKF-Abschluss)

**Ergebnis:** `wissen/projekt/technische-spec.md` additiv um den Abschnitt „Laufnachweis, Fehlerklassifikation und manueller Nachlauf (A8)“ ergänzt (Status-/Exit-Mapping inkl. `teilweise`→1, Blockade-/Fehler-Codes, fail-closed `effektiver_status`, `teilweise`/Teilresultate, `aggregator/nachweis.py` und Prüf-CLI, `--force`/`lauf_id`-Semantik, Archivierung/Belegaufbewahrung, additive Laufbericht-Felder); bestehende A1/A3/A6/A9-Abschnitte unverändert. OKF gepflegt: `wissen/features/opencode-tageslauf.md`, `wissen/features.md`, `wissen/log.md` (Tagesabschnitt 2026-12-17) und `wissen/aufgaben/index.md` (A8 nach Laufende verschoben); `wissen/features/tagesvorschau-aggregation.md` unverändert, da A8 dort nicht zugeordnet ist.
**Befunde:** T54 gegen die Spec geprüft: alle geforderten Punkte genannt.
**Offene Punkte:** S3 wartet extern auf A9-S1; endgültiger Aufgabenstatus und Commit durch den PM.
**Belege:** `wissen/projekt/technische-spec.md`, `wissen/aufgaben/a8-laufnachweis-und-fallback.md`, OKF-Dateien.

## 2026-12-17 — reviewer (Review P1–P3 und P4)

**Ergebnis:** P1–P3 nach Rücklauf/Nachbesserung freigegeben; P4 ohne kritische Befunde freigegeben.
**Befunde:** A3-Felder `recherchiert`/`nicht_gefunden` bleiben erhalten; additive Felder und Validierung entsprechen dem Plan; 26 fokussierte Tests und Gesamtsuite mit 248 passed.
**Offene Punkte:** keine kritischen; S3 bleibt extern von A9-S1 abhängig.
**Belege:** `aggregator/nachweis.py`, `aggregator/laufbericht.py`, `aggregator/tests/test_nachweis.py`, `aggregator/tests/test_laufbericht.py`.

## 2026-12-17 — coder (P4: additive Laufbericht-Felder und erweiterte Validierung)

**Ergebnis:** `aggregator/laufbericht.py` additiv um `gestartet_am`, `beendet_am`, `dauer_sekunden`, `session_id`, `terminanzahl`, `schreibziele`, `teilresultate` und `vorlauf_lauf_id` erweitert (alle mit Defaults am Ende; A3-Felder `recherchiert`/`nicht_gefunden` erhalten). T51 in `aggregator/tests/test_laufbericht.py` und T52 in `aggregator/tests/test_nachweis.py` ergänzt.
**Befunde:** 26 fokussierte Tests grün, Gesamtsuite 248 passed.
**Offene Punkte:** keine.
**Belege:** `aggregator/laufbericht.py`, `aggregator/tests/test_laufbericht.py`, `aggregator/tests/test_nachweis.py`.

## 2026-12-17 — coder (P1–P3: Status-/Exit-Mapping, Nachweisprüfung, Nachlauf; inkl. Nachbesserung)

**Ergebnis:** `aggregator/nachweis.py` neu umgesetzt (`STATUS_EXIT_CODES`, `exit_code`, `klassifiziere_fehler`, `effektiver_status`, `Teilresultat`, `status_aus_teilschritten`, `pruefe_laufbericht`, `pruefe_belege`, `pruefe_nachweis`, `NachweisPruefung`, `entscheide_nachlauf`, `NachlaufEntscheidung`, `belege_zusammenfuehren`, `roh_beleg_bestand`, `vorbereiten_nachlauf`, `NachlaufVorbereitung`, CLI `haupt`/`pruefen`); `aggregator/tests/test_nachweis.py` mit T37–T50, T52, T53 ergänzt. 21+ Tests grün.
**Befunde:** Nachbesserung nach Rücklauf umgesetzt; Review danach freigegeben.
**Offene Punkte:** P4 war bis A3-Release gesperrt; siehe eigener Eintrag.
**Belege:** `aggregator/nachweis.py`, `aggregator/tests/test_nachweis.py`.

## 2026-12-17 — tester (P6: Nachweis-Szenario & Regression)

**Ergebnis:** Regression, K1 und K2 bestanden; S3 ist extern blockiert (A9-S1 fehlt noch). Keine Code-Änderungen durch `tester`; keine Datei unter `daten/` verändert.

**Befunde & Belege:**

- **T53 Regression:** `python3 -m pytest aggregator/tests/ -q` → `248 passed`, Exit `0`. `python3 -m aggregator.nachweis --help` → Exit `0` (zeigt Subbefehl `pruefen`). Fokussiert zur Bestätigung: `python3 -m pytest aggregator/tests/test_nachweis.py aggregator/tests/test_laufbericht.py -q` → `26 passed`, Exit `0`.
- **K1 (2026-12-15):** `python3 -m aggregator.nachweis pruefen --datum 2026-12-15` → Exit `0`; Ausgabe `vorhanden=ja`, `status=blockiert`, `exit_code=3`, `belege_geprueft=2`, `beleg_bestand=daten/roh/2026-12-15/blockade_uebersicht.png,daten/roh/2026-12-15/uebersicht.html`, `pruefung=ok`. Mit `--json` → Exit `0`, `bericht_probleme: []`, `beleg_probleme: []`, `ok: true`. `blockiert` ist ein gültiger Bericht; die Prüf-CLI bestätigt ihn daher mit Exit `0`.
- **K1 (2026-12-16):** `python3 -m aggregator.nachweis pruefen --datum 2026-12-16` → Exit `0`; Ausgabe `vorhanden=ja`, `status=nicht_gefunden`, `exit_code=1`, `belege_geprueft=1`, `pruefung=ok`. Mit `--json` → Exit `0`, `bericht_probleme: []`, `beleg_probleme: []`, `ok: true`. (Hinweis: Unter `daten/laeufe/2026-12-16/` liegt bereits ein `nicht_gefunden`-Bericht; das ist kein `erfolg`-Lauf im Sinne von S3.)
- **K2 (temporärer Projektroot `/tmp/opencode/a8-k2-20261217`, außerhalb des Repos):**
  - Gültiger `erfolg`-Bericht mit 3 nicht-leeren Belegen unter `daten/roh/2026-12-16/` → Exit `0`, `vorhanden=ja`, `status=erfolg`, `exit_code=0`, `belege_geprueft=3`, `pruefung=ok`; `--json` → Exit `0`, `ok: true`, `bericht_probleme: []`, `beleg_probleme: []`, alle erwarteten Schlüssel vorhanden.
  - Fehlender Beleg (`artikel.png` entfernt) → Exit `1`, `problem=beleg fehlt: daten/roh/2026-12-16/artikel.png`, `pruefung=fehlerhaft`; `--json` → Exit `1`, `beleg_probleme: ["beleg fehlt: daten/roh/2026-12-16/artikel.png"]`, `ok: false`.
  - Ungültige Dauer (`dauer_sekunden=-1`) → Exit `1`, `problem=dauer_sekunden: darf nicht negativ sein`, `pruefung=fehlerhaft`.
  - Datum-Abweichung (Bericht `2026-12-15` beim Prüfdatum `2026-12-16`) → Exit `1`, `problem=datum: Bericht weicht vom Prüfdatum ab ('2026-12-15' != '2026-12-16')` sowie Meldungen `beleg außerhalb daten/roh/2026-12-15/` je Beleg, `pruefung=fehlerhaft`.
  - Verzeichnis ohne `lauf.json` → Exit `1`, `vorhanden=nein`, `problem=laufbericht fehlt: daten/laeufe/2026-12-16/lauf.json`, `pruefung=fehlerhaft`.
  - Aufruffehler: `--datum ungueltig` → Exit `2`, stderr `Fehler: argument --datum: Ungültiges Datum 'ungueltig' (erwartet YYYY-MM-DD)`; fehlendes `--datum` → Exit `2`, stderr `Fehler: the following arguments are required: --datum`. Keine Dateien angelegt.
- **Unveränderlichkeit `daten/`:** SHA-256 aller Dateien unter `daten/` vor und nach K1/K2 identisch (`diff` Exit `0`); temporärer K2-Root lag ausschließlich unter `/tmp/opencode/a8-k2-20261217`.
- **S3 (Live-Erfolg):** **blockiert (extern: A9-S1 fehlt noch)**. Unter `daten/laeufe/` existieren weiterhin nur `2026-12-15/lauf.json` (`status=blockiert`, `lauf_id=c75e70d2f350`) und `2026-12-16/lauf.json` (`status=nicht_gefunden`, `lauf_id=8e13b51d40e2`); kein `erfolg`-Bericht mit vollständigen Belegen. Nicht bestanden im Sinne der S3-Definition, aber kein A8-Fehler.

**Offene Punkte:**

- A9-S1 muss einen echten `erfolg`-Lauf mit Belegen unter `daten/roh/<datum>/` erzeugen; danach K1/S3 erneut ausführen und `belege_geprueft` gegen die Belegliste in `lauf.json` abgleichen.
- T54 (Spec-Prüfung) liegt außerhalb von P6 (P5/reviewer/documenter).
