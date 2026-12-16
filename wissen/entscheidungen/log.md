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
