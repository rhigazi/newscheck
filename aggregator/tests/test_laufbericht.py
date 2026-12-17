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


def test_t51_additive_laufbericht_felder_bleiben_rueckwaertskompatibel(
    tmp_path,
):
    nur_a1 = Laufbericht(
        lauf_id="l-1",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="erfolg",
    )
    assert nur_a1.gestartet_am == ""
    assert nur_a1.beendet_am == ""
    assert nur_a1.dauer_sekunden is None
    assert nur_a1.session_id is None
    assert nur_a1.terminanzahl == 0
    assert nur_a1.schreibziele == []
    assert nur_a1.teilresultate == []
    assert nur_a1.vorlauf_lauf_id is None
    # Bestehende A1/A3-Felder bleiben unverändert.
    assert nur_a1.artikel_url is None
    assert nur_a1.abgerufen_am == ""
    assert nur_a1.bezugsdatum == ""
    assert nur_a1.belege == []
    assert nur_a1.fehler is None
    assert nur_a1.fehler_code is None
    assert nur_a1.quellen_abrufe == []
    assert nur_a1.recherchiert == 0
    assert nur_a1.nicht_gefunden == 0

    ziel = tmp_path / "lauf.json"
    schreibe_laufbericht(ziel, nur_a1)
    daten = json.loads(ziel.read_bytes().decode("utf-8"))
    a1_schluessel = {
        "lauf_id",
        "datum",
        "quelle",
        "status",
        "artikel_url",
        "abgerufen_am",
        "bezugsdatum",
        "belege",
        "fehler",
        "fehler_code",
        "quellen_abrufe",
        "recherchiert",
        "nicht_gefunden",
    }
    neue_schluessel = {
        "gestartet_am",
        "beendet_am",
        "dauer_sekunden",
        "session_id",
        "terminanzahl",
        "schreibziele",
        "teilresultate",
        "vorlauf_lauf_id",
    }
    assert a1_schluessel <= set(daten)
    assert neue_schluessel <= set(daten)
    assert daten["gestartet_am"] == ""
    assert daten["beendet_am"] == ""
    assert daten["dauer_sekunden"] is None
    assert daten["session_id"] is None
    assert daten["terminanzahl"] == 0
    assert daten["schreibziele"] == []
    assert daten["teilresultate"] == []
    assert daten["vorlauf_lauf_id"] is None

    voll = Laufbericht(
        lauf_id="l-2",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="erfolg",
        artikel_url="https://example.test/artikel",
        abgerufen_am="2026-12-16T18:00:00+01:00",
        bezugsdatum="2026-12-16",
        belege=["daten/roh/2026-12-16/uebersicht.html"],
        fehler=None,
        fehler_code=None,
        quellen_abrufe=[{"url": "https://example.test", "status": 200}],
        recherchiert=2,
        nicht_gefunden=1,
        gestartet_am="2026-12-16T17:59:00+01:00",
        beendet_am="2026-12-16T18:01:00+01:00",
        dauer_sekunden=120.5,
        session_id="ses-1",
        terminanzahl=4,
        schreibziele=["daten/woche-2026-12-16.md"],
        teilresultate=[
            {
                "schritt": "recherche",
                "status": "teilweise",
                "hinweis": "Quelle nicht erreichbar",
                "belege": ["daten/roh/2026-12-16/uebersicht.html"],
            }
        ],
        vorlauf_lauf_id="alt1",
    )
    schreibe_laufbericht(ziel, voll)
    daten_voll = json.loads(ziel.read_bytes().decode("utf-8"))
    assert daten_voll["lauf_id"] == "l-2"
    assert daten_voll["recherchiert"] == 2
    assert daten_voll["nicht_gefunden"] == 1
    assert daten_voll["gestartet_am"] == voll.gestartet_am
    assert daten_voll["beendet_am"] == voll.beendet_am
    assert daten_voll["dauer_sekunden"] == 120.5
    assert daten_voll["session_id"] == "ses-1"
    assert daten_voll["terminanzahl"] == 4
    assert daten_voll["schreibziele"] == voll.schreibziele
    assert daten_voll["teilresultate"] == voll.teilresultate
    assert daten_voll["vorlauf_lauf_id"] == "alt1"
