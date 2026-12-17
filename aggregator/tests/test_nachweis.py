"""Tests für Nachweisprüfung und Nachlauf-Fallback (A8, P1–P3)."""

import io
import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from aggregator import live_lauf
from aggregator.laufbericht import Laufbericht, schreibe_laufbericht
from aggregator import nachweis


def test_t37_status_zu_exit_code_mapping_ist_vollstaendig_und_konsistent():
    erwartet = {
        "erfolg": 0,
        "teilweise": 1,
        "fehler": 1,
        "nicht_gefunden": 1,
        "blockiert": 3,
    }
    assert nachweis.STATUS_EXIT_CODES == erwartet
    for status, code in erwartet.items():
        assert nachweis.exit_code(status) == code
        assert nachweis.exit_code(status) == nachweis.STATUS_EXIT_CODES[status]

    with pytest.raises(ValueError) as exc_info:
        nachweis.exit_code("unbekannt")
    assert "unbekannt" in str(exc_info.value)

    # Parität mit dem bestehenden A9-Mapping (nur lesend geprüft).
    assert live_lauf._STATUS_EXIT_CODES == {
        "erfolg": live_lauf.EXIT_ERFOLG,
        "nicht_gefunden": live_lauf.EXIT_FEHLER,
        "fehler": live_lauf.EXIT_FEHLER,
        "blockiert": live_lauf.EXIT_BLOCKIERT,
    }
    for status, a9_code in live_lauf._STATUS_EXIT_CODES.items():
        assert nachweis.exit_code(status) == a9_code
    assert nachweis.EXIT_ERFOLG == live_lauf.EXIT_ERFOLG
    assert nachweis.EXIT_FEHLER == live_lauf.EXIT_FEHLER
    assert nachweis.EXIT_AUFRUFFEHLER == live_lauf.EXIT_AUFRUFFEHLER
    assert nachweis.EXIT_BLOCKIERT == live_lauf.EXIT_BLOCKIERT


def test_t38_effektiver_status_verhindert_stille_fehlresultate():
    faelle = [
        (("erfolg", None), "erfolg"),
        (("erfolg", "cloudflare_marker"), "blockiert"),
        (("erfolg", "abruf_fehler"), "fehler"),
        (("nicht_gefunden", "http_403"), "blockiert"),
        (("nicht_gefunden", "abruf_fehler"), "fehler"),
        (("teilweise", "abruf_fehler"), "teilweise"),
        (("teilweise", "captcha_marker"), "blockiert"),
        (("blockiert", "abruf_fehler"), "blockiert"),
        (("quatsch", None), "fehler"),
    ]
    for (status, fehler_code), erwartet in faelle:
        assert (
            nachweis.effektiver_status(status, fehler_code) == erwartet
        ), (status, fehler_code)
        assert nachweis.effektiver_status(status, fehler_code) in (
            nachweis.GUELTIGE_STATUS
        )


def test_t39_fehler_blockade_klassifikation_ueber_fehler_code():
    assert nachweis.klassifiziere_fehler(None) is None
    assert nachweis.klassifiziere_fehler("") is None

    for code in (
        "http_403",
        "http_429",
        "http_503",
        "cloudflare_marker",
        "captcha_marker",
        "leerer_inhalt",
    ):
        assert nachweis.klassifiziere_fehler(code) == "blockade"

    for code in ("abruf_fehler", "screenshot_fehler", "unbekannter_code"):
        assert nachweis.klassifiziere_fehler(code) == "fehler"


def test_t40_teilresultate_werden_deterministisch_aggregiert():
    faelle = [
        (["erfolg", "erfolg"], "erfolg"),
        (["erfolg", "fehler"], "teilweise"),
        (["erfolg", "nicht_gefunden"], "teilweise"),
        (["erfolg", "blockiert"], "blockiert"),
        (["blockiert", "fehler"], "blockiert"),
        (["fehler", "fehler"], "fehler"),
        (["fehler", "nicht_gefunden"], "fehler"),
        (["nicht_gefunden", "nicht_gefunden"], "nicht_gefunden"),
        (["teilweise", "fehler"], "teilweise"),
    ]
    for statusliste, erwartet in faelle:
        assert nachweis.status_aus_teilschritten(statusliste) == erwartet

    with pytest.raises(ValueError):
        nachweis.status_aus_teilschritten([])
    with pytest.raises(ValueError):
        nachweis.status_aus_teilschritten(["quatsch"])


def _bericht(**felder) -> Laufbericht:
    basis = {
        "lauf_id": "lauf-1",
        "datum": "2026-12-16",
        "quelle": "boerse-stuttgart",
        "status": "erfolg",
        "abgerufen_am": "2026-12-16T18:00:00+01:00",
        "belege": ["daten/roh/2026-12-16/uebersicht.html"],
    }
    basis.update(felder)
    return Laufbericht(**basis)


def test_t41_gueltige_laufberichte_bestehen_die_nachweispruefung():
    gueltige = [
        _bericht(status="erfolg"),
        _bericht(
            status="blockiert",
            fehler_code="captcha_marker",
            fehler="Captcha erkannt",
        ),
        _bericht(status="fehler", fehler="Abruf fehlgeschlagen"),
        _bericht(status="teilweise", fehler="Recherche unvollständig"),
        _bericht(status="nicht_gefunden", belege=[]),
    ]
    for bericht in gueltige:
        assert nachweis.pruefe_laufbericht(bericht) == []


def test_t42_verletzte_laufbericht_invarianten_werden_gemeldet():
    faelle = [
        (_bericht(status="erfolg", belege=[]), "belege"),
        (
            _bericht(status="blockiert", fehler="Blockade", fehler_code=None),
            "fehler_code",
        ),
        (
            _bericht(
                status="blockiert",
                fehler="Blockade",
                fehler_code="abruf_fehler",
            ),
            "fehler_code",
        ),
        (
            _bericht(
                status="blockiert",
                fehler="Blockade",
                fehler_code="http_403",
                belege=[],
            ),
            "belege",
        ),
        (_bericht(status="fehler", fehler=None), "fehler"),
        (_bericht(status="teilweise", fehler=None), "fehler"),
        (_bericht(status="unbekannt"), "status"),
        (_bericht(lauf_id=""), "lauf_id"),
        (_bericht(datum=""), "datum"),
        (_bericht(datum="2026-13-99"), "datum"),
        (_bericht(abgerufen_am="kein-zeitstempel"), "abgerufen_am"),
        (
            _bericht(
                belege=[
                    "daten/roh/2026-12-16/uebersicht.html",
                    "daten/roh/2026-12-16/uebersicht.html",
                ]
            ),
            "duplikat",
        ),
    ]
    for bericht, feld in faelle:
        meldungen = nachweis.pruefe_laufbericht(bericht)
        assert meldungen, (bericht, feld)
        text = " ".join(meldungen).lower()
        assert feld in text, (feld, meldungen)

    # Doppelte Belegliste wird als Duplikat mit Feldbezug gemeldet.
    doppelt = nachweis.pruefe_laufbericht(
        _bericht(
            belege=[
                "daten/roh/2026-12-16/uebersicht.html",
                "daten/roh/2026-12-16/uebersicht.html",
            ]
        )
    )
    assert any("belege" in m and "duplikat" in m.lower() for m in doppelt)

    # Gültige Felder werden nicht fälschlich beanstandet.
    nur_belege = " ".join(
        nachweis.pruefe_laufbericht(_bericht(status="erfolg", belege=[]))
    )
    for feld in ("lauf_id", "datum", "quelle", "abgerufen_am"):
        assert feld not in nur_belege

    nur_code = " ".join(
        nachweis.pruefe_laufbericht(
            _bericht(status="blockiert", fehler="Blockade", fehler_code=None)
        )
    )
    for feld in ("belege", "lauf_id", "datum", "quelle", "abgerufen_am"):
        assert feld not in nur_code

    nur_am = " ".join(
        nachweis.pruefe_laufbericht(
            _bericht(abgerufen_am="kein-zeitstempel")
        )
    )
    for feld in ("lauf_id", "datum", "quelle", "belege"):
        assert feld not in nur_am


def _snapshot(root: Path) -> list[tuple[str, bytes]]:
    return sorted(
        (p.relative_to(root).as_posix(), p.read_bytes())
        for p in root.rglob("*")
        if p.is_file()
    )


def test_t43_belegpruefung_verlangt_existierende_nicht_leere_belege(tmp_path):
    beleg_pfad = tmp_path / "daten/roh/2026-12-16/uebersicht.html"
    beleg_pfad.parent.mkdir(parents=True, exist_ok=True)
    beleg_pfad.write_text("<html>ok</html>", encoding="utf-8")
    bericht = _bericht(belege=["daten/roh/2026-12-16/uebersicht.html"])

    vorher = _snapshot(tmp_path)
    assert nachweis.pruefe_belege(bericht, tmp_path) == []
    assert _snapshot(tmp_path) == vorher

    fehlend = nachweis.pruefe_belege(
        _bericht(belege=["daten/roh/2026-12-16/fehlt.html"]), tmp_path
    )
    assert fehlend and "fehlt" in " ".join(fehlend)

    leer_pfad = tmp_path / "daten/roh/2026-12-16/leer.html"
    leer_pfad.write_bytes(b"")
    leer = nachweis.pruefe_belege(
        _bericht(belege=["daten/roh/2026-12-16/leer.html"]), tmp_path
    )
    assert leer and "leer" in " ".join(leer)

    alt_pfad = tmp_path / "daten/roh/2026-12-15/uebersicht.html"
    alt_pfad.parent.mkdir(parents=True, exist_ok=True)
    alt_pfad.write_text("<html>alt</html>", encoding="utf-8")
    falsches_datum = nachweis.pruefe_belege(
        _bericht(belege=["daten/roh/2026-12-15/uebersicht.html"]), tmp_path
    )
    assert falsches_datum and "außerhalb" in " ".join(falsches_datum)

    traversal = nachweis.pruefe_belege(
        _bericht(
            belege=["daten/roh/2026-12-16/../2026-12-15/uebersicht.html"]
        ),
        tmp_path,
    )
    assert traversal and "außerhalb" in " ".join(traversal)

    aussen = tmp_path / "aussen.html"
    aussen.write_text("<html>aussen</html>", encoding="utf-8")
    absolut = nachweis.pruefe_belege(
        _bericht(belege=[str(aussen)]), tmp_path
    )
    assert absolut and "außerhalb" in " ".join(absolut)

    # Bestehende Belege bleiben unverändert.
    for rel, inhalt in vorher:
        assert (tmp_path / rel).read_bytes() == inhalt
    assert beleg_pfad.read_bytes() == b"<html>ok</html>"


def _cli(argv: list[str], root: Path):
    ausgabe = io.StringIO()
    fehler_ausgabe = io.StringIO()
    code = nachweis.haupt(
        argv, ausgabe=ausgabe, fehler_ausgabe=fehler_ausgabe, projekt_root=root
    )
    return code, ausgabe.getvalue(), fehler_ausgabe.getvalue()


def _lege_gueltigen_lauf_an(root: Path) -> Path:
    for name in ("uebersicht.html", "artikel.txt"):
        pfad = root / "daten/roh/2026-12-16" / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(f"inhalt {name}", encoding="utf-8")
    bericht = _bericht(
        belege=[
            "daten/roh/2026-12-16/uebersicht.html",
            "daten/roh/2026-12-16/artikel.txt",
        ]
    )
    ziel = root / "daten/laeufe/2026-12-16/lauf.json"
    schreibe_laufbericht(ziel, bericht)
    return ziel


def test_t44_cli_pruefen_liefert_exit_codes_und_ausgabe(tmp_path):
    _lege_gueltigen_lauf_an(tmp_path)
    code, out, _ = _cli(
        ["pruefen", "--datum", "2026-12-16", "--projekt-root", str(tmp_path)],
        tmp_path,
    )
    assert code == 0
    for erwartet in (
        "vorhanden=ja",
        "status=erfolg",
        "exit_code=0",
        "belege_geprueft=2",
        "pruefung=ok",
    ):
        assert erwartet in out

    # (b) fehlender Beleg
    fehlend_root = tmp_path / "fehlend"
    ziel = _lege_gueltigen_lauf_an(fehlend_root)
    (fehlend_root / "daten/roh/2026-12-16/artikel.txt").unlink()
    fehlender_pfad = "daten/roh/2026-12-16/artikel.txt"
    code, out, _ = _cli(
        ["pruefen", "--datum", "2026-12-16"],
        fehlend_root,
    )
    assert code == 1
    assert "problem=" in out
    assert fehlender_pfad in out
    assert "pruefung=fehlerhaft" in out
    assert ziel.is_file()

    # (c) Verzeichnis ohne lauf.json
    leer_root = tmp_path / "leer"
    (leer_root / "daten/laeufe/2026-12-16").mkdir(parents=True)
    code, out, _ = _cli(
        ["pruefen", "--datum", "2026-12-16", "--projekt-root", str(leer_root)],
        leer_root,
    )
    assert code == 1
    assert "vorhanden=nein" in out

    # (d) Aufruffehler: ungültiges oder fehlendes Datum, keine Dateien angelegt
    aufruf_root = tmp_path / "aufruf"
    aufruf_root.mkdir()
    for argv in (
        ["pruefen", "--datum", "ungueltig"],
        ["pruefen"],
    ):
        code, _, err = _cli(argv, aufruf_root)
        assert code == 2
        assert err.strip()
        assert list(aufruf_root.iterdir()) == []

    # (e) --json
    code, out, _ = _cli(
        [
            "pruefen",
            "--datum",
            "2026-12-16",
            "--projekt-root",
            str(tmp_path),
            "--json",
        ],
        tmp_path,
    )
    assert code == 0
    daten = json.loads(out)
    assert set(daten) == {
        "datum",
        "laufbericht",
        "vorhanden",
        "status",
        "exit_code",
        "belege_geprueft",
        "beleg_bestand",
        "bericht_probleme",
        "beleg_probleme",
        "ok",
    }
    assert daten["datum"] == "2026-12-16"
    assert daten["laufbericht"] == "daten/laeufe/2026-12-16/lauf.json"
    assert daten["vorhanden"] is True
    assert daten["status"] == "erfolg"
    assert daten["exit_code"] == 0
    assert daten["belege_geprueft"] == 2
    assert daten["beleg_bestand"] == [
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/uebersicht.html",
    ]
    assert daten["bericht_probleme"] == []
    assert daten["beleg_probleme"] == []
    assert daten["ok"] is True


def _schreibe_alt_lauf(
    root: Path,
    *,
    status: str = "erfolg",
    lauf_id: str = "alt1",
    quelle: str = "boerse-stuttgart",
    belege: list[str] | None = None,
) -> Path:
    ziel = root / "daten/laeufe/2026-12-16/lauf.json"
    bericht = Laufbericht(
        lauf_id=lauf_id,
        datum="2026-12-16",
        quelle=quelle,
        status=status,
        abgerufen_am="2026-12-16T18:00:00+01:00",
        belege=belege if belege is not None else [],
    )
    schreibe_laufbericht(ziel, bericht)
    return ziel


def test_t45_nachlauf_entscheidung_ohne_vorhandenen_laufbericht(tmp_path):
    entscheidung = nachweis.entscheide_nachlauf(tmp_path, "2026-12-16")

    assert entscheidung.aktion == "ausfuehren"
    assert entscheidung.vorheriger_status is None
    assert entscheidung.vorherige_lauf_id is None
    assert list(tmp_path.rglob("*")) == []


def test_t46_idempotenz_force_und_neue_lauf_id_steuern_nachlauf(tmp_path):
    lauf_pfad = _schreibe_alt_lauf(tmp_path)
    original = lauf_pfad.read_bytes()

    faelle = [
        ({}, "ueberspringen"),
        ({"lauf_id": "alt1"}, "ueberspringen"),
        ({"force": True}, "nacharbeiten"),
        ({"lauf_id": "neu2"}, "nacharbeiten"),
        ({"force": True, "lauf_id": "alt1"}, "nacharbeiten"),
        ({"quelle": "andere-quelle"}, "nacharbeiten"),
    ]
    for optionen, erwartet in faelle:
        entscheidung = nachweis.entscheide_nachlauf(
            tmp_path, "2026-12-16", **optionen
        )
        assert entscheidung.aktion == erwartet, optionen
        assert entscheidung.vorherige_lauf_id == "alt1"
        assert entscheidung.vorheriger_status == "erfolg"
        assert (
            entscheidung.vorheriger_bericht_unlesbar is False
        )

    assert lauf_pfad.read_bytes() == original


def test_t47_nachlauf_bei_nicht_erfolgreichem_oder_unlesbarem_alt_lauf(
    tmp_path,
):
    varianten = [
        ("fehler", {"status": "fehler", "lauf_id": "alt1"}, False, "alt1"),
        (
            "blockiert",
            {"status": "blockiert", "lauf_id": "alt1"},
            False,
            "alt1",
        ),
        (
            "teilweise",
            {"status": "teilweise", "lauf_id": "alt1"},
            False,
            "alt1",
        ),
        (
            "nicht_gefunden",
            {"status": "nicht_gefunden", "lauf_id": "alt1"},
            False,
            "alt1",
        ),
    ]
    for name, felder, unlesbar, lauf_id in varianten:
        root = tmp_path / name
        lauf_pfad = _schreibe_alt_lauf(root, **felder)
        original = lauf_pfad.read_bytes()
        for optionen in ({}, {"force": True}):
            entscheidung = nachweis.entscheide_nachlauf(
                root, "2026-12-16", **optionen
            )
            assert entscheidung.aktion == "nacharbeiten", (name, optionen)
            assert entscheidung.vorherige_lauf_id == lauf_id
            assert entscheidung.vorheriger_status == felder["status"]
            assert (
                entscheidung.vorheriger_bericht_unlesbar is unlesbar
            )
        assert lauf_pfad.read_bytes() == original

    kaputt = tmp_path / "kaputt"
    kaputt_pfad = kaputt / "daten/laeufe/2026-12-16/lauf.json"
    kaputt_pfad.parent.mkdir(parents=True)
    kaputt_pfad.write_text("{ungueltig", encoding="utf-8")
    original_kaputt = kaputt_pfad.read_bytes()
    for optionen in ({}, {"force": True}):
        entscheidung = nachweis.entscheide_nachlauf(
            kaputt, "2026-12-16", **optionen
        )
        assert entscheidung.aktion == "nacharbeiten"
        assert entscheidung.vorherige_lauf_id is None
        assert entscheidung.vorheriger_bericht_unlesbar is True
    assert kaputt_pfad.read_bytes() == original_kaputt

    ohne_felder = tmp_path / "ohne_felder"
    ohne_pfad = ohne_felder / "daten/laeufe/2026-12-16/lauf.json"
    ohne_pfad.parent.mkdir(parents=True)
    ohne_pfad.write_text(json.dumps({"quelle": "boerse-stuttgart"}))
    original_ohne = ohne_pfad.read_bytes()
    for optionen in ({}, {"force": True}):
        entscheidung = nachweis.entscheide_nachlauf(
            ohne_felder, "2026-12-16", **optionen
        )
        assert entscheidung.aktion == "nacharbeiten"
        assert entscheidung.vorherige_lauf_id is None
        assert entscheidung.vorheriger_bericht_unlesbar is True
    assert ohne_pfad.read_bytes() == original_ohne


def test_t48_beleglisten_werden_ohne_duplikate_zusammengefuehrt():
    assert nachweis.belege_zusammenfuehren(["a", "b"], ["b", "c"]) == [
        "a",
        "b",
        "c",
    ]
    assert nachweis.belege_zusammenfuehren([], ["a"]) == ["a"]
    assert nachweis.belege_zusammenfuehren(["a"], []) == ["a"]
    assert nachweis.belege_zusammenfuehren(["a", "a"], ["a"]) == ["a"]
    assert nachweis.belege_zusammenfuehren(
        ["b", "a"], ["c", "b", "d"]
    ) == ["b", "a", "c", "d"]


def test_t49_nachlauf_bereitet_archivierung_vor_und_erhaelt_rohbelege(
    tmp_path,
):
    roh = tmp_path / "daten/roh/2026-12-16"
    roh.mkdir(parents=True)
    inhalte = {
        "uebersicht.html": b"<html>uebersicht</html>",
        "artikel.txt": b"Artikeltext",
        "extra.txt": b"Extra",
    }
    for name, inhalt in inhalte.items():
        (roh / name).write_bytes(inhalt)

    lauf_pfad = _schreibe_alt_lauf(
        tmp_path,
        belege=[
            "daten/roh/2026-12-16/uebersicht.html",
            "daten/roh/2026-12-16/artikel.txt",
        ],
    )
    alte_bytes = lauf_pfad.read_bytes()
    archiv_pfad = tmp_path / "daten/laeufe/2026-12-16/lauf_alt1.json"

    vorbereitung = nachweis.vorbereiten_nachlauf(
        tmp_path, "2026-12-16", force=True
    )
    assert vorbereitung.entscheidung.aktion == "nacharbeiten"
    assert vorbereitung.archiv_pfad == archiv_pfad
    assert archiv_pfad.is_file()
    assert archiv_pfad.read_bytes() == alte_bytes
    assert vorbereitung.beleg_bestand == [
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/extra.txt",
        "daten/roh/2026-12-16/uebersicht.html",
    ]
    for name, inhalt in inhalte.items():
        assert (roh / name).read_bytes() == inhalt

    lauf_dateien = sorted(
        p.name
        for p in (tmp_path / "daten/laeufe/2026-12-16").iterdir()
    )
    assert lauf_dateien == ["lauf.json", "lauf_alt1.json"]

    # Zweiter identischer Aufruf ändert nichts und legt kein zweites Archiv an.
    zweite = nachweis.vorbereiten_nachlauf(
        tmp_path, "2026-12-16", force=True
    )
    assert zweite.entscheidung.aktion == "nacharbeiten"
    assert zweite.archiv_pfad == archiv_pfad
    assert archiv_pfad.read_bytes() == alte_bytes
    assert sorted(
        p.name
        for p in (tmp_path / "daten/laeufe/2026-12-16").iterdir()
    ) == ["lauf.json", "lauf_alt1.json"]
    for name, inhalt in inhalte.items():
        assert (roh / name).read_bytes() == inhalt

    # Ohne force: überspringen, kein Archiv.
    dritte = nachweis.vorbereiten_nachlauf(
        tmp_path, "2026-12-16", force=False, lauf_id=None
    )
    assert dritte.entscheidung.aktion == "ueberspringen"
    assert dritte.archiv_pfad is None
    assert sorted(
        p.name
        for p in (tmp_path / "daten/laeufe/2026-12-16").iterdir()
    ) == ["lauf.json", "lauf_alt1.json"]
    assert lauf_pfad.is_file()
    for name, inhalt in inhalte.items():
        assert (roh / name).read_bytes() == inhalt


def test_t50_integrationskette_erstlauf_nachweis_force_nachlauf(tmp_path):
    roh = tmp_path / "daten/roh/2026-12-16"
    roh.mkdir(parents=True)
    alt_belege = [
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/artikel.png",
    ]
    for pfad in alt_belege:
        (tmp_path / pfad).write_bytes(f"alt:{pfad}".encode())
    lauf_pfad = tmp_path / "daten/laeufe/2026-12-16/lauf.json"
    alt_bericht = _bericht(
        status="erfolg", lauf_id="alt1", belege=alt_belege
    )
    schreibe_laufbericht(lauf_pfad, alt_bericht)
    alte_bytes = lauf_pfad.read_bytes()

    pruefung = nachweis.pruefe_nachweis(tmp_path, "2026-12-16")
    assert pruefung.ok is True

    vorbereitung = nachweis.vorbereiten_nachlauf(
        tmp_path, "2026-12-16", force=True
    )
    assert vorbereitung.entscheidung.aktion == "nacharbeiten"
    archiv_pfad = tmp_path / "daten/laeufe/2026-12-16/lauf_alt1.json"
    assert archiv_pfad.read_bytes() == alte_bytes
    for pfad in alt_belege:
        assert (tmp_path / pfad).read_bytes() == f"alt:{pfad}".encode()

    neu_belege = [
        "daten/roh/2026-12-16/neu_1.txt",
        "daten/roh/2026-12-16/neu_2.png",
    ]
    for pfad in neu_belege:
        (tmp_path / pfad).write_bytes(f"neu:{pfad}".encode())
    zusammengefuehrt = nachweis.belege_zusammenfuehren(
        alt_belege, neu_belege
    )
    neu_bericht = _bericht(
        status="erfolg",
        lauf_id="neu2",
        belege=zusammengefuehrt,
    )
    schreibe_laufbericht(lauf_pfad, neu_bericht)

    daten = json.loads(lauf_pfad.read_text(encoding="utf-8"))
    assert daten["lauf_id"] == "neu2"
    assert len(daten["belege"]) == len(set(daten["belege"]))
    for pfad in alt_belege + neu_belege:
        assert (tmp_path / pfad).is_file()
        assert pfad in daten["belege"]
    assert archiv_pfad.read_bytes() == alte_bytes

    assert nachweis.pruefe_nachweis(tmp_path, "2026-12-16").ok is True
    assert (
        nachweis.entscheide_nachlauf(tmp_path, "2026-12-16").aktion
        == "ueberspringen"
    )


def test_ruecklauf_pruefe_nachweis_kompatibel_ohne_optionale_laufbericht_felder(
    monkeypatch, tmp_path
):
    @dataclass
    class SchlankerLaufbericht:
        lauf_id: str
        datum: str
        quelle: str
        status: str
        artikel_url: str | None = None
        abgerufen_am: str = ""
        bezugsdatum: str = ""
        belege: list[str] = field(default_factory=list)
        fehler: str | None = None
        fehler_code: str | None = None
        quellen_abrufe: list[dict] = field(default_factory=list)

    _lege_gueltigen_lauf_an(tmp_path)
    monkeypatch.setattr(nachweis, "Laufbericht", SchlankerLaufbericht)

    ergebnis = nachweis.pruefe_nachweis(tmp_path, "2026-12-16")

    assert ergebnis.ok is True
    assert ergebnis.status == "erfolg"


def test_ruecklauf_archivname_ist_bereinigt_und_bleibt_im_laufverzeichnis(
    tmp_path,
):
    lauf_pfad = _schreibe_alt_lauf(
        tmp_path, lauf_id="../../boese/id"
    )
    vorbereitung = nachweis.vorbereiten_nachlauf(
        tmp_path, "2026-12-16", force=True
    )
    erwartet = lauf_pfad.parent / "lauf_.._.._boese_id.json"
    assert vorbereitung.archiv_pfad == erwartet
    assert (
        vorbereitung.archiv_pfad.resolve().parent
        == lauf_pfad.parent.resolve()
    )
    assert erwartet.is_file()
    assert not any(p.name == "boese" for p in tmp_path.rglob("*"))

    faelle = [
        ("..", "lauf_unbekannt.json"),
        (".", "lauf_unbekannt.json"),
        ("", "lauf_unbekannt.json"),
        ("a/b", "lauf_a_b.json"),
        ("x y", "lauf_x_y.json"),
    ]
    for index, (lauf_id, dateiname) in enumerate(faelle):
        root = tmp_path / f"fall_{index}"
        lauf = _schreibe_alt_lauf(root, lauf_id=lauf_id or "leer")
        if not lauf_id:
            daten = json.loads(lauf.read_text(encoding="utf-8"))
            daten["lauf_id"] = lauf_id
            lauf.write_text(
                json.dumps(daten, ensure_ascii=False), encoding="utf-8"
            )
        ergebnis = nachweis.vorbereiten_nachlauf(
            root, "2026-12-16", force=True
        )
        assert ergebnis.archiv_pfad is not None
        assert ergebnis.archiv_pfad.name == dateiname
        assert (
            ergebnis.archiv_pfad.resolve().parent
            == lauf.parent.resolve()
        )


def test_ruecklauf_archiv_nie_ueberschreiben_und_unlesbarer_lauf(tmp_path):
    root = tmp_path / "wieder"
    lauf_pfad = _schreibe_alt_lauf(root)
    erste = nachweis.vorbereiten_nachlauf(
        root, "2026-12-16", force=True
    )
    archiv = erste.archiv_pfad
    assert archiv is not None
    alte_bytes = archiv.read_bytes()

    neuer_bericht = _bericht(
        lauf_id="alt1",
        status="erfolg",
        belege=["daten/roh/2026-12-16/neu.html"],
    )
    schreibe_laufbericht(lauf_pfad, neuer_bericht)
    assert lauf_pfad.read_bytes() != alte_bytes

    zweite = nachweis.vorbereiten_nachlauf(
        root, "2026-12-16", force=True
    )
    assert zweite.entscheidung.aktion == "nacharbeiten"
    assert zweite.archiv_pfad == archiv
    assert archiv.read_bytes() == alte_bytes
    assert sorted(
        p.name for p in lauf_pfad.parent.iterdir()
    ) == ["lauf.json", "lauf_alt1.json"]

    kaputt = tmp_path / "unlesbar"
    kaputt_lauf = kaputt / "daten/laeufe/2026-12-16/lauf.json"
    kaputt_lauf.parent.mkdir(parents=True)
    kaputt_lauf.write_text("{kaputt", encoding="utf-8")
    kaputt_bytes = kaputt_lauf.read_bytes()
    vorbereitung = nachweis.vorbereiten_nachlauf(
        kaputt, "2026-12-16", force=False
    )
    assert vorbereitung.archiv_pfad == (
        kaputt_lauf.parent / "lauf_unbekannt.json"
    )
    assert vorbereitung.archiv_pfad.read_bytes() == kaputt_bytes
    assert kaputt_lauf.read_bytes() == kaputt_bytes

    archiv_dir_root = tmp_path / "archivdir"
    archiv_dir_lauf = _schreibe_alt_lauf(archiv_dir_root)
    archiv_ziel = archiv_dir_lauf.parent / "lauf_alt1.json"
    archiv_ziel.mkdir()
    dritte = nachweis.vorbereiten_nachlauf(
        archiv_dir_root, "2026-12-16", force=True
    )
    assert dritte.archiv_pfad is None
    assert archiv_ziel.is_dir()
    assert archiv_dir_lauf.is_file()


def test_ruecklauf_zeitstempel_und_dauer_sind_absturzsicher():
    bericht = _bericht()
    bericht.gestartet_am = "2026-12-16T18:00:00+01:00"
    bericht.beendet_am = "2026-12-16T17:00:00"
    bericht.dauer_sekunden = "zehn"

    meldungen = nachweis.pruefe_laufbericht(bericht)

    assert any("beendet_am" in m for m in meldungen)
    assert any("dauer_sekunden" in m for m in meldungen)

    nur_dauer = _bericht()
    nur_dauer.dauer_sekunden = True
    assert any(
        "dauer_sekunden" in m
        for m in nachweis.pruefe_laufbericht(nur_dauer)
    )


def test_ruecklauf_pruefe_nachweis_meldet_abweichendes_bericht_datum(tmp_path):
    for name in ("uebersicht.html", "artikel.txt"):
        pfad = tmp_path / "daten/roh/2026-12-16" / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(f"inhalt {name}", encoding="utf-8")
    bericht = _bericht(
        datum="2026-12-16",
        belege=[
            "daten/roh/2026-12-16/uebersicht.html",
            "daten/roh/2026-12-16/artikel.txt",
        ],
    )
    schreibe_laufbericht(
        tmp_path / "daten/laeufe/2026-12-17/lauf.json", bericht
    )

    ergebnis = nachweis.pruefe_nachweis(tmp_path, "2026-12-17")

    assert ergebnis.ok is False
    assert any(
        "datum" in m for m in ergebnis.bericht_probleme
    )


def test_ruecklauf_pruefe_belege_lehnt_manipuliertes_datum_ab(tmp_path):
    projekt = tmp_path / "projekt"
    projekt.mkdir()
    (tmp_path / "aussen.txt").write_text("geheim", encoding="utf-8")
    bericht = _bericht(
        datum="../../../aussen",
        belege=["daten/roh/../../../aussen/aussen.txt"],
    )

    meldungen = nachweis.pruefe_belege(bericht, projekt)

    assert meldungen
    assert any(
        "datum" in m or "außerhalb" in m for m in meldungen
    )


def test_ruecklauf_pruefe_laufbericht_meldet_status_code_widerspruch():
    faelle = [
        _bericht(status="erfolg", fehler_code="cloudflare_marker"),
        _bericht(status="erfolg", fehler_code="abruf_fehler"),
        _bericht(status="nicht_gefunden", fehler_code="http_403"),
    ]
    for bericht in faelle:
        meldungen = nachweis.pruefe_laufbericht(bericht)
        assert any("status" in m for m in meldungen)

    gueltig = _bericht(
        status="blockiert",
        fehler="Blockade",
        fehler_code="captcha_marker",
    )
    assert nachweis.pruefe_laufbericht(gueltig) == []


def test_t52_erweiterte_felder_und_teilresultate_werden_validiert():
    teilresultat = nachweis.Teilresultat(
        "recherche",
        "teilweise",
        "Quelle nicht erreichbar",
        ["daten/roh/2026-12-16/uebersicht.html"],
    )
    als_dict = teilresultat.als_dict()
    assert set(als_dict) == {"schritt", "status", "hinweis", "belege"}

    gueltig = _bericht(
        gestartet_am="2026-12-16T18:00:00+01:00",
        beendet_am="2026-12-16T18:05:00+01:00",
        dauer_sekunden=300.0,
        teilresultate=[als_dict],
    )
    assert nachweis.pruefe_laufbericht(gueltig) == []

    zu_frueh = _bericht(
        gestartet_am="2026-12-16T18:05:00+01:00",
        beendet_am="2026-12-16T18:00:00+01:00",
    )
    meldungen = nachweis.pruefe_laufbericht(zu_frueh)
    assert any(
        "beendet_am" in m or "gestartet_am" in m for m in meldungen
    )

    negative_dauer = _bericht(dauer_sekunden=-1)
    assert any(
        "dauer_sekunden" in m
        for m in nachweis.pruefe_laufbericht(negative_dauer)
    )

    ohne_schritt = _bericht(
        teilresultate=[{"status": "erfolg"}]
    )
    assert any(
        "teilresultate" in m
        for m in nachweis.pruefe_laufbericht(ohne_schritt)
    )

    quatsch_status = _bericht(
        teilresultate=[{"schritt": "recherche", "status": "quatsch"}]
    )
    assert any(
        "teilresultate" in m
        for m in nachweis.pruefe_laufbericht(quatsch_status)
    )

    unparsebar = _bericht(
        gestartet_am="kein-zeitstempel",
        beendet_am="auch-kein-zeitstempel",
    )
    meldungen_unparsebar = nachweis.pruefe_laufbericht(unparsebar)
    assert any(
        "gestartet_am" in m for m in meldungen_unparsebar
    )
    assert any(
        "beendet_am" in m for m in meldungen_unparsebar
    )


def test_t52_pruefe_nachweis_reicht_p4_felder_aus_json_durch(tmp_path):
    _lege_gueltigen_lauf_an(tmp_path)
    lauf = tmp_path / "daten/laeufe/2026-12-16/lauf.json"
    daten = json.loads(lauf.read_text(encoding="utf-8"))
    daten.update(
        {
            "gestartet_am": "2026-12-16T18:00:00+01:00",
            "beendet_am": "2026-12-16T18:05:00+01:00",
            "dauer_sekunden": 300.0,
            "session_id": "ses-1",
            "terminanzahl": 2,
            "schreibziele": ["daten/woche-2026-12-16.md"],
            "teilresultate": [
                {
                    "schritt": "recherche",
                    "status": "teilweise",
                    "hinweis": "Quelle nicht erreichbar",
                    "belege": ["daten/roh/2026-12-16/uebersicht.html"],
                }
            ],
            "vorlauf_lauf_id": "alt1",
        }
    )
    lauf.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    assert nachweis.pruefe_nachweis(tmp_path, "2026-12-16").ok is True

    daten["gestartet_am"] = "2026-12-16T18:05:00+01:00"
    daten["beendet_am"] = "2026-12-16T18:00:00+01:00"
    daten["dauer_sekunden"] = -1
    daten["teilresultate"] = [{"schritt": "", "status": "quatsch"}]
    lauf.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")

    ergebnis = nachweis.pruefe_nachweis(tmp_path, "2026-12-16")
    assert ergebnis.ok is False
    text = " ".join(ergebnis.bericht_probleme)
    assert "beendet_am" in text
    assert "dauer_sekunden" in text
    assert "teilresultate" in text

    code, out, _ = _cli(
        ["pruefen", "--datum", "2026-12-16", "--projekt-root", str(tmp_path)],
        tmp_path,
    )
    assert code == 1
    assert "pruefung=fehlerhaft" in out
