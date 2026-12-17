---
type: Task
title: 'A7: Erweiterbare Quellenarchitektur für zehn weitere Aggregationsaufgaben'
description: Weitere Informationsquellen können als eigene Adapter in der Registry
  ergänzt werden, ohne den Aggregator-Kern umzubauen.
task_status: offen
phase: 2 Planung
priority: mittel
assigned_to: coder
user_story: /projekt/user-stories/us-07-erweiterbare-quellen.md
owner: ai
freigabe: false
---

# Ziel

Als Projektleitung möchte ich, dass weitere Quellen und gleichartige Aggregationsaufgaben als eigene Quellen-Adapter ergänzt werden können, damit die zehn folgenden Aufgaben systematisch auf derselben Basis aufsetzen können.

# Akzeptanzkriterien

- Quellen sind über eine Registry/Konfiguration aktivierbar und austauschbar.
- Jeder Adapter liefert das gemeinsame Datenmodell (`Termin`, `RechercheErgebnis`) und nutzt denselben Writer sowie Laufbericht.
- Der Kern enthält keine Börse-Stuttgart-spezifischen Sonderfälle; quellenspezifische Logik liegt im Adapter.
- Ein neuer Adapter kann mit Fixtures getestet werden, ohne Live-Website und ohne Kernänderung.
- Die Dokumentation im OKF beschreibt, wie eine weitere Quelle ergänzt wird.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-07-erweiterbare-quellen](/projekt/user-stories/us-07-erweiterbare-quellen.md)
- Feature: [Erweiterbare Informationsquellen](/features/erweiterbare-quellen.md)

Technische Hinweise aus der User Story:

- Siehe [Technische Spec](/projekt/technische-spec.md): Abschnitt „Quellen-Adapter & Erweiterbarkeit“, `aggregator/quellen/registry.py`, gemeinsames Datenmodell.
- Die inhaltliche Liste der zehn Folgeaufgaben ist noch offen (Konzept Q6).

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
