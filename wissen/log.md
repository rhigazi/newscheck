# Update-Log Wissensdatenbank

## 2026-12-16
- **Update:** Wissensdatenbank auf die OKF-Vorlage zurückgesetzt (`tools/neues_projekt.py --ja`); Altstand gesichert in `wissen-backup-20261216-170531.tar.gz`; QMD-Index und Graphify-Code-Graph neu aufgebaut.
- **Creation:** Projektkonzept für den täglichen Nachrichten-Aggregator in [projekt/konzept.md](/projekt/konzept.md) angelegt.
- **Creation:** Technische Spec mit OpenCode-Automatisierung, Moli-Browser-Worker, Quellen-Registry und Datenmodell in [projekt/technische-spec.md](/projekt/technische-spec.md) angelegt.
- **Creation:** Acht User Stories US-01 bis US-08 unter [projekt/user-stories/](/projekt/user-stories/index.md) und vier offene Features unter [features/](/features.md) angelegt.

<!-- Einträge neueste zuerst; Format: ## YYYY-MM-DD (ISO-Datum), darunter Stichpunkte mit **Update**/**Creation**/**Deprecation** -->

<!-- Dateien: `log.md` aktiv, Fortsetzungen `log-2.md`, `log-3.md` … (ebenfalls aktiv, werden gelesen); Archiv `archiv/log-<YYYY-MM>.md`, `-2.md` … (archiviert). Grenzen je Datei: Vorwarnung ab 250 KiB, Split ab 300 KiB — Split ≠ Archivieren. Der Tagesstart splittet mechanisch (ohne Flag), archiviert aber nur mit `--rotieren-bis <YYYY-MM-DD>` durch den Master nach bestätigtem Wellenabschluss (Standard: Trockenlauf-Bericht). Einträge sind Fundstellen: kurz halten, Details in der kanonischen Zieldatei verlinken; gelesen wird über QMD (`hole <dokument> --eintrag <anker>` liefert genau einen Abschnitt). Abschnitte werden beim Split/Archiv byte-identisch übernommen, Überschriften und Anker bleiben unverändert. -->
