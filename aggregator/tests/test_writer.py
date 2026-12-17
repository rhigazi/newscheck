"""Tests für den Writer der Wochendateien (A4)."""

import os
import threading
from dataclasses import dataclass, field
from datetime import date, datetime

import pytest

from aggregator.writer import (
    ARCHIV_UNTERPFAD,
    DEFAULT_QUELLE,
    WOCHENDATEIEN,
    SchreibErgebnis,
    SchreibFehler,
    formatiere_block,
    schreibe_wochendateien,
    wochendatei_fuer,
)

BEZUGSDATUM = date(2026, 12, 16)


def _termin(**abweichungen):
    daten = {
        "termin_id": "t1",
        "termin_datum": date(2026, 12, 14),
        "kategorie": "unternehmen",
        "uhrzeit": "07:00",
        "land": "DEU",
        "subjekt": "Test AG",
        "beschreibung": "Hauptversammlung",
    }
    daten.update(abweichungen)
    return daten


def _ergebnis(termin_id="t1", **abweichungen):
    daten = {
        "termin_id": termin_id,
        "status": "veroeffentlicht",
        "ergebnis": "Bestätigt",
        "quellen": [
            {
                "url": "https://example.test/q",
                "titel": "Quelle",
                "abgerufen_am": "2026-12-16T18:00:00+01:00",
            }
        ],
    }
    daten.update(abweichungen)
    return daten


@dataclass
class TerminDaten:
    termin_id: str
    termin_datum: date | None = date(2026, 12, 14)
    kategorie: str = "unternehmen"
    uhrzeit: str | None = "07:00"
    land: str | None = "DEU"
    subjekt: str = "Test AG"
    beschreibung: str = "Hauptversammlung"


@dataclass
class ErgebnisDaten:
    termin_id: str
    status: str
    ergebnis: str = ""
    quellen: list[dict] = field(default_factory=list)


def test_t01_wochentag_mapping_montag_bis_freitag():
    erwartet = [
        (date(2026, 12, 14), "montag.txt"),
        (date(2026, 12, 15), "dienstag.txt"),
        (date(2026, 12, 16), "mittwoch.txt"),
        (date(2026, 12, 17), "donnerstag.txt"),
        (date(2026, 12, 18), "freitag.txt"),
    ]
    for datum, dateiname in erwartet:
        assert wochendatei_fuer(datum, BEZUGSDATUM) == dateiname


def test_t02_wochenend_mapping_auf_samstag():
    assert wochendatei_fuer(date(2026, 12, 19), BEZUGSDATUM) == "samstag.txt"
    assert wochendatei_fuer(date(2026, 12, 20), BEZUGSDATUM) == "samstag.txt"


@pytest.mark.parametrize("termin_datum", [None, ""])
def test_t03_fehlendes_terminsdatum_faellt_auf_bezugsdatum_zurueck(
    tmp_path, termin_datum
):
    termin = _termin(termin_datum=termin_datum)

    ergebnis = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    ziel = tmp_path / "mittwoch.txt"
    assert ergebnis.geschrieben == (ziel,)
    assert ziel.is_file()
    inhalt = ziel.read_text(encoding="utf-8")
    assert inhalt.startswith(
        "===== NEWSCHECK-AGGREGAT | 2026-12-16 | boerse-stuttgart | lauf=L1 ====="
    )


@pytest.mark.parametrize(
    ("termin_datum", "erwartet"),
    [
        (date(2026, 12, 18), "freitag.txt"),
        (datetime(2026, 12, 18, 9, 30), "freitag.txt"),
        ("2026-12-18", "freitag.txt"),
        ("kaputt", "mittwoch.txt"),
    ],
)
def test_t04_tolerante_datumsformen(termin_datum, erwartet):
    assert wochendatei_fuer(termin_datum, BEZUGSDATUM) == erwartet


def test_t04_ungueltiges_bezugsdatum_erzeugt_value_error():
    with pytest.raises(ValueError):
        wochendatei_fuer(None, "kein-datum")
    with pytest.raises(ValueError):
        wochendatei_fuer("kaputt", "kein-datum")


def test_t05_leere_terminliste_ist_noop(tmp_path):
    ziel = tmp_path / "mittwoch.txt"
    ziel.write_text("alter Bestand\n", encoding="utf-8")
    vorher = ziel.read_bytes()

    ergebnis = schreibe_wochendateien(
        [],
        None,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    assert ergebnis == SchreibErgebnis((), (), ())
    assert ziel.read_bytes() == vorher
    assert not (tmp_path / "daten").exists()


def test_t06_exaktes_blockformat():
    termin = {
        "termin_id": "t1",
        "termin_datum": date(2026, 12, 16),
        "kategorie": "unternehmen",
        "uhrzeit": "07:00",
        "land": "DEU",
        "subjekt": "Thyssenkrupp Nucera",
        "beschreibung": "10.00 Bilanz-Pk, 8.00 Analystencall",
    }
    ergebnisse = {
        "t1": {
            "termin_id": "t1",
            "status": "veroeffentlicht",
            "ergebnis": "Umsatz bestätigt",
            "quellen": [
                {
                    "url": "https://example.test/q",
                    "abgerufen_am": "2026-12-16T18:00:00+01:00",
                }
            ],
        }
    }

    block = formatiere_block(
        [termin],
        ergebnisse,
        datum=date(2026, 12, 16),
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )

    soll = (
        "===== NEWSCHECK-AGGREGAT | 2026-12-16 | boerse-stuttgart | lauf=L1 =====\n"
        "[TERMINE UNTERNEHMEN]\n"
        "Termin: 07:00 | DEU | Thyssenkrupp Nucera\n"
        "Beschreibung: 10.00 Bilanz-Pk, 8.00 Analystencall\n"
        "Ergebnis: Umsatz bestätigt\n"
        "Status: veroeffentlicht\n"
        "Quellen: https://example.test/q (abgerufen 2026-12-16T18:00:00+01:00)\n"
        "[TERMINE KONJUNKTUR]\n"
        "[SONSTIGE TERMINE]\n"
        "===== ENDE NEWSCHECK-AGGREGAT | lauf=L1 =====\n"
    )
    assert block == soll


def test_t07_kategorien_gruppierung_und_fallback_sonstiges():
    termine = [
        _termin(termin_id="s1", subjekt="Sonstiges Eins", kategorie="sonstiges"),
        _termin(termin_id="k1", subjekt="Konjunktur", kategorie="konjunktur"),
        _termin(termin_id="u1", subjekt="Unternehmen", kategorie="unternehmen"),
        _termin(termin_id="x1", subjekt="Spezial", kategorie="spezial"),
        _termin(termin_id="m1", subjekt="Ohne Kategorie", kategorie=""),
    ]

    block = formatiere_block(
        termine,
        None,
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )

    pos_u = block.index("[TERMINE UNTERNEHMEN]")
    pos_k = block.index("[TERMINE KONJUNKTUR]")
    pos_s = block.index("[SONSTIGE TERMINE]")
    assert pos_u < pos_k < pos_s
    assert pos_u < block.index("| Unternehmen") < pos_k
    assert pos_k < block.index("| Konjunktur") < pos_s
    assert pos_s < block.index("| Spezial") < block.index("===== ENDE")
    assert pos_s < block.index("| Ohne Kategorie") < block.index("===== ENDE")


def test_t08_mehrere_termine_je_kategorie_behalten_reihenfolge():
    termine = [
        _termin(termin_id="a", subjekt="Erster AG"),
        _termin(termin_id="b", subjekt="Zweiter AG"),
    ]

    block = formatiere_block(
        termine,
        None,
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )

    assert block.index("| Erster AG") < block.index("| Zweiter AG")
    assert "" not in block.splitlines()
    assert block.count("Termin: ") == 2
    assert block.count("Beschreibung: ") == 2
    assert block.count("Ergebnis:") == 2
    assert block.count("Status: ") == 2
    assert block.count("Quellen: ") == 2
    assert block.count("[TERMINE UNTERNEHMEN]") == 1


def test_t09_fehlende_optionale_termindfelder():
    termin = _termin(uhrzeit=None, land=None, subjekt="", beschreibung=None)

    block = formatiere_block(
        [termin],
        None,
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )

    assert "Termin: - | - | -" in block
    assert "Beschreibung: -" in block
    assert "None" not in block
    assert "null" not in block


def test_t10_leeres_ergebnis_bei_nicht_gefunden():
    termin = _termin(termin_id="t1")
    ergebnisse = {
        "t1": _ergebnis(
            status="nicht_gefunden",
            ergebnis="",
            quellen=[{"url": "https://example.test/q"}],
        )
    }

    block = formatiere_block(
        [termin],
        ergebnisse,
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )

    assert "Status: nicht_gefunden" in block
    assert "Ergebnis:" in block.splitlines()
    assert "Ergebnis: -" not in block
    assert not any(zeile.endswith(" ") for zeile in block.splitlines())


def test_t11_quellenformat_und_fehlende_quellen():
    termin = _termin(termin_id="t1")

    def block_mit(quellen, schluessel_vorhanden=True):
        ergebnis = {
            "termin_id": "t1",
            "status": "veroeffentlicht",
            "ergebnis": "Text",
        }
        if schluessel_vorhanden:
            ergebnis["quellen"] = quellen
        return formatiere_block(
            [termin],
            {"t1": ergebnis},
            datum=BEZUGSDATUM,
            quelle="boerse-stuttgart",
            lauf_id="L1",
        )

    eine = block_mit(
        [
            {
                "url": "https://example.test/a",
                "abgerufen_am": "2026-12-16T18:00:00+01:00",
            }
        ]
    )
    assert (
        "Quellen: https://example.test/a (abgerufen 2026-12-16T18:00:00+01:00)"
        in eine
    )

    zwei = block_mit(
        [
            {
                "url": "https://example.test/a",
                "abgerufen_am": "2026-12-16T18:00:00+01:00",
            },
            {
                "url": "https://example.test/b",
                "abgerufen_am": "2026-12-16T19:00:00+01:00",
            },
        ]
    )
    assert (
        "Quellen: https://example.test/a (abgerufen 2026-12-16T18:00:00+01:00); "
        "https://example.test/b (abgerufen 2026-12-16T19:00:00+01:00)"
    ) in zwei

    ohne_zeit = block_mit([{"url": "https://example.test/c"}])
    assert "Quellen: https://example.test/c" in ohne_zeit
    assert "(abgerufen" not in ohne_zeit

    for leere_quellen, schluessel_vorhanden in [
        ([], True),
        (None, True),
        (None, False),
    ]:
        block = block_mit(leere_quellen, schluessel_vorhanden)
        assert "Quellen: -" in block


def test_t12_umlaute_sonderzeichen_und_mehrzeiligkeit():
    termin = _termin(
        termin_id="t1",
        subjekt="Börse München & Söhne",
        beschreibung="Zeile 1\nZeile 2\r\nZeile 3",
    )
    ergebnisse = {
        "t1": _ergebnis(ergebnis="Größe: 1,5 Mrd. € – bestätigt")
    }

    block = formatiere_block(
        [termin],
        ergebnisse,
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )

    assert "Börse München & Söhne" in block
    assert "Beschreibung: Zeile 1 Zeile 2 Zeile 3" in block
    assert "Ergebnis: Größe: 1,5 Mrd. € – bestätigt" in block
    assert "\r" not in block
    assert block.encode("utf-8").decode("utf-8") == block


def test_t13_tolerante_ergebniszuordnung():
    termine = [
        _termin(termin_id="t1"),
        _termin(termin_id="t2", subjekt="Ohne Ergebnis"),
    ]

    block_mapping = formatiere_block(
        termine,
        {"t1": _ergebnis(status="entschieden", ergebnis="Ja")},
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )
    assert "Status: entschieden" in block_mapping
    assert "Ergebnis: Ja" in block_mapping
    assert "Status: kein_ergebnis" in block_mapping
    assert block_mapping.count("Status: kein_ergebnis") == 1

    block_objekte = formatiere_block(
        [TerminDaten(termin_id="t1"), TerminDaten(termin_id="t2", subjekt="B")],
        [
            ErgebnisDaten(
                termin_id="t1",
                status="verschoben",
                ergebnis="Neuer Termin",
                quellen=[{"url": "https://example.test/d"}],
            )
        ],
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="L1",
    )
    assert "Status: verschoben" in block_objekte
    assert "Ergebnis: Neuer Termin" in block_objekte
    assert "Quellen: https://example.test/d" in block_objekte
    assert "Status: kein_ergebnis" in block_objekte
    assert "Quellen: -" in block_objekte


def test_t14_idempotenz_bei_gleicher_lauf_id(tmp_path):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))
    ergebnisse = {"t1": _ergebnis()}
    ziel = tmp_path / "montag.txt"

    erster = schreibe_wochendateien(
        [termin],
        ergebnisse,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )
    assert erster.geschrieben == (ziel,)
    assert erster.uebersprungen == ()
    assert erster.archiviert == ()
    inhalt_nach_erstem = ziel.read_bytes()

    zweiter = schreibe_wochendateien(
        [termin],
        ergebnisse,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )
    assert zweiter.geschrieben == ()
    assert zweiter.uebersprungen == (ziel,)
    assert zweiter.archiviert == ()
    assert ziel.read_bytes() == inhalt_nach_erstem
    text = ziel.read_text(encoding="utf-8")
    assert text.count("===== NEWSCHECK-AGGREGAT | ") == 1
    assert text.count("===== ENDE NEWSCHECK-AGGREGAT | ") == 1
    assert not (tmp_path / "daten" / "archiv").exists()


def test_t15_neue_lauf_id_schreibt_und_keine_substring_kollision(tmp_path):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))
    ziel = tmp_path / "montag.txt"
    ziel.write_text(
        formatiere_block(
            [termin],
            {"t1": _ergebnis()},
            datum=date(2026, 12, 14),
            quelle=DEFAULT_QUELLE,
            lauf_id="L10",
        ),
        encoding="utf-8",
    )

    ergebnis = schreibe_wochendateien(
        [termin],
        {"t1": _ergebnis()},
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    assert ergebnis.geschrieben == (ziel,)
    assert ergebnis.uebersprungen == ()
    text = ziel.read_text(encoding="utf-8")
    assert text.count("===== NEWSCHECK-AGGREGAT | ") == 2
    assert "| lauf=L10 =====\n" in text
    assert "| lauf=L1 =====\n" in text
    assert "===== ENDE NEWSCHECK-AGGREGAT | lauf=L10 =====" in text
    assert "===== ENDE NEWSCHECK-AGGREGAT | lauf=L1 =====" in text

    # Umgekehrt: vorhandenes L1 darf nicht als L10-Marker erkannt werden.
    root_l1 = tmp_path / "gegenrichtung"
    ziel_l1 = root_l1 / "montag.txt"
    ziel_l1.parent.mkdir(parents=True)
    ziel_l1.write_text(
        formatiere_block(
            [termin],
            {"t1": _ergebnis()},
            datum=date(2026, 12, 14),
            quelle=DEFAULT_QUELLE,
            lauf_id="L1",
        ),
        encoding="utf-8",
    )

    ergebnis_l10 = schreibe_wochendateien(
        [termin],
        {"t1": _ergebnis()},
        lauf_id="L10",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_l1,
    )
    assert ergebnis_l10.geschrieben == (ziel_l1,)
    assert ergebnis_l10.uebersprungen == ()
    text_l1 = ziel_l1.read_text(encoding="utf-8")
    assert text_l1.count("===== NEWSCHECK-AGGREGAT | ") == 2
    assert "| lauf=L1 =====\n" in text_l1
    assert "| lauf=L10 =====\n" in text_l1


def test_t16_atomares_schreiben_und_fehler_ohne_teil_schreiben(tmp_path, monkeypatch):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))

    # (a) normaler Schreibvorgang
    root_a = tmp_path / "a"
    ergebnis_a = schreibe_wochendateien(
        [termin],
        {"t1": _ergebnis()},
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_a,
    )
    ziel_a = root_a / "montag.txt"
    assert ergebnis_a.geschrieben == (ziel_a,)
    assert ziel_a.is_file()
    assert list(root_a.rglob("*.tmp")) == []

    # (b) os.replace wirft OSError
    root_b = tmp_path / "b"
    schreibe_wochendateien(
        [termin],
        {"t1": _ergebnis()},
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_b,
    )
    ziel_b = root_b / "montag.txt"
    vorher_b = ziel_b.read_bytes()

    def schreibfehler(*args, **kwargs):
        raise OSError("Schreibfehler")

    monkeypatch.setattr(os, "replace", schreibfehler)
    with pytest.raises(SchreibFehler) as fehler_b:
        schreibe_wochendateien(
            [termin],
            {"t1": _ergebnis()},
            lauf_id="L2",
            bezugsdatum=BEZUGSDATUM,
            projekt_root=root_b,
        )
    assert isinstance(fehler_b.value.__cause__, OSError)
    assert ziel_b.read_bytes() == vorher_b
    assert list(root_b.rglob("*.tmp")) == []
    monkeypatch.undo()

    # (c) os.fsync wirft OSError
    root_c = tmp_path / "c"
    schreibe_wochendateien(
        [termin],
        {"t1": _ergebnis()},
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_c,
    )
    ziel_c = root_c / "montag.txt"
    vorher_c = ziel_c.read_bytes()
    monkeypatch.setattr(os, "fsync", schreibfehler)
    with pytest.raises(SchreibFehler) as fehler_c:
        schreibe_wochendateien(
            [termin],
            {"t1": _ergebnis()},
            lauf_id="L2",
            bezugsdatum=BEZUGSDATUM,
            projekt_root=root_c,
        )
    assert isinstance(fehler_c.value.__cause__, OSError)
    assert ziel_c.read_bytes() == vorher_c
    assert list(root_c.rglob("*.tmp")) == []


def test_t17_parallele_laeufe_werden_per_lock_serialisiert(tmp_path):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))
    barrier = threading.Barrier(2)
    fehler = []

    def lauf(gruppe: str):
        try:
            barrier.wait(timeout=5)
            for index in range(5):
                schreibe_wochendateien(
                    [termin],
                    {"t1": _ergebnis()},
                    lauf_id=f"{gruppe}-{index}",
                    bezugsdatum=BEZUGSDATUM,
                    projekt_root=tmp_path,
                )
        except BaseException as exc:  # noqa: BLE001
            fehler.append(exc)

    threads = [
        threading.Thread(target=lauf, args=(gruppe,))
        for gruppe in ("T1", "T2")
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    assert fehler == []
    ziel = tmp_path / "montag.txt"
    text = ziel.read_text(encoding="utf-8")
    assert text.count("===== NEWSCHECK-AGGREGAT | ") == 10
    assert text.count("===== ENDE NEWSCHECK-AGGREGAT | ") == 10
    assert text.endswith("=====\n")

    bloecke = text.rstrip("\n").split("\n\n")
    assert len(bloecke) == 10
    erwartet = {
        formatiere_block(
            [termin],
            {"t1": _ergebnis()},
            datum=date(2026, 12, 14),
            quelle=DEFAULT_QUELLE,
            lauf_id=f"{gruppe}-{index}",
        ).rstrip("\n")
        for gruppe in ("T1", "T2")
        for index in range(5)
    }
    assert set(bloecke) == erwartet


def test_t18_altbestand_wird_vor_erstem_schreiben_archiviert(tmp_path):
    ziel = tmp_path / "montag.txt"
    alt = "alter Bestand\nZeile 2\n".encode("utf-8")
    ziel.write_bytes(alt)
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))
    archiv_pfad = tmp_path / ARCHIV_UNTERPFAD / "L7" / "montag.txt"

    ergebnis = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L7",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    assert archiv_pfad.is_file()
    assert archiv_pfad.read_bytes() == alt
    assert ergebnis.archiviert == (archiv_pfad,)
    assert ergebnis.geschrieben == (ziel,)
    soll = formatiere_block(
        [termin],
        None,
        datum=date(2026, 12, 14),
        quelle=DEFAULT_QUELLE,
        lauf_id="L7",
    )
    assert ziel.read_text(encoding="utf-8") == soll
    assert "alter Bestand" not in ziel.read_text(encoding="utf-8")


def test_t19_mehrfaches_schreiben_archiviert_nicht_erneut(tmp_path):
    ziel = tmp_path / "montag.txt"
    alt = "alter Bestand\nZeile 2\n".encode("utf-8")
    ziel.write_bytes(alt)
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))

    erster = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L7",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )
    archiv_pfad = tmp_path / ARCHIV_UNTERPFAD / "L7" / "montag.txt"
    assert erster.archiviert == (archiv_pfad,)

    zweiter = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L8",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )
    assert zweiter.archiviert == ()
    assert zweiter.geschrieben == (ziel,)
    text = ziel.read_text(encoding="utf-8")
    assert text.count("===== NEWSCHECK-AGGREGAT | ") == 2
    assert text.count("===== ENDE NEWSCHECK-AGGREGAT | ") == 2

    dritter = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L8",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )
    assert dritter.archiviert == ()
    assert dritter.geschrieben == ()
    assert dritter.uebersprungen == (ziel,)
    assert ziel.read_text(encoding="utf-8") == text
    assert archiv_pfad.read_bytes() == alt
    archiv_wurzel = tmp_path / ARCHIV_UNTERPFAD
    assert [p.name for p in archiv_wurzel.iterdir()] == ["L7"]

    # Neue und leere Datei erzeugen kein Archiv.
    root_neu = tmp_path / "neu"
    root_neu.mkdir()
    (root_neu / "montag.txt").write_text("", encoding="utf-8")
    neu = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L8",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_neu,
    )
    assert neu.archiviert == ()
    assert not (root_neu / "daten" / "archiv").exists()

    root_fehlt = tmp_path / "fehlt"
    fehlt = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L8",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_fehlt,
    )
    assert fehlt.archiviert == ()
    assert not (root_fehlt / "daten" / "archiv").exists()


def test_t20_archivfehler_bricht_vor_dem_schreiben_ab(tmp_path, monkeypatch):
    ziel = tmp_path / "montag.txt"
    alt = "alter Bestand\nZeile 2\n".encode("utf-8")
    ziel.write_bytes(alt)
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))

    def scheitert(*args, **kwargs):
        raise OSError("Archiv nicht schreibbar")

    monkeypatch.setattr(os, "replace", scheitert)

    with pytest.raises(SchreibFehler) as fehler:
        schreibe_wochendateien(
            [termin],
            None,
            lauf_id="L7",
            bezugsdatum=BEZUGSDATUM,
            projekt_root=tmp_path,
        )

    assert isinstance(fehler.value.__cause__, OSError)
    assert ziel.read_bytes() == alt
    assert "NEWSCHECK-AGGREGAT" not in ziel.read_text(encoding="utf-8")
    assert list(tmp_path.rglob("*.tmp")) == []


def test_t21_ein_lauf_verteilt_termine_auf_mehrere_wochendateien(tmp_path):
    termine = [
        _termin(termin_id="mo", termin_datum=date(2026, 12, 14)),
        _termin(termin_id="di", termin_datum=date(2026, 12, 15)),
        _termin(termin_id="so", termin_datum=date(2026, 12, 20)),
    ]

    ergebnis = schreibe_wochendateien(
        termine,
        None,
        lauf_id="L9",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    montag = tmp_path / "montag.txt"
    dienstag = tmp_path / "dienstag.txt"
    samstag = tmp_path / "samstag.txt"
    assert set(ergebnis.geschrieben) == {montag, dienstag, samstag}
    assert {p.name for p in tmp_path.glob("*.txt")} == {
        "montag.txt",
        "dienstag.txt",
        "samstag.txt",
    }
    assert "| 2026-12-14 |" in montag.read_text(encoding="utf-8")
    assert "| 2026-12-15 |" in dienstag.read_text(encoding="utf-8")
    assert "| 2026-12-20 |" in samstag.read_text(encoding="utf-8")
    for pfad in (montag, dienstag, samstag):
        text = pfad.read_text(encoding="utf-8")
        assert text.count("===== NEWSCHECK-AGGREGAT | ") == 1
        assert text.count("===== ENDE NEWSCHECK-AGGREGAT | lauf=L9 =====") == 1


def test_samstag_und_sonntag_bloecke_sind_mit_leerzeile_getrennt(tmp_path):
    termin_sa = _termin(termin_id="sa", termin_datum=date(2026, 12, 19))
    termin_so = _termin(termin_id="so", termin_datum=date(2026, 12, 20))

    ergebnis = schreibe_wochendateien(
        [termin_sa, termin_so],
        None,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    ziel = tmp_path / "samstag.txt"
    assert ergebnis.geschrieben == (ziel,)
    block_sa = formatiere_block(
        [termin_sa],
        None,
        datum=date(2026, 12, 19),
        quelle=DEFAULT_QUELLE,
        lauf_id="L1",
    )
    block_so = formatiere_block(
        [termin_so],
        None,
        datum=date(2026, 12, 20),
        quelle=DEFAULT_QUELLE,
        lauf_id="L1",
    )
    text = ziel.read_text(encoding="utf-8")
    assert text == block_sa + "\n" + block_so
    assert "=====\n\n===== NEWSCHECK-AGGREGAT | " in text
    assert text.count("===== NEWSCHECK-AGGREGAT | ") == 2
    assert text.count("===== ENDE NEWSCHECK-AGGREGAT | ") == 2


@pytest.mark.parametrize(
    "lauf_id",
    ["", "   ", "L1\nX", "L1\rX", "L\t1", "\x00L1"],
)
def test_lauf_id_wird_validiert(tmp_path, lauf_id):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))

    with pytest.raises(ValueError):
        schreibe_wochendateien(
            [termin],
            None,
            lauf_id=lauf_id,
            bezugsdatum=BEZUGSDATUM,
            projekt_root=tmp_path,
        )

    assert not (tmp_path / "montag.txt").exists()


def test_lauf_id_wird_getrimmt_und_konsistent_verwendet(tmp_path):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))

    ergebnis = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="  L1  ",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )

    ziel = tmp_path / "montag.txt"
    assert ergebnis.geschrieben == (ziel,)
    text = ziel.read_text(encoding="utf-8")
    assert text.startswith(
        "===== NEWSCHECK-AGGREGAT | 2026-12-14 | boerse-stuttgart | "
        "lauf=L1 =====\n"
    )
    assert text.endswith("===== ENDE NEWSCHECK-AGGREGAT | lauf=L1 =====\n")
    assert "  L1" not in text

    zweiter = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=tmp_path,
    )
    assert zweiter.geschrieben == ()
    assert zweiter.uebersprungen == (ziel,)

    root_archiv = tmp_path / "archiv"
    root_archiv.mkdir()
    (root_archiv / "montag.txt").write_text("alt\n", encoding="utf-8")
    dritter = schreibe_wochendateien(
        [termin],
        None,
        lauf_id="  L7  ",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_archiv,
    )
    assert dritter.archiviert == (
        root_archiv / ARCHIV_UNTERPFAD / "L7" / "montag.txt",
    )


def test_t22_fehlende_oder_leere_quelle_im_header(tmp_path):
    termin = _termin(termin_id="t1", termin_datum=date(2026, 12, 14))

    root_leer = tmp_path / "leer"
    schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L1",
        quelle="",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_leer,
    )
    text_leer = (root_leer / "montag.txt").read_text(encoding="utf-8")
    assert text_leer.startswith(
        "===== NEWSCHECK-AGGREGAT | 2026-12-14 | unbekannt | lauf=L1 =====\n"
    )
    assert text_leer.endswith("===== ENDE NEWSCHECK-AGGREGAT | lauf=L1 =====\n")

    root_default = tmp_path / "default"
    schreibe_wochendateien(
        [termin],
        None,
        lauf_id="L1",
        bezugsdatum=BEZUGSDATUM,
        projekt_root=root_default,
    )
    text_default = (root_default / "montag.txt").read_text(encoding="utf-8")
    assert text_default.startswith(
        "===== NEWSCHECK-AGGREGAT | 2026-12-14 | boerse-stuttgart | lauf=L1 =====\n"
    )
    assert text_default.endswith("===== ENDE NEWSCHECK-AGGREGAT | lauf=L1 =====\n")
