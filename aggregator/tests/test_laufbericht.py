"""Tests für den Laufbericht-Schreiber (A1, P4)."""

import json
from pathlib import Path

from aggregator.laufbericht import Laufbericht, schreibe_laufbericht


def test_t20_laufbericht_schreiber_ist_atomar_und_utf8_sicher(tmp_path):
    bericht = Laufbericht(
        lauf_id="lauf-2026-12-16",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="fehler",
        artikel_url="https://example.test/artikel",
        abgerufen_am="2026-12-16T18:00:00+01:00",
        bezugsdatum="2026-12-16",
        belege=["daten/roh/2026-12-16/uebersicht.html"],
        fehler="Übersicht nicht verfügbar: Börse Stuttgart – Ölpreis steigt",
        fehler_code="abruf_fehler",
        quellen_abrufe=[
            {
                "url": "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/",
                "abgerufen_am": "2026-12-16T18:00:00+01:00",
                "status": 200,
            }
        ],
    )
    ziel = tmp_path / "lauf.json"

    schreibe_laufbericht(ziel, bericht)

    assert ziel.is_file()
    roh_text = ziel.read_bytes().decode("utf-8")
    assert "Übersicht" in roh_text
    assert "Börse Stuttgart – Ölpreis" in roh_text
    assert "\\u00dc" not in roh_text
    daten = json.loads(roh_text)
    assert daten["lauf_id"] == "lauf-2026-12-16"
    assert daten["fehler"] == "Übersicht nicht verfügbar: Börse Stuttgart – Ölpreis steigt"
    assert daten["fehler_code"] == "abruf_fehler"
    assert daten["belege"] == ["daten/roh/2026-12-16/uebersicht.html"]
    assert daten["quellen_abrufe"][0]["status"] == 200
    # Keine Temp-Datei im Zielverzeichnis zurückgeblieben.
    assert [eintrag.name for eintrag in Path(tmp_path).iterdir()] == ["lauf.json"]


def test_t58_laufbericht_weist_recherche_zaehler_mit_default_0_aus(tmp_path):
    bericht = Laufbericht(
        lauf_id="l-1",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="erfolg",
    )
    ziel = tmp_path / "lauf.json"

    schreibe_laufbericht(ziel, bericht)

    assert bericht.recherchiert == 0
    assert bericht.nicht_gefunden == 0
    daten = json.loads(ziel.read_bytes().decode("utf-8"))
    assert daten["recherchiert"] == 0
    assert daten["nicht_gefunden"] == 0

    bericht_mit_werten = Laufbericht(
        lauf_id="l-2",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="erfolg",
        recherchiert=2,
        nicht_gefunden=1,
    )
    schreibe_laufbericht(ziel, bericht_mit_werten)

    daten_mit_werten = json.loads(ziel.read_bytes().decode("utf-8"))
    assert daten_mit_werten["recherchiert"] == 2
    assert daten_mit_werten["nicht_gefunden"] == 1
