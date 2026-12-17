"""Quellen-Adapter Börse Stuttgart (A1, P2)."""

from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import Seitenabruf
from aggregator.quellen.boerse_stuttgart import (
    UEBERSICHT_URL,
    ArtikelRoh,
    LeererInhaltFehler,
    TagesvorschauEintrag,
    bezugsdatum_standard,
    erkenne_blockade,
    extrahiere_artikeltext,
    extrahiere_termin_datum,
    finde_tagesvorschau,
)

FIXTURES = Path(__file__).parent / "fixtures" / "boerse_stuttgart"
BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)


def _lies(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _abruf(html: str, status_code: int = 200, url: str = UEBERSICHT_URL) -> Seitenabruf:
    return Seitenabruf(
        url=url, html=html, status_code=status_code, abgerufen_am=FESTE_ZEIT
    )


def test_t5_standard_bezugsdatum_ist_vortag_inklusive_jahres_und_monatswechsel():
    assert bezugsdatum_standard(
        datetime(2026, 1, 1, 8, 0, tzinfo=BERLIN)
    ) == date(2025, 12, 31)
    assert bezugsdatum_standard(
        datetime(2026, 3, 30, 8, 0, tzinfo=BERLIN)
    ) == date(2026, 3, 29)


def test_t5b_naive_zeit_gilt_als_berliner_zeit_und_utc_wird_umgerechnet():
    # Naiv: 31.12.2025 23:30 in Berlin -> Vortag ist der 30.12.2025.
    assert bezugsdatum_standard(datetime(2025, 12, 31, 23, 30)) == date(2025, 12, 30)
    # Bewusst UTC: 31.12.2025 23:30 UTC ist in Berlin bereits der 01.01.2026 00:30.
    assert bezugsdatum_standard(
        datetime(2025, 12, 31, 23, 30, tzinfo=timezone.utc)
    ) == date(2025, 12, 31)


def test_t6_passender_tagesvorschau_eintrag_wird_ausgewaehlt_und_url_aufgeloest():
    eintrag = finde_tagesvorschau(
        _lies("uebersicht.html"), UEBERSICHT_URL, date(2026, 12, 16)
    )

    assert isinstance(eintrag, TagesvorschauEintrag)
    assert eintrag.titel.startswith("TAGESVORSCHAU:")
    assert eintrag.url == urljoin(
        UEBERSICHT_URL,
        "/de-de/nachrichten/detail/tagesvorschau-termine-am-17-dezember-2026",
    )
    assert eintrag.veroeffentlicht_am == datetime(2026, 12, 16, 17, 35, tzinfo=BERLIN)
    # Kein Eintrag eines anderen Datums.
    assert "16-dezember" not in eintrag.url


def test_t6b_absoluter_url_zweig_bleibt_unveraendert():
    eintrag = finde_tagesvorschau(
        _lies("uebersicht.html"), UEBERSICHT_URL, date(2026, 12, 15)
    )

    assert eintrag is not None
    assert eintrag.url == (
        "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/"
        "tagesvorschau-termine-am-16-dezember-2026"
    )
    assert eintrag.veroeffentlicht_am == datetime(2026, 12, 15, 17, 40, tzinfo=BERLIN)


def test_t6c_titel_ohne_angehaengtes_datum_wenn_link_titel_und_datum_umschliesst():
    html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-17-dezember">
        TAGESVORSCHAU: Termine am 17. Dezember 2026
        <time datetime="2026-12-16T17:35:00+01:00">16.12.2026, 17:35</time>
      </a>
    </article></main>"""

    eintrag = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))

    assert eintrag is not None
    assert eintrag.titel == "TAGESVORSCHAU: Termine am 17. Dezember 2026"
    assert eintrag.veroeffentlicht_am == datetime(2026, 12, 16, 17, 35, tzinfo=BERLIN)


def test_t6d_mehrfaches_datum_im_container_wird_nicht_verworfen():
    html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-17-dezember">
        TAGESVORSCHAU: Termine am 17. Dezember 2026
      </a>
      <span class="date">16.12.2026, 17:35</span>
      <span class="sr-only">Veröffentlicht am 16.12.2026</span>
    </article></main>"""

    eintrag = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))

    assert eintrag is not None
    assert eintrag.url == urljoin(
        UEBERSICHT_URL, "/de-de/nachrichten/detail/tagesvorschau-17-dezember"
    )
    assert eintrag.veroeffentlicht_am == datetime(2026, 12, 16, 17, 35, tzinfo=BERLIN)


def test_t6e_time_datetime_hat_vorrang_vor_textdatum():
    html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-17-dezember">
        TAGESVORSCHAU: Termine am 17. Dezember 2026
      </a>
      <span class="sr-only">15.12.2026</span>
      <time datetime="2026-12-16T17:35:00+01:00">16.12.2026</time>
    </article></main>"""

    eintrag = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))

    assert eintrag is not None
    assert eintrag.veroeffentlicht_am == datetime(2026, 12, 16, 17, 35, tzinfo=BERLIN)


def test_t7_mehrere_treffer_am_selben_tag_spaetester_zeitstempel_gewinnt():
    html = _lies("uebersicht_mehrere.html")
    erwartete_url = urljoin(
        UEBERSICHT_URL,
        "/de-de/nachrichten/detail/tagesvorschau-termine-am-17-dezember-2026-spaet",
    )

    erste_auswahl = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))
    zweite_auswahl = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))

    assert erste_auswahl is not None
    assert erste_auswahl.url == erwartete_url
    assert erste_auswahl.veroeffentlicht_am == datetime(
        2026, 12, 16, 17, 35, tzinfo=BERLIN
    )
    assert zweite_auswahl == erste_auswahl


def test_t8_kein_passender_eintrag_liefert_none():
    assert (
        finde_tagesvorschau(
            _lies("uebersicht_ohne_tagesvorschau.html"),
            UEBERSICHT_URL,
            date(2026, 12, 16),
        )
        is None
    )


def test_t9_artikeltext_wird_vollstaendig_ohne_navigationsrauschen_extrahiert():
    roh = extrahiere_artikeltext(
        _lies("artikel_tagesvorschau.html"), "https://example.test/artikel"
    )

    assert isinstance(roh, ArtikelRoh)
    assert roh.url == "https://example.test/artikel"
    assert roh.titel == "TAGESVORSCHAU: Termine am 17. Dezember 2026"
    assert roh.veroeffentlicht_am == datetime(2026, 12, 16, 17, 35, tzinfo=BERLIN)

    erwartete_zeilen = [
        "TAGESVORSCHAU: Termine am 17. Dezember 2026",
        "16.12.2026, 17:35",
        "Ein Überblick über die wichtigsten Termine des Tages.",
        "TERMINE UNTERNEHMEN",
        "07:00 | DEU | Thyssenkrupp Nucera, Jahreszahlen (endgültig)",
        "10:00 Bilanz-Pressekonferenz, 08:00 Analystencall",
        "10:00 | DEU | Beispiel AG, Hauptversammlung",
        "ohne Uhrzeit: Muster GmbH, Bilanzpressekonferenz",
        "TERMINE KONJUNKTUR",
        "08:00 | EUR | ZEW-Konjunkturerwartungen",
        "Prognose und Vormonatswert werden veröffentlicht",
        "14:00 | USA | US-Industrieproduktion",
        "ohne Uhrzeit: EZB, Ratsmitglied spricht in Frankfurt",
        "SONSTIGE TERMINE",
        "09:30 | DEU | Bundesbank, Monatsbericht",
        "ganztägig: Börse Stuttgart, Anlegermesse",
        "Weitere Termine ohne Uhrzeit: Bilanzpressekonferenz der Beispiel SE.",
    ]
    zeilen = roh.text.splitlines()
    assert zeilen == erwartete_zeilen
    assert len(zeilen) == len(set(zeilen))

    for rauschen in ("Startseite", "Märkte", "Impressum", "Datenschutz"):
        assert rauschen not in roh.text


def test_t10_leerer_artikelinhalt_wird_als_fehler_erkannt():
    html = _lies("artikel_leer.html")

    with pytest.raises(LeererInhaltFehler):
        extrahiere_artikeltext(html, "https://example.test/leer")

    assert erkenne_blockade(_abruf(html)) == "leerer_inhalt"


def test_t10b_leeres_teaser_article_wird_uebersprungen():
    mit_article = """<html><body><main>
      <article class="teaser"></article>
      <article class="detail">
        <h1>TAGESVORSCHAU: Testtag</h1>
        <p>07:00 | DEU | Beispiel AG, Hauptversammlung</p>
      </article>
    </main></body></html>"""
    roh_article = extrahiere_artikeltext(mit_article, "https://example.test/a")
    assert roh_article.titel == "TAGESVORSCHAU: Testtag"
    assert roh_article.text == (
        "TAGESVORSCHAU: Testtag\n07:00 | DEU | Beispiel AG, Hauptversammlung"
    )

    mit_main = """<html><body><main>
      <article class="teaser">   </article>
      <h1>TAGESVORSCHAU: Testtag</h1>
      <p>08:00 | EUR | ZEW-Konjunkturerwartungen</p>
    </main></body></html>"""
    roh_main = extrahiere_artikeltext(mit_main, "https://example.test/b")
    assert roh_main.titel == "TAGESVORSCHAU: Testtag"
    assert roh_main.text == (
        "TAGESVORSCHAU: Testtag\n08:00 | EUR | ZEW-Konjunkturerwartungen"
    )


def test_t11_cloudflare_und_captcha_seite_werden_als_blockade_erkannt():
    cloudflare = erkenne_blockade(_abruf(_lies("blockade_cloudflare.html")))
    assert cloudflare == "cloudflare_marker"

    captcha_html = (
        "<html><head><title>Captcha</title></head>"
        "<body><div class='g-recaptcha'>Bitte bestätigen</div></body></html>"
    )
    assert erkenne_blockade(_abruf(captcha_html)) == "captcha_marker"


def test_t11b_analytics_script_kommentar_und_captcha_wort_im_artikel_sind_keine_blockade():
    uebersicht_mit_analytics = _lies("uebersicht.html").replace(
        "</head>",
        '<script src="https://static.cloudflareinsights.com/beacon.min.js"></script>'
        "</head>",
    )
    assert erkenne_blockade(_abruf(uebersicht_mit_analytics)) is None

    with_kommentar = _lies("uebersicht.html").replace(
        "</main>",
        "<!-- cloudflare cf-chl captcha just a moment --></main>",
    )
    assert erkenne_blockade(_abruf(with_kommentar)) is None

    artikel_mit_captcha = _lies("artikel_tagesvorschau.html").replace(
        "Ein Überblick über die wichtigsten Termine des Tages.",
        "Ein Überblick über Captcha-Verfahren und die wichtigsten Termine des Tages.",
    )
    assert (
        erkenne_blockade(
            _abruf(artikel_mit_captcha, url="https://example.test/artikel")
        )
        is None
    )


def test_t12_http_blockadestatus_und_normale_seite():
    for status_code, erwartet in (
        (403, "http_403"),
        (429, "http_429"),
        (503, "http_503"),
    ):
        assert (
            erkenne_blockade(
                Seitenabruf(
                    url=UEBERSICHT_URL,
                    html="<html></html>",
                    status_code=status_code,
                    abgerufen_am=FESTE_ZEIT,
                )
            )
            == erwartet
        )

    normale_uebersicht = _abruf(_lies("uebersicht.html"), status_code=200)
    assert erkenne_blockade(normale_uebersicht) is None


def test_t67_finde_tagesvorschau_erkennt_ausgeschriebenen_deutschen_monatsnamen():
    html = """<main><article>
      <a href="/de-de/nachrichten/uebersicht/nachricht/?id=abc">
        <p>17:36</p>
        <p>TAGESVORSCHAU: Termine am 17. Dezember 2026</p>
      </a>
    </article></main>"""

    eintrag = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 17))

    assert eintrag is not None
    assert eintrag.titel == "TAGESVORSCHAU: Termine am 17. Dezember 2026"
    assert eintrag.url == (
        "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/nachricht/?id=abc"
    )
    assert eintrag.veroeffentlicht_am is None
    # Kein +1-Fallback: der 17.12.-Titel passt nicht zum Bezugsdatum 16.12.
    assert finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16)) is None


def test_t67b_titel_terminsdatum_gilt_exakt_und_nicht_am_vortag():
    html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-16-dezember-2026">
        TAGESVORSCHAU: Termine am 16. Dezember 2026
      </a>
    </article></main>"""

    treffer = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))

    assert treffer is not None
    assert treffer.titel == "TAGESVORSCHAU: Termine am 16. Dezember 2026"
    assert treffer.veroeffentlicht_am is None
    assert finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 17)) is None


def test_t67c_gemischte_liste_waehlt_exakt_den_eintrag_des_terminsdatums():
    html = """<main>
      <article>
        <a href="/de-de/nachrichten/detail/tagesvorschau-16-dezember-2026">
          TAGESVORSCHAU: Termine am 16. Dezember 2026
        </a>
      </article>
      <article>
        <a href="/de-de/nachrichten/detail/tagesvorschau-17-dezember-2026">
          TAGESVORSCHAU: Termine am 17. Dezember 2026
        </a>
      </article>
    </main>"""

    am_16 = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 16))
    assert am_16 is not None
    assert "16-dezember-2026" in am_16.url
    assert "17-dezember-2026" not in am_16.url

    am_17 = finde_tagesvorschau(html, UEBERSICHT_URL, date(2026, 12, 17))
    assert am_17 is not None
    assert "17-dezember-2026" in am_17.url
    assert "16-dezember-2026" not in am_17.url


def test_t68_deutsche_monate_jahreswechsel_und_vorrang_expliziter_datumsangaben():
    jahreswechsel_html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-1-januar-2027">
        TAGESVORSCHAU: Termine am 1. Januar 2027
      </a>
    </article></main>"""
    jahreswechsel = finde_tagesvorschau(
        jahreswechsel_html, UEBERSICHT_URL, date(2027, 1, 1)
    )
    assert jahreswechsel is not None
    assert jahreswechsel.titel == "TAGESVORSCHAU: Termine am 1. Januar 2027"
    assert jahreswechsel.veroeffentlicht_am is None

    oktober_html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-3-oktober-2026">
        TAGESVORSCHAU: Termine am 3.  OKTOBER   2026
      </a>
    </article></main>"""
    oktober = finde_tagesvorschau(oktober_html, UEBERSICHT_URL, date(2026, 10, 3))
    assert oktober is not None
    assert oktober.titel == "TAGESVORSCHAU: Termine am 3. OKTOBER 2026"
    assert oktober.veroeffentlicht_am is None

    klein_html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-4-november-2026">
        TAGESVORSCHAU: Termine am 4.  november  2026
      </a>
    </article></main>"""
    november = finde_tagesvorschau(klein_html, UEBERSICHT_URL, date(2026, 11, 4))
    assert november is not None
    assert november.veroeffentlicht_am is None

    ungueltig_html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-31-februar-2026">
        TAGESVORSCHAU: Termine am 31. Februar 2026
      </a>
    </article></main>"""
    assert (
        finde_tagesvorschau(ungueltig_html, UEBERSICHT_URL, date(2026, 2, 27)) is None
    )

    time_html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-17-dezember-2026">
        TAGESVORSCHAU: Termine am 17. Dezember 2026
      </a>
      <time datetime="2026-12-16T17:35:00+01:00">16.12.2026, 17:35</time>
    </article></main>"""
    mit_time = finde_tagesvorschau(time_html, UEBERSICHT_URL, date(2026, 12, 16))
    assert mit_time is not None
    assert mit_time.veroeffentlicht_am == datetime(2026, 12, 16, 17, 35, tzinfo=BERLIN)
    # Vorhandenes <time> bleibt vorrangig; Titel-Terminsdatum greift nicht ersatzweise.
    assert finde_tagesvorschau(time_html, UEBERSICHT_URL, date(2026, 12, 17)) is None

    numerisch_html = """<main><article>
      <a href="/de-de/nachrichten/detail/tagesvorschau-18-dezember-2026">
        TAGESVORSCHAU: Termine am 18. Dezember 2026
      </a>
      <span class="date">17.12.2026, 17:40</span>
    </article></main>"""
    mit_numerisch = finde_tagesvorschau(
        numerisch_html, UEBERSICHT_URL, date(2026, 12, 17)
    )
    assert mit_numerisch is not None
    assert mit_numerisch.veroeffentlicht_am == datetime(
        2026, 12, 17, 17, 40, tzinfo=BERLIN
    )


def test_t69_extrahiere_termin_datum_liefert_datum_aus_ueberschrift_oder_titel():
    dezember_html = (
        "<html><body><article><h1>TAGESVORSCHAU: Termine am 17. Dezember 2026"
        "</h1></article></body></html>"
    )
    assert extrahiere_termin_datum(dezember_html) == date(2026, 12, 17)
    assert (
        extrahiere_termin_datum("", titel="TAGESVORSCHAU: Termine am 17. Dezember 2026")
        == date(2026, 12, 17)
    )

    januar_html = (
        "<html><body><main><h1>TAGESVORSCHAU: Termine am 1. Januar 2027"
        "</h1></main></body></html>"
    )
    assert extrahiere_termin_datum(januar_html) == date(2027, 1, 1)

    assert (
        extrahiere_termin_datum(
            "<html><body><h1>TAGESVORSCHAU: Termine heute</h1></body></html>"
        )
        is None
    )
    assert (
        extrahiere_termin_datum("", titel="TAGESVORSCHAU: Termine am 31. Februar 2026")
        is None
    )
    assert extrahiere_termin_datum("") is None
