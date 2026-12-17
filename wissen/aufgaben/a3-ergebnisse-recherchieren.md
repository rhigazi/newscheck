---
type: Task
title: 'A3: Ergebnis je Termin im Internet recherchieren'
description: Für jeden geparsten Termin recherchiert der Aggregator das tatsächliche
  Ergebnis im Internet und dokumentiert es mit Status und Quellenangabe.
task_status: zur Abnahme
phase: 9 Abnahme
aktuell: ""
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-03-ergebnisse-recherchieren.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass zu jedem Termin recherchiert wird, was inzwischen zum Ergebnis bekannt ist, damit die Tagesdateien nicht nur Erwartungen, sondern auch die eingetretenen Fakten als Analysegrundlage enthalten.

# Akzeptanzkriterien

- **(AK1)** Jeder Termin erhält ein Rechercheergebnis mit Status, Ergebnistext, Quelle(n), Abrufzeitpunkt und Konfidenz.
- **(AK2)** Bevorzugt werden offizielle Quellen und seriöse Nachrichtenagenturen; keine Quelle bedeutet Status `nicht_gefunden`.
- **(AK3)** Verschiebung, Absage und kein auffindbares Ergebnis werden als eigene Statuswerte dokumentiert statt stillschweigend ignoriert.
- **(AK4)** Ergebnisse werden nicht erfunden; jede Aussage im Ergebnistext stützt sich auf eine angegebene Quelle.
- **(AK5)** Der Laufbericht weist Anzahl recherchierter und nicht gefundener Termine aus.

# Testfälle (TDD)

Alle Unit-/Integrationstests laufen ohne Live-Website, ohne Netzwerk und ohne Moli- oder OpenCode-Prozess; der Recherche-Runner wird als injizierbares Callable gemockt. Ausführung: `python3 -m pytest aggregator/tests/test_recherche.py aggregator/tests/test_laufbericht.py -q` (danach `python3 -m pytest aggregator/tests/ -q`). Die Nummerierung setzt A1 (T1–T20) und A9 (T21–T36) fort; T61–T63 sind Regressionstests aus der Review-Nachbesserung. Die AK-Kürzel beziehen sich auf die nummerierten Akzeptanzkriterien oben.

| Nr. | Testfall | Eingabe/Setup | Erwartetes Ergebnis | AK-Bezug | Paket |
|---|---|---|---|---|---|
| T37 | `RechercheErgebnis`/`Quelle`-Datenmodell und JSON-Serialisierung | `RechercheErgebnis(termin_id="t-1", status="veroeffentlicht", ergebnis="Jahreszahlen veröffentlicht", quellen=(Quelle(url="https://www.destatis.de/presse/2026", titel="Destatis", abgerufen_am="2026-12-17T10:30:00+01:00"),), konfidenz="hoch")`; zweites Ergebnis mit `hinweis="Termin lag in der Zukunft"` | Felder exakt gesetzt; `als_dict()` enthält `termin_id`, `status`, `ergebnis`, `quellen` (Liste von Dicts mit `url`/`titel`/`abgerufen_am`), `konfidenz`; `hinweis` nur bei gesetztem Wert enthalten; `json.dumps(als_dict(), ensure_ascii=False)` ist gültig; `set(STATUS_WERTE) == {"veroeffentlicht", "entschieden", "verschoben", "abgesagt", "kein_ergebnis", "nicht_gefunden"}` | AK1, AK3 | P1 |
| T38 | Gültiges `veroeffentlicht`-Ergebnis mit offizieller Quelle wird normalisiert | `normalisiere_rechercheergebnis("t-1", {"status": "veroeffentlicht", "ergebnis": "  Quartalszahlen veröffentlicht  ", "quellen": [{"url": "https://www.destatis.de/presse/2026", "titel": "  Destatis Pressemitteilung  "}]}, uhr=FIXE_UHR)` mit `FIXE_UHR = 2026-12-17T10:30:00+01:00` | `status == "veroeffentlicht"`; `ergebnis == "Quartalszahlen veröffentlicht"`; genau eine Quelle mit getrimmtem `titel == "Destatis Pressemitteilung"` und fehlendem `abgerufen_am` → `"2026-12-17T10:30:00+01:00"`; `konfidenz == "hoch"`; `hinweis is None`; `termin_id == "t-1"` | AK1, AK2 | P1 |
| T39 | Status `entschieden` mit Agenturquelle | `normalisiere_rechercheergebnis("t-2", {"status": "entschieden", "ergebnis": "Leitzins unverändert", "quellen": [{"url": "https://de.reuters.com/markets/zinsen", "titel": "Reuters", "abgerufen_am": "2026-12-17T09:00:00+01:00"}]}, uhr=FIXE_UHR)` | `status == "entschieden"`; `ergebnis == "Leitzins unverändert"`; Quelle erhalten; `konfidenz == "mittel"` | AK1, AK2 | P1 |
| T40 | Status `verschoben` bleibt eigener Status | `normalisiere_rechercheergebnis("t-3", {"status": "verschoben", "ergebnis": "Termin auf 15.01.2027 verschoben", "quellen": [{"url": "https://www.bundesbank.de/termin", "titel": "Bundesbank", "abgerufen_am": "2026-12-17T09:00:00+01:00"}]}, uhr=FIXE_UHR)` | `status == "verschoben"`; Ergebnistext und Quelle erhalten; `konfidenz == "hoch"`; keine Umdeutung in einen anderen Status | AK3, AK1 | P1 |
| T41 | Status `abgesagt` bleibt eigener Status | `normalisiere_rechercheergebnis("t-4", {"status": "abgesagt", "ergebnis": "Termin abgesagt", "quellen": [{"url": "https://www.dpa.com/de/termin", "titel": "dpa", "abgerufen_am": "2026-12-17T09:00:00+01:00"}]}, uhr=FIXE_UHR)` | `status == "abgesagt"`; Ergebnistext und Quelle erhalten; `konfidenz == "mittel"` | AK3, AK1 | P1 |
| T42 | Status `kein_ergebnis` bleibt eigener Status | `normalisiere_rechercheergebnis("t-5", {"status": "kein_ergebnis", "ergebnis": "Sitzung endete ohne Beschluss", "quellen": [{"url": "https://www.bundesregierung.de/termin", "titel": "Bundesregierung", "abgerufen_am": "2026-12-17T09:00:00+01:00"}]}, uhr=FIXE_UHR)` | `status == "kein_ergebnis"`; Ergebnistext und Quelle erhalten; `konfidenz == "hoch"` | AK3, AK1 | P1 |
| T43 | `nicht_gefunden` ist quellen- und ergebnislos | `normalisiere_rechercheergebnis("t-6", {"status": "nicht_gefunden", "ergebnis": "erfundener Text", "quellen": [{"url": "https://www.destatis.de/x", "titel": "Destatis", "abgerufen_am": "2026-12-17T09:00:00+01:00"}], "hinweis": "Termin lag in der Zukunft"}, uhr=FIXE_UHR)` | `status == "nicht_gefunden"`; `ergebnis == ""`; `quellen == ()` (leer); `konfidenz == "niedrig"`; `hinweis == "Termin lag in der Zukunft"` | AK4, AK1 | P1 |
| T44 | Quellenpflicht: ohne gültige Quelle wird daraus `nicht_gefunden` | Drei Raw-Mappings mit Status `veroeffentlicht` und Text `"Erfundenes Ergebnis"`: (a) `quellen: []`; (b) `quellen: [{"url": "javascript:alert(1)", "titel": "X"}, {"url": "relativ/pfad", "titel": "Y"}]`; (c) `quellen: "https://www.destatis.de/x"` (Nicht-Liste) | Alle drei ergeben `status == "nicht_gefunden"`, `ergebnis == ""`, `quellen == ()`, `konfidenz == "niedrig"`; `hinweis` ist nicht leer und enthält `"Quelle"`; keine Ausnahme | AK2, AK4 | P1 |
| T45 | Leerer Ergebnistext ist keine zulässige Aussage | `normalisiere_rechercheergebnis("t-7", {"status": "veroeffentlicht", "ergebnis": "   ", "quellen": [{"url": "https://www.destatis.de/x", "titel": "Destatis"}]}, uhr=FIXE_UHR)` | `status == "nicht_gefunden"`; `ergebnis == ""`; `quellen == ()`; `konfidenz == "niedrig"`; `hinweis` enthält `"Ergebnis"` | AK4 | P1 |
| T46 | Fehlender oder unbekannter Status wird nicht erfunden | (a) `{"ergebnis": "Text", "quellen": [gültige Quelle]}`; (b) `{"status": "spekuliert", "ergebnis": "Text", "quellen": [gültige Quelle]}` | Beide `status == "nicht_gefunden"`, `ergebnis == ""`, `quellen == ()`, `konfidenz == "niedrig"`, nicht-leerer `hinweis`; keine Ausnahme | AK4 | P1 |
| T47 | Agenten-JSON wird robust geparst | Gültiges JSON-String-Objekt (`json.dumps` eines `veroeffentlicht`-Mappings mit offizieller Quelle) sowie `"kein json"`, `""`, `"[]"`, `None`, `[]` | JSON-String-Objekt liefert normalisiertes Ergebnis; alle ungültigen Strukturen liefern `nicht_gefunden` mit nicht-leerem `hinweis` und ohne Ausnahme | AK4 | P1 |
| T48 | Quellen-Normalisierung: URL-Prüfung, Titel-Fallback, Zeitpunkt, Dedup | `normalisiere_rechercheergebnis` mit `quellen`: (1) `{"url": "https://www.reuters.com/markets/a", "titel": "   ", "abgerufen_am": "2026-12-16T18:00:00+01:00"}`; (2) Duplikat derselben URL mit anderem Titel; (3) `{"url": "javascript:alert(1)", "titel": "Kaputt"}`; (4) `{"url": "/relativ", "titel": "Kaputt"}`; (5) `{"url": "https://www.destatis.de/presse", "titel": "Destatis", "abgerufen_am": "gestern"}` | Genau 2 Quellen (Dedup nach URL, ungültige verworfen); Reuters-Titel fällt auf `"reuters.com"` zurück; gültiger `abgerufen_am` bleibt `"2026-12-16T18:00:00+01:00"`; ungültiger `abgerufen_am` wird mit `FIXE_UHR` zu `"2026-12-17T10:30:00+01:00"`; `konfidenz == "hoch"` | AK1, AK2, AK4 | P1 |
| T49 | Status-Normalisierung: Schreibvarianten und Alias | `normalisiere_rechercheergebnis` mit `"status"` jeweils `" Veröffentlicht "`, `"VERÖFFENTLICHT"`, `"Entschieden"` sowie `"irgendwas"` (je mit gültiger Quelle und Text) | `"veroeffentlicht"` (zweimal), `"entschieden"`; `"irgendwas"` → `nicht_gefunden` mit nicht-leerem `hinweis` | AK1, AK4 | P1 |
| T50 | Quellenklassifikation offiziell/Agentur/sonstige | `klassifiziere_quelle` für `"https://www.destatis.de/DE/presse"`, `"https://www.ecb.europa.eu/press"`, `"https://www.sec.gov/news"`, `"https://de.reuters.com/markets"`, `"https://www.dpa.com/de"`, `"https://blog.example.test/x"`, `"https://WWW.REUTERS.COM/x"`, `"https://WWW.ECB.EUROPA.EU/x"`; zusätzlich `klassifiziere_quelle("https://amt.example.test/x", offizielle_domains={"amt.example.test"})` und `quellen_prioritaet` für die ersten drei Kategorien | `"offiziell"` für Destatis, ECB, SEC, ECB-Großschreibung und Custom-Domain; `"agentur"` für Reuters, dpa, Reuters-Großschreibung; `"sonstige"` für blog.example.test; `quellen_prioritaet` liefert `"offiziell"` < `"agentur"` < `"sonstige"` (z. B. 0/1/2) | AK2 | P2 |
| T51 | Quellen werden nach Priorität sortiert und stabil gehalten | `normalisiere_rechercheergebnis` mit drei Quellen in Reihenfolge `https://blog.example.test/a`, `https://www.reuters.com/b`, `https://www.destatis.de/c` (jeweils Titel/Zeit) | `result.quellen` Reihenfolge Destatis, Reuters, blog (offiziell → Agentur → sonstige) unabhängig von der Eingabereihenfolge; zweiter Aufruf liefert dieselbe Reihenfolge | AK2 | P2 |
| T52 | Konfidenzregeln | `bestimme_konfidenz` bzw. Normalisierung mit: (a) nur offizielle Quelle, (b) nur Agenturquelle, (c) zwei verschiedene sonstige Quellen, (d) eine sonstige Quelle, (e) offizielle + sonstige Quelle, (f) leere Quellenliste | (a) `"hoch"`, (b) `"mittel"`, (c) `"mittel"`, (d) `"niedrig"`, (e) `"hoch"`, (f) `"niedrig"` | AK1, AK2 | P2 |
| T53 | Agenten-Konfidenz wird nicht übernommen | Raw `veroeffentlicht` mit offizieller Quelle und `"konfidenz": "niedrig"`; Raw `nicht_gefunden` mit `"konfidenz": "hoch"` | Ersteres `konfidenz == "hoch"` (aus Quellen berechnet), zweiteres `konfidenz == "niedrig"`; ungültige Agentenwerte werden ignoriert | AK1, AK2, AK4 | P2 |
| T54 | `auftrag_aus_termin` unterstützt A2-Termin per Duck-Typing | (a) `SimpleNamespace(termin_id="t-1", termin_datum="2026-12-17", kategorie="unternehmen", uhrzeit="08:00", land="DEU", subjekt="Beispiel AG", beschreibung="Jahreszahlen", quelle_url="https://example.test/artikel", bezugsdatum="2026-12-16")`; (b) Mapping `{"termin_id": "t-2", "subjekt": "Nur Pflichtfelder"}`; (c) Objekt ohne `termin_id` | (a) `RechercheAuftrag` mit allen Werten; (b) `RechercheAuftrag` mit `termin_id="t-2"`, `subjekt` gesetzt, optionale Felder `None`/leer; (c) wirft `ValueError` mit `termin_id` in der Meldung; kein Import aus `aggregator.parser` nötig | AK1 | P3 |
| T55 | `recherchiere_termin` ruft injizierten Mock-Runner und normalisiert | Fake-Runner protokolliert Aufrufe und liefert `{"termin_id": "falsch", "status": "veroeffentlicht", "ergebnis": "Ergebnis", "quellen": [{"url": "https://www.destatis.de/x", "titel": "Destatis"}]}`; Aufruf `recherchiere_termin(termin, runner, uhr=FIXE_UHR)` | Runner genau einmal mit `RechercheAuftrag` der Termindaten aufgerufen; Ergebnis-`termin_id` ist die angeforderte `termin_id` (nicht die Raw-ID); `status == "veroeffentlicht"`, `konfidenz == "hoch"`, `abgerufen_am == "2026-12-17T10:30:00+01:00"`; kein Netzwerkzugriff | AK1, AK2 | P3 |
| T56 | Runner-Ausnahme führt zu `nicht_gefunden` statt Absturz | Fake-Runner wirft `TimeoutError("Zeitüberschreitung")`; `recherchiere_termin(termin, runner, uhr=FIXE_UHR)` | Keine Ausnahme nach außen; `status == "nicht_gefunden"`, `ergebnis == ""`, `quellen == ()`, `konfidenz == "niedrig"`; `hinweis` enthält `"fehlgeschlagen"` und die Ursache; Runner genau einmal aufgerufen | AK1, AK4 | P3 |
| T57 | `recherchiere_termine` verarbeitet alle Termine und zählt korrekt | 4 Fake-Termine in Reihenfolge; Mock-Runner liefert für t1 `veroeffentlicht` (offizielle Quelle), t2 `verschoben` (offizielle Quelle), wirft für t3 `RuntimeError("kaputt")`, liefert für t4 `nicht_gefunden`; `recherchiere_termine(termine, runner, uhr=FIXE_UHR)` | `lauf.ergebnisse` hat 4 Einträge in Eingabereihenfolge mit `termin_id` t1–t4 und Status `["veroeffentlicht", "verschoben", "nicht_gefunden", "nicht_gefunden"]`; `lauf.recherchiert == 2`; `lauf.nicht_gefunden == 2`; Runner in Reihenfolge t1–t4 aufgerufen; kein Abbruch durch t3 | AK1, AK3, AK5 | P3 |
| T58 | `Laufbericht` weist Recherche-Zähler mit Default 0 aus | In `test_laufbericht.py`: `Laufbericht(lauf_id="l-1", datum="2026-12-16", quelle="boerse-stuttgart", status="erfolg")`; zusätzlich ein Bericht mit `recherchiert=2, nicht_gefunden=1`; jeweils `schreibe_laufbericht(tmp_path / "lauf.json", bericht)` | Default-Bericht: `recherchiert == 0`, `nicht_gefunden == 0`; JSON enthält beide Schlüssel mit `0`; Bericht mit Werten schreibt `recherchiert == 2` und `nicht_gefunden == 1`; bestehende A1-Felder und T20 bleiben unverändert grün | AK5 | P4 |
| T59 | `RechercheLaufErgebnis.aktualisiere_laufbericht` setzt Zähler und persistiert sie | In `test_recherche.py`: `RechercheLaufErgebnis(ergebnisse=(Ergebnis mit veroeffentlicht, Ergebnis mit verschoben, Ergebnis mit nicht_gefunden))`; `bericht = Laufbericht(... status="erfolg")`; `lauf.aktualisiere_laufbericht(bericht)`; danach `schreibe_laufbericht(tmp_path / "lauf.json", bericht)` | `aktualisiere_laufbericht` liefert denselben Bericht zurück; `bericht.recherchiert == 2`, `bericht.nicht_gefunden == 1`; `status`, `datum`, `lauf_id` unverändert; `lauf.json` enthält `recherchiert: 2` und `nicht_gefunden: 1` | AK5 | P5 |
| T60 | Aktualisierung ist idempotent und leere Läufe setzen 0/0 | Denselben `aktualisiere_laufbericht`-Aufruf mit 2/1 zweimal hintereinander; `RechercheLaufErgebnis(ergebnisse=())` auf Bericht mit 2/1; `recherchiere_termine([], spy_runner, uhr=FIXE_UHR)` | Nach zweimaligem Aufruf weiterhin `recherchiert == 2`, `nicht_gefunden == 1` (Setzen, kein Aufsummieren); leeres Lauf-Ergebnis setzt `0`/`0`; `recherchiere_termine([])` liefert leeres Ergebnis mit `recherchiert == 0`, `nicht_gefunden == 0` und ruft den Runner nie auf | AK5 | P5 |
| T61 | Malformed URL wird ohne Ausnahme verworfen (Regression aus Review-Blocker) | `klassifiziere_quelle("http://[::1")` und `quellen_prioritaet("http://[::1")`; `normalisiere_rechercheergebnis` mit je einer kaputten Quelle neben einer gültigen Destatis-Quelle sowie nur mit der kaputten Quelle | `klassifiziere_quelle` liefert `"sonstige"` (kein `ValueError`), `quellen_prioritaet` liefert `2`; mit gültiger Zweitquelle bleibt `status == "veroeffentlicht"` und nur die Destatis-Quelle erhalten; mit ausschließlich kaputter Quelle `nicht_gefunden` mit leerem Ergebnis, leeren Quellen, `konfidenz == "niedrig"` und nicht-leerem `hinweis` | AK2, AK4 | P1/P2 (Nachbesserung) |
| T62 | Fehlende `termin_id` in `recherchiere_termine` bricht den Lauf nicht ab (Regression) | Drei Termine: gültig `t1`, Mapping ohne `termin_id`, gültig `t3`; Mock-Runner liefert für `t1` ein Ergebnis, für `t3` `nicht_gefunden`; `recherchiere_termine(termine, runner, uhr=FIXE_UHR)` | Statusfolge `["veroeffentlicht", "nicht_gefunden", "nicht_gefunden"]`; fehlerhafter Eintrag hat `termin_id == "unbekannt"`, `hinweis` nennt `termin_id`; `recherchiert == 1`, `nicht_gefunden == 2`; Runner nur für `t1` und `t3` aufgerufen | AK1, AK4 | P3 (Nachbesserung) |
| T63 | ISO-Zeit ohne Zeitzone bzw. reines Datum bleibt erhalten (Regression) | `normalisiere_rechercheergebnis` mit zwei Destatis-Quellen, `abgerufen_am` einmal `"2026-12-17T10:30:00"` (ohne Offset) und einmal `"2026-12-17"` (Datumsangabe), `uhr=FIXE_UHR` | Beide Angaben bleiben unverändert erhalten (kein Uhr-Fallback, keine Ablehnung); `konfidenz == "hoch"` | AK1 | P1 (Nachbesserung) |

## Teststrategie und Testhygiene

- **Mock-Runner statt Netzwerk:** Alle Tests injizieren ein Fake-Callable (`runner(auftrag) -> Mapping|str|Exception`); `aggregator/recherche.py` enthält keinen HTTP-/Browser-/OpenCode-Standardrunner und keine Netzwerkimporte. Die reale Anbindung an den Agenten `news-browser` erfolgt in A5/A6 über den injizierten Runner.
- **Feste Uhr:** Zeitstempel werden über eine injizierte Uhr (`uhr: Callable[[], datetime]`, Default Berlin-aware) erzeugt; Tests nutzen `FIXE_UHR = 2026-12-17T10:30:00+01:00`.
- **Keine Fixture-Dateien nötig:** Rohe Agentenantworten werden als Python-Mappings/JSON-Strings inline aufgebaut; dadurch keine zusätzlichen Fixture-Dateien und keine Kollision mit A1/A9-Fixtures.
- **Kein UI-/Moli-Szenario:** A3 ist reine Domänen-/Normalisierungslogik ohne App-UI oder Live-Seite; der `tester` führt die fokussierten pytest-Tests (T37–T63) und die Aggregator-Gesamtsuite aus.
- **Red-Green-Refactor je Paket:** Testfälle des Pakets zuerst schreiben und rot sehen, dann das Minimum implementieren, danach refaktorisieren.

# Planung (TDD)

## Leitentscheidungen

- **Ein injizierbarer Recherche-Runner, kein Netzwerk im Kern:** `aggregator/recherche.py` orchestriert die Recherche rein deterministisch. Der Runner ist ein Callable `runner(auftrag: RechercheAuftrag) -> object` (Protocol `RechercheRunner`), das rohe Agenten-/Suchdaten (Mapping, JSON-String oder Exception) liefert. Es gibt keinen Default-Runner mit HTTP-Zugriff; die echte OpenCode-/Agenten-Anbindung verdrahtet A6 (bzw. A5) über diesen Parameter. Unit-Tests nutzen ausschließlich Mock-Runner.
- **Duck-Typing zum A2-Termin:** A2 (`aggregator/parser.py`) läuft parallel und wird nicht importiert. `auftrag_aus_termin(termin)` liest Felder per Duck-Typing (Attribut oder Mapping-Schlüssel): `termin_id` (Pflicht, nicht leer), `termin_datum`, `kategorie`, `uhrzeit`, `land`, `subjekt`, `beschreibung`, optional `quelle_url`, `bezugsdatum`. Fehlende optionale Felder werden `None`/leer; fehlende `termin_id` löst `ValueError` aus. Damit entsteht keine Datei- oder Importabhängigkeit zu A2.
- **Datenmodell exakt nach Spec:** `RechercheErgebnis` enthält `termin_id`, `status`, `ergebnis`, `quellen` (Liste/Tupel von `Quelle` mit `url`, `titel`, `abgerufen_am`), `konfidenz`, optional `hinweis`. Erlaubte Statuswerte: `veroeffentlicht`, `entschieden`, `verschoben`, `abgesagt`, `kein_ergebnis`, `nicht_gefunden`. Erlaubte Konfidenzwerte: `hoch`, `mittel`, `niedrig`. Der Abrufzeitpunkt wird je Quelle geführt (Spec); `nicht_gefunden` hat keine Quelle und keinen Abrufzeitpunkt.
- **Statusnormalisierung:** Status werden getrimmt, kleingeschrieben und über eine Alias-Tabelle normalisiert (mindestens `veröffentlicht` → `veroeffentlicht`); nicht bekannte oder fehlende Statuswerte werden nicht geraten, sondern zu `nicht_gefunden` mit erklärendem `hinweis`.
- **Keine Erfindungen / Quellenpflicht:** Ein Ergebnis mit Status ungleich `nicht_gefunden` ist nur gültig, wenn ein nicht-leerer `ergebnis`-Text UND mindestens eine gültige Quelle vorhanden sind. Fehlt eines davon oder sind alle Quellen ungültig, wird das Ergebnis zu `nicht_gefunden` (`ergebnis=""`, `quellen=()`, `konfidenz="niedrig"`, `hinweis` mit Grund) normalisiert. Für `nicht_gefunden` werden mitgelieferter Text und Quellen verworfen (Status `nicht_gefunden` ist quellen- und ergebnislos).
- **Quellenvalidierung und -normalisierung:** Eine Quelle ist gültig mit absoluter `http`/`https`-URL; relative URLs und andere Schemata (z. B. `javascript:`) werden verworfen. `titel` wird getrimmt; fehlt er, wird der Hostname ohne führendes `www.` als Titel-Fallback genutzt. `abgerufen_am` wird als ISO-8601-String normalisiert; gültige Angabe bleibt erhalten, fehlende/ungültige wird mit der injizierten Uhr (`uhr()`, Default `Europe/Berlin`) ergänzt. Doppelte URLs werden (erste Angabe gewinnt) dedupliziert.
- **Quellenpriorität:** Offizielle Quellen und seriöse Nachrichtenagenturen werden bevorzugt. `klassifiziere_quelle(url, offizielle_domains=..., agentur_domains=...)` liefert `offiziell`, `agentur` oder `sonstige` anhand konfigurierbarer Domain-Mengen (Standard: offizielle Domains wie `destatis.de`, `bundesbank.de`, `bundesregierung.de`, `ecb.europa.eu`, `eurostat.ec.europa.eu`, `*.europa.eu`, `*.gov`, `*.bund.de`, `*.admin.ch`; Agenturen `reuters.com`, `dpa.com`, `dpa.de`, `afp.com`, `bloomberg.com`, `apnews.com`; Host case-insensitiv, Subdomains zählen mit). `quellen_prioritaet(url)` bildet darauf 0/1/2 ab; `normalisiere_rechercheergebnis` sortiert die Quellen stabil (offiziell → Agentur → sonstige).
- **Konfidenzregeln (Default, siehe Q1):** Deterministisch aus den normalisierten Quellen berechnet, nicht vom Agenten übernommen: `hoch`, wenn mindestens eine offizielle Quelle vorhanden ist; `mittel`, wenn mindestens eine Agenturquelle oder mindestens zwei verschiedene sonstige Quellen vorhanden sind; `niedrig`, wenn nur eine sonstige Quelle vorhanden ist oder keine Quellen/`nicht_gefunden` vorliegt. Eine Agentenangabe zu `konfidenz` wird validiert/ignoriert.
- **Robuste Agentenantwort:** `normalisiere_rechercheergebnis(termin_id, rohdaten, uhr=uhr_jetzt)` akzeptiert Mapping oder JSON-String-Objekt; kaputtes JSON, `None`, Listen/Skalare und ungültige Strukturen führen nie zu einer Ausnahme, sondern zu `nicht_gefunden` mit `hinweis`. `recherchiere_termin` fängt Runner-Exceptions (`Exception`) ab und liefert ebenfalls `nicht_gefunden` mit `hinweis` (Ursache genannt), damit ein Terminfehler die übrigen Termine nicht abbricht.
- **Laufbericht additiv erweitern:** `Laufbericht` erhält am Ende zwei Felder mit Default `0`: `recherchiert: int = 0` und `nicht_gefunden: int = 0`. Bestehende A1-Konstruktion und T20 bleiben unverändert gültig. `RechercheLaufErgebnis.recherchiert` = Anzahl Ergebnisse mit Status ≠ `nicht_gefunden`; `.nicht_gefunden` = Anzahl mit Status `nicht_gefunden`; Summe = Anzahl verarbeiteter Termine (Default, siehe Q4). `aktualisiere_laufbericht(bericht)` setzt beide Felder idempotent (kein Aufsummieren) und gibt denselben Bericht zurück; A6/A8 rufen es vor `schreibe_laufbericht` auf.
- **Abstraktion/Marktregeln:** Keine Regeln zu konkreten Personen, Unternehmen oder Datumsständen in A3; Status-/Quellenlogik ist generisch über Typen und Domänenklassen. Die inhaltliche Marktregel-Synthese bleibt A4/Zelle 4.5.

## Module und Schnittstellen

### `aggregator/recherche.py` (neu)

- Konstanten: `STATUS_WERTE`, `KONFIDENZ_WERTE`, `OFFIZIELLE_DOMAINS`, `AGENTUR_DOMAINS`, `QUELLEN_RANG`.
- `uhr_jetzt() -> datetime`: Berlin-bewusste Default-Uhr für Normalisierung/Zeitfallbacks (eigene kleine Hilfsfunktion, keine Abhängigkeit zu `beschaffung.py`/Moli).
- `@dataclass(frozen=True) Quelle`: `url: str`, `titel: str`, `abgerufen_am: str`; `als_dict() -> dict[str, str]`.
- `@dataclass(frozen=True) RechercheErgebnis`: `termin_id: str`, `status: str`, `ergebnis: str`, `quellen: tuple[Quelle, ...]`, `konfidenz: str`, `hinweis: str | None = None`; `als_dict() -> dict` (Spec-Felder; `hinweis` nur bei gesetztem Wert).
- `@dataclass(frozen=True) RechercheAuftrag`: `termin_id: str`, `termin_datum: str`, `kategorie: str`, `uhrzeit: str | None`, `land: str | None`, `subjekt: str`, `beschreibung: str`, `quelle_url: str | None = None`, `bezugsdatum: str | None = None`.
- `class RechercheRunner(Protocol)`: `__call__(auftrag: RechercheAuftrag) -> object`.
- `@dataclass(frozen=True) RechercheLaufErgebnis`: `ergebnisse: tuple[RechercheErgebnis, ...]`; Properties `recherchiert: int`, `nicht_gefunden: int`; Methode `aktualisiere_laufbericht(bericht: Laufbericht) -> Laufbericht`.
- `klassifiziere_quelle(url: str, *, offizielle_domains: Collection[str] | None = None, agentur_domains: Collection[str] | None = None) -> str` und `quellen_prioritaet(...) -> int`.
- `bestimme_konfidenz(quellen: Sequence[Quelle]) -> str`.
- `normalisiere_rechercheergebnis(termin_id: str, rohdaten: object, uhr: Callable[[], datetime] = uhr_jetzt) -> RechercheErgebnis`.
- `auftrag_aus_termin(termin: object) -> RechercheAuftrag`.
- `recherchiere_termin(termin: object, runner: RechercheRunner, uhr: Callable[[], datetime] = uhr_jetzt) -> RechercheErgebnis`.
- `recherchiere_termine(termine: Iterable[object], runner: RechercheRunner, uhr: Callable[[], datetime] = uhr_jetzt) -> RechercheLaufErgebnis` (sequenziell, Reihenfolge erhalten, kein Abbruch bei Einzelterm-Fehler).

### `aggregator/laufbericht.py` (geändert)

- `Laufbericht` erhält additiv `recherchiert: int = 0` und `nicht_gefunden: int = 0` (nach `quellen_abrufe`, alle neuen Felder mit Default). `schreibe_laufbericht` bleibt atomar/UTF-8 und schreibt die Felder automatisch über `asdict` mit.
- Keine Umbenennung/Entfernung bestehender A1-Felder; `test_laufbericht.py::test_t20...` bleibt unverändert.

### Schnittstelle zu A2 (Termin) und A6 (Runner)

- **A2 → A3:** Erwartete Terminattribute gemäß Technischer Spec: `termin_id`, `termin_datum`, `kategorie`, `uhrzeit`, `land`, `subjekt`, `beschreibung`, optional `quelle_url`, `bezugsdatum`. A3 importiert `parser.py` nicht und ruft `auftrag_aus_termin` mit dem fertigen Termin auf; dadurch kann A2 parallel implementiert werden.
- **A5/A6 → A3:** A6 (oder ein späterer Runner-Adapter) übergibt ein Callable, das die Suchanfrage/Agentenantwort liefert; A3 erwartet nur `runner(auftrag) -> Mapping|JSON-String`. Nach `lauf = recherchiere_termine(termine, runner)` ruft A6 `lauf.aktualisiere_laufbericht(bericht)` vor `schreibe_laufbericht` auf. A3 legt keinen OpenCode-/Moli-Aufruf an.

## Granulare Umsetzungspakete (Reihenfolge, Abhängigkeiten, Konflikte)

| Paket | Priorität | Ziel und TDD-Schritte | Abhängigkeiten | Betroffene Dateien | Konfliktmarkierung |
|---|---|---|---|---|---|
| P1: Datenmodell & Normalisierung/Validierung | hoch | 1. Tests T37–T49 in `aggregator/tests/test_recherche.py` schreiben und rot laufen lassen. 2. `aggregator/recherche.py` mit `Quelle`, `RechercheErgebnis`, Status-/Quellen-Normalisierung, Quellenpflicht, `nicht_gefunden`-Fallback, JSON-String-Parsing und Uhr-Fallback implementieren. 3. Tests grün, Red-Green-Refactor. | — | `aggregator/recherche.py` (neu), `aggregator/tests/test_recherche.py` (neu) | Gleiche Dateien wie P2/P3/P5 → **nicht parallel** zu P2/P3/P5. P4 ist dateidisjunkt und parallel möglich. |
| P2: Quellenpriorität & Konfidenzregeln | hoch | 1. Tests T50–T53 schreiben (rot). 2. `klassifiziere_quelle`, `quellen_prioritaet`, `bestimme_konfidenz`, Domain-Mengen, Sortierung in der Normalisierung und Ignorieren der Agenten-Konfidenz implementieren. 3. Tests grün. | P1 | `aggregator/recherche.py`, `aggregator/tests/test_recherche.py` | **Sequenziell nach P1**; gleiche Dateien wie P3/P5 → nicht parallel zu diesen. |
| P3: Termin-Auftrag & Runner-Orchestrierung | hoch | 1. Tests T54–T57 schreiben (rot). 2. `RechercheAuftrag`, `auftrag_aus_termin` (Duck-Typing), `recherchiere_termin`, `recherchiere_termine`, `RechercheLaufErgebnis`-Properties implementieren; Runner-Exceptions abfangen. 3. Tests grün, kein Netzwerkimport. | P1, P2 | `aggregator/recherche.py`, `aggregator/tests/test_recherche.py` | **Sequenziell nach P2**; gleiche Dateien wie P5 → nicht parallel. Keine Dateien von A2/A9 berührt. |
| P4: Laufbericht-Felder | mittel | 1. T58 in `aggregator/tests/test_laufbericht.py` schreiben und rot sehen (Feld fehlt). 2. `Laufbericht` um `recherchiert: int = 0`, `nicht_gefunden: int = 0` ergänzen; bestehende T20/Gesamtsuite grün halten. | — | `aggregator/laufbericht.py`, `aggregator/tests/test_laufbericht.py` | **Parallel zu P1–P3 möglich** (getrennte Dateien; Feldnamen `recherchiert`/`nicht_gefunden` sind der feste Vertrag für P5). Nicht mit A8/A1-Änderungen an `laufbericht.py` parallel planen. |
| P5: Statistik-Anbindung & Idempotenz | mittel | 1. Tests T59–T60 in `aggregator/tests/test_recherche.py` schreiben (rot). 2. `RechercheLaufErgebnis.aktualisiere_laufbericht` implementieren (setzt Zähler idempotent, gibt Bericht zurück); Zählregeln aus T57/T59/T60 umsetzen. 3. Tests grün. | P3, P4 | `aggregator/recherche.py`, `aggregator/tests/test_recherche.py` | **Sequenziell nach P3 und P4**; gleiche Dateien wie P1–P3 → nicht parallel. |
| P6: OKF-/Doku-Abschluss (`documenter`, nachgelagert) | niedrig | Nach grünem Review/Test: A3-Ergebnisse, Feature-/Index-/Log-Pflege gemäß OKF-Regeln dokumentieren; keine Codeänderung. | P1–P5 + Review/Test | `wissen/aufgaben/a3-ergebnisse-recherchieren.md` (`# Ergebnisse`), `wissen/features/tagesvorschau-aggregation.md`, `wissen/features.md`, `wissen/log.md`, ggf. `wissen/aufgaben/index.md` | Keine Überschneidung mit den Coder-Paketen; sequenziell nach Review/Test. |

## Konflikt- und Abhängigkeitsprüfung

- **Innerhalb A3:** P1, P2, P3 und P5 ändern dieselben Dateien (`aggregator/recherche.py`, `aggregator/tests/test_recherche.py`) und müssen sequenziell in dieser Reihenfolge laufen. P4 ändert ausschließlich `aggregator/laufbericht.py` und `aggregator/tests/test_laufbericht.py` und kann parallel zu P1–P3 an eine zweite `coder`-Session gehen; P5 wartet auf P3 und P4. Keine zwei Pakete schreiben gleichzeitig in dieselbe Datei.
- **Gegen A9:** Keine Überschneidung. A9 berührt `aggregator/moli_browser.py`, `aggregator/beschaffung.py`, `aggregator/tests/test_moli_browser.py`, `aggregator/tests/test_beschaffung.py`, `aggregator/tagesvorschau.py`, `aggregator/tests/test_tagesvorschau.py`, `aggregator/live_lauf.py`, `aggregator/tests/test_live_lauf.py`, `.opencode/agents/news-browser.md`, `wissen/projekt/live-pruefung.md`, `wissen/projekt/technische-spec.md`, `.gitignore`. A3 berührt keine dieser Dateien; A3 importiert auch nicht `beschaffung.py`/`moli_browser.py` (eigene Berlin-Uhr in `recherche.py`).
- **Gegen A2:** A2 bearbeitet `aggregator/parser.py`, `aggregator/tests/test_parser.py`, `aggregator/tests/fixtures/tagesvorschau_beispiel.txt`. A3 berührt keine davon und importiert nicht aus `parser.py`; die Kopplung ist ausschließlich das dokumentierte Duck-Typing in `auftrag_aus_termin`.
- **Gegen A4:** A4 bearbeitet `aggregator/writer.py`, `aggregator/tests/test_writer.py`. A3 berührt keine davon; A4 konsumiert später `RechercheErgebnis.als_dict()`/`quelle.als_dict()` als Datenvertrag.
- **Gegen A6:** A6 bearbeitet `aggregator/__main__.py`, `aggregator/cli.py`, `aggregator/lauf.py`, `aggregator/opencode_runner.py` und zugehörige Tests. Keine Dateiüberschneidung; A6 ist Konsument von `recherchiere_termine`/`aktualisiere_laufbericht` und ergänzt den Runner-Standardpfad. Änderungen an `aggregator/laufbericht.py` durch A6 sind nur additiv und dürfen die A3-Felder nicht umbenennen.
- **Gegen A1/A8:** A1 ist abgeschlossen/zur Abnahme; A3 erweitert `Laufbericht` additiv mit Defaults und hält T20 grün. A8 (offen) darf `lauf.json` additiv erweitern, muss aber die Felder `recherchiert`/`nicht_gefunden` in Bedeutung und Namen beibehalten; bei gleichzeitiger Änderung an `laufbericht.py` ist eine Abstimmung mit A3 nötig.
- **Testdateien:** `aggregator/tests/test_recherche.py` (neu) und `aggregator/tests/test_laufbericht.py` (geändert) kollidieren nicht mit A1/A9-Tests; alle bestehenden Tests in `aggregator/tests/` und `tools/tests/` bleiben unberührt.

## Empfehlung zur Parallelisierung

- **Zwei Coder-Sessions maximal:** Session A arbeitet P1 → P2 → P3 → P5 sequenziell ab; Session B übernimmt P4 parallel zu P1 (kleines, dateidisjunktes Paket). Wenn nur eine Coder-Session verfügbar ist, ist die Reihenfolge P1 → P2 → P3 → P4 → P5 oder P4 → P1 → P2 → P3 → P5; P4 zuerst ist wegen der kleinen Änderung und der Entkopplung von P5 günstig.
- **Gegenüber laufenden Aufgaben:** A3 kann parallel zu A9 (Moli/Live) sowie A2/A4/A6 in getrennten Sessions laufen, weil die Dateimengen disjunkt sind. Wegen `aggregator/laufbericht.py` nicht parallel zu einer A8-Umsetzung an derselben Datei starten; mit A9 gibt es keine geteilte Datei.

# Fragen an die Projektleitung

Nicht blockierend — die Planung und Umsetzung folgen bis zu einer Antwort den jeweils genannten Default-Annahmen.

**Status (2026-12-17):** Q1–Q5 sind als Default-Annahmen umgesetzt (P1–P5, Tests grün) und bleiben offen zur Antwort der Projektleitung.

**Q1 — Konfidenzregeln**
- **Kontext:** Die Spec nennt die Werte `hoch`/`mittel`/`niedrig`, aber keine Berechnungsregel; Agenten könnten eine eigene Konfidenz liefern.
- **Offene Entscheidung:** Soll die Konfidenz deterministisch aus Quellenart und -anzahl berechnet werden oder darf die Agentenangabe übernommen werden?
- **Weiterarbeit:** P1/P2 werden unabhängig davon umgesetzt; die Regel ist in `bestimme_konfidenz` gekapselt.
- **Default-Annahme:** Deterministisch aus Quellen: `hoch` bei mindestens einer offiziellen Quelle; `mittel` bei mindestens einer Agenturquelle oder ≥2 verschiedenen sonstigen Quellen; `niedrig` bei nur einer sonstigen Quelle oder `nicht_gefunden`/leer. Agenten-Konfidenz wird ignoriert.

**Q2 — Domain-Listen für offizielle Quellen und Agenturen**
- **Kontext:** AK2 verlangt Bevorzugung offizieller Quellen und seriöser Nachrichtenagenturen; die konkrete Abgrenzung ist fachlich zu bestätigen.
- **Offene Entscheidung:** Welche Domains/Kategorien gelten als offiziell bzw. Agentur, und sollen sie konfigurierbar bleiben?
- **Weiterarbeit:** P2 setzt die Default-Listen als Konstanten um; Tests nutzen synthetische/offensichtliche Domains und Custom-Override.
- **Default-Annahme:** Offizielle Domains inkl. `destatis.de`, `bundesbank.de`, `bundesregierung.de`, `ecb.europa.eu`, `eurostat.ec.europa.eu`, `*.europa.eu`, `*.gov`, `*.bund.de`, `*.admin.ch`; Agenturen `reuters.com`, `dpa.com`, `dpa.de`, `afp.com`, `bloomberg.com`, `apnews.com`; Subdomains zählen mit, Host case-insensitiv, Override per Parameter möglich; alles andere ist `sonstige`.

**Q3 — Umgang mit fehlenden/ungültigen Agenten-JSON-Antworten**
- **Kontext:** Der Agent kann unvollständige, kaputte oder schemafremde Antworten liefern; der Orchestrator darf nicht ungeprüft schreiben.
- **Offene Entscheidung:** Soll eine ungültige Antwort einen Fehler/Status `fehler` erzeugen oder als `nicht_gefunden` mit Hinweis dokumentiert werden?
- **Weiterarbeit:** P3 normalisiert robust ohne Ausnahme; die genaue Zuordnung ist in `normalisiere_rechercheergebnis` isoliert.
- **Default-Annahme:** Keine Ausnahme, kein Teil-Schreiben; ungültige/fehlende Status-, Text- oder Quellenangaben führen zu `nicht_gefunden` mit `ergebnis=""`, `quellen=()`, `konfidenz="niedrig"` und erklärendem `hinweis`. Runner-Exceptions werden ebenso je Termin zu `nicht_gefunden` mit Ursache im `hinweis`.

**Q4 — Zählweise im Laufbericht**
- **Kontext:** `lauf.json` soll `recherchiert` und `nicht_gefunden` ausweisen; die Spec lässt offen, ob `recherchiert` alle bearbeiteten oder nur erfolgreich angereicherte Termine zählt.
- **Offene Entscheidung:** Ist `recherchiert` die Gesamtzahl bearbeiteter Termine (mit `nicht_gefunden` als Teilmenge) oder die Zahl der Termine mit Status ≠ `nicht_gefunden`?
- **Weiterarbeit:** P4/P5 implementieren die Zählung in `RechercheLaufErgebnis`/`aktualisiere_laufbericht`; eine spätere Umstellung ist auf diese Stelle begrenzt.
- **Default-Annahme:** `recherchiert` = Anzahl Termine mit Status ≠ `nicht_gefunden`; `nicht_gefunden` = Anzahl Termine mit Status `nicht_gefunden`; Summe = Anzahl verarbeiteter Termine. Die Aktualisierung setzt beide Werte idempotent (kein Aufsummieren).

**Q5 — Abrufzeitpunkt bei fehlender Agentenangabe**
- **Kontext:** Jede Quelle soll `abgerufen_am` tragen; der Agent könnte den Zeitpunkt weglassen oder ungültig liefern.
- **Offene Entscheidung:** Soll eine fehlende/ungültige Zeitangabe verworfen, mit einem Fehler abgelehnt oder mit der Orchestrator-Uhr ergänzt werden?
- **Weiterarbeit:** P1 normalisiert in `_normalisiere_quelle`; gültige Agentenangaben bleiben unverändert.
- **Default-Annahme:** Gültige ISO-8601-Angabe bleibt erhalten; fehlende/ungültige wird mit der injizierten Uhr (`uhr()`, Default `Europe/Berlin`) als ISO-8601-String ergänzt. `nicht_gefunden` hat keine Quelle und keinen Abrufzeitpunkt.

# Kontext

- User Story: [us-03-ergebnisse-recherchieren](/projekt/user-stories/us-03-ergebnisse-recherchieren.md)
- Feature: [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md)
- Verwandte Aufgaben: A1 (deterministischer Kern, `aggregator/laufbericht.py`, `uhr_jetzt`), A2 (Termin-Parser `aggregator/parser.py`, läuft parallel — nur Duck-Typing, kein Import), A4 (Writer konsumiert `RechercheErgebnis`), A5/A6 (Agent/OpenCode-Runner und Tageslauf verdrahten den injizierten Runner), A9 (Moli-Browser/Live-Nachweis, keine gemeinsamen Dateien).

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Datenmodell `RechercheErgebnis`, Recherche über Agent `news-browser` (websearch/webfetch und Browser-Fallback), Normalisierung in `aggregator/recherche.py`, Laufbericht-Felder `recherchiert` und `nicht_gefunden`.
- A3 liefert nur die deterministische Normalisierung/Orchestrierung mit injizierbarem Mock-Runner; es gibt in A3 keinen Live-Netzwerkzugriff und keinen OpenCode-/Moli-Prozessstart.

# Betroffene Dateien

**Neu (A3):**

- `aggregator/recherche.py` (Datenmodell `Quelle`/`RechercheErgebnis`/`RechercheAuftrag`/`RechercheLaufErgebnis`, Normalisierung, Quellenpriorität/Konfidenz, `auftrag_aus_termin`, `recherchiere_termin`, `recherchiere_termine`)
- `aggregator/tests/test_recherche.py` (T37–T57, T59–T63 inkl. Regressionstests aus der Review-Nachbesserung; Mock-Runner, keine Netzwerkzugriffe, keine Fixture-Dateien)

**Geändert (A3):**

- `aggregator/laufbericht.py` (`Laufbericht` additiv um `recherchiert: int = 0` und `nicht_gefunden: int = 0` am Ende; bestehende A1-Felder unverändert)
- `aggregator/tests/test_laufbericht.py` (T58; T20 bleibt unverändert grün)
- `wissen/aufgaben/a3-ergebnisse-recherchieren.md` (Planung/Testfälle/Betroffene Dateien; `# Ergebnisse` wird durch `documenter` gepflegt)

**Zur Laufzeit erzeugt (durch A6/A4, nicht Teil der A3-Codeänderung):**

- `daten/laeufe/<datum>/lauf.json` (A3 ändert nur das Schema des `Laufbericht` additiv; geschrieben wird weiterhin über `schreibe_laufbericht`)
- keine eigenen Beleg-/Rohdateien durch A3; Tests schreiben ausschließlich nach `tmp_path`.

**Konfliktprüfung gegen laufende/geplante Aufgaben:**

- **A9 (keine Überschneidung):** A9 berührt `aggregator/moli_browser.py`, `aggregator/beschaffung.py`, `aggregator/tests/test_moli_browser.py`, `aggregator/tests/test_beschaffung.py`, `aggregator/tagesvorschau.py`, `aggregator/tests/test_tagesvorschau.py`, `aggregator/live_lauf.py`, `aggregator/tests/test_live_lauf.py`, `.opencode/agents/news-browser.md`, `wissen/projekt/live-pruefung.md`, `wissen/projekt/technische-spec.md` und `.gitignore`. Keine dieser Dateien wird von A3 geändert; A3 importiert auch nicht `beschaffung.py`/`moli_browser.py`.
- **A2 (keine Überschneidung):** A2 bearbeitet `aggregator/parser.py`, `aggregator/tests/test_parser.py` und `aggregator/tests/fixtures/tagesvorschau_beispiel.txt`. A3 nutzt ausschließlich Duck-Typing und importiert nicht aus `aggregator.parser`.
- **A4 (keine Überschneidung):** A4 bearbeitet `aggregator/writer.py` und `aggregator/tests/test_writer.py`; A4 konsumiert lediglich die A3-Datenverträge (`RechercheErgebnis.als_dict()`).
- **A6 (keine Dateiüberschneidung):** A6 bearbeitet `aggregator/__main__.py`, `aggregator/cli.py`, `aggregator/lauf.py`, `aggregator/opencode_runner.py` und Tests; A6 ist Konsument von `recherchiere_termine`/`aktualisiere_laufbericht` und liefert den realen Runner.
- **A1 (abgeschlossen/zur Abnahme, additive Erweiterung):** A3 hängt `Laufbericht`-Felder mit Defaults an; `aggregator/tests/test_laufbericht.py` T20 bleibt grün.
- **A8 (offen, mögliche späte Überschneidung auf `laufbericht.py`):** A8 darf `lauf.json` additiv erweitern, muss die A3-Felder `recherchiert`/`nicht_gefunden` aber in Name und Bedeutung beibehalten; keine parallele Änderung an `aggregator/laufbericht.py` ohne Abstimmung.

# Ergebnisse

## 2026-12-17 — planner

- **Ergebnis:** TDD-Feinplanung für A3 mit Testfällen T37–T60 (fortlaufend nach A1 T1–T20 und A9 T21–T36), Paketen P1–P6, Modul-/Schnittstellenfestlegung, Quellen-/Konfidenzregeln, Laufbericht-Erweiterung und Konfliktprüfung erstellt.
- **Befunde:** A2-Terminmodell existiert parallel noch nicht; Schnittstelle als Duck-Typing (`auftrag_aus_termin`) ohne Import aus `parser.py` definiert. Keine Dateiüberschneidung mit A9/A2/A4/A6; `aggregator/laufbericht.py` wird nur additiv mit Defaults erweitert, damit A1-T20 grün bleibt.
- **Offene Punkte:** Q1–Q5 unter `# Fragen an die Projektleitung` als nicht blockierende Default-Annahmen dokumentiert (Konfidenzregeln, Domain-Listen, ungültige Agentenantworten, Zählweise im Laufbericht, Abrufzeitpunkt-Fallback).
- **Belege:** Abschnitte `# Testfälle (TDD)`, `# Planung (TDD)`, `# Fragen an die Projektleitung`, `# Betroffene Dateien` in dieser Datei.

## 2026-12-17 — coder

- **Ergebnis:** Pakete P1–P5 nach TDD umgesetzt. Neu: `aggregator/recherche.py` mit `uhr_jetzt`, `Quelle`, `RechercheErgebnis`, `RechercheAuftrag`, `RechercheLaufErgebnis`, `normalisiere_rechercheergebnis`, `klassifiziere_quelle`, `quellen_prioritaet`, `bestimme_konfidenz`, `auftrag_aus_termin`, `recherchiere_termin` und `recherchiere_termine` sowie `RechercheLaufErgebnis.aktualisiere_laufbericht`; `aggregator/tests/test_recherche.py` mit T37–T57, T59–T60 und den Regressionstests T61–T63 (26 Tests). Geändert: `aggregator/laufbericht.py` additiv um `recherchiert: int = 0` und `nicht_gefunden: int = 0` am Ende; `aggregator/tests/test_laufbericht.py` um T58 ergänzt (T20 unverändert).
- **Befunde:** Kein Netzwerk-, Moli- oder OpenCode-Zugriff in A3; der Recherche-Runner ist als Callable injizierbar (`runner(auftrag) -> Mapping|JSON-String`). A2-Termine werden per Duck-Typing über `auftrag_aus_termin` angenommen (kein Import aus `parser.py`). Quellen werden geprüft, dedupliziert und nach Priorität sortiert; ungültige/fehlende Agentenantworten und Runner-Ausnahmen führen je Termin zu `nicht_gefunden` mit `hinweis`. Q1–Q5 sind als Default-Annahmen umgesetzt (deterministische Konfidenz, Domain-Listen mit Override, ungültige Antworten → `nicht_gefunden`, `recherchiert` = Status ≠ `nicht_gefunden`, `abgerufen_am`-Fallback über injizierte Uhr).
- **Offene Punkte:** Q1–Q5 bleiben bis zur Antwort der Projektleitung als Default gültig; kein realer Runner/Live-Netzwerkzugriff in A3 (Anbindung über A5/A6).
- **Belege:** `aggregator/recherche.py`, `aggregator/laufbericht.py`, `aggregator/tests/test_recherche.py` (26 Tests), `aggregator/tests/test_laufbericht.py` (2 Tests); `python3 -m pytest aggregator/tests/test_recherche.py -q` → 26 passed, `python3 -m pytest aggregator/tests/test_laufbericht.py -q` → 2 passed.

## 2026-12-17 — reviewer

- **Ergebnis:** Review mit einem kritischen Befund (Blocker) zu malformed URLs; Nachbesserung durch `coder` umgesetzt und mit Regressionstests abgesichert, danach keine offenen kritischen Befunde gemeldet.
- **Befunde:** Blocker: `urlsplit` kann bei malformed URLs (z. B. `http://[::1`) `ValueError` auslösen und die Quellen-/Ergebnis-Normalisierung abbrechen. Nachbesserung: `_normalisiere_quelle` und `klassifiziere_quelle` fangen `ValueError` fail-closed ab (Quelle verworfen bzw. Klasse `sonstige`/Priorität `2`); T61 deckt den Blocker ab. Ergänzend sichern T62 fehlende `termin_id` in `recherchiere_termine` (Abbruch verhindert, `termin_id == "unbekannt"`, Hinweis nennt `termin_id`) und T63 gültige ISO-Angaben ohne Zeitzone bzw. reines Datum in `abgerufen_am` ab.
- **Offene Punkte:** Keine kritischen Befunde offen; Q1–Q5 bleiben bis zur Projektleitungs-Antwort als Default gültig.
- **Belege:** T61–T63 in `aggregator/tests/test_recherche.py`; `aggregator/recherche.py` (`_normalisiere_quelle`, `klassifiziere_quelle`, `recherchiere_termine`).

## 2026-12-17 — tester

- **Ergebnis:** Fokussierte Tests grün: `python3 -m pytest aggregator/tests/test_recherche.py -q` → 26 passed (T37–T57, T59–T60, T61–T63); `python3 -m pytest aggregator/tests/test_laufbericht.py -q` → 2 passed (T20, T58); Nachbartests → 34 passed; Aggregator-Gesamtring ohne die parallel in Arbeit befindliche A6-Datei → 199 passed; Smoke OK.
- **Befunde:** Keine Fehler in A3; A3 ist reine Domänen-/Normalisierungslogik ohne App-UI/Moli-Szenario. Der Gesamtring wurde wegen paralleler A6-Arbeit ohne die A6-Datei ausgeführt; A3 ist von den A6-Arbeiten nicht betroffen.
- **Offene Punkte:** Keine.
- **Belege:** Pytest-Ausgaben oben; T37–T63 in `aggregator/tests/test_recherche.py`, T58 in `aggregator/tests/test_laufbericht.py`.

## 2026-12-17 — documenter

- **Ergebnis:** OKF-/Doku-Abschluss P6: `# Ergebnisse` um coder/reviewer/tester/documenter ergänzt, Testfall-Tabelle um Regressionstests T61–T63 erweitert und Q1–Q5 als umgesetzte Default-Annahmen mit offener Projektleitungs-Antwort gekennzeichnet; [Feature Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md) um A3-Umsetzungs-/Testnachweis ergänzt; [features.md](/features.md) (A3 in Doku), [log.md](/log.md) (Chronik-Eintrag 2026-12-17) und [aufgaben/index.md](/aufgaben/index.md) (A3 in Doku · Phase 7 Doku) gepflegt; [technische Spec](/projekt/technische-spec.md) im Datenmodell-Abschnitt um die A3-Schnittstelle/Regeln ergänzt. Keine Codeänderung, kein Commit/Push.
- **Befunde:** Die parallel laufende A9-Dokumentation hatte `wissen/projekt/technische-spec.md` bereits in anderen Abschnitten geändert; die A3-Ergänzung beschränkt sich auf den A3-Abschnitt „Recherche (A3)“ im Datenmodell und lässt die A9-Abschnitte unverändert. Frontmatter der Aufgabe bleibt auf `task_status: in Doku`, `phase: 7 Doku`; der Statuswechsel auf `zur Abnahme` sowie Commit/Push liegen beim PM.
- **Offene Punkte:** Q1–Q5 warten auf die Antwort der Projektleitung; bei Bestätigung bleibt der Code unverändert, bei abweichender Vorgabe ist `bestimme_konfidenz`, die Domain-Konstanten, die Zählweise in `RechercheLaufErgebnis` bzw. `_normalisiere_quelle` anzupassen.
- **Belege:** Diese Datei (`# Ergebnisse`, `# Testfälle (TDD)`, `# Fragen an die Projektleitung`); [Feature Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md); [features.md](/features.md); [log.md](/log.md); [aufgaben/index.md](/aufgaben/index.md); [technische Spec](/projekt/technische-spec.md).
