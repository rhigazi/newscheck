"""Tests des Rückwärtsblätterns über die Börse-Stuttgart-Übersicht (A9, P10)."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import AbrufFehler, Seitenabruf
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL
from aggregator.recherche_browser import (
    PagingBrowser,
    suche_und_extrahiere,
)

BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
BEZUGSDATUM = date(2026, 12, 16)
ARTIKEL_URL = urljoin(
    UEBERSICHT_URL,
    "/de-de/nachrichten/detail/tagesvorschau-termine-am-17-dezember-2026",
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
<h1>TAGESVORSCHAU: Termine am 17. Dezember 2026</h1>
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
    titel: str = "TAGESVORSCHAU: Termine am 17. Dezember 2026",
    extra: int = 2,
) -> str:
    links = _eintraege_links(extra)
    treffer = (
        '<article><a href="/de-de/nachrichten/detail/'
        'tagesvorschau-termine-am-17-dezember-2026">'
        f"{titel}</a></article>"
    )
    return f"<html><body><main>{links}{treffer}</main></body></html>"


def _seite(anzahl: int, praefix: str = "meldung") -> str:
    return (
        "<html><body><main>"
        f"{_eintraege_links(anzahl, praefix)}"
        "</main></body></html>"
    )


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
    ) -> None:
        self.html_text = html
        self.status_code = status_code
        self.seiten = dict(seiten or {})
        self._klick_handler = klick_handler
        self._warte_auf_handler = warte_auf_handler
        self.lade_aufrufe: list[str] = []
        self.warte_auf_aufrufe: list[tuple[str, float]] = []
        self.klicke_aufrufe: list[str] = []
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
