"""Tests für den recherche_lauf-Einstieg mit Paging (A9, P11)."""
from __future__ import annotations

import inspect
import io
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import AbrufFehler, Seitenabruf
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL
from aggregator.recherche_browser import MoliPagingBrowser
from aggregator.recherche_lauf import _erstelle_parser, haupt

BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
ARTIKEL_URL = urljoin(
    UEBERSICHT_URL,
    "/de-de/nachrichten/detail/tagesvorschau-termine-am-16-dezember-2026",
)
WEITERE = "Weitere Finanznachrichten"
PNG = (
    Path(__file__).parent
    / "fixtures"
    / "boerse_stuttgart"
    / "screenshot_blockade.png"
).read_bytes()
ROH = "daten/roh/2026-12-16"
LAUFBERICHT = "daten/laeufe/2026-12-16/lauf.json"

ARTIKEL_HTML = """\
<html><body><main><article>
<h1>TAGESVORSCHAU: Termine am 16. Dezember 2026</h1>
<time datetime="2026-12-16T17:45:00+01:00">16.12.2026 17:45</time>
<p>Vollständiger Artikeltext für den Test.</p>
</article></main></body></html>
"""


def _links(anzahl: int, praefix: str = "meldung") -> str:
    teile = []
    for index in range(anzahl):
        href = f"/de-de/nachrichten/detail/{praefix}-{index}"
        teile.append(
            f'<article><a href="{href}">{praefix.title()} {index}</a></article>'
        )
    return "".join(teile)


def _seite(anzahl: int, praefix: str = "meldung") -> str:
    return f"<html><body><main>{_links(anzahl, praefix)}</main></body></html>"


def _uebersicht_mit_treffer(
    titel: str = "TAGESVORSCHAU: Termine am 16. Dezember 2026",
    extra: int = 2,
) -> str:
    treffer = (
        '<article><a href="/de-de/nachrichten/detail/'
        'tagesvorschau-termine-am-16-dezember-2026">'
        f"{titel}</a></article>"
    )
    return f"<html><body><main>{_links(extra)}{treffer}</main></body></html>"


def _abruf(url: str, html: str, status_code: int = 200) -> Seitenabruf:
    return Seitenabruf(
        url=url, html=html, status_code=status_code, abgerufen_am=FESTE_ZEIT
    )


class FakePagingBrowser:
    """Fake des Paging-Browsers ohne Netzwerk und ohne Moli-Prozess."""

    def __init__(
        self,
        html: str = "",
        *,
        uebersicht_url: str = UEBERSICHT_URL,
        uebersicht_status: int = 200,
        seiten: dict[str, Seitenabruf] | None = None,
        klick_handler=None,
        warte_auf_handler=None,
        screenshot_bytes: bytes | None = None,
        screenshot_fehler: Exception | None = None,
        schritt_screenshot_fehler: Exception | None = None,
        **optionen,
    ) -> None:
        self.html_text = html
        self.uebersicht_url = uebersicht_url
        self.uebersicht_status = uebersicht_status
        self.seiten = dict(seiten or {})
        self._klick_handler = klick_handler
        self._warte_auf_handler = warte_auf_handler
        self._screenshot_bytes = PNG if screenshot_bytes is None else screenshot_bytes
        self._screenshot_fehler = screenshot_fehler
        self._schritt_screenshot_fehler = schritt_screenshot_fehler
        self.optionen = optionen
        self.lade_aufrufe: list[str] = []
        self.klicke_aufrufe: list[str] = []
        self.warte_auf_aufrufe: list[tuple[str, float]] = []
        self.screenshot_html_aufrufe: list[tuple[str, str]] = []
        self.screenshot_aufrufe = 0
        self.geschlossen = False

    def lade(self, url: str) -> Seitenabruf:
        self.lade_aufrufe.append(url)
        if url == self.uebersicht_url:
            return _abruf(url, self.html_text, self.uebersicht_status)
        if url in self.seiten:
            abruf = self.seiten[url]
            # Nach dem Artikelladevorgang ist die aktuelle Seite der Artikel;
            # `html()` und `screenshot()` beziehen sich auf diesen Stand.
            self.html_text = abruf.html
            return abruf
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
        self.screenshot_aufrufe += 1
        if self._screenshot_fehler is not None:
            raise self._screenshot_fehler
        return self._screenshot_bytes

    def screenshot_html(self, html: str, basis_url: str) -> bytes:
        self.screenshot_html_aufrufe.append((html, basis_url))
        if self._schritt_screenshot_fehler is not None:
            raise self._schritt_screenshot_fehler
        return PNG

    def schliesse(self) -> None:
        self.geschlossen = True


def _fabrik(erzeugte: list[FakePagingBrowser], **konfiguration):
    def browser_fabrik(**optionen) -> FakePagingBrowser:
        browser = FakePagingBrowser(**konfiguration, **optionen)
        erzeugte.append(browser)
        return browser

    return browser_fabrik


def _klick_kette(zustaende: list[str]):
    zaehler = {"anzahl": 0}

    def klick(browser: FakePagingBrowser, text: str) -> bool:
        if text != WEITERE:
            return False
        zaehler["anzahl"] += 1
        browser.html_text = zustaende[min(zaehler["anzahl"], len(zustaende) - 1)]
        return True

    return klick


def _aufruf(tmp_path, browser_fabrik, argv, uhr=FIXE_UHR):
    ausgabe = io.StringIO()
    fehler_ausgabe = io.StringIO()
    exit_code = haupt(
        argv,
        browser_fabrik=browser_fabrik,
        projekt_root=tmp_path,
        uhr=uhr,
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )
    return exit_code, ausgabe.getvalue(), fehler_ausgabe.getvalue()


# --- T79: Erfolg mit Belegen, Klickprotokoll und Laufbericht -----------------


def test_t79_erfolg_belege_klickprotokoll_und_laufbericht(tmp_path):
    zustaende = [
        _seite(10, "seite0"),
        _seite(20, "seite1"),
        _seite(30, "seite2"),
        _seite(40, "seite3"),
        _uebersicht_mit_treffer(extra=50),
    ]
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html=zustaende[0],
        seiten={ARTIKEL_URL: _abruf(ARTIKEL_URL, ARTIKEL_HTML)},
        klick_handler=_klick_kette(zustaende),
        warte_auf_handler=lambda browser, ausdruck, timeout: True,
    )

    exit_code, ausgabe, fehler_ausgabe = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 0
    assert fehler_ausgabe == ""
    assert "status=erfolg" in ausgabe
    assert f"artikel_url={ARTIKEL_URL}" in ausgabe
    assert "klicks=4" in ausgabe
    assert f"laufbericht={LAUFBERICHT}" in ausgabe
    beleg_schluessel = {
        "uebersicht.html": "uebersicht",
        "uebersicht_klicks.json": "uebersicht_klicks",
        "artikel.html": "artikel",
        "artikel.txt": "artikel_text",
        "artikel.png": "artikel_screenshot",
    }
    for name, schluessel in beleg_schluessel.items():
        assert f"beleg_{schluessel}=daten/roh/2026-12-16/{name}" in ausgabe

    roh = tmp_path / ROH
    assert "TAGESVORSCHAU" in (roh / "uebersicht.html").read_text(encoding="utf-8")
    assert (roh / "uebersicht_klicks.json").is_file()
    assert (roh / "artikel.html").read_bytes() == ARTIKEL_HTML.encode("utf-8")
    assert (
        "Vollständiger Artikeltext" in (roh / "artikel.txt").read_text(encoding="utf-8")
    )
    assert (roh / "artikel.png").read_bytes() == PNG

    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "erfolg"
    assert daten["artikel_url"] == ARTIKEL_URL
    assert daten["abgerufen_am"] == "2026-12-16T18:00:00+01:00"
    assert daten["bezugsdatum"] == "2026-12-16"
    assert daten["fehler"] is None
    assert daten["fehler_code"] is None
    assert daten["quellen_abrufe"][0]["url"] == UEBERSICHT_URL
    assert daten["quellen_abrufe"][1]["url"] == ARTIKEL_URL
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/uebersicht_klicks.json",
        "daten/roh/2026-12-16/nachrichten_eintraege.json",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/artikel.png",
        "daten/roh/2026-12-16/uebersicht_hydration.png",
        "daten/roh/2026-12-16/uebersicht_seite_1.png",
        "daten/roh/2026-12-16/uebersicht_seite_2.png",
        "daten/roh/2026-12-16/uebersicht_seite_3.png",
        "daten/roh/2026-12-16/uebersicht_seite_4.png",
        "daten/roh/2026-12-16/tagesvorschau_artikel.png",
    }

    klick_protokoll = json.loads(
        (roh / "uebersicht_klicks.json").read_text(encoding="utf-8")
    )
    assert klick_protokoll["klicks"] == 4
    assert klick_protokoll["eintraege"] == 51
    assert klick_protokoll["filter_versuch"] is False
    assert klick_protokoll["hydration"] is True
    assert klick_protokoll["layout"] == "mock"
    assert len(
        [eintrag for eintrag in klick_protokoll["protokoll"] if eintrag["ereignis"] == "klick"]
    ) == 4

    assert len(erzeugte) == 1
    assert erzeugte[0].geschlossen is True
    assert erzeugte[0].screenshot_aufrufe == 1


def test_t79b_terminsdatum_abweichung_wird_im_laufbericht_dokumentiert(tmp_path):
    falscher_artikel = ARTIKEL_HTML.replace(
        "16. Dezember 2026", "17. Dezember 2026"
    )
    fabrik = _fabrik(
        [],
        html=_uebersicht_mit_treffer(),
        seiten={ARTIKEL_URL: _abruf(ARTIKEL_URL, falscher_artikel)},
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 1
    assert "status=fehler" in ausgabe
    assert "fehler_code=termin_datum_abweichung" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "termin_datum_abweichung"
    assert "2026-12-17" in daten["fehler"]
    assert "2026-12-16" in daten["fehler"]


# --- T80: Status-, Exit- und Belegpfade für Fehlerfälle ---------------------


def test_t80a_nicht_gefunden_exit_1_mit_laufbericht(tmp_path):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(erzeugte, html=_seite(10))

    exit_code, ausgabe, _ = _aufruf(tmp_path, fabrik, ["--datum", "2026-12-16"])

    assert exit_code == 1
    assert "status=nicht_gefunden" in ausgabe
    assert f"laufbericht={LAUFBERICHT}" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "nicht_gefunden"
    assert daten["fehler_code"] == "kein_weiterer_button"
    assert not (tmp_path / ROH / "artikel.txt").exists()
    assert (tmp_path / ROH / "uebersicht_klicks.json").is_file()
    assert erzeugte[0].geschlossen is True


def test_t80b_uebersicht_blockiert_exit_3_mit_blockadebeleg(tmp_path):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html="<html><body><main>Zugriff verweigert</main></body></html>",
        uebersicht_status=403,
    )

    exit_code, ausgabe, _ = _aufruf(tmp_path, fabrik, ["--datum", "2026-12-16"])

    assert exit_code == 3
    assert "status=blockiert" in ausgabe
    assert "fehler_code=http_403" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["fehler_code"] == "http_403"
    assert (tmp_path / ROH / "blockade_uebersicht.png").read_bytes() == PNG
    assert not (tmp_path / ROH / "blockade_artikel.png").exists()
    assert not (tmp_path / ROH / "artikel.txt").exists()
    assert not (tmp_path / ROH / "artikel.png").exists()
    assert erzeugte[0].geschlossen is True


def test_t80c_artikel_blockiert_exit_3_mit_blockadebeleg(tmp_path):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html=_uebersicht_mit_treffer(),
        seiten={
            ARTIKEL_URL: _abruf(
                ARTIKEL_URL,
                "<html><body><main>Zugriff verweigert</main></body></html>",
                status_code=403,
            )
        },
    )

    exit_code, ausgabe, _ = _aufruf(tmp_path, fabrik, ["--datum", "2026-12-16"])

    assert exit_code == 3
    assert "status=blockiert" in ausgabe
    assert f"artikel_url={ARTIKEL_URL}" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["artikel_url"] == ARTIKEL_URL
    assert daten["fehler_code"] == "http_403"
    assert (tmp_path / ROH / "blockade_artikel.png").read_bytes() == PNG
    assert not (tmp_path / ROH / "blockade_uebersicht.png").exists()
    assert not (tmp_path / ROH / "artikel.txt").exists()
    assert erzeugte[0].geschlossen is True


def test_t80d_hydration_timeout_exit_1_mit_fehler_code(tmp_path):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html='<html><body><main><div aria-busy="true">Skeleton</div></main></body></html>',
        warte_auf_handler=lambda browser, ausdruck, timeout: False,
    )

    exit_code, ausgabe, _ = _aufruf(tmp_path, fabrik, ["--datum", "2026-12-16"])

    assert exit_code == 1
    assert "status=fehler" in ausgabe
    assert "fehler_code=hydration_timeout" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "hydration_timeout"
    assert (tmp_path / ROH / "uebersicht.html").is_file()
    klicks = json.loads(
        (tmp_path / ROH / "uebersicht_klicks.json").read_text(encoding="utf-8")
    )
    assert klicks["klicks"] == 0
    assert klicks["hydration"] is False
    assert not (tmp_path / ROH / "artikel.txt").exists()
    assert erzeugte[0].geschlossen is True


@pytest.mark.parametrize(
    "screenshot_konfiguration",
    [
        {"screenshot_fehler": AbrufFehler("Screenshot nicht verfügbar")},
        {"screenshot_bytes": b"kein png"},
    ],
)
def test_t80e_erfolg_mit_screenshot_fehler_wird_zum_fehler(tmp_path, screenshot_konfiguration):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html=_uebersicht_mit_treffer(),
        seiten={ARTIKEL_URL: _abruf(ARTIKEL_URL, ARTIKEL_HTML)},
        **screenshot_konfiguration,
    )

    exit_code, ausgabe, _ = _aufruf(tmp_path, fabrik, ["--datum", "2026-12-16"])

    assert exit_code == 1
    assert "status=fehler" in ausgabe
    assert "fehler_code=screenshot_fehler" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "screenshot_fehler"
    assert (tmp_path / ROH / "artikel.txt").is_file()
    assert not (tmp_path / ROH / "artikel.png").exists()
    assert not (tmp_path / ROH / "tagesvorschau_artikel.png").exists()
    assert "beleg_artikel_screenshot=" not in ausgabe
    assert "beleg_tagesvorschau_artikel=" not in ausgabe
    assert erzeugte[0].geschlossen is True
    assert erzeugte[0].screenshot_aufrufe == 1


# --- T81: Argumente, Default-Datum und Durchreichung ------------------------


def test_t81a_default_bezugsdatum_ist_vortag_in_berlin(tmp_path):
    projekt_root = tmp_path / "default"
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(erzeugte, html=_seite(10))
    uhr = lambda: datetime(2026, 1, 1, 8, 0, tzinfo=BERLIN)  # noqa: E731

    exit_code, ausgabe, fehler_ausgabe = _aufruf(projekt_root, fabrik, [], uhr=uhr)

    assert fehler_ausgabe == ""
    assert exit_code == 1
    assert "laufbericht=daten/laeufe/2025-12-31/lauf.json" in ausgabe
    laufbericht = projekt_root / "daten" / "laeufe" / "2025-12-31" / "lauf.json"
    daten = json.loads(laufbericht.read_text(encoding="utf-8"))
    assert daten["bezugsdatum"] == "2025-12-31"
    assert (projekt_root / "daten" / "roh" / "2025-12-31" / "uebersicht.html").is_file()
    assert not (projekt_root / "daten" / "roh" / "2026-12-16").exists()


def test_t81b_explizites_datum_gewinnen(tmp_path):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(erzeugte, html=_seite(10))
    uhr = lambda: datetime(2026, 1, 1, 8, 0, tzinfo=BERLIN)  # noqa: E731

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"], uhr=uhr
    )

    assert exit_code == 1
    assert "laufbericht=daten/laeufe/2026-12-16/lauf.json" in ausgabe
    assert (tmp_path / LAUFBERICHT).is_file()


@pytest.mark.parametrize(
    "argv",
    [
        ["--datum", "ungueltig"],
        ["--datum", "2026-13-01"],
        ["--port", "0"],
        ["--port", "99999"],
        ["--port", "abc"],
        ["--max-klicks", "0"],
        ["--max-klicks", "-1"],
        ["--timeout", "0"],
        ["--timeout", "-1"],
        ["--timeout", "abc"],
        ["--layout", "lazy"],
    ],
)
def test_t81c_ungueltige_argumente_exit_2_ohne_nebeneffekte(tmp_path, argv):
    projekt_root = tmp_path / "ungueltig"
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(erzeugte, html=_uebersicht_mit_treffer())

    exit_code, ausgabe, fehler_ausgabe = _aufruf(projekt_root, fabrik, argv)

    assert exit_code == 2
    assert "Fehler:" in fehler_ausgabe
    assert ausgabe == ""
    assert erzeugte == []
    assert not projekt_root.exists() or not any(projekt_root.rglob("*"))


def test_t81d_optionen_werden_an_fabrik_und_algorithmus_durchgereicht(tmp_path):
    custom_url = urljoin(UEBERSICHT_URL, "/de-de/nachrichten/uebersicht-test/")
    zustaende = [_seite(10 + index, f"runde{index}") for index in range(8)]
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html=zustaende[0],
        uebersicht_url=custom_url,
        klick_handler=_klick_kette(zustaende),
        warte_auf_handler=lambda browser, ausdruck, timeout: True,
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path,
        fabrik,
        [
            "--datum",
            "2026-12-16",
            "--profil",
            "profil-test",
            "--uebersicht-url",
            custom_url,
            "--port",
            "9222",
            "--moli-bin",
            "/tmp/moli-test",
            "--max-klicks",
            "5",
            "--timeout",
            "12.5",
        ],
    )

    assert exit_code == 1
    assert "klicks=5" in ausgabe
    optionen = erzeugte[0].optionen
    assert optionen["profile_dir"] == tmp_path / "profil-test"
    assert optionen["port"] == 9222
    assert optionen["moli_bin"] == Path("/tmp/moli-test")
    assert optionen["host"] == "127.0.0.1"
    assert optionen["layout"] == "mock"
    assert optionen["timeout"] == 12.5
    assert optionen["uhr"] is FIXE_UHR
    assert erzeugte[0].lade_aufrufe[0] == custom_url
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["quellen_abrufe"][0]["url"] == custom_url
    klicks = json.loads(
        (tmp_path / ROH / "uebersicht_klicks.json").read_text(encoding="utf-8")
    )
    assert klicks["layout"] == "mock"
    assert klicks["max_klicks"] == 5
    assert klicks["timeout_s"] == 12.5


def test_t81e_default_browser_fabrik_ist_moli_paging_browser():
    parameter = inspect.signature(haupt).parameters["browser_fabrik"]
    assert parameter.default is MoliPagingBrowser


def test_t81f_explizites_none_verwendet_standard_fabrik(tmp_path, monkeypatch):
    erzeugte: list[FakePagingBrowser] = []
    monkeypatch.setattr(
        "aggregator.recherche_lauf.MoliPagingBrowser",
        _fabrik(erzeugte, html=_seite(10)),
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, None, ["--datum", "2026-12-16"]
    )

    assert exit_code == 1
    assert "status=nicht_gefunden" in ausgabe
    assert len(erzeugte) == 1


def test_t81g_kein_layout_in_cli_und_hilfe_beschreibt_echten_standardmodus(
    tmp_path,
):
    hilfe = _erstelle_parser().format_help()

    assert "python3 -m aggregator.recherche_lauf --datum YYYY-MM-DD" in hilfe
    assert "echten Moli-Browser" in hilfe
    assert "Standardmodus" in hilfe
    assert "kein Fixture" in hilfe
    assert "keine --layout-Option" in hilfe
    assert "  --layout " not in hilfe

    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(erzeugte, html=_uebersicht_mit_treffer())
    exit_code, ausgabe, fehler_ausgabe = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16", "--layout", "lazy"]
    )

    assert exit_code == 2
    assert "unrecognized arguments: --layout lazy" in fehler_ausgabe
    assert ausgabe == ""
    assert erzeugte == []
    assert not tmp_path.exists() or not any(tmp_path.rglob("*"))


def test_t81h_cli_defaults_decken_live_lauf_ab():
    parser = _erstelle_parser()
    optionen = vars(parser.parse_args([]))
    assert optionen["max_klicks"] == 40
    assert optionen["timeout"] == 180.0

    hilfe = parser.format_help()
    assert "(Standard: 40)" in hilfe
    assert "(Standard: 180)" in hilfe


# --- P15: Schritt-Belege, Schritt-Metadaten und Bot-Erkennung ---------------


def test_t82_lauf_schreibt_schritt_screenshots_und_metadaten(tmp_path):
    zustaende = [_seite(20, "seite1"), _uebersicht_mit_treffer(extra=30)]
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html=zustaende[0],
        seiten={ARTIKEL_URL: _abruf(ARTIKEL_URL, ARTIKEL_HTML)},
        klick_handler=_klick_kette(zustaende),
        warte_auf_handler=lambda browser, ausdruck, timeout: True,
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 0
    roh = tmp_path / ROH
    assert (roh / "uebersicht_hydration.png").read_bytes() == PNG
    assert (roh / "uebersicht_seite_1.png").read_bytes() == PNG
    assert (roh / "artikel.png").read_bytes() == PNG
    assert (roh / "tagesvorschau_artikel.png").read_bytes() == PNG
    assert f"beleg_uebersicht_hydration={ROH}/uebersicht_hydration.png" in ausgabe
    assert f"beleg_uebersicht_seite_1={ROH}/uebersicht_seite_1.png" in ausgabe
    assert f"beleg_tagesvorschau_artikel={ROH}/tagesvorschau_artikel.png" in ausgabe

    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    for name in (
        "uebersicht_hydration.png",
        "uebersicht_seite_1.png",
        "tagesvorschau_artikel.png",
    ):
        assert f"{ROH}/{name}" in daten["belege"]

    roh_json = (roh / "uebersicht_klicks.json").read_text(encoding="utf-8")
    schritte = json.loads(roh_json)["schritte"]
    assert [s["schritt"] for s in schritte] == ["hydration", "seite_1", "artikel"]
    for schritt in schritte:
        assert set(schritt) >= {
            "schritt",
            "titel",
            "url",
            "text_auszug",
            "screenshot",
        }
        assert schritt["screenshot"].startswith(f"{ROH}/")
        assert len(schritt["text_auszug"]) <= 300
    assert schritte[0]["url"] == UEBERSICHT_URL
    assert schritte[-1]["url"] == ARTIKEL_URL
    assert "<html" not in roh_json
    assert "<main>" not in roh_json
    assert len(roh_json) < 5000
    assert len(erzeugte[0].screenshot_html_aufrufe) == 3
    assert erzeugte[0].screenshot_aufrufe == 1


def test_t83_cloudflare_blockade_schreibt_extra_beleg_und_bot_hinweis(tmp_path):
    html = (
        "<html><head><title>Just a moment...</title></head>"
        "<body><main>Cloudflare prüft die Verbindung</main></body></html>"
    )
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(erzeugte, html=html)

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 3
    assert "fehler_code=cloudflare_marker" in ausgabe
    roh = tmp_path / ROH
    assert (roh / "blockade_uebersicht.png").read_bytes() == PNG
    assert (roh / "blockade_cloudflare_2026-12-16.png").read_bytes() == PNG
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert f"{ROH}/blockade_cloudflare_2026-12-16.png" in daten["belege"]

    schritte = json.loads(
        (roh / "uebersicht_klicks.json").read_text(encoding="utf-8")
    )["schritte"]
    assert [s["schritt"] for s in schritte] == ["blockade"]
    assert schritte[0]["titel"] == "Just a moment..."
    assert schritte[0]["bot_hinweis"] == "cloudflare_marker"
    assert schritte[0]["blockiert"] is True
    assert schritte[0]["screenshot"] == (
        f"{ROH}/blockade_cloudflare_2026-12-16.png"
    )


def test_t84_schritt_screenshot_fehler_dokumentiert_aber_kein_abbruch(tmp_path):
    erzeugte: list[FakePagingBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        html=_uebersicht_mit_treffer(),
        seiten={ARTIKEL_URL: _abruf(ARTIKEL_URL, ARTIKEL_HTML)},
        schritt_screenshot_fehler=AbrufFehler("moli nicht verfügbar"),
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 0
    assert "status=erfolg" in ausgabe
    roh = tmp_path / ROH
    assert not (roh / "uebersicht_hydration.png").exists()
    assert (roh / "tagesvorschau_artikel.png").read_bytes() == PNG
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["fehler"] is None
    assert daten["fehler_code"] is None
    schritte = json.loads(
        (roh / "uebersicht_klicks.json").read_text(encoding="utf-8")
    )["schritte"]
    assert [s["schritt"] for s in schritte] == ["hydration", "artikel"]
    for schritt in schritte:
        assert schritt["screenshot"] is None
        assert "moli nicht verfügbar" in schritt["screenshot_fehler"]
        assert "moli nicht verfügbar" in schritt["hinweis"]
