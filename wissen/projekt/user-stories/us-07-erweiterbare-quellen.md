---
type: User Story
title: "US-07: Erweiterbare Quellenarchitektur für zehn weitere Aggregationsaufgaben"
description: Weitere Informationsquellen können als eigene Adapter in der Registry ergänzt werden, ohne den Aggregator-Kern umzubauen.
story_status: offen
priority: mittel
---

# Story

Als Projektleitung möchte ich, dass weitere Quellen und gleichartige Aggregationsaufgaben als eigene Quellen-Adapter ergänzt werden können, damit die zehn folgenden Aufgaben systematisch auf derselben Basis aufsetzen können.

# Akzeptanzkriterien

- Quellen sind über eine Registry/Konfiguration aktivierbar und austauschbar.
- Jeder Adapter liefert das gemeinsame Datenmodell (`Termin`, `RechercheErgebnis`) und nutzt denselben Writer sowie Laufbericht.
- Der Kern enthält keine Börse-Stuttgart-spezifischen Sonderfälle; quellenspezifische Logik liegt im Adapter.
- Ein neuer Adapter kann mit Fixtures getestet werden, ohne Live-Website und ohne Kernänderung.
- Die Dokumentation im OKF beschreibt, wie eine weitere Quelle ergänzt wird.

# Technische Hinweise

- Siehe [Technische Spec](/projekt/technische-spec.md): Abschnitt „Quellen-Adapter & Erweiterbarkeit“, `aggregator/quellen/registry.py`, gemeinsames Datenmodell.
- Die inhaltliche Liste der zehn Folgeaufgaben ist noch offen (Konzept Q6).
