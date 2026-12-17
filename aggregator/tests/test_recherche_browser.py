"""Tests des Rückwärtsblätterns über die Börse-Stuttgart-Übersicht (A9, P10)."""
from __future__ import annotations

import inspect
import json
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import AbrufFehler, Seitenabruf
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL
from aggregator.recherche_browser import (
    _JS_HYDRATION,
    _eintraege_als_daten,
    _eintraege_info,
    _js_eintraege_geaendert,
    Blaetterergebnis,
    MoliPagingBrowser,
    PagingBrowser,
    schreibe_nachrichten_eintraege,
    suche_und_extrahiere,
)

BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
BEZUGSDATUM = date(2026, 12, 16)
ARTIKEL_URL = urljoin(
    UEBERSICHT_URL,
    "/de-de/nachrichten/detail/tagesvorschau-termine-am-16-dezember-2026",
)
WEITERE = "Weitere Finanznachrichten"
FILTER = "Termine"
PNG = (
    Path(__file__).parent
    / "fixtures"
    / "boerse_stuttgart"
    / "screenshot_blockade.png"
).read_bytes()

ARTIKEL_HTML = """\
<html><body><main><article>
<h1>TAGESVORSCHAU: Termine am 16. Dezember 2026</h1>
<time datetime="2026-12-16T17:45:00+01:00">16.12.2026 17:45</time>
<p>Vollständiger Artikeltext für den Test.</p>
</article></main></body></html>
"""


def _eintraege_links(anzahl: int, praefix: str = "meldung") -> str:
    teile = []
    for index in range(anzahl):
        href = f"/de-de/nachrichten/detail/{praefix}-{index}"
        teile.append(
            f'<article><a href="{href}">{praefix.title()} {index}</a></article>'
        )
    return "".join(teile)


def _uebersicht_mit_treffer(
    titel: str = "TAGESVORSCHAU: Termine am 16. Dezember 2026",
    extra: int = 2,
) -> str:
    links = _eintraege_links(extra)
    treffer = (
        '<article><a href="/de-de/nachrichten/detail/'
        'tagesvorschau-termine-am-16-dezember-2026">'
        f"{titel}</a></article>"
    )
    return f"<html><body><main>{links}{treffer}</main></body></html>"


def _seite(anzahl: int, praefix: str = "meldung") -> str:
    return (
        "<html><body><main>"
        f"{_eintraege_links(anzahl, praefix)}"
        "</main></body></html>"
    )


DPA_PFAD = "/de-de/nachrichten/uebersicht/nachricht/"
DPA_ID = "abc"
DPA_ARTIKEL_URL = urljoin(UEBERSICHT_URL, f"{DPA_PFAD}?id={DPA_ID}")


def _dpa_eintraege_links(
    anzahl: int, *, id_praefix: str = "abc", absolut: bool = False
) -> str:
    teile = []
    for index in range(anzahl):
        href = f"{DPA_PFAD}?id={id_praefix}{index}"
        if absolut:
            href = urljoin(UEBERSICHT_URL, href)
        teile.append(
            f'<article><a href="{href}">Dpa-Meldung {index}</a></article>'
        )
    return "".join(teile)


def _dpa_seite(anzahl: int, *, absolut: bool = False) -> str:
    return (
        "<html><body><main>"
        f"{_dpa_eintraege_links(anzahl, absolut=absolut)}"
        "</main></body></html>"
    )


def _dpa_uebersicht_mit_treffer(
    titel: str = "TAGESVORSCHAU: Termine am 16. Dezember 2026",
    extra: int = 2,
    *,
    id: str = DPA_ID,
    absolut: bool = False,
) -> str:
    href = f"{DPA_PFAD}?id={id}"
    if absolut:
        href = urljoin(UEBERSICHT_URL, href)
    treffer = f'<article><a href="{href}">{titel}</a></article>'
    return (
        "<html><body><main>"
        f"{_dpa_eintraege_links(extra, absolut=absolut)}{treffer}"
        "</main></body></html>"
    )


def _dpa_artikel_seite(url: str = DPA_ARTIKEL_URL) -> dict[str, Seitenabruf]:
    return {
        url: Seitenabruf(
            url=url,
            html=ARTIKEL_HTML,
            status_code=200,
            abgerufen_am=FESTE_ZEIT,
        )
    }


class _FakePagingBrowser:
    """Fake-`PagingBrowser` ohne Netzwerk- oder Moli-Prozess."""

    def __init__(
        self,
        html: str,
        *,
        status_code: int = 200,
        seiten: dict[str, Seitenabruf] | None = None,
        klick_handler=None,
        warte_auf_handler=None,
        screenshot_html_fehler: Exception | None = None,
    ) -> None:
        self.html_text = html
        self.status_code = status_code
        self.seiten = dict(seiten or {})
        self._klick_handler = klick_handler
        self._warte_auf_handler = warte_auf_handler
        self._screenshot_html_fehler = screenshot_html_fehler
        self.lade_aufrufe: list[str] = []
        self.warte_auf_aufrufe: list[tuple[str, float]] = []
        self.klicke_aufrufe: list[str] = []
        self.screenshot_html_aufrufe: list[tuple[str, str]] = []
        self.geschlossen = False

    def lade(self, url: str) -> Seitenabruf:
        self.lade_aufrufe.append(url)
        if url == UEBERSICHT_URL:
            return Seitenabruf(
                url=url,
                html=self.html_text,
                status_code=self.status_code,
                abgerufen_am=FESTE_ZEIT,
            )
        if url in self.seiten:
            return self.seiten[url]
        raise AbrufFehler(f"Keine Testseite für {url}")

    def html(self) -> str:
        return self.html_text

    def warte_auf(self, js_ausdruck: str, timeout: float) -> bool:
        self.warte_auf_aufrufe.append((js_ausdruck, timeout))
        if self._warte_auf_handler is not None:
            return bool(self._warte_auf_handler(self, js_ausdruck, timeout))
        return True

    def klicke_text(self, text: str) -> bool:
        self.klicke_aufrufe.append(text)
        if self._klick_handler is not None:
            return bool(self._klick_handler(self, text))
        return False

    def screenshot(self) -> bytes:
        return PNG

    def screenshot_html(self, html: str, basis_url: str) -> bytes:
        self.screenshot_html_aufrufe.append((html, basis_url))
        if self._screenshot_html_fehler is not None:
            raise self._screenshot_html_fehler
        return PNG

    def schliesse(self) -> None:
        self.geschlossen = True


class _VerbotenerNetzzugriff:
    def __init__(self) -> None:
        self.aufrufe: list[str] = []

    def __call__(self, *args, **kwargs):
        self.aufrufe.append(str(args[:1]))
        raise AssertionError("Direkter HTTP-/Prozessaufruf ist im Ablauf verboten")


def _artikel_seite(
    status_code: int = 200, html: str = ARTIKEL_HTML
) -> dict[str, Seitenabruf]:
    return {
        ARTIKEL_URL: Seitenabruf(
            url=ARTIKEL_URL,
            html=html,
            status_code=status_code,
            abgerufen_am=FESTE_ZEIT,
        )
    }


def test_t74_hydration_wartet_und_extrahiert_beim_ersten_treffer_ohne_klick():
    fake = _FakePagingBrowser(
        "<html><body><main><div aria-busy=\"true\">Skeleton</div></main></body></html>",
        seiten=_artikel_seite(),
    )
    assert isinstance(fake, PagingBrowser)
    abfragen = {"anzahl": 0}

    def warte_auf(browser, ausdruck, timeout):
        for _ in range(2):
            abfragen["anzahl"] += 1
            if abfragen["anzahl"] >= 2:
                browser.html_text = _uebersicht_mit_treffer()
                return True
        return False

    fake._warte_auf_handler = warte_auf
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert abfragen["anzahl"] == 2
    assert ergebnis.status == "erfolg"
    assert ergebnis.klicks == 0
    assert ergebnis.filter_versuch is False
    assert ergebnis.eintrag is not None
    assert ergebnis.eintrag.url == ARTIKEL_URL
    assert ergebnis.artikel_url == ARTIKEL_URL
    assert ergebnis.artikel is not None
    assert "Vollständiger Artikeltext" in ergebnis.artikel.text
    assert "TAGESVORSCHAU" in ergebnis.uebersicht_html
    assert fake.lade_aufrufe == [UEBERSICHT_URL, ARTIKEL_URL]
    assert fake.klicke_aufrufe == []
    assert len(ergebnis.quellen_abrufe) == 2


def test_t75_autonomes_rueckwaertsblaettern_bis_zum_treffer_nach_vier_klicks(
    monkeypatch,
):
    urllib_spy = _VerbotenerNetzzugriff()
    monkeypatch.setattr("urllib.request.urlopen", urllib_spy)
    seiten = _artikel_seite()
    fake = _FakePagingBrowser(_seite(10, "seite0"), seiten=seiten)
    zustaende = [
        _seite(10, "seite0"),
        _seite(20, "seite1"),
        _seite(30, "seite2"),
        _seite(40, "seite3"),
        _uebersicht_mit_treffer(extra=50),
    ]
    clicks = {"anzahl": 0}

    def klick(browser, text):
        if text != WEITERE:
            return False
        if clicks["anzahl"] >= 4:
            clicks["anzahl"] += 1
            browser.html_text = _seite(60, "seite5")
            return True
        clicks["anzahl"] += 1
        browser.html_text = zustaende[clicks["anzahl"]]
        return True

    fake._klick_handler = klick
    fake._warte_auf_handler = lambda browser, ausdruck, timeout: True
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert ergebnis.klicks == 4
    assert ergebnis.filter_versuch is False
    assert ergebnis.artikel is not None
    assert fake.klicke_aufrufe == [WEITERE] * 4
    assert fake.lade_aufrufe == [UEBERSICHT_URL, ARTIKEL_URL]
    klick_ereignisse = [
        eintrag
        for eintrag in ergebnis.klick_protokoll
        if eintrag.get("ereignis") == "klick"
    ]
    assert len(klick_ereignisse) == 4
    assert [e["eintraege_vorher"] for e in klick_ereignisse] == [10, 20, 30, 40]
    assert [e["eintraege_nachher"] for e in klick_ereignisse] == [20, 30, 40, 51]
    assert all(e["zustand"] == "neue_eintraege" for e in klick_ereignisse)
    assert urllib_spy.aufrufe == []


def test_t76a_begrenzter_abbruch_ohne_button():
    fake = _FakePagingBrowser(_seite(10))
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.klicks == 0
    assert ergebnis.fehler_code == "kein_weiterer_button"
    assert ergebnis.artikel is None
    assert fake.lade_aufrufe == [UEBERSICHT_URL]


def test_t76b_begrenzter_abbruch_ohne_neue_eintraege():
    fake = _FakePagingBrowser(_seite(10))

    def klick(browser, text):
        return text == WEITERE

    warteschritte = {"anzahl": 0}

    def warte_auf(browser, ausdruck, timeout):
        warteschritte["anzahl"] += 1
        return warteschritte["anzahl"] == 1

    fake._klick_handler = klick
    fake._warte_auf_handler = warte_auf
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.fehler_code == "keine_neuen_eintraege"
    assert ergebnis.klicks == 1
    assert fake.klicke_aufrufe.count(WEITERE) == 1
    assert warteschritte["anzahl"] == 2
    assert fake.lade_aufrufe == [UEBERSICHT_URL]


def test_t76c_begrenzter_abbruch_bei_max_klicks():
    fake = _FakePagingBrowser(_seite(10))
    zaehler = {"klicks": 0}

    def klick(browser, text):
        if text != WEITERE:
            return False
        zaehler["klicks"] += 1
        browser.html_text = _seite(10 + zaehler["klicks"], f"runde{zaehler['klicks']}")
        return True

    fake._klick_handler = klick
    ergebnis = suche_und_extrahiere(
        fake, BEZUGSDATUM, max_klicks=3, uhr=FIXE_UHR
    )

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.fehler_code == "max_klicks_erreicht"
    assert ergebnis.klicks == 3
    assert fake.klicke_aufrufe == [WEITERE] * 3
    assert fake.lade_aufrufe == [UEBERSICHT_URL]


def test_t77a_hydration_timeout_ohne_filter():
    fake = _FakePagingBrowser(
        "<html><body><main><div aria-busy=\"true\">Skeleton</div></main></body></html>"
    )
    fake._warte_auf_handler = lambda browser, ausdruck, timeout: False
    ergebnis = suche_und_extrahiere(
        fake, BEZUGSDATUM, timeout_s=1.0, uhr=FIXE_UHR
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.fehler_code == "hydration_timeout"
    assert ergebnis.klicks == 0
    assert ergebnis.filter_versuch is False
    assert ergebnis.artikel is None
    assert fake.lade_aufrufe == [UEBERSICHT_URL]
    assert fake.klicke_aufrufe == [FILTER]


def test_t77b_einmaliger_alternativfilter_termine_fuehrt_zum_treffer():
    fake = _FakePagingBrowser(
        "<html><body><main><div aria-busy=\"true\">Skeleton</div></main></body></html>",
        seiten=_artikel_seite(),
    )
    warte_zaehler = {"anzahl": 0}

    def klick(browser, text):
        if text != FILTER:
            return False
        browser.html_text = _uebersicht_mit_treffer()
        return True

    def warte_auf(browser, ausdruck, timeout):
        warte_zaehler["anzahl"] += 1
        return warte_zaehler["anzahl"] >= 2

    fake._klick_handler = klick
    fake._warte_auf_handler = warte_auf
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert ergebnis.filter_versuch is True
    assert ergebnis.klicks == 0
    assert fake.klicke_aufrufe == [FILTER]
    assert fake.lade_aufrufe == [UEBERSICHT_URL, ARTIKEL_URL]
    assert ergebnis.artikel is not None


def test_t77c_filterklick_ohne_hydration_bricht_ohne_zweiten_versuch_ab():
    fake = _FakePagingBrowser(
        "<html><body><main><div aria-busy=\"true\">Skeleton</div></main></body></html>"
    )
    fake._warte_auf_handler = lambda browser, ausdruck, timeout: False
    fake._klick_handler = lambda browser, text: text == FILTER
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "fehler"
    assert ergebnis.fehler_code == "hydration_timeout"
    assert ergebnis.filter_versuch is True
    assert fake.klicke_aufrufe == [FILTER]
    assert fake.lade_aufrufe == [UEBERSICHT_URL]


@pytest.mark.parametrize(
    ("status_code", "html", "erwarteter_code"),
    [
        (403, "<html><body><main>Zugriff verweigert</main></body></html>", "http_403"),
        (
            200,
            "<html><head><title>Just a moment...</title></head>"
            "<body><main>Cloudflare prüft die Verbindung</main></body></html>",
            "cloudflare_marker",
        ),
    ],
)
def test_t78a_blockade_auf_uebersicht_beendet_sofort(
    status_code, html, erwarteter_code, monkeypatch
):
    urllib_spy = _VerbotenerNetzzugriff()
    monkeypatch.setattr("urllib.request.urlopen", urllib_spy)
    monkeypatch.setattr("subprocess.run", urllib_spy)
    fake = _FakePagingBrowser(html, status_code=status_code)

    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "blockiert"
    assert ergebnis.fehler_code == erwarteter_code
    assert ergebnis.klicks == 0
    assert ergebnis.filter_versuch is False
    assert ergebnis.artikel is None
    assert fake.klicke_aufrufe == []
    assert fake.warte_auf_aufrufe == []
    assert fake.lade_aufrufe == [UEBERSICHT_URL]
    assert urllib_spy.aufrufe == []


@pytest.mark.parametrize(
    ("status_code", "html", "erwarteter_code"),
    [
        (403, "<html><body><main>Zugriff verweigert</main></body></html>", "http_403"),
        (
            200,
            "<html><head><title>Just a moment...</title></head>"
            "<body><main>Cloudflare prüft die Verbindung</main></body></html>",
            "cloudflare_marker",
        ),
    ],
)
def test_t78b_blockade_auf_artikel_beendet_ohne_weitere_klicks(
    status_code, html, erwarteter_code, monkeypatch
):
    urllib_spy = _VerbotenerNetzzugriff()
    monkeypatch.setattr("urllib.request.urlopen", urllib_spy)
    monkeypatch.setattr("subprocess.run", urllib_spy)
    fake = _FakePagingBrowser(
        _uebersicht_mit_treffer(),
        seiten=_artikel_seite(status_code=status_code, html=html),
    )

    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "blockiert"
    assert ergebnis.fehler_code == erwarteter_code
    assert ergebnis.artikel_url == ARTIKEL_URL
    assert ergebnis.artikel is None
    assert ergebnis.klicks == 0
    assert fake.klicke_aufrufe == []
    assert fake.lade_aufrufe == [UEBERSICHT_URL, ARTIKEL_URL]
    assert urllib_spy.aufrufe == []


def test_eintraege_info_zaehlt_dpa_afx_und_detail_aber_kein_menue():
    html = (
        f'<a href="{DPA_PFAD}?id=abc">dpa-relativ</a>'
        f'<a href="{urljoin(UEBERSICHT_URL, DPA_PFAD)}?id=def">dpa-absolut</a>'
        '<a href="/de-de/nachrichten/detail/statisch">statisch</a>'
        f'<a href="{UEBERSICHT_URL}">Uebersicht</a>'
        '<a href="/de-de/blog/foo">Blog</a>'
        '<a href="/de-de/nachrichten/presse/">Presse</a>'
    )

    anzahl, signatur = _eintraege_info(html)

    assert anzahl == 3
    assert f"{DPA_PFAD}?id=abc|dpa-relativ" in signatur
    assert f"{urljoin(UEBERSICHT_URL, DPA_PFAD)}?id=def|dpa-absolut" in signatur
    assert "/de-de/nachrichten/detail/statisch|statisch" in signatur
    assert "Uebersicht" not in signatur
    assert "Blog" not in signatur
    assert "Presse" not in signatur


def test_js_ausdruecke_decken_dpa_afx_und_detail_links_ab():
    marker = "/nachrichten/uebersicht/nachricht/?id="
    for ausdruck in (_JS_HYDRATION, _js_eintraege_geaendert("alt")):
        assert marker in ausdruck
        assert "/nachrichten/detail/" in ausdruck
        assert 'a[href*="/nachrichten/"]' in ausdruck


def test_t74_hydration_mit_dpa_afx_id_link():
    fake = _FakePagingBrowser(
        "<html><body><main><div aria-busy=\"true\">Skeleton</div></main></body></html>",
        seiten=_dpa_artikel_seite(),
    )
    abfragen = {"anzahl": 0}

    def warte_auf(browser, ausdruck, timeout):
        for _ in range(2):
            abfragen["anzahl"] += 1
            if abfragen["anzahl"] >= 2:
                browser.html_text = _dpa_uebersicht_mit_treffer(extra=3)
                return True
        return False

    fake._warte_auf_handler = warte_auf
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert ergebnis.klicks == 0
    assert ergebnis.artikel_url == DPA_ARTIKEL_URL
    assert ergebnis.eintrag is not None
    assert ergebnis.eintrag.url == DPA_ARTIKEL_URL
    assert ergebnis.artikel is not None
    hydrat = next(
        eintrag
        for eintrag in ergebnis.klick_protokoll
        if eintrag["ereignis"] == "hydration"
    )
    assert hydrat["zustand"] == "hydriert"
    assert hydrat["eintraege"] == 4


def test_t74_hydration_mit_absolutem_dpa_afx_id_link():
    fake = _FakePagingBrowser(
        "<html><body><main><div aria-busy=\"true\">Skeleton</div></main></body></html>",
        seiten=_dpa_artikel_seite(),
    )
    abfragen = {"anzahl": 0}

    def warte_auf(browser, ausdruck, timeout):
        for _ in range(2):
            abfragen["anzahl"] += 1
            if abfragen["anzahl"] >= 2:
                browser.html_text = _dpa_uebersicht_mit_treffer(
                    extra=3, absolut=True
                )
                return True
        return False

    fake._warte_auf_handler = warte_auf
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert ergebnis.artikel_url == DPA_ARTIKEL_URL
    hydrat = next(
        eintrag
        for eintrag in ergebnis.klick_protokoll
        if eintrag["ereignis"] == "hydration"
    )
    assert hydrat["eintraege"] == 4


def test_t75_rueckwaertsblaettern_mit_dpa_afx_eintraegen():
    fake = _FakePagingBrowser(_dpa_seite(10), seiten=_dpa_artikel_seite())
    zustaende = [
        _dpa_seite(10),
        _dpa_seite(20),
        _dpa_uebersicht_mit_treffer(extra=30),
    ]
    clicks = {"anzahl": 0}

    def klick(browser, text):
        if text != WEITERE:
            return False
        clicks["anzahl"] += 1
        browser.html_text = zustaende[clicks["anzahl"]]
        return True

    fake._klick_handler = klick
    fake._warte_auf_handler = lambda browser, ausdruck, timeout: True
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert ergebnis.klicks == 2
    assert ergebnis.artikel_url == DPA_ARTIKEL_URL
    klick_ereignisse = [
        eintrag
        for eintrag in ergebnis.klick_protokoll
        if eintrag.get("ereignis") == "klick"
    ]
    assert [e["eintraege_vorher"] for e in klick_ereignisse] == [10, 20]
    assert [e["eintraege_nachher"] for e in klick_ereignisse] == [20, 31]
    assert all(e["zustand"] == "neue_eintraege" for e in klick_ereignisse)


def test_t76b_keine_neuen_dpa_afx_eintraege():
    fake = _FakePagingBrowser(_dpa_seite(10))
    fake._klick_handler = lambda browser, text: text == WEITERE
    fake._warte_auf_handler = lambda browser, ausdruck, timeout: True
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.fehler_code == "keine_neuen_eintraege"
    assert ergebnis.klicks == 1
    klick_ereignis = next(
        eintrag
        for eintrag in ergebnis.klick_protokoll
        if eintrag["ereignis"] == "klick"
    )
    assert klick_ereignis["eintraege_vorher"] == 10
    assert klick_ereignis["eintraege_nachher"] == 10


# --- T82–T85: Schritt-Belege und echter DOM-Screenshot (P15) ----------------


def _seite_mit_titel(anzahl: int, titel: str, praefix: str = "meldung") -> str:
    return (
        f"<html><head><title>{titel}</title></head><body><main>"
        f"{_eintraege_links(anzahl, praefix)}</main></body></html>"
    )


def _uebersicht_mit_titel_treffer() -> str:
    return (
        "<html><head><title>Übersicht Treffer</title></head><body><main>"
        '<article><a href="/de-de/nachrichten/detail/'
        'tagesvorschau-termine-am-16-dezember-2026">'
        "TAGESVORSCHAU: Termine am 16. Dezember 2026</a></article>"
        "</main></body></html>"
    )


def _artikel_seite_mit_titel() -> dict[str, Seitenabruf]:
    html = (
        "<html><head><title>  Artikel   Titel  </title></head><body>"
        "<script>geheimer script text</script><main><article>"
        "<h1>TAGESVORSCHAU: Termine am 16. Dezember 2026</h1>"
        '<time datetime="2026-12-16T17:45:00+01:00">16.12.2026 17:45</time>'
        "<p>Vollständiger Artikeltext für den Test.</p>"
        "</article></main><style>.geheim{color:red}</style></body></html>"
    )
    return {
        ARTIKEL_URL: Seitenabruf(
            url=ARTIKEL_URL, html=html, status_code=200, abgerufen_am=FESTE_ZEIT
        )
    }


def test_t82_schritte_enthalten_metadaten_und_echte_png_bytes():
    zustaende = [
        _seite_mit_titel(20, "Seite 1"),
        _uebersicht_mit_titel_treffer(),
    ]
    fake = _FakePagingBrowser(
        _seite_mit_titel(10, "Übersicht Start"),
        seiten=_artikel_seite_mit_titel(),
    )

    def klick(browser, text):
        if text != WEITERE:
            return False
        browser.html_text = zustaende[len(fake.klicke_aufrufe) - 1]
        return True

    fake._klick_handler = klick
    fake._warte_auf_handler = lambda browser, ausdruck, timeout: True
    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert [s["schritt"] for s in ergebnis.schritte] == [
        "hydration",
        "seite_1",
        "seite_2",
        "artikel",
    ]
    for schritt in ergebnis.schritte:
        assert schritt["titel"]
        assert schritt["url"]
        assert schritt["text_auszug"]
        assert schritt["screenshot"] == PNG
        assert "screenshot_fehler" not in schritt
    assert [s["titel"] for s in ergebnis.schritte] == [
        "Übersicht Start",
        "Seite 1",
        "Übersicht Treffer",
        "Artikel Titel",
    ]
    assert [s["url"] for s in ergebnis.schritte[:-1]] == [UEBERSICHT_URL] * 3
    assert ergebnis.schritte[-1]["url"] == ARTIKEL_URL
    assert "geheimer" not in ergebnis.schritte[-1]["text_auszug"]
    assert "Vollständiger Artikeltext" in ergebnis.schritte[-1]["text_auszug"]
    assert len(fake.screenshot_html_aufrufe) == 4
    assert all(basis == UEBERSICHT_URL for _, basis in fake.screenshot_html_aufrufe[:3])
    assert fake.screenshot_html_aufrufe[-1][1] == ARTIKEL_URL


def test_t83_screenshot_fehler_laesst_suche_erfolgreich_laufen():
    fake = _FakePagingBrowser(
        _uebersicht_mit_treffer(),
        seiten=_artikel_seite(),
        screenshot_html_fehler=AbrufFehler("moli nicht verfügbar"),
    )

    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert [s["schritt"] for s in ergebnis.schritte] == ["hydration", "artikel"]
    for schritt in ergebnis.schritte:
        assert schritt["screenshot"] is None
        assert "moli nicht verfügbar" in schritt["screenshot_fehler"]


def test_t79a_post_load_terminsdatum_abweichung_schlaegt_fehl():
    """Ein falsches Artikeldatum darf trotz Treffer in der Übersicht keinen Erfolg geben."""
    falscher_artikel = ARTIKEL_HTML.replace(
        "16. Dezember 2026", "17. Dezember 2026"
    )
    fake = _FakePagingBrowser(
        _uebersicht_mit_treffer(),
        seiten=_artikel_seite(html=falscher_artikel),
    )

    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "fehler"
    assert ergebnis.fehler_code == "termin_datum_abweichung"
    assert ergebnis.fehler
    assert "2026-12-17" in ergebnis.fehler
    assert "2026-12-16" in ergebnis.fehler
    assert ergebnis.artikel is not None
    assert [s["schritt"] for s in ergebnis.schritte] == ["hydration", "artikel"]


def test_t79b_post_load_terminsdatum_nicht_verifizierbar_schlaegt_fehl():
    """Fehlt das Datum im Artikel, wird fail-closed abgebrochen."""
    artikel_ohne_datum = ARTIKEL_HTML.replace(
        "TAGESVORSCHAU: Termine am 16. Dezember 2026",
        "TAGESVORSCHAU: Termine ohne Datum",
    )
    fake = _FakePagingBrowser(
        _uebersicht_mit_treffer(),
        seiten=_artikel_seite(html=artikel_ohne_datum),
    )

    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "fehler"
    assert ergebnis.fehler_code == "termin_datum_abweichung"
    assert "nicht verifizierbar" in ergebnis.fehler
    assert ergebnis.artikel is not None


def test_t79c_post_load_korrektes_terminsdatum_behaelt_erfolg():
    fake = _FakePagingBrowser(
        _uebersicht_mit_treffer(),
        seiten=_artikel_seite(),
    )

    ergebnis = suche_und_extrahiere(fake, BEZUGSDATUM, uhr=FIXE_UHR)

    assert ergebnis.status == "erfolg"
    assert ergebnis.fehler_code is None
    assert ergebnis.fehler is None


class _FetchErgebnis:
    def __init__(
        self, returncode: int = 0, stdout: bytes = PNG, stderr: bytes = b""
    ) -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_t84_moli_screenshot_html_schreibt_live_dom_mit_basis_und_file_uri():
    args_gesehen: list[list[str]] = []
    htmls: list[str] = []

    def fetch(args: list[str]) -> _FetchErgebnis:
        args_gesehen.append(args)
        htmls.append(Path(args[2][len("file://") :]).read_text(encoding="utf-8"))
        return _FetchErgebnis()

    browser = MoliPagingBrowser(transport=object(), fetch_runner=fetch)
    png = browser.screenshot_html(
        "<html><head><title>Live</title></head><body>x</body></html>",
        "https://example.org/nachrichten/",
    )

    assert png == PNG
    args = args_gesehen[0]
    assert args[1] == "fetch"
    assert args[2].startswith("file://")
    assert "--lazy" in args
    assert "--disable-js" in args
    assert "--force-device-scale-factor" in args
    assert "0.5" in args
    assert "screenshot_full" in args
    assert '<base href="https://example.org/nachrichten/">' in htmls[0]
    assert htmls[0].index("<base") < htmls[0].index("</head>")
    assert not Path(args[2][len("file://") :]).exists()


@pytest.mark.parametrize(
    "ergebnis",
    [
        _FetchErgebnis(returncode=1, stderr=b"boom"),
        _FetchErgebnis(stdout=b"kein png"),
    ],
)
def test_t85_moli_screenshot_html_wirft_bei_fehler_abruffehler(ergebnis):
    browser = MoliPagingBrowser(transport=object(), fetch_runner=lambda args: ergebnis)

    with pytest.raises(AbrufFehler):
        browser.screenshot_html(
            "<html><head></head><body>x</body></html>", "https://example.org/"
        )


def test_default_grenzen_decken_live_lauf_ab():
    parameter = inspect.signature(suche_und_extrahiere).parameters
    assert parameter["max_klicks"].default == 40
    assert parameter["timeout_s"].default == 180.0


def test_nachrichten_eintraege_als_strukturiertes_beleg(tmp_path):
    html = (
        "<html><body>"
        '<a href="/nachrichten/detail/a">Verbraucherpreise</a>'
        '<a href="https://www.boerse-stuttgart.de/nachrichten/detail/b">'
        "Industrieproduktion</a>"
        '<a href="/nachrichten/uebersicht">Menü</a>'
        "</body></html>"
    )

    eintraege = _eintraege_als_daten(html, UEBERSICHT_URL)

    assert [eintrag["titel"] for eintrag in eintraege] == [
        "Verbraucherpreise",
        "Industrieproduktion",
    ]
    assert eintraege[0]["url"] == urljoin(
        UEBERSICHT_URL, "/nachrichten/detail/a"
    )
    assert eintraege[1]["url"] == (
        "https://www.boerse-stuttgart.de/nachrichten/detail/b"
    )

    ergebnis = Blaetterergebnis(
        status="erfolg", nachrichten_eintraege=eintraege
    )
    ziel = schreibe_nachrichten_eintraege(ergebnis, BEZUGSDATUM, tmp_path)

    assert ziel == (
        tmp_path
        / "daten"
        / "roh"
        / "2026-12-16"
        / "nachrichten_eintraege.json"
    )
    assert json.loads(ziel.read_text(encoding="utf-8")) == eintraege
