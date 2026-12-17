"""Unit-Tests für den Tagesvorschau-Parser (A2, T1–T13)."""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from datetime import date
from pathlib import Path

import pytest

from aggregator.parser import (
    QUELLE_STANDARD,
    Termin,
    berechne_termin_id,
    parse_tagesvorschau,
)

FIXTURE = Path(__file__).parent / "fixtures" / "tagesvorschau_beispiel.txt"
BEZUGSDATUM = date(2026, 12, 17)
TERMIN_DATUM = date(2026, 12, 18)
QUELLE_URL = (
    "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/"
    "tagesvorschau-termine-am-18-dezember-2026"
)
ROHDATEN_PFAD = "daten/roh/2026-12-17/artikel.txt"


def _fixture_text() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def _termin(
    termin_id: str = "id-1",
    quelle: str = QUELLE_STANDARD,
    bezugsdatum: str = "2026-12-17",
    termin_datum: str = "2026-12-18",
    kategorie: str = "unternehmen",
    uhrzeit: str | None = "07:00",
    land: str | None = "DEU",
    subjekt: str = "Beispiel AG",
    beschreibung: str = "Beispiel AG, Quartalszahlen",
    quelle_url: str | None = None,
    rohdaten_pfad: str | None = None,
) -> Termin:
    return Termin(
        termin_id=termin_id,
        quelle=quelle,
        bezugsdatum=bezugsdatum,
        termin_datum=termin_datum,
        kategorie=kategorie,
        uhrzeit=uhrzeit,
        land=land,
        subjekt=subjekt,
        beschreibung=beschreibung,
        quelle_url=quelle_url,
        rohdaten_pfad=rohdaten_pfad,
    )


def _erwartete_fixture_termine() -> list[tuple[str, str | None, str | None, str, str]]:
    return [
        (
            "unternehmen",
            "07:00",
            "DEU",
            "Thyssenkrupp Nucera",
            "Thyssenkrupp Nucera, Jahreszahlen (endgültig)",
        ),
        (
            "unternehmen",
            "10:00",
            "DEU",
            "Metro",
            "Metro, Jahres-Pressekonferenz, Düsseldorf",
        ),
        ("unternehmen", "22:15", "USA", "Nike", "Nike, Q2-Zahlen"),
        (
            "unternehmen",
            None,
            "DEU",
            "Hensoldt AG",
            "Hensoldt AG, Capital Markets Day",
        ),
        (
            "unternehmen",
            None,
            "GBR",
            "Marks & Spencer",
            "Marks & Spencer, Capital Markets Day",
        ),
        (
            "konjunktur",
            "08:00",
            "DEU",
            "Verarbeitendes Gewerbe (Auftragsbestand) 10/26",
            "Verarbeitendes Gewerbe (Auftragsbestand) 10/26",
        ),
        (
            "konjunktur",
            "10:00",
            "EUR",
            "S&P Global PMI Verarbeitendes Gewerbe und Dienste 12/26 "
            "(1. Veröffentlichung)",
            "S&P Global PMI Verarbeitendes Gewerbe und Dienste 12/26 "
            "(1. Veröffentlichung)",
        ),
        (
            "konjunktur",
            "14:30",
            "USA",
            "Verbraucherpreise 10/26",
            "Verbraucherpreise 10/26",
        ),
        (
            "konjunktur",
            None,
            "CHN",
            "Handelsbilanz 10/26",
            "Handelsbilanz 10/26",
        ),
        (
            "sonstiges",
            "10:00",
            "DEU",
            "Hybrid-Pressegespräch Bundesverband der Energie- und "
            "Wasserwirtschaft e.V. (BDEW) zu aktuellen energiepolitischen "
            "Entwicklungen",
            "Hybrid-Pressegespräch Bundesverband der Energie- und "
            "Wasserwirtschaft e.V. (BDEW) zu aktuellen energiepolitischen "
            "Entwicklungen und zu einem energiepolitischen Ausblick auf das "
            "Jahr 2027",
        ),
        (
            "sonstiges",
            "12:00",
            "DEU",
            "Bundesbank veröffentlicht Aufsatz aus Monatsbericht Dezember "
            "zur Kapitalrente",
            "Bundesbank veröffentlicht Aufsatz aus Monatsbericht Dezember "
            "zur Kapitalrente Titel: «Eine Kapitalrente für Deutschland nach "
            "schwedischem Vorbild: Zusammenhänge und Modellszenarien»",
        ),
        (
            "sonstiges",
            None,
            "EUR",
            "EU-Gipfel: Mit Vertagung der Haushaltsberatungen wurde der für "
            "zwei Tage geplante Gipfel (17.+18.12.26) auf ein Treffen am "
            "Abend des 16. Dezember verkürzt.",
            "EU-Gipfel: Mit Vertagung der Haushaltsberatungen wurde der für "
            "zwei Tage geplante Gipfel (17.+18.12.26) auf ein Treffen am "
            "Abend des 16. Dezember verkürzt.",
        ),
    ]


def _parse_fixture(**kwargs):
    return parse_tagesvorschau(
        _fixture_text(),
        bezugsdatum=BEZUGSDATUM,
        quelle=QUELLE_STANDARD,
        termin_datum=TERMIN_DATUM,
        quelle_url=QUELLE_URL,
        rohdaten_pfad=ROHDATEN_PFAD,
    ) if not kwargs else parse_tagesvorschau(
        _fixture_text(), bezugsdatum=BEZUGSDATUM, **kwargs
    )


def test_t1_termin_datenmodell_und_als_dict() -> None:
    felder = [
        "termin_id",
        "quelle",
        "bezugsdatum",
        "termin_datum",
        "kategorie",
        "uhrzeit",
        "land",
        "subjekt",
        "beschreibung",
        "quelle_url",
        "rohdaten_pfad",
    ]
    mit_uhrzeit = _termin(quelle_url="https://example.test/a", rohdaten_pfad="daten/a")
    ohne_uhrzeit = _termin(uhrzeit=None, land=None)

    daten = mit_uhrzeit.als_dict()
    assert list(daten.keys()) == felder
    assert daten == {
        "termin_id": "id-1",
        "quelle": QUELLE_STANDARD,
        "bezugsdatum": "2026-12-17",
        "termin_datum": "2026-12-18",
        "kategorie": "unternehmen",
        "uhrzeit": "07:00",
        "land": "DEU",
        "subjekt": "Beispiel AG",
        "beschreibung": "Beispiel AG, Quartalszahlen",
        "quelle_url": "https://example.test/a",
        "rohdaten_pfad": "daten/a",
    }

    daten_ohne = ohne_uhrzeit.als_dict()
    assert daten_ohne["uhrzeit"] is None
    assert daten_ohne["land"] is None
    assert daten_ohne["quelle_url"] is None
    assert daten_ohne["rohdaten_pfad"] is None

    with pytest.raises(FrozenInstanceError):
        mit_uhrzeit.uhrzeit = "08:00"  # type: ignore[misc]


def test_t2_berechne_termin_id_deterministisch_und_feldabhaengig() -> None:
    basis = dict(
        quelle="boerse-stuttgart",
        termin_datum="2026-12-18",
        kategorie="unternehmen",
        uhrzeit="07:00",
        subjekt="Thyssenkrupp Nucera",
        beschreibung="Thyssenkrupp Nucera, Jahreszahlen (endgültig)",
    )
    id_a = berechne_termin_id(**basis)
    id_b = berechne_termin_id(**basis)
    assert id_a == id_b
    assert re.fullmatch(r"[0-9a-f]{64}", id_a)
    assert id_a == "b9ad10f8589b2ca819d98c5cfe39c5eceff53cf908d00075476d13566c14030f"

    varianten = [
        ("quelle", "andere-quelle"),
        ("termin_datum", "2026-12-19"),
        ("kategorie", "konjunktur"),
        ("uhrzeit", "08:00"),
        ("subjekt", "Anderes Unternehmen"),
        ("beschreibung", "Andere Beschreibung"),
    ]
    for feld, wert in varianten:
        geaendert = dict(basis)
        geaendert[feld] = wert
        assert berechne_termin_id(**geaendert) != id_a, feld

    mit_none = dict(basis, uhrzeit=None)
    mit_null = dict(basis, uhrzeit="00:00")
    assert berechne_termin_id(**mit_none) != berechne_termin_id(**mit_null)


def test_t3_leerer_text_bzw_ohne_abschnitt_liefert_leere_liste() -> None:
    assert parse_tagesvorschau("", date(2026, 12, 17)) == []

    vorspann = (
        "Nachricht - Börse Stuttgart\n\n"
        "17.12.2026 / 17:35:00\n\n"
        "# TAGESVORSCHAU: Termine am 18. Dezember 2026\n\n"
        "(dpa-AFX) FRANKFURT - Wirtschafts- und Finanztermine am Freitag\n"
    )
    assert parse_tagesvorschau(vorspann, date(2026, 12, 17)) == []


def test_t4_abschnittsueberschriften_werden_auf_kategorien_abgebildet() -> None:
    text = (
        "TERMINE UNTERNEHMEN\n"
        "07:00 DEU: Alpha AG, Zahlen\n"
        "TERMINE UNTERNEHMEN OHNE ZEITANGABE\n"
        "DEU: Beta AG, Capital Markets Day\n"
        "termine konjunktur\n"
        "08:00 DEU: Gamma-Indikator 12/26\n"
        "Sonstige Termine\n"
        "EUR: Delta-Treffen\n"
    )
    terme = parse_tagesvorschau(text, date(2026, 12, 17))
    assert [t.kategorie for t in terme] == [
        "unternehmen",
        "unternehmen",
        "konjunktur",
        "sonstiges",
    ]


def test_t5_einzeilige_termine_felder() -> None:
    text = (
        "TERMINE KONJUNKTUR\n"
        "09:30 DEU: Bundesbank, Monatsbericht\n"
        "08:00 DEU: Ifo-Geschäftsklima 12/26\n"
    )
    terme = parse_tagesvorschau(text, date(2026, 12, 17))
    assert len(terme) == 2

    erster, zweiter = terme
    assert erster.uhrzeit == "09:30"
    assert erster.land == "DEU"
    assert erster.subjekt == "Bundesbank"
    assert erster.beschreibung == "Bundesbank, Monatsbericht"

    assert zweiter.uhrzeit == "08:00"
    assert zweiter.land == "DEU"
    assert zweiter.subjekt == "Ifo-Geschäftsklima 12/26"
    assert zweiter.beschreibung == "Ifo-Geschäftsklima 12/26"


def test_t6_termine_ohne_uhrzeit_und_uhrzeit_normalisierung() -> None:
    text = (
        "SONSTIGE TERMINE\n"
        "EUR: EU-Gipfel: Treffen der Staats- und Regierungschefs\n"
        "9:30 DEU: Bundesbank, Monatsbericht\n"
    )
    terme = parse_tagesvorschau(text, date(2026, 12, 17))
    assert len(terme) == 2

    gipfel, bundesbank = terme
    assert gipfel.uhrzeit is None
    assert gipfel.land == "EUR"
    assert gipfel.subjekt == "EU-Gipfel: Treffen der Staats- und Regierungschefs"
    assert gipfel.beschreibung == gipfel.subjekt

    assert bundesbank.uhrzeit == "09:30"


def test_t7_kontextfelder_und_defaults() -> None:
    text = "TERMINE UNTERNEHMEN\n07:00 DEU: Alpha AG, Zahlen\n"

    standard = parse_tagesvorschau(text, date(2026, 12, 17))
    assert len(standard) == 1
    termin = standard[0]
    assert termin.quelle == "boerse-stuttgart"
    assert termin.bezugsdatum == "2026-12-17"
    assert termin.termin_datum == "2026-12-17"
    assert termin.quelle_url is None
    assert termin.rohdaten_pfad is None

    kontext = parse_tagesvorschau(
        text,
        date(2026, 12, 17),
        quelle="test-quelle",
        termin_datum=date(2026, 12, 18),
        quelle_url="https://example.test/artikel",
        rohdaten_pfad="daten/roh/2026-12-17/artikel.txt",
    )
    assert len(kontext) == 1
    termin = kontext[0]
    assert termin.quelle == "test-quelle"
    assert termin.bezugsdatum == "2026-12-17"
    assert termin.termin_datum == "2026-12-18"
    assert termin.quelle_url == "https://example.test/artikel"
    assert termin.rohdaten_pfad == "daten/roh/2026-12-17/artikel.txt"


def test_t8_vorspann_und_titelzeilen_werden_ignoriert() -> None:
    text = (
        "Nachricht - Börse Stuttgart\n\n"
        "17.12.2026 / 17:35:00\n\n"
        "# TAGESVORSCHAU: Termine am 18. Dezember 2026\n\n"
        "(dpa-AFX) FRANKFURT (dpa-AFX) - Wirtschafts- und Finanztermine\n\n"
        "TERMINE UNTERNEHMEN\n"
        "07:00 DEU: Thyssenkrupp Nucera, Jahreszahlen (endgültig)\n"
    )
    terme = parse_tagesvorschau(text, date(2026, 12, 17))
    assert len(terme) == 1
    assert terme[0].beschreibung == "Thyssenkrupp Nucera, Jahreszahlen (endgültig)"


def test_t9_mehrzeilige_eintraege_werden_zusammengefuehrt() -> None:
    terme = _parse_fixture(
        quelle=QUELLE_STANDARD,
        termin_datum=TERMIN_DATUM,
        quelle_url=QUELLE_URL,
        rohdaten_pfad=ROHDATEN_PFAD,
    )
    sonstige = [t for t in terme if t.kategorie == "sonstiges"]
    assert len(sonstige) == 3

    bdew, bundesbank, gipfel = sonstige
    assert bdew.beschreibung == (
        "Hybrid-Pressegespräch Bundesverband der Energie- und Wasserwirtschaft "
        "e.V. (BDEW) zu aktuellen energiepolitischen Entwicklungen und zu "
        "einem energiepolitischen Ausblick auf das Jahr 2027"
    )
    assert bdew.subjekt == (
        "Hybrid-Pressegespräch Bundesverband der Energie- und Wasserwirtschaft "
        "e.V. (BDEW) zu aktuellen energiepolitischen Entwicklungen"
    )
    assert "Titel: «Eine Kapitalrente für Deutschland nach schwedischem Vorbild: " \
        "Zusammenhänge und Modellszenarien»" in bundesbank.beschreibung
    assert gipfel.uhrzeit is None
    assert sum(1 for t in terme if t.beschreibung.startswith("und zu ")) == 0
    assert sum(1 for t in terme if t.beschreibung.startswith("Titel: ")) == 0


def test_t10_leerzeilen_und_aufeinanderfolgende_termine_trennen() -> None:
    text = (
        "TERMINE KONJUNKTUR\n"
        "09:00 DEU: Erster Indikator, 10/26\n"
        "10:00 DEU: Zweiter Indikator, 11/26\n"
        "\n"
        "EUR: Dritter Termin ohne Uhrzeit\n"
        "\n"
        "11:00 DEU: Vierter Indikator, 12/26\n"
    )
    terme = parse_tagesvorschau(text, date(2026, 12, 17))
    assert len(terme) == 4
    assert [t.subjekt for t in terme] == [
        "Erster Indikator",
        "Zweiter Indikator",
        "Dritter Termin ohne Uhrzeit",
        "Vierter Indikator",
    ]
    assert terme[2].uhrzeit is None
    assert terme[2].land == "EUR"
    assert terme[0].beschreibung == "Erster Indikator, 10/26"
    assert terme[1].beschreibung == "Zweiter Indikator, 11/26"
    assert terme[3].beschreibung == "Vierter Indikator, 12/26"


def test_t11_vollstaendige_fixture() -> None:
    terme = _parse_fixture(
        quelle=QUELLE_STANDARD,
        termin_datum=TERMIN_DATUM,
        quelle_url=QUELLE_URL,
        rohdaten_pfad=ROHDATEN_PFAD,
    )
    erwartet = _erwartete_fixture_termine()
    assert len(terme) == 12
    assert len(erwartet) == 12

    for nummer, (termin, (kategorie, uhrzeit, land, subjekt, beschreibung)) in enumerate(
        zip(terme, erwartet), start=1
    ):
        daten = termin.als_dict()
        assert list(daten.keys()) == [
            "termin_id",
            "quelle",
            "bezugsdatum",
            "termin_datum",
            "kategorie",
            "uhrzeit",
            "land",
            "subjekt",
            "beschreibung",
            "quelle_url",
            "rohdaten_pfad",
        ]
        assert daten["quelle"] == "boerse-stuttgart", nummer
        assert daten["bezugsdatum"] == "2026-12-17", nummer
        assert daten["termin_datum"] == "2026-12-18", nummer
        assert daten["quelle_url"] == QUELLE_URL, nummer
        assert daten["rohdaten_pfad"] == ROHDATEN_PFAD, nummer
        assert daten["kategorie"] == kategorie, nummer
        assert daten["uhrzeit"] == uhrzeit, nummer
        assert daten["land"] == land, nummer
        assert daten["subjekt"] == subjekt, nummer
        assert daten["beschreibung"] == beschreibung, nummer
        assert daten["termin_id"] == berechne_termin_id(
            quelle="boerse-stuttgart",
            termin_datum="2026-12-18",
            kategorie=kategorie,
            uhrzeit=uhrzeit,
            subjekt=subjekt,
            beschreibung=beschreibung,
        ), nummer
        assert re.fullmatch(r"[0-9a-f]{64}", daten["termin_id"]), nummer

    kategorien = [t.kategorie for t in terme]
    assert kategorien.count("unternehmen") == 5
    assert kategorien.count("konjunktur") == 4
    assert kategorien.count("sonstiges") == 3
    assert sum(1 for t in terme if t.uhrzeit is not None) == 8
    assert sum(1 for t in terme if t.uhrzeit is None) == 4
    assert terme[0].termin_id == (
        "b9ad10f8589b2ca819d98c5cfe39c5eceff53cf908d00075476d13566c14030f"
    )


def test_t12_deterministischer_parser() -> None:
    kwargs = dict(
        quelle=QUELLE_STANDARD,
        termin_datum=TERMIN_DATUM,
        quelle_url=QUELLE_URL,
        rohdaten_pfad=ROHDATEN_PFAD,
    )
    lauf_a = [t.als_dict() for t in _parse_fixture(**kwargs)]
    lauf_b = [t.als_dict() for t in _parse_fixture(**kwargs)]
    assert lauf_a == lauf_b
    assert lauf_a[0] is not lauf_b[0]

    abweichend = [
        t.als_dict()
        for t in _parse_fixture(
            quelle=QUELLE_STANDARD,
            termin_datum=date(2026, 12, 19),
            quelle_url=QUELLE_URL,
            rohdaten_pfad=ROHDATEN_PFAD,
        )
    ]
    assert all(d["termin_datum"] == "2026-12-19" for d in abweichend)
    assert [d["termin_id"] for d in abweichend] != [d["termin_id"] for d in lauf_a]


def test_t13_whitespace_crlf_und_leerzeilen_robustheit() -> None:
    def _verschmutzen(text: str) -> str:
        teile: list[str] = []
        for zeile in text.splitlines():
            if zeile:
                teile.append(f" \t{zeile.replace(' ', ' \t ')} \t ")
            else:
                teile.append("")
                teile.append("   ")
        return "\r\n".join(teile) + "\r\n"

    roh = _verschmutzen(_fixture_text())
    assert "\r\n" in roh

    kwargs = dict(
        quelle=QUELLE_STANDARD,
        termin_datum=TERMIN_DATUM,
        quelle_url=QUELLE_URL,
        rohdaten_pfad=ROHDATEN_PFAD,
    )
    erwartet = [
        t.als_dict()
        for t in parse_tagesvorschau(
            _fixture_text(), bezugsdatum=BEZUGSDATUM, **kwargs
        )
    ]
    tatsaechlich = [
        t.als_dict()
        for t in parse_tagesvorschau(roh, bezugsdatum=BEZUGSDATUM, **kwargs)
    ]
    assert tatsaechlich == erwartet
    assert len(tatsaechlich) == 12
