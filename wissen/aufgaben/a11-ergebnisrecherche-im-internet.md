---
type: Task
title: 'A11: Ergebnisse der Vortags-Termine im Internet recherchieren'
description: Gebündelter Hy4-Recherche-Agent ermittelt je Termin Zahlen und Interpretation mit Quellen; A3 normalisiert, A4 schreibt in den Folgetag.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-03-ergebnisse-recherchieren.md
owner: ai
freigabe: true
---

# Ziel

Als Projektleitung möchte ich, dass die Termine der Tagesvorschau des Vortags im Internet recherchiert werden, um zu verstehen, **was das Ergebnis war**. Aus der Recherche ergeben sich Zahlen und deren Interpretation aus den Nachrichten; diese werden mit Quellen in die Tagesdatei des Folgetags geschrieben. Erste Version – Ausbau später möglich.

# Akzeptanzkriterien

- Für jeden Termin des 16.12.-Artikels entsteht ein `RechercheErgebnis` mit `termin_id`, `status`, `ergebnis` (Zahlen + Interpretation in Fließtext), `quellen` (mindestens eine echte URL bei `status == "gefunden"`) und `konfidenz`.
- Die Recherche läuft **gebündelt in einem Agentendurchlauf**: ein `auftrag.json` enthält alle Termine; der Agent schreibt `daten/laeufe/<bezug>/recherche_ergebnisse.json`.
- Der Aufruf erfolgt über `opencode run --standalone --agent rechercheur --format json --auto --model opencode-go/hy4-flash …`; ohne Modell-Override darf nicht gearbeitet werden.
- **Keine erfundenen Fakten:** Ohne Fund → `status: nicht_gefunden`, leeres `ergebnis`, keine Quelle, Hinweis mit Suchbegriff. Ein „gefunden"-Eintrag ohne echte Quelle wird auf `nicht_gefunden` zurückgesetzt.
- Die Ergebnisse werden durch A3 `normalisiere_rechercheergebnis` normalisiert und von A4 in die Tagesdatei des **Folgetags** geschrieben (`bezug + 1` = 17.12. → `donnerstag.txt`), mit den Zeilen `Ergebnis:`, `Status:`, `Quellen:`.
- Bestehende A3/A4/A9-Tests bleiben grün; keine neuen Abhängigkeiten.

# Testfälle (TDD)

- `RechercheRunner` mit injiziertem Agenten: gültiges `recherche_ergebnisse.json` → `RechercheLaufErgebnis` mit korrekter Anzahl `recherchiert`/`nicht_gefunden`.
- Fail-closed: fehlende/ungültige JSON-Datei → alle Termine `nicht_gefunden` mit Hinweis, keine Ausnahme nach außen.
- Quellpflicht: `gefunden` ohne `quellen` → normalisiert zu `nicht_gefunden`.
- Integration: `schreibe_wochendateien` schreibt `Ergebnis: …`, `Status: gefunden`, `Quellen: <url>` in die Zieldatei (Mock-Recherche, kein Live-Netz).
- Live-Probe (nach grünen Unit-Tests): 3 Termine des 16.12.-Artikels echt recherchieren und Ergebnisse/Quellen prüfen; danach gebündelt alle 29.

# Kontext

A3 (`aggregator/recherche.py`) stellt `RechercheAuftrag`, `RechercheErgebnis`, `normalisiere_rechercheergebnis` und `recherchiere_termine` bereit. A4 (`aggregator/writer.py`) schreibt `Ergebnis/Status/Quellen` bereits in die Wochendatei. Bisher fehlt ein **echter Runner**: `aggregator/e2e_lauf.py` nutzt `KeinErgebnisRunner()` → beim letzten Lauf `recherchiert: 0`, `nicht_gefunden: 32`, alle Ergebnisfelder leer. Die Projektleitung hat am 2026-12-17 der Empfehlung zugestimmt: gebündelter Agent, Hy4 flash, Quellenpflicht, Fail-closed, später ausbaubar. Zeitmodell: Vortag (16.12.) liefert die Termine, Auswertung und Schreiben erfolgen am Folgetag (17.12., Donnerstag).

# Betroffene Dateien

- neu: `aggregator/recherche_runner.py`, `aggregator/tests/test_recherche_runner.py`
- neu: `.opencode/agents/rechercheur.md` (websearch/webfetch erlaubt, Schreiben nur `daten/laeufe/**`)
- Verdrahtung (nach A9-Finallauf): `aggregator/e2e_lauf.py`, `aggregator/tests/test_e2e_lauf.py`

Keine Änderung an `aggregator/parser.py`, A5-/A6-Dateien oder `news-browser.md`. A9 läuft parallel; die Verdrahtung in `e2e_lauf.py` erst nach A9-Commit/Push.

# Ergebnisse

*Noch keine.*
