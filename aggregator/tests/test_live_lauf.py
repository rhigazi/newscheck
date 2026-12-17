"""Tests für den Live-Einstieg der Tagesvorschau-Erfassung (A9, P3)."""

import io
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from aggregator.beschaffung import (
    AbrufFehler,
    FixtureBrowser,
    Seitenabruf,
)
from aggregator.live_lauf import haupt
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL

FIXTURES = Path(__file__).parent / "fixtures" / "boerse_stuttgart"
BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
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


class FakeMoliBrowser(FixtureBrowser):
    """Ersetzt `MoliBrowser` im Live-Einstieg und merkt sich die Optionen."""

    def __init__(
        self,
        *,
        uebersicht_html: str = "",
        artikel_html: str | None = None,
        uebersicht_status: int = 200,
        artikel_status: int = 200,
        screenshot_bytes: bytes | None = None,
        lade_fehler: Exception | dict[str, Exception] | None = None,
        uebersicht_url: str = UEBERSICHT_URL,
        **optionen,
    ) -> None:
        seiten = {
            uebersicht_url: _abruf(
                uebersicht_url, uebersicht_html, status_code=uebersicht_status
            )
        }
        if artikel_html is not None:
            seiten[ARTIKEL_URL] = _abruf(
                ARTIKEL_URL, artikel_html, status_code=artikel_status
            )
        super().__init__(
            seiten,
            screenshot_bytes=screenshot_bytes,
            lade_fehler=lade_fehler,
        )
        self.optionen = optionen


def _fabrik(erzeugte: list[FakeMoliBrowser], **konfiguration):
    def browser_fabrik(**optionen) -> FakeMoliBrowser:
        browser = FakeMoliBrowser(**konfiguration, **optionen)
        erzeugte.append(browser)
        return browser

    return browser_fabrik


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


def test_t28_live_einstieg_fuehrt_a1_ablauf_aus_und_legt_belege_an(tmp_path):
    screenshot_bytes = (FIXTURES / "screenshot_blockade.png").read_bytes()
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        uebersicht_html=_lies("uebersicht.html"),
        artikel_html=_lies("artikel_tagesvorschau.html"),
        screenshot_bytes=screenshot_bytes,
    )

    exit_code, ausgabe, fehler_ausgabe = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 0
    assert fehler_ausgabe == ""
    assert "status=erfolg" in ausgabe
    assert f"artikel_url={ARTIKEL_URL}" in ausgabe
    assert f"laufbericht={LAUFBERICHT.as_posix()}" in ausgabe
    for pfad in (
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/artikel.png",
    ):
        assert pfad in ausgabe

    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").read_bytes() == _lies("uebersicht.html").encode("utf-8")
    assert (roh / "artikel.html").read_bytes() == _lies("artikel_tagesvorschau.html").encode("utf-8")
    assert (roh / "artikel.txt").is_file()
    assert (roh / "artikel.png").read_bytes() == screenshot_bytes

    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "erfolg"
    assert daten["artikel_url"] == ARTIKEL_URL
    assert daten["abgerufen_am"] == "2026-12-16T18:00:00+01:00"
    assert set(daten["belege"]) == {
        "daten/roh/2026-12-16/uebersicht.html",
        "daten/roh/2026-12-16/artikel.html",
        "daten/roh/2026-12-16/artikel.txt",
        "daten/roh/2026-12-16/artikel.png",
    }
    assert len(erzeugte) == 1
    assert erzeugte[0].geschlossen is True


def test_t28b_optionen_und_uebersicht_url_werden_weitergereicht(tmp_path):
    custom_url = urljoin(UEBERSICHT_URL, "/de-de/nachrichten/uebersicht-test/")
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        uebersicht_html=_lies("uebersicht.html"),
        artikel_html=_lies("artikel_tagesvorschau.html"),
        uebersicht_url=custom_url,
    )

    exit_code, _, _ = _aufruf(
        tmp_path,
        fabrik,
        [
            "--datum",
            "2026-12-16",
            "--profil",
            "profil-test",
            "--port",
            "9222",
            "--moli-bin",
            "/tmp/moli-test",
            "--uebersicht-url",
            custom_url,
        ],
    )

    assert exit_code == 0
    assert len(erzeugte) == 1
    optionen = erzeugte[0].optionen
    assert optionen["profile_dir"] == tmp_path / "profil-test"
    assert optionen["port"] == 9222
    assert optionen["moli_bin"] == Path("/tmp/moli-test")
    assert optionen["uhr"] is FIXE_UHR
    assert erzeugte[0].geladene_urls[0] == custom_url
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["quellen_abrufe"][0]["url"] == custom_url


def test_t29_default_bezugsdatum_ist_vortag_in_berlin(tmp_path):
    projekt_root = tmp_path / "default"
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        uebersicht_html=_lies("uebersicht.html"),
        artikel_html=_lies("artikel_tagesvorschau.html"),
    )
    uhr = lambda: datetime(2026, 1, 1, 8, 0, tzinfo=BERLIN)  # noqa: E731

    exit_code, ausgabe, fehler_ausgabe = _aufruf(
        projekt_root, fabrik, [], uhr=uhr
    )

    assert fehler_ausgabe == ""
    assert exit_code == 1
    assert "status=nicht_gefunden" in ausgabe
    assert "laufbericht=daten/laeufe/2025-12-31/lauf.json" in ausgabe
    laufbericht = projekt_root / "daten" / "laeufe" / "2025-12-31" / "lauf.json"
    assert laufbericht.is_file()
    daten = json.loads(laufbericht.read_text(encoding="utf-8"))
    assert daten["bezugsdatum"] == "2025-12-31"
    assert (projekt_root / "daten" / "roh" / "2025-12-31" / "uebersicht.html").is_file()
    assert not (projekt_root / "daten" / "roh" / "2026-12-16").exists()


def test_t29b_explizites_datum_wird_verwendet(tmp_path):
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        uebersicht_html=_lies("uebersicht.html"),
        artikel_html=_lies("artikel_tagesvorschau.html"),
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 0
    assert "laufbericht=daten/laeufe/2026-12-16/lauf.json" in ausgabe
    assert (tmp_path / LAUFBERICHT).is_file()


def test_t29c_ungueltiges_datum_liefert_exit_2_ohne_dateien(tmp_path):
    projekt_root = tmp_path / "ungueltig"
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(erzeugte, uebersicht_html=_lies("uebersicht.html"))

    exit_code, _, fehler_ausgabe = _aufruf(
        projekt_root, fabrik, ["--datum", "ungueltig"]
    )

    assert exit_code == 2
    assert "ungueltig" in fehler_ausgabe
    assert erzeugte == []
    assert not projekt_root.exists() or not any(projekt_root.rglob("*"))


def test_t30_nicht_gefunden_liefert_exit_1_mit_laufbericht(tmp_path):
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        uebersicht_html=_lies("uebersicht_ohne_tagesvorschau.html"),
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 1
    assert "status=nicht_gefunden" in ausgabe
    assert f"laufbericht={LAUFBERICHT.as_posix()}" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "nicht_gefunden"
    assert erzeugte[0].geschlossen is True


def test_t30b_blockiert_liefert_exit_3_mit_blockadebeleg(tmp_path):
    screenshot_bytes = (FIXTURES / "screenshot_blockade.png").read_bytes()
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        uebersicht_html=_lies("blockade_cloudflare.html"),
        uebersicht_status=403,
        screenshot_bytes=screenshot_bytes,
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 3
    assert "status=blockiert" in ausgabe
    assert f"laufbericht={LAUFBERICHT.as_posix()}" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"
    assert daten["fehler_code"] == "http_403"
    assert (tmp_path / ROH / "blockade_uebersicht.png").read_bytes() == screenshot_bytes
    assert erzeugte[0].geschlossen is True


def test_t30c_fehler_liefert_exit_1_mit_fehler_code(tmp_path):
    erzeugte: list[FakeMoliBrowser] = []
    fabrik = _fabrik(
        erzeugte,
        lade_fehler=AbrufFehler("Navigation fehlgeschlagen"),
    )

    exit_code, ausgabe, _ = _aufruf(
        tmp_path, fabrik, ["--datum", "2026-12-16"]
    )

    assert exit_code == 1
    assert "status=fehler" in ausgabe
    assert f"laufbericht={LAUFBERICHT.as_posix()}" in ausgabe
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "abruf_fehler"
    assert erzeugte[0].geschlossen is True
