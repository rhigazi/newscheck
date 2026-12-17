"""Tests für Erkennung und Textextraktion der Morgen-Meldungen (A13)."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

from aggregator.e2e_lauf import E2ELaufErgebnis, haupt
from aggregator.nachrichten_texte import (
    beschaffe_eintrag,
    erkenne_eintrag,
    erkenne_eintraege,
    sammle_nachrichtentexte,
    sortiere_eintraege,
    vollstaendiger_artikeltext,
)
from aggregator.writer import (
    formatiere_nachrichtentexte,
    schreibe_nachrichtentexte,
)

BEZUG = "2026-12-17"
VORTAG = "2026-12-16"
ARTIKEL_URL = (
    "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/morning-briefing-de"
)
VORTAG_URL = (
    "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/morning-briefing-alt"
)

MB_DE = "07:31 MORNING BRIEFING - Deutschland/Europa"
MB_DE_2 = "07:32 MORNING BRIEFING - Deutschland/Europa -2-"
MB_DE_3 = "07:33 MORNING BRIEFING - Deutschland/Europa -3-"
MB_USA = "07:45 MORNING BRIEFING - USA/Asien"
MB_USA_2 = "07:46 MORNING BRIEFING - USA/Asien -2-"
PS_UNTERNEHMEN_DJ = "06:34 PRESSESPIEGEL/Unternehmen"
PS_UNTERNEHMEN_DPA = "06:24 PRESSESPIEGEL/Unternehmen"
PS_ZINSEN_DJ = "06:22 PRESSESPIEGEL/Zinsen, Konjunktur, Kapitalmärkte, Branchen"
PS_ZINSEN_DPA = "06:37 PRESSESPIEGEL/Zinsen, Konjunktur, Kapitalmärkte, Branchen"
RESSORT_ZINSEN = "Zinsen, Konjunktur, Kapitalmärkte, Branchen"
QUELLEN_SUFFIX = "Marktberichte/Unternehmensnachrichten / Dow Jones Newswires"

ECHTER_DE_BASIS = f"07:31 MORNING BRIEFING - Deutschland/Europa {QUELLEN_SUFFIX}"
ECHTER_DE_2 = f"07:31 MORNING BRIEFING - Deutschland/Europa -2- {QUELLEN_SUFFIX}"
ECHTER_USA = f"07:45 MORNING BRIEFING - USA/Asien {QUELLEN_SUFFIX}"
ECHTER_PS_UNTERNEHMEN = f"06:34 PRESSESPIEGEL/Unternehmen {QUELLEN_SUFFIX}"
ECHTER_PS_ZINSEN = f"06:37 PRESSESPIEGEL/{RESSORT_ZINSEN} {QUELLEN_SUFFIX}"


def _html(text: str) -> str:
    return (
        "<html><body><article><h1>Morgen-Meldung</h1>"
        f"<p>{text}</p></article></body></html>"
    )


def _lader(text: str):
    def laden(url: str) -> str:
        del url
        return _html(text)

    return laden


def _eintrag(titel: str, url: str = ARTIKEL_URL, **weitere):
    daten = {"titel": titel, "url": url}
    daten.update(weitere)
    return daten


def _schreibe_eintraege(root: Path, bezug: str, eintraege: list[dict]) -> None:
    pfad = root / "daten" / "roh" / bezug / "nachrichten_eintraege.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(eintraege, ensure_ascii=False), encoding="utf-8")


# --- T01/T02: Erkennung trotz Uhrzeit-Präfix, Kategorien, Fortsetzungen ---------


def test_t01_titel_mit_uhrzeitpraefix_wird_erkannt():
    eintrag = erkenne_eintrag(MB_DE, 0)

    assert eintrag is not None
    assert eintrag.uhrzeit == "07:31"
    assert eintrag.kategorie == "deutschland_europa"
    assert eintrag.teil == 1


def test_t01_usa_asien_wird_erkannt():
    eintrag = erkenne_eintrag(MB_USA, 0)

    assert eintrag is not None
    assert eintrag.kategorie == "usa_asien"


def test_t01b_titel_ohne_uhrzeitpraefix_ist_kein_treffer():
    assert erkenne_eintrag("MORNING BRIEFING - Deutschland/Europa", 0) is None


def test_t02_fortsetzungen_sind_eigene_eintraege():
    eintraege = erkenne_eintraege(
        [_eintrag(t) for t in (MB_DE, MB_DE_2, MB_DE_3, MB_USA, MB_USA_2)]
    )

    assert len(eintraege) == 5
    de = [e for e in eintraege if e.kategorie == "deutschland_europa"]
    usa = [e for e in eintraege if e.kategorie == "usa_asien"]
    assert [e.teil for e in de] == [1, 2, 3]
    assert [e.teil for e in usa] == [1, 2]


# --- T03: PRESSESPIEGEL-Ressorts, keine Dedup ----------------------------------


def test_t03_pressespiegel_ressorts_und_beide_quellenbleiben():
    eintraege = erkenne_eintraege(
        [
            _eintrag(PS_UNTERNEHMEN_DJ),
            _eintrag(PS_UNTERNEHMEN_DPA, url=VORTAG_URL),
            _eintrag(PS_ZINSEN_DJ),
            _eintrag(PS_ZINSEN_DPA, url=VORTAG_URL),
        ]
    )

    assert len(eintraege) == 4
    assert {e.kategorie for e in eintraege} == {"Unternehmen", RESSORT_ZINSEN}
    unternehmen = [e for e in eintraege if e.kategorie == "Unternehmen"]
    assert {e.uhrzeit for e in unternehmen} == {"06:24", "06:34"}
    zinsen = [e for e in eintraege if e.kategorie == RESSORT_ZINSEN]
    assert {e.uhrzeit for e in zinsen} == {"06:22", "06:37"}


# --- T04: Negativfälle und stabile Sortierung ----------------------------------


def test_t04_negativ_ohne_praefix_und_video():
    assert erkenne_eintrag("07:31 Börsenlage im Überblick", 0) is None
    assert erkenne_eintrag("07:31 Video: Morning Briefing", 0) is None
    assert erkenne_eintrag(
        "07:31 Videos MORNING BRIEFING - Deutschland/Europa", 0
    ) is None


def test_t04_sortierung_nach_uhrzeit_teil_index():
    roh = [
        _eintrag(MB_USA_2),
        _eintrag(PS_ZINSEN_DPA),
        _eintrag(MB_DE_3),
        _eintrag(MB_DE),
        _eintrag(MB_DE_2),
        _eintrag(MB_USA),
        _eintrag(PS_ZINSEN_DJ),
    ]

    sortiert = sortiere_eintraege(erkenne_eintraege(roh))

    assert [e.titel for e in sortiert] == [
        PS_ZINSEN_DJ,
        PS_ZINSEN_DPA,
        MB_DE,
        MB_DE_2,
        MB_DE_3,
        MB_USA,
        MB_USA_2,
    ]


# --- Echte Titel: Quellen-Suffix vor Kategorie/Fortsetzung abtrennen -----------


def test_echte_titel_pressespiegel_kategorie_exakt():
    unternehmen = erkenne_eintrag(ECHTER_PS_UNTERNEHMEN, 0)
    zinsen = erkenne_eintrag(ECHTER_PS_ZINSEN, 0)

    assert unternehmen is not None
    assert zinsen is not None
    assert unternehmen.kategorie == "Unternehmen"
    assert zinsen.kategorie == RESSORT_ZINSEN


def test_echte_titel_fortsetzung_erkannt():
    basis = erkenne_eintrag(ECHTER_DE_BASIS, 1)
    fortsetzung = erkenne_eintrag(ECHTER_DE_2, 0)

    assert basis is not None
    assert fortsetzung is not None
    assert basis.kategorie == fortsetzung.kategorie == "deutschland_europa"
    assert basis.teil == 1
    assert fortsetzung.teil == 2


def test_echte_titel_sortierung_basis_vor_fortsetzung():
    roh = [_eintrag(ECHTER_DE_2), _eintrag(ECHTER_DE_BASIS)]

    sortiert = sortiere_eintraege(erkenne_eintraege(roh))

    assert [e.teil for e in sortiert] == [1, 2]


def test_suffix_generisch_auch_anderer_anbieter():
    eintrag = erkenne_eintrag(
        "06:24 PRESSESPIEGEL/Unternehmen Wirtschaft/News / dpa-AFX", 0
    )

    assert eintrag is not None
    assert eintrag.kategorie == "Unternehmen"
    assert eintrag.uhrzeit == "06:24"


# --- T05: Bezug strikt aktueller Tag, kein Vortags-Fallback --------------------


def test_t05_vortag_dient_nicht_als_inhaltsquelle(tmp_path):
    _schreibe_eintraege(tmp_path, VORTAG, [_eintrag(MB_DE, url=VORTAG_URL)])

    ergebnis = sammle_nachrichtentexte(
        tmp_path, date(2026, 12, 17), artikel_lader=_lader("Echter Text")
    )

    assert ergebnis == []


def test_t05_aktueller_tag_wird_gelesen(tmp_path):
    _schreibe_eintraege(tmp_path, BEZUG, [_eintrag(MB_DE)])

    ergebnis = sammle_nachrichtentexte(
        tmp_path, date(2026, 12, 17), artikel_lader=_lader("Echter Text")
    )

    assert len(ergebnis) == 1
    assert ergebnis[0].status == "gefunden"
    assert "Echter Text" in ergebnis[0].text


# --- T06: vollständiger Text, Boilerplate-Schnitt, echte Quelle intern ---------


def test_t06_vollstaendiger_text_jenseits_600_zeichen():
    text = ("Marktbericht ohne Kennzahl. " * 30) + "Entscheidende Meldung am Ende."

    verarbeitet = vollstaendiger_artikeltext(text)

    assert "Entscheidende Meldung am Ende." in verarbeitet
    assert verarbeitet.count("Marktbericht ohne Kennzahl.") == 30


def test_t06_boilerplate_wird_abgeschnitten():
    text = (
        "Der Absatz stieg im ersten Quartal um 12,4 Prozent auf 1,8 Milliarden Euro. "
        "Weitere relevante Nachrichten: Konkurrent B meldet 44,4 Prozent mehr. "
        "Wertpapiere im Kontext: Aktie C plus 99,9 Prozent. "
        "Aktuelle Videos: 30:15 Marktcheck."
    )

    verarbeitet = vollstaendiger_artikeltext(text)

    assert "12,4 Prozent" in verarbeitet
    for boilerplate in (
        "Weitere relevante Nachrichten",
        "Wertpapiere im Kontext",
        "Aktuelle Videos",
        "44,4 Prozent",
        "99,9 Prozent",
        "30:15",
    ):
        assert boilerplate not in verarbeitet


def test_t06_quelle_intern_geprueft():
    basis = erkenne_eintrag(MB_DE, 0)
    assert basis is not None
    eintrag = replace(basis, url=ARTIKEL_URL)

    ergebnis = beschaffe_eintrag(eintrag, artikel_lader=_lader("Echter Text"))

    assert ergebnis.status == "gefunden"
    assert ergebnis.url == ARTIKEL_URL
    assert "Echter Text" in ergebnis.text


# --- T07: Fail-closed bei Blockade, leerem Artikel und fehlender URL -----------


def test_t07_blockade_oder_fehlender_artikel_fail_closed():
    basis = erkenne_eintrag(MB_DE, 0)
    assert basis is not None
    eintrag = replace(basis, url=ARTIKEL_URL)

    ergebnis = beschaffe_eintrag(eintrag, artikel_lader=lambda url: None)

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.text == ""
    assert ergebnis.url == ""
    assert ergebnis.hinweis


def test_t07_keine_echte_url_fail_closed():
    basis = erkenne_eintrag(MB_DE, 0)
    assert basis is not None
    eintrag = replace(basis, url="keine-url")

    ergebnis = beschaffe_eintrag(eintrag, artikel_lader=_lader("Echter Text"))

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.text == ""
    assert ergebnis.url == ""
    assert ergebnis.hinweis


# --- T08: additiver Writer ohne URLs ------------------------------------------


def test_t08_writer_haelt_bestehende_bloecke_byte_identisch(tmp_path):
    ziel = tmp_path / "donnerstag.txt"
    original = "# TERMINE UNTERNEHMEN\n\nBestehender Block byte-identisch.\n"
    ziel.write_text(original, encoding="utf-8")
    basis = erkenne_eintrag(MB_DE, 0)
    assert basis is not None
    eintrag = replace(
        basis,
        url=ARTIKEL_URL,
        status="gefunden",
        text="Vollständiger Artikeltext ohne Link.",
    )

    schreibe_nachrichtentexte(
        [eintrag],
        datum=date(2026, 12, 17),
        ziel=ziel,
        lauf_id="A13-test",
        projekt_root=tmp_path,
    )

    inhalt = ziel.read_text(encoding="utf-8")
    assert inhalt.startswith(original)
    assert "# MORNING BRIEFING" in inhalt
    assert "Vollständiger Artikeltext ohne Link." in inhalt
    assert "http" not in inhalt


def test_t08_writer_ohne_eintraege_lasst_datei_unveraendert(tmp_path):
    ziel = tmp_path / "donnerstag.txt"
    original = "# TERMINE\n\nBestehend.\n"
    ziel.write_text(original, encoding="utf-8")

    schreibe_nachrichtentexte(
        [],
        datum=date(2026, 12, 17),
        ziel=ziel,
        lauf_id="A13-test",
        projekt_root=tmp_path,
    )

    assert ziel.read_text(encoding="utf-8") == original
    assert formatiere_nachrichtentexte(
        [], datum=date(2026, 12, 17), lauf_id="A13-test"
    ) == ""


def test_t08_ueberschrift_enthaelt_uhrzeit_nur_einmal():
    basis = erkenne_eintrag(MB_DE, 0)
    assert basis is not None
    eintrag = replace(basis, url=ARTIKEL_URL, status="gefunden", text="Artikeltext.")

    block = formatiere_nachrichtentexte(
        [eintrag], datum=date(2026, 12, 17), lauf_id="A13-test"
    )

    ueberschriften = [z for z in block.splitlines() if z.startswith("## ")]
    assert ueberschriften == ["## 07:31 MORNING BRIEFING - Deutschland/Europa"]
    assert block.count("07:31") == 1


def test_t08_writer_nicht_gefunden_mit_hinweis_aber_ohne_url(tmp_path):
    basis = erkenne_eintrag(PS_UNTERNEHMEN_DJ, 0)
    assert basis is not None
    eintrag = replace(
        basis,
        url=ARTIKEL_URL,
        status="nicht_gefunden",
        hinweis="Artikel nicht geladen",
    )

    block = formatiere_nachrichtentexte(
        [eintrag], datum=date(2026, 12, 17), lauf_id="A13-test"
    )

    assert "nicht_gefunden" in block
    assert "Artikel nicht geladen" in block
    assert "http" not in block


# --- T09: opt-in-Schalter, Default byte-identisch ------------------------------


def _fake_e2e_ergebnis(monkeypatch, termin_datum: str = "2026-12-17") -> None:
    def fake(**kwargs):
        del kwargs
        return E2ELaufErgebnis(
            status="erfolg",
            datum="2026-12-16",
            bezugsdatum="2026-12-16",
            termin_datum=termin_datum,
            quelle="boerse-stuttgart",
            lauf_id="e2e-1",
        )

    monkeypatch.setattr("aggregator.e2e_lauf.fuehre_e2e_aus", fake)


def test_t09_default_ohne_schalter_lasst_tagesdatei_unveraendert(tmp_path, monkeypatch):
    ziel = tmp_path / "donnerstag.txt"
    original = b"# TERMINE\n\nBestehend.\n"
    ziel.write_bytes(original)
    _fake_e2e_ergebnis(monkeypatch)

    def verboten(*args, **kwargs):
        raise AssertionError("sammle_nachrichtentexte darf ohne Schalter nicht laufen")

    monkeypatch.setattr(
        "aggregator.e2e_lauf.sammle_nachrichtentexte", verboten
    )

    haupt(
        ["--datum", VORTAG],
        projekt_root=tmp_path,
        ausgabe=io.StringIO(),
        fehler_ausgabe=io.StringIO(),
    )

    assert ziel.read_bytes() == original


def test_t09_opt_in_schreibt_abschnitt(tmp_path, monkeypatch):
    ziel = tmp_path / "donnerstag.txt"
    original = "# TERMINE\n\nBestehend.\n"
    ziel.write_text(original, encoding="utf-8")
    _fake_e2e_ergebnis(monkeypatch)
    basis = erkenne_eintrag(MB_DE, 0)
    assert basis is not None
    gefunde = replace(
        basis, url=ARTIKEL_URL, status="gefunden", text="Echter Morgentext."
    )
    monkeypatch.setattr(
        "aggregator.e2e_lauf.sammle_nachrichtentexte",
        lambda root, bezug, **kwargs: [gefunde],
    )

    haupt(
        ["--datum", VORTAG, "--mit-nachrichtentexten"],
        projekt_root=tmp_path,
        ausgabe=io.StringIO(),
        fehler_ausgabe=io.StringIO(),
    )

    inhalt = ziel.read_text(encoding="utf-8")
    assert inhalt.startswith(original)
    assert "# MORNING BRIEFING" in inhalt
    assert "Echter Morgentext." in inhalt
    assert "http" not in inhalt


def test_t09_sammeln_bekommt_projekt_root(tmp_path, monkeypatch):
    ziel = tmp_path / "donnerstag.txt"
    ziel.write_text("# TERMINE\n", encoding="utf-8")
    _fake_e2e_ergebnis(monkeypatch)
    aufrufe: list[tuple[object, str, dict]] = []

    def fake_sammeln(root, bezug, **kwargs):
        aufrufe.append((root, bezug, kwargs))
        return []

    monkeypatch.setattr(
        "aggregator.e2e_lauf.sammle_nachrichtentexte", fake_sammeln
    )

    haupt(
        ["--datum", VORTAG, "--mit-nachrichtentexten"],
        projekt_root=tmp_path,
        ausgabe=io.StringIO(),
        fehler_ausgabe=io.StringIO(),
    )

    assert len(aufrufe) == 1
    assert aufrufe[0][0] == tmp_path
    assert aufrufe[0][2].get("projekt_root") == tmp_path


def test_t09_termin_datum_override_bestimmt_ziel(tmp_path, monkeypatch):
    ziel = tmp_path / "freitag.txt"
    original = "# TERMINE\n\nBestehend.\n"
    ziel.write_text(original, encoding="utf-8")
    _fake_e2e_ergebnis(monkeypatch, termin_datum="2026-12-18")
    aufrufe: list[tuple[str, dict]] = []

    def fake_sammeln(root, bezug, **kwargs):
        del root, kwargs
        aufrufe.append(("sammeln", {"bezug": bezug}))
        return []

    def fake_schreiben(eintraege, **kwargs):
        del eintraege
        aufrufe.append(("schreiben", kwargs))
        return None

    monkeypatch.setattr(
        "aggregator.e2e_lauf.sammle_nachrichtentexte", fake_sammeln
    )
    monkeypatch.setattr(
        "aggregator.e2e_lauf.schreibe_nachrichtentexte", fake_schreiben
    )

    haupt(
        [
            "--datum",
            VORTAG,
            "--termin-datum",
            "2026-12-18",
            "--mit-nachrichtentexten",
        ],
        projekt_root=tmp_path,
        ausgabe=io.StringIO(),
        fehler_ausgabe=io.StringIO(),
    )

    assert aufrufe[0][1]["bezug"] == "2026-12-18"
    assert aufrufe[1][1]["datum"].isoformat() == "2026-12-18"
    assert aufrufe[1][1]["ziel"] == ziel
    assert ziel.read_text(encoding="utf-8") == original


# --- T10: Integration über den echten Lader ------------------------------------


def test_t10_sammeln_komplette_liste_in_reihenfolge(tmp_path):
    _schreibe_eintraege(
        tmp_path,
        BEZUG,
        [
            _eintrag(MB_USA_2),
            _eintrag(PS_UNTERNEHMEN_DJ),
            _eintrag(MB_DE_2),
            _eintrag(MB_DE),
        ],
    )

    ergebnis = sammle_nachrichtentexte(
        tmp_path, BEZUG, artikel_lader=_lader("Gesammelter Artikeltext")
    )

    assert [e.titel for e in ergebnis] == [
        PS_UNTERNEHMEN_DJ,
        MB_DE,
        MB_DE_2,
        MB_USA_2,
    ]
    assert all(e.status == "gefunden" for e in ergebnis)
    assert all("Gesammelter Artikeltext" in e.text for e in ergebnis)
