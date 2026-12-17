# Update-Log Wissensdatenbank

## 2026-12-17
- **Creation:** Neue Aufgabe [A9](/aufgaben/a9-moli-browser-live-tests.md) für echte Moli-Browser-Integration und Live-Tests mit sichtbarem Ergebnis angelegt; in [aufgaben/index.md](/aufgaben/index.md) und [features.md](/features.md) verlinkt; Abnahme von A1 bis zum Live-Nachweis zurückgestellt.
- **Creation:** Erste Aufgaben A1 bis A8 aus den User Stories US-01..US-08 angelegt, eindeutig nummeriert und in [aufgaben/index.md](/aufgaben/index.md) sowie [features.md](/features.md) verlinkt.
- **Update:** OKF-Frontmatter der acht User Stories unter [projekt/user-stories/](/projekt/user-stories/index.md) korrigiert (Titel mit Doppelpunkt gequotet); YAML ist wieder gültig.
- **Update:** Protokolldateien unter `sessions/logs/` tragen OKF-Frontmatter (`type: Session Log`); `tools/tagesstart.py` schreibt den Kopf beim Anlegen neuer Protokoll- und Rotationsdateien automatisch (Test angepasst).
- **Update:** Sechs Kausalregeln in [okf-regeln/](../okf-regeln/index.md) auf das Schema `Causal Behavioral Rule` mit `id` und `kausal_schema` gemäß `market-causal-patterns` angeglichen.
- **Update:** QMD-Wrapper bricht bei fehlendem Projektindex mit Einrichtungshinweis ab, statt still „keine Treffer“ zu liefern; Modelle und Embeddings werden für die Hybridsuche eingerichtet. Auf CPU-only-Umgebungen ist das Reranking von `frage` sehr langsam; der Skill nennt den schnellen Fallback `qmd query … --no-rerank`.
- **Update:** Skill-Dokumente angeglichen: `duckdb-docs` nutzt die aktuelle DuckDB-SQL-Syntax und vorhandene Doku-Versionen; die Kopie `agent/skills/okf-knowledge-base/SKILL.md` entspricht wieder `.agents/skills/`.
- **Update:** A1 (Tagesvorschau-Erfassung) umgesetzt und dokumentiert: deterministischer Kern in `aggregator/` mit injizierbarer Browser-Schnittstelle, 30 Tests grün; Aufgabe [A1](/aufgaben/a1-tagesvorschau-erfassen.md) steht auf `zur Abnahme` (Phase 9 Abnahme). Laufbericht-Status `nicht_gefunden` in [technische Spec](/projekt/technische-spec.md) ergänzt; Feature [Tagesvorschau-Aggregation](/features/tagesvorschau-aggregation.md) auf `in Umsetzung` gesetzt.
- **Update:** A2 (Termine strukturieren) umgesetzt und dokumentiert: deterministischer Parser `aggregator/parser.py` (API `QUELLE_STANDARD`, `Termin`, `berechne_termin_id`, `parse_tagesvorschau`) zerlegt die Tagesvorschau in Abschnitte, Einzeilen-, Mehrzeilen- und Einträge ohne Uhrzeit; Fixture `aggregator/tests/fixtures/tagesvorschau_beispiel.txt` (12 Termine) und 13 Unit-Tests (T1–T13) grün; Review und Test ohne Befunde zu A2. Aufgabe [A2](/aufgaben/a2-termine-strukturieren.md) steht auf `zur Abnahme` (Phase 9 Abnahme); Default-Annahmen Q1–Q3 im [Entscheidungslog](/entscheidungen/log.md) festgehalten.

## 2026-12-16
- **Update:** Wissensdatenbank auf die OKF-Vorlage zurückgesetzt (`tools/neues_projekt.py --ja`); Altstand gesichert in `wissen-backup-20261216-170531.tar.gz`; QMD-Index und Graphify-Code-Graph neu aufgebaut.
- **Creation:** Projektkonzept für den täglichen Nachrichten-Aggregator in [projekt/konzept.md](/projekt/konzept.md) angelegt.
- **Creation:** Technische Spec mit OpenCode-Automatisierung, Moli-Browser-Worker, Quellen-Registry und Datenmodell in [projekt/technische-spec.md](/projekt/technische-spec.md) angelegt.
- **Creation:** Acht User Stories US-01 bis US-08 unter [projekt/user-stories/](/projekt/user-stories/index.md) und vier offene Features unter [features/](/features.md) angelegt.

<!-- Einträge neueste zuerst; Format: ## YYYY-MM-DD (ISO-Datum), darunter Stichpunkte mit **Update**/**Creation**/**Deprecation** -->

<!-- Dateien: `log.md` aktiv, Fortsetzungen `log-2.md`, `log-3.md` … (ebenfalls aktiv, werden gelesen); Archiv `archiv/log-<YYYY-MM>.md`, `-2.md` … (archiviert). Grenzen je Datei: Vorwarnung ab 250 KiB, Split ab 300 KiB — Split ≠ Archivieren. Der Tagesstart splittet mechanisch (ohne Flag), archiviert aber nur mit `--rotieren-bis <YYYY-MM-DD>` durch den Master nach bestätigtem Wellenabschluss (Standard: Trockenlauf-Bericht). Einträge sind Fundstellen: kurz halten, Details in der kanonischen Zieldatei verlinken; gelesen wird über QMD (`hole <dokument> --eintrag <anker>` liefert genau einen Abschnitt). Abschnitte werden beim Split/Archiv byte-identisch übernommen, Überschriften und Anker bleiben unverändert. -->
