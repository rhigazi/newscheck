---
type: Task
title: 'A9: Moli-Browser integrieren und echte Live-Tests mit sichtbarem Ergebnis ermöglichen'
description: Echte Moli-Browser-Anbindung und ausführbarer Live-Lauf, der für A1
  und künftige Aufgaben ein prüfbares Ergebnis mit Belegen erzeugt.
task_status: offen
phase: 2 Planung
priority: hoch
assigned_to: coder
user_story: /projekt/user-stories/us-05-agentischer-browser-worker.md
owner: ai
freigabe: false
---

# Ziel

Den in A1 angelegten `MoliBrowser`-Stub durch eine echte Moli-Browser-Anbindung ersetzen und einen ausführbaren Live-Lauf bereitstellen, der die Börse-Stuttgart-Übersicht tatsächlich über `moli serve` lädt, den `TAGESVORSCHAU:`-Artikel extrahiert, Belege und Laufbericht unter `daten/` erzeugt und das Ergebnis für die Projektleitung einsehbar macht. Die Live-Prüfung wird als wiederverwendbares Muster für die Abnahme jeder Aufgabe etabliert.

# Akzeptanzkriterien

- `MoliBrowser` ist echt implementiert: nutzt `/root/.local/bin/moli` (`moli serve`) mit persistentem Browserprofil (`.browser-profile/`, gitignored) und lädt die Börse-Stuttgart-Übersicht real; kein direkter HTTP- oder `curl`-Fallback auf blockierte Seiten.
- Ein dokumentierter, ohne manuelle Zwischenschritte startbarer Einstieg führt den A1-Ablauf live für ein Bezugsdatum aus und erzeugt `daten/roh/<datum>/` mit Belegen (Übersichts-HTML, Artikel-HTML und -Text, Screenshot) sowie `daten/laeufe/<datum>/lauf.json` mit Artikel-URL, Abrufzeitpunkt und Belegpfaden.
- Ein echter Live-Lauf wurde mindestens einmal erfolgreich ausgeführt; das Ergebnis (Belege, extrahierter Artikeltext, Laufbericht) liegt im Projekt vor und ist für die Projektleitung über einen dokumentierten Weg einsehbar.
- Blockade/Captcha/Cloudflare wird als `blockiert` mit Screenshot belegt; der Lauf endet sauber und ohne Umgehungsschleife.
- Falls der Lauf über OpenCode `opencode run` angesteuert wird, ist `.opencode/agents/news-browser.md` als dedizierter Agent mit eng begrenzten Rechten definiert (Schreiben nur unter `daten/roh/**` und `daten/laeufe/**`, keine Code-, Git- oder Wissensänderungen); der Lauf funktioniert nicht-interaktiv.
- Die Live-Prüfung ist als Muster für Folgeaufgaben in den Projektunterlagen dokumentiert: jedes `tester`-Szenario einer Aufgabe benennt ein konkretes reales Ergebnis (Datei, URL, Screenshot oder CLI-Ausgabe) samt Ablageort, das die Projektleitung einsehen kann; Mock-/Fixture-Tests allein genügen nicht als Abnahme-Nachweis.
- Die Live-Szenarien S1/S2 aus A1 sind ausgeführt und mit Beleg im Abschnitt `# Ergebnisse` dieser Aufgabe dokumentiert.
- Unit-Tests bleiben grün (`python3 -m pytest aggregator/tests/ -q`); keine neuen Abhängigkeiten ohne Ansage und Begründung; bekannte vorbestehende Testfehler werden nicht als A9-Regression gewertet.

# Testfälle (TDD)

Noch keine Einträge — der `planner` ergänzt die Testfälle.

# Kontext

- User Story: [us-05-agentischer-browser-worker](/projekt/user-stories/us-05-agentischer-browser-worker.md)
- Bezug: A1 (deterministischer Kern; `MoliBrowser`-Stub in `aggregator/beschaffung.py`), A5 (Browser-Worker), A6 (OpenCode-Tageslauf), A8 (Laufnachweis) sowie [technische Spec](/projekt/technische-spec.md) Abschnitte „Agentischer Browser-Worker (Moli)“ und „OpenCode-Automatisierung“.
- Projektleitung: A1 wird ohne echten Live-Test nicht abgenommen; jede Aufgabe soll so getestet werden können, dass ein echtes, für die Projektleitung einsehbares Ergebnis entsteht.
- Abgrenzung: A9 liefert den Integrationsschnitt und echten Live-Nachweis für A1 und das Live-Prüfmuster; die generische Ausbaustufe von Browser-Worker (A5) und Tageslauf/CLI (A6) bleibt bei den bestehenden Aufgaben. Der `planner` legt die Schnittstellen abgestimmt fest.
- Entscheidungen: `moli` liegt unter `/root/.local/bin/moli` (nicht im Standard-PATH); `daten/roh/` und `daten/laeufe/` sind gitignored; Bezugsdatum ist standardmäßig der Vortag in `Europe/Berlin`; kein passender Artikel ergibt `nicht_gefunden`; Live-Szenario wird durch den `tester` begleitet.

# Betroffene Dateien

Noch keine Einträge — die Planung ergänzt die betroffenen Dateien.

# Ergebnisse

Noch keine Einträge. Der `documenter` pflegt hier je Übergabe Datum, Rolle (coder/reviewer/tester), Ergebnis, Befunde, offene Punkte und Belege.
