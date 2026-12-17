"""Tests für die Orchestrierung der Tagesvorschau-Erfassung (A1, P3/P4)."""

import json
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import AbrufFehler, FixtureBrowser, Seitenabruf
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL, LeererInhaltFehler
from aggregator.tagesvorschau import erfasse_tagesvorschau

FIXTURES = Path(__file__).parent / "fixtures" / "boerse_stuttgart"
BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
BEZUGSDATUM = date(2026, 12, 16)
ARTIKEL_URL = urljoin(
    UEBERSICHT_URL,
    "/de-de/nachrichten/detail/tagesvorschau-termine-am-17-dezember-2026",
)
ROH = Path("daten") / "roh" / "2026-12-16"
LAUFBERICHT = Path("daten") / "laeufe" / "2026-12-16" / "lauf.json"


def _lies(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _abruf(url: str, html: str, status_code: int = 200) -> Seitenabruf:
    return Seitenabruf(
        url=url, html=html, status_code=status_code, abgerufen_am=FESTE_ZEIT
    )


def _browser(
    uebersicht_html: str,
    artikel_html: str | None = None,
    uebersicht_status: int = 200,
    artikel_status: int = 200,
    screenshot_bytes: bytes | None = None,
    lade_fehler: Exception | dict[str, Exception] | None = None,
    screenshot_fehler: Exception | None = None,
    uebersicht_url: str = UEBERSICHT_URL,
) -> FixtureBrowser:
    seiten = {
        uebersicht_url: _abruf(
            uebersicht_url, uebersicht_html, status_code=uebersicht_status
        )
    }
    if artikel_html is not None:
        seiten[ARTIKEL_URL] = _abruf(
            ARTIKEL_URL, artikel_html, status_code=artikel_status
        )
    return FixtureBrowser(
        seiten,
        screenshot_bytes=screenshot_bytes,
        lade_fehler=lade_fehler,
        screenshot_fehler=screenshot_fehler,
    )


def test_t13_erfolgspfad_schreibt_belege_und_artikeltext(tmp_path):
    uebersicht_html = _lies("uebersicht.html")
    artikel_html = _lies("artikel_tagesvorschau.html")
    screenshot_bytes = (FIXTURES / "screenshot_blockade.png").read_bytes()
    browser = _browser(
        uebersicht_html, artikel_html, screenshot_bytes=screenshot_bytes
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "erfolg"
    assert ergebnis.artikel is not None
    assert ergebnis.eintrag is not None
    assert (tmp_path / ROH / "uebersicht.html").read_bytes() == uebersicht_html.encode("utf-8")
    assert (tmp_path / ROH / "artikel.html").read_bytes() == artikel_html.encode("utf-8")
    artikel_text = (tmp_path / ROH / "artikel.txt").read_text(encoding="utf-8")
    assert artikel_text == ergebnis.artikel.text
    assert (tmp_path / ROH / "artikel.png").read_bytes() == screenshot_bytes
    assert ergebnis.belege["uebersicht"] == tmp_path / ROH / "uebersicht.html"
    assert ergebnis.belege["artikel"] == tmp_path / ROH / "artikel.html"
    assert ergebnis.belege["artikel_text"] == tmp_path / ROH / "artikel.txt"
    assert ergebnis.belege["artikel_screenshot"] == tmp_path / ROH / "artikel.png"
    assert browser.geschlossen is True


def test_t14_laufbericht_bei_erfolg_enthaelt_url_zeitpunkt_und_belegpfade(tmp_path):
    browser = _browser(
        _lies("uebersicht.html"), _lies("artikel_tagesvorschau.html")
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.bericht.status == "erfolg"
    pfad = tmp_path / LAUFBERICHT
    assert pfad.is_file()
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert daten["status"] == "erfolg"
    assert daten["datum"] == "2026-12-16"
    assert daten["bezugsdatum"] == "2026-12-16"
    assert daten["quelle"] == "boerse-stuttgart"
    assert daten["artikel_url"] == ARTIKEL_URL
    assert daten["abgerufen_am"] == "2026-12-16T18:00:00+01:00"
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/artikel.png",
    }
    assert daten["lauf_id"]
    assert daten["fehler"] is None
    assert daten["fehler_code"] is None
    assert [eintrag["url"] for eintrag in daten["quellen_abrufe"]] == [
        UEBERSICHT_URL,
        ARTIKEL_URL,
    ]
    for eintrag in daten["quellen_abrufe"]:
        assert eintrag["abgerufen_am"] == "2026-12-16T18:00:00+01:00"
        assert eintrag["status"] == 200


def test_t14b_uebergebene_lauf_id_landet_im_bericht(tmp_path):
    browser = _browser(
        _lies("uebersicht.html"), _lies("artikel_tagesvorschau.html")
    )

    ergebnis = erfasse_tagesvorschau(
        browser,
        BEZUGSDATUM,
        tmp_path,
        uhr=FIXE_UHR,
        lauf_id="custom-lauf-42",
    )

    assert ergebnis.bericht.lauf_id == "custom-lauf-42"
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["lauf_id"] == "custom-lauf-42"


def test_t15_blockade_der_uebersicht_liefert_screenshot_beleg_und_sauberen_abbruch(tmp_path):
    blockade_html = _lies("blockade_cloudflare.html")
    screenshot_bytes = (FIXTURES / "screenshot_blockade.png").read_bytes()
    browser = _browser(
        blockade_html,
        uebersicht_status=403,
        screenshot_bytes=screenshot_bytes,
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.bericht.status == "blockiert"
    assert ergebnis.bericht.fehler_code == "http_403"
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").read_bytes() == blockade_html.encode("utf-8")
    assert (roh / "blockade_uebersicht.png").read_bytes() == screenshot_bytes
    assert not (roh / "artikel.html").exists()
    assert not (roh / "artikel.txt").exists()
    assert ergebnis.belege["blockade_uebersicht"] == roh / "blockade_uebersicht.png"
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["fehler_code"] == "http_403"
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/blockade_uebersicht.png",
    }
    assert browser.geschlossen is True


def test_t16_blockade_des_artikels_nach_erfolgreicher_uebersicht(tmp_path):
    blockade_html = _lies("blockade_cloudflare.html")
    screenshot_bytes = (FIXTURES / "screenshot_blockade.png").read_bytes()
    browser = _browser(
        _lies("uebersicht.html"),
        blockade_html,
        screenshot_bytes=screenshot_bytes,
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.bericht.status == "blockiert"
    assert ergebnis.bericht.fehler_code == "cloudflare_marker"
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").is_file()
    assert (roh / "artikel.html").read_bytes() == blockade_html.encode("utf-8")
    assert ergebnis.belege["artikel"] == roh / "artikel.html"
    assert (roh / "blockade_artikel.png").read_bytes() == screenshot_bytes
    assert not (roh / "artikel.txt").exists()
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["artikel_url"] == ARTIKEL_URL
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/blockade_artikel.png",
    }
    assert browser.geschlossen is True


def test_t16b_leerer_artikelinhalt_wird_als_blockade_leerer_inhalt_gefuehrt(
    tmp_path, monkeypatch
):
    def wirf_leerer_inhalt(html, url):
        raise LeererInhaltFehler("kein verwertbarer Inhalt")

    monkeypatch.setattr(
        "aggregator.tagesvorschau.extrahiere_artikeltext", wirf_leerer_inhalt
    )
    browser = _browser(
        _lies("uebersicht.html"), _lies("artikel_tagesvorschau.html")
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.bericht.status == "blockiert"
    assert ergebnis.bericht.fehler_code == "leerer_inhalt"
    assert ergebnis.bericht.artikel_url == ARTIKEL_URL
    assert not (tmp_path / ROH / "artikel.txt").exists()
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["fehler_code"] == "leerer_inhalt"
    assert browser.geschlossen is True


def test_t17_kein_passender_tagesvorschau_artikel(tmp_path):
    uebersicht_html = _lies("uebersicht_ohne_tagesvorschau.html")
    browser = _browser(uebersicht_html)

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.bericht.status == "nicht_gefunden"
    assert ergebnis.bericht.fehler_code is None
    assert ergebnis.bericht.artikel_url is None
    assert ergebnis.artikel is None
    assert ergebnis.eintrag is None
    assert "2026-12-16" in ergebnis.bericht.fehler
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").is_file()
    assert not (roh / "artikel.html").exists()
    assert not (roh / "artikel.txt").exists()
    assert set(ergebnis.belege) == {"uebersicht"}
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "nicht_gefunden"
    assert daten["fehler_code"] is None
    assert browser.geschlossen is True


def test_t18_abruffehler_bricht_sauber_in_bericht_ab(tmp_path):
    browser = _browser(
        "",
        lade_fehler=AbrufFehler("Navigation fehlgeschlagen"),
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.bericht.status == "fehler"
    assert ergebnis.bericht.fehler_code == "abruf_fehler"
    assert "Navigation fehlgeschlagen" in ergebnis.bericht.fehler
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "abruf_fehler"
    assert browser.geschlossen is True


def test_t18b_abruffehler_beim_artikel_bricht_sauber_in_bericht_ab(tmp_path):
    browser = _browser(
        _lies("uebersicht.html"),
        lade_fehler={ARTIKEL_URL: AbrufFehler("Artikel nicht erreichbar")},
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.bericht.status == "fehler"
    assert ergebnis.bericht.fehler_code == "abruf_fehler"
    assert ergebnis.bericht.artikel_url == ARTIKEL_URL
    assert "Artikel nicht erreichbar" in ergebnis.bericht.fehler
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").is_file()
    assert not (roh / "artikel.html").exists()
    assert not (roh / "artikel.txt").exists()
    assert set(ergebnis.belege) == {"uebersicht"}
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "abruf_fehler"
    assert set(daten["belege"]) == {"daten/roh/2026-12-16/uebersicht.html"}
    assert browser.geschlossen is True


def test_t19_screenshot_fehler_bei_blockade_stuerzt_nicht_ab(tmp_path):
    browser = _browser(
        _lies("blockade_cloudflare.html"),
        uebersicht_status=403,
        screenshot_fehler=AbrufFehler("Screenshot nicht möglich"),
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.bericht.fehler_code == "http_403"
    assert "Screenshot nicht verfügbar" in ergebnis.bericht.fehler
    assert "blockade_uebersicht" not in ergebnis.belege
    assert not (tmp_path / ROH / "blockade_uebersicht.png").exists()
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["fehler_code"] == "http_403"
    assert browser.geschlossen is True


def test_t27_erfolgspfad_schreibt_artikelscreenshot_als_beleg(tmp_path):
    screenshot_bytes = (FIXTURES / "screenshot_blockade.png").read_bytes()
    browser = _browser(
        _lies("uebersicht.html"),
        _lies("artikel_tagesvorschau.html"),
        screenshot_bytes=screenshot_bytes,
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "erfolg"
    roh = tmp_path / ROH
    assert (roh / "artikel.png").read_bytes() == screenshot_bytes
    assert ergebnis.belege["artikel_screenshot"] == roh / "artikel.png"
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert len(daten["belege"]) == 4
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/artikel.png",
    }
    assert browser.geschlossen is True


def test_t33_screenshot_fehler_im_erfolgspfad_gilt_nicht_als_erfolg(tmp_path):
    browser = _browser(
        _lies("uebersicht.html"),
        _lies("artikel_tagesvorschau.html"),
        screenshot_fehler=AbrufFehler("Screenshot nicht möglich"),
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.bericht.status == "fehler"
    assert ergebnis.bericht.fehler_code == "screenshot_fehler"
    assert "Screenshot" in ergebnis.bericht.fehler
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").is_file()
    assert (roh / "artikel.html").is_file()
    assert (roh / "artikel.txt").is_file()
    assert not (roh / "artikel.png").exists()
    assert "artikel_screenshot" not in ergebnis.belege
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "screenshot_fehler"
    assert "Screenshot" in daten["fehler"]
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
    }
    assert browser.geschlossen is True


@pytest.mark.parametrize(
    "screenshot_bytes",
    [b"", b"kein gueltiges png"],
    ids=["leer", "ungueltig"],
)
def test_t33b_ungueltige_screenshot_bytes_im_erfolgspfad_gelten_nicht_als_erfolg(
    tmp_path, screenshot_bytes
):
    browser = _browser(
        _lies("uebersicht.html"),
        _lies("artikel_tagesvorschau.html"),
        screenshot_bytes=screenshot_bytes,
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.bericht.status == "fehler"
    assert ergebnis.bericht.fehler_code == "screenshot_fehler"
    assert "Screenshot" in ergebnis.bericht.fehler
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").is_file()
    assert (roh / "artikel.html").is_file()
    assert (roh / "artikel.txt").is_file()
    assert not (roh / "artikel.png").exists()
    assert set(ergebnis.belege) == {"uebersicht", "artikel", "artikel_text"}
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "screenshot_fehler"
    assert "Screenshot" in daten["fehler"]
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
    }
    assert browser.geschlossen is True


def test_uebersicht_url_override_wird_fuer_uebersichtsabruf_genutzt(tmp_path):
    custom_url = urljoin(
        UEBERSICHT_URL, "/de-de/nachrichten/uebersicht-test/"
    )
    browser = _browser(
        _lies("uebersicht.html"),
        _lies("artikel_tagesvorschau.html"),
        uebersicht_url=custom_url,
    )

    ergebnis = erfasse_tagesvorschau(
        browser,
        BEZUGSDATUM,
        tmp_path,
        uhr=FIXE_UHR,
        uebersicht_url=custom_url,
    )

    assert ergebnis.status == "erfolg"
    assert browser.geladene_urls[0] == custom_url
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["quellen_abrufe"][0]["url"] == custom_url
    assert daten["artikel_url"] == ARTIKEL_URL
