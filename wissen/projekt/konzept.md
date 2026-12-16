---
type: Concept
title: Projektkonzept
description: Täglicher Nachrichten-Aggregator mit agentischer Browserbeschaffung, Ergebnisrecherche und Ablage in Wochendateien als Rohdatenbasis für qualitative Analysen.
tags: [projekt, konzept, aggregation, opencode, browser]
status: draft
---

# Ziel

Wir bauen einen täglich startbaren, automatisierten Nachrichten-Aggregator. Er besucht selbstständig vorgegebene Quellen, liest die tagesaktuelle Nachrichtenübersicht, folgt den relevanten Artikeln und bereitet die gefundenen Informationen in den bestehenden Wochendateien (`montag.txt` bis `samstag.txt`) auf.

Der erste Anwendungsfall ist die Börse-Stuttgart-Seite `https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/`:

1. Die Übersicht täglich nach Artikeln mit `TAGESVORSCHAU:` durchsuchen.
2. Dem Artikel folgen und den Inhalt auslesen.
3. Die Termine in `TERMINE UNTERNEHMEN`, `TERMINE KONJUNKTUR` und `SONSTIGE TERMINE` zerlegen.
4. Zu jedem einzelnen Termin im Internet recherchieren, was inzwischen zum Ergebnis dieses Termins bekannt ist.
5. Die Informationen tagesgenau in die Wochendatei schreiben, damit sie später qualitativ analysiert werden können.

Das ist die **erste von elf gleichartigen Aufgabenstellungen**. Die Architektur muss daher als wiederverwendbares, erweiterbares Muster für weitere Informationsquellen und Aggregationsschritte angelegt werden — nicht als Einzelskript für Börse Stuttgart.

# Leitprinzipien

- **Agentisch statt naiv gescrapt:** Die Zielseiten blockieren einfache automatisierte Abrufe (bestätigt: `moli fetch` erhielt HTTP 403 durch Cloudflare). Die Beschaffung läuft über OpenCode und einen speziellen Browser mit menschenähnlicher Navigation.
- **Trennung von Beschaffung und Verarbeitung:** Der agentische Browser-Worker liefert strukturierte Rohdaten und Belege; deterministischer Python-Code validiert, speichert und schreibt die Wochendateien.
- **Nichts erfinden:** Ergebnisse werden nur mit Quellenangabe übernommen; fehlende oder unklare Ergebnisse werden als Status dokumentiert.
- **Idempotent und nachvollziehbar:** Ein erneuter Tageslauf erzeugt keine doppelten Einträge. Jeder Lauf hinterlässt einen Laufbericht mit Quellen, Zeitstempeln und Belegen.
- **Erweiterbar:** Weitere Quellen (die zehn Folgeaufgaben) werden als eigene Quellen-Adapter in einer Registry ergänzt, ohne den Kern umzubauen.
- **Mensch im Prozess:** Der Tageslauf wird täglich gestartet; Blockaden, Captchas oder unklare Befunde werden sichtbar gemeldet statt umgangen.

# Scope des ersten Meilensteins (MVP)

- Ein täglicher CLI-Befehl startet den Gesamtlauf.
- OpenCode wird nicht-interaktiv über `opencode run` angesteuert; ein eigener Browser-Worker-Agent navigiert mit `moli serve` und menschenähnlichem Verhalten durch die Börse-Stuttgart-Seite.
- Der `TAGESVORSCHAU:`-Artikel wird gefunden, sein Inhalt extrahiert und die Termine werden strukturiert geparst.
- Jeder Termin wird recherchiert und mit Ergebnis, Status und Quellenangabe angereichert.
- Die Ergebnisse werden in die passende Wochendatei geschrieben (`montag.txt` … `samstag.txt`).
- Ein Laufbericht dokumentiert Erfolg, Teilresultate, Blockaden und offene Termine.

# Nicht-Ziele

- Keine automatische Handelsentscheidung und keine Prognose in diesem Schritt — geliefert wird die Informationsbasis.
- Kein Umgehen von Schutzmechanismen oder Captchas; bei Blockade wird abgebrochen und gemeldet.
- Keine vollständige Neuentwicklung der späteren Analyse-Pipeline (`Daily_Newscheck.ipynb`, OKF-Regeln); diese konsumiert die Wochendateien weiter.
- Zunächst kein Web-Frontend für den Aggregator; Verwaltung erfolgt über PM-Tool/OKF und CLI.

# Bestehende Bausteine im System

- `montag.txt` … `samstag.txt`: bestehende Wochendateien; werden von den Notebooks als Nachrichtenquelle gelesen. Der Altcode mappt Sonntag auf `samstag.txt`.
- `Daily_Newscheck.ipynb` / `RegelAnalyse_okf.ipynb`: spätere Analyse- und Prognosepipeline; lesen die Wochendateien und `termine.md`.
- `makeGesamt.py`: kombiniert Wochendateien rückwärts ab dem heutigen Wochentag.
- `termine.md`, `erwartung.md`, `okf-regeln/`, `Zelle.md`: bestehende Domänenartefakte für die spätere qualitative Analyse.
- `moli` (v1.1.32): Browser-Engine mit `fetch` und `serve` (CDP/WebDriver/BiDi, persistente Profile).
- OpenCode v2.5.1: nicht-interaktiver Lauf über `opencode run --standalone --format json`.

# Dokumentierte Annahmen und offene Fragen

- **Q1 — Altbestand der Wochendateien:** Sollen die alten Inhalte vor dem ersten Schreiben archiviert und die Dateien geleert werden? *Default:* Ja, bei der ersten Ausführung Altbestand sichern und mit leeren Tagesdateien für das neue Projekt starten, weil die spätere Analyse die Dateien sonst mit alten Texten füllt.
- **Q2 — Eintragsformat:** Strukturierter Block je Termin mit Datum, Kategorie, Termin, Ergebnis, Status und Quelle. *Default:* Ja, maschinenfreundlicher Klartextblock mit stabilen Trennmarkern.
- **Q3 — Kalendertag-Zuordnung:** Ziel-Wochendatei nach dem Kalendertag des Termins; Samstag und Sonntag fallen auf `samstag.txt` zurück (wie im Altcode). *Default:* Terminsdatum aus dem Artikel, Fallback Bezugsdatum des Laufs.
- **Q4 — Recherchequellen und -tiefe:** Bevorzugt offizielle Quellen (Unternehmens-IR, Statistikämter, Zentralbanken) und seriöse Nachrichtenagenturen; nur belegte Ergebnisse mit URL. *Default:* Quellenfreiheit mit nachvollziehbarer Angabe, keine Quelle = Status `nicht_gefunden`.
- **Q5 — Zeitplan:** Täglicher Lauf manuell per Befehl; optionale Automatisierung (Cron/Zeitplan) ist nachgelagert. *Default:* manueller CLI-Start, jederzeit skriptfähig.
- **Q6 — Die zehn weiteren Aufgaben:** Inhalte und Reihenfolge sind noch nicht spezifiziert. *Default:* Architektur als Quellen-Registry auslegen; jede weitere Quelle wird als eigene User Story/Aufgabe ergänzt.
- **Q7 — Blockadeverhalten:** Bei Cloudflare/Captcha/menschlicher Prüfung abbrechen und als `blockiert` melden; kein automatisches Umgehen. *Default:* Ja.
