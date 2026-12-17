"""Tests der echten Moli-Browser-Anbindung (A9, P1)."""

import json
from collections import deque
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import AbrufFehler, MoliBrowser, Seitenabruf
from aggregator.moli_browser import (
    MOLI_BIN,
    STANDARD_PROFIL_DIR,
    MoliServeTransport,
)
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL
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
PNG = (FIXTURES / "screenshot_blockade.png").read_bytes()
ROH = Path("daten") / "roh" / "2026-12-16"
LAUFBERICHT = Path("daten") / "laeufe" / "2026-12-16" / "lauf.json"


def _lies(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class _FakeTransport:
    def __init__(
        self,
        seiten: dict[str, tuple[str, str, int]] | None = None,
        screenshot_bytes: bytes = PNG,
        navigiere_fehler: Exception | None = None,
    ) -> None:
        self._seiten = dict(seiten or {})
        self._screenshot_bytes = screenshot_bytes
        self._navigiere_fehler = navigiere_fehler
        self.gestartet = 0
        self.beendet = 0
        self.navigiert: list[str] = []
        self.screenshot_aufrufe = 0

    def starte(self) -> None:
        self.gestartet += 1

    def navigiere(self, url: str) -> tuple[str, str, int]:
        self.navigiert.append(url)
        if self._navigiere_fehler is not None:
            raise self._navigiere_fehler
        if url not in self._seiten:
            raise AbrufFehler(f"Keine Testseite für {url}")
        return self._seiten[url]

    def screenshot(self) -> bytes:
        self.screenshot_aufrufe += 1
        return self._screenshot_bytes

    def beende(self) -> None:
        self.beendet += 1


class _FakeProzess:
    def __init__(self) -> None:
        self.laeuft = True
        self.terminate_aufrufe = 0
        self.kill_aufrufe = 0
        self.wait_aufrufe = 0

    def poll(self):
        return None if self.laeuft else 0

    def terminate(self) -> None:
        self.terminate_aufrufe += 1
        self.laeuft = False

    def wait(self, timeout=None) -> int:
        self.wait_aufrufe += 1
        return 0

    def kill(self) -> None:
        self.kill_aufrufe += 1
        self.laeuft = False


class _FakeWebSocket:
    def __init__(self) -> None:
        self.gesendet: list[dict] = []
        self.geschlossen = False
        self.timeout = None
        self._antworten: deque[str] = deque()

    def send(self, text: str) -> None:
        nachricht = json.loads(text)
        self.gesendet.append(nachricht)
        ergebnis = {}
        if nachricht["method"] == "Page.getFrameTree":
            ergebnis = {"frameTree": {"frame": {"id": "main-frame"}}}
        self._antworten.append(
            json.dumps({"id": nachricht["id"], "result": ergebnis})
        )

    def recv(self) -> str:
        if not self._antworten:
            raise AssertionError("Keine WebSocket-Antwort vorbereitet")
        return self._antworten.popleft()

    def settimeout(self, wert) -> None:
        self.timeout = wert

    def close(self) -> None:
        self.geschlossen = True


class _SteigendeUhr:
    def __init__(self, schritt_sekunden: float = 0.25) -> None:
        self._jetzt = FESTE_ZEIT
        self._schritt = timedelta(seconds=schritt_sekunden)

    def __call__(self) -> datetime:
        aktuell = self._jetzt
        self._jetzt += self._schritt
        return aktuell


def _verbotener_http(aufrufe: list[str]):
    def verboten(url, *args, **kwargs):
        aufrufe.append(str(url))
        raise AssertionError(f"Direkter HTTP-Aufruf an {url} ist verboten")

    return verboten


def test_t21_moli_browser_nutzt_standard_bin_und_startet_transport_einmal():
    url = "https://example.test/seite"
    finale_url = "https://example.test/seite/final"
    transport = _FakeTransport({url: (finale_url, "<html>ok</html>", 200)})
    browser = MoliBrowser(transport=transport, uhr=FIXE_UHR)

    assert MOLI_BIN == Path("/root/.local/bin/moli")
    assert browser.moli_bin == MOLI_BIN
    assert browser.profile_dir == STANDARD_PROFIL_DIR
    standard_browser = MoliBrowser(uhr=FIXE_UHR)
    assert standard_browser.moli_bin == MOLI_BIN
    assert isinstance(standard_browser.transport, MoliServeTransport)
    assert standard_browser.transport.moli_bin == MOLI_BIN
    standard_browser.schliesse()

    abruf = browser.lade(url)

    assert abruf == Seitenabruf(
        url=finale_url,
        html="<html>ok</html>",
        status_code=200,
        abgerufen_am=FESTE_ZEIT,
    )
    assert abruf.abgerufen_am.tzinfo is not None
    assert getattr(abruf.abgerufen_am.tzinfo, "key", None) == "Europe/Berlin"
    assert transport.gestartet == 1
    assert transport.navigiert == [url]


def test_t22_mehrere_seitenabrufe_teilen_sich_eine_transport_session(monkeypatch):
    url1 = "https://example.test/eins"
    url2 = "https://example.test/zwei"
    transport = _FakeTransport(
        {
            url1: ("https://example.test/eins/final", "<html>eins</html>", 200),
            url2: ("https://example.test/zwei/final", "<html>zwei</html>", 201),
        }
    )
    aufrufe: list[str] = []
    monkeypatch.setattr(
        "urllib.request.urlopen", _verbotener_http(aufrufe)
    )
    browser = MoliBrowser(transport=transport, uhr=FIXE_UHR)

    abruf1 = browser.lade(url1)
    abruf2 = browser.lade(url2)

    assert abruf1.url == "https://example.test/eins/final"
    assert abruf1.html == "<html>eins</html>"
    assert abruf1.status_code == 200
    assert abruf2.url == "https://example.test/zwei/final"
    assert abruf2.html == "<html>zwei</html>"
    assert abruf2.status_code == 201
    assert transport.gestartet == 1
    assert transport.navigiert == [url1, url2]
    assert aufrufe == []


def test_t23_screenshot_und_idempotenter_abschluss(tmp_path):
    profil = tmp_path / "profil"
    transport = _FakeTransport(screenshot_bytes=PNG)
    browser = MoliBrowser(
        transport=transport, profile_dir=profil, uhr=FIXE_UHR
    )

    assert browser.screenshot() == PNG
    assert transport.gestartet == 1
    assert transport.screenshot_aufrufe == 1

    browser.schliesse()
    browser.schliesse()

    assert transport.beendet == 1
    assert browser.profile_dir == profil


def test_t24_fehlender_moli_binary_bricht_ohne_http_fallback_ab(tmp_path, monkeypatch):
    aufrufe: list[str] = []
    monkeypatch.setattr("urllib.request.urlopen", _verbotener_http(aufrufe))
    transport = MoliServeTransport(
        moli_bin=MOLI_BIN,
        profile_dir=tmp_path / "profil",
        timeout=1.0,
        prozess_start=lambda args: (_ for _ in ()).throw(
            FileNotFoundError("kein moli unter diesem Pfad")
        ),
        http_get=lambda url, timeout: pytest.fail(
            "Statusabfrage darf ohne Prozess nicht laufen"
        ),
        ws_connect=lambda url, timeout: pytest.fail(
            "WebSocket darf ohne Prozess nicht verbunden werden"
        ),
        uhr=FIXE_UHR,
    )
    browser = MoliBrowser(
        transport=transport, moli_bin=MOLI_BIN, uhr=FIXE_UHR
    )

    with pytest.raises(AbrufFehler) as fehler:
        browser.lade("https://example.test/seite")

    meldung = str(fehler.value)
    assert "/root/.local/bin/moli" in meldung or "moli serve" in meldung
    assert "https://example.test/seite" in meldung
    assert aufrufe == []
    browser.schliesse()


def test_t24_status_timeout_bricht_ab_und_beendet_prozess(tmp_path, monkeypatch):
    aufrufe: list[str] = []
    monkeypatch.setattr("urllib.request.urlopen", _verbotener_http(aufrufe))
    prozess = _FakeProzess()
    uhr = _SteigendeUhr(schritt_sekunden=0.25)
    transport = MoliServeTransport(
        moli_bin=MOLI_BIN,
        profile_dir=tmp_path / "profil",
        port=9446,
        timeout=1.0,
        prozess_start=lambda args: prozess,
        http_get=lambda url, timeout: json.dumps(
            {"value": {"ready": False, "message": ""}}
        ).encode("utf-8"),
        ws_connect=lambda url, timeout: pytest.fail(
            "WebSocket darf bei Timeout nicht verbunden werden"
        ),
        uhr=uhr,
        poll_intervall=0,
    )
    browser = MoliBrowser(
        transport=transport, moli_bin=MOLI_BIN, uhr=uhr
    )

    with pytest.raises(AbrufFehler) as fehler:
        browser.lade("https://example.test/seite")

    meldung = str(fehler.value)
    assert "moli serve" in meldung or "/root/.local/bin/moli" in meldung
    assert prozess.terminate_aufrufe == 1
    assert aufrufe == []
    browser.schliesse()
    assert prozess.terminate_aufrufe == 1


@pytest.mark.parametrize(
    "ursache",
    [TimeoutError("Zeitüberschreitung"), RuntimeError("CDP-Fehler")],
)
def test_t25_navigationsfehler_wird_zu_abruffehler(ursache):
    transport = _FakeTransport(navigiere_fehler=ursache)
    browser = MoliBrowser(transport=transport, uhr=FIXE_UHR)

    with pytest.raises(AbrufFehler) as fehler:
        browser.lade("https://example.test/fehler")

    assert "https://example.test/fehler" in str(fehler.value)
    browser.schliesse()
    assert transport.beendet == 1


def test_t26_moli_serve_transport_bildet_argumente_und_wartet_auf_status(tmp_path):
    profil = tmp_path / "profil"
    prozess = _FakeProzess()
    gestartete_prozesse: list[list[str]] = []
    status_antworten = deque(
        [
            json.dumps({"value": {"ready": False, "message": ""}}).encode("utf-8"),
            json.dumps({"value": {"ready": True, "message": ""}}).encode("utf-8"),
        ]
    )
    http_aufrufe: list[str] = []

    def fake_http_get(url: str, timeout: float) -> bytes:
        http_aufrufe.append(url)
        if url.endswith("/status"):
            return status_antworten.popleft()
        if url.endswith("/json/list"):
            return json.dumps(
                [
                    {
                        "type": "page",
                        "url": "about:blank",
                        "webSocketDebuggerUrl": (
                            "ws://127.0.0.1:9444/devtools/page/abc"
                        ),
                    }
                ]
            ).encode("utf-8")
        raise AssertionError(f"Unerwarteter HTTP-Aufruf: {url}")

    ws = _FakeWebSocket()
    ws_aufrufe: list[tuple[str, float]] = []

    def fake_ws_connect(url: str, timeout: float):
        ws_aufrufe.append((url, timeout))
        return ws

    def fake_prozess_start(args: list[str]):
        gestartete_prozesse.append(args)
        return prozess

    transport = MoliServeTransport(
        moli_bin=MOLI_BIN,
        profile_dir=profil,
        host="127.0.0.1",
        port=9444,
        timeout=5.0,
        prozess_start=fake_prozess_start,
        ws_connect=fake_ws_connect,
        http_get=fake_http_get,
        uhr=FIXE_UHR,
        poll_intervall=0,
    )

    transport.starte()

    assert gestartete_prozesse == [
        [
            str(MOLI_BIN),
            "serve",
            "--lazy",
            "--host",
            "127.0.0.1",
            "--port",
            "9444",
            "--profile-dir",
            str(profil),
        ]
    ]
    status_aufrufe = [url for url in http_aufrufe if url.endswith("/status")]
    assert len(status_aufrufe) == 2
    assert http_aufrufe[-1] == "http://127.0.0.1:9444/json/list"
    assert ws_aufrufe == [("ws://127.0.0.1:9444/devtools/page/abc", 5.0)]
    methoden = [nachricht["method"] for nachricht in ws.gesendet]
    assert methoden[:2] == ["Page.enable", "Network.enable"]
    assert "Page.getFrameTree" in methoden

    transport.beende()
    assert prozess.terminate_aufrufe == 1
    assert ws.geschlossen is True


def test_t26_moli_serve_transport_beendet_prozess_bei_status_timeout(tmp_path):
    profil = tmp_path / "profil"
    prozess = _FakeProzess()
    http_aufrufe: list[str] = []
    transport = MoliServeTransport(
        moli_bin=MOLI_BIN,
        profile_dir=profil,
        host="127.0.0.1",
        port=9445,
        timeout=1.0,
        prozess_start=lambda args: prozess,
        http_get=lambda url, timeout: (
            http_aufrufe.append(url)
            or json.dumps({"value": {"ready": False, "message": ""}}).encode(
                "utf-8"
            )
        ),
        ws_connect=lambda url, timeout: pytest.fail(
            "WebSocket darf bei Timeout nicht verbunden werden"
        ),
        uhr=_SteigendeUhr(schritt_sekunden=0.25),
        poll_intervall=0,
    )

    with pytest.raises(AbrufFehler) as fehler:
        transport.starte()

    assert "moli serve" in str(fehler.value)
    assert len(http_aufrufe) >= 1
    assert prozess.terminate_aufrufe == 1
    transport.beende()
    assert prozess.terminate_aufrufe == 1


def test_t31_blockade_der_uebersicht_ueber_moli_browser_pfad(tmp_path):
    blockade_html = _lies("blockade_cloudflare.html")
    transport = _FakeTransport(
        {UEBERSICHT_URL: (UEBERSICHT_URL, blockade_html, 403)},
        screenshot_bytes=PNG,
    )
    browser = MoliBrowser(
        transport=transport, profile_dir=tmp_path / "profil", uhr=FIXE_UHR
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.bericht.fehler_code in ("http_403", "cloudflare_marker")
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").read_bytes() == blockade_html.encode("utf-8")
    assert (roh / "blockade_uebersicht.png").read_bytes() == PNG
    assert not (roh / "artikel.html").exists()
    assert not (roh / "artikel.txt").exists()
    assert transport.navigiert == [UEBERSICHT_URL]
    assert transport.beendet == 1
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"


def test_t32_blockade_des_artikels_nach_erfolgreicher_uebersicht(tmp_path):
    uebersicht_html = _lies("uebersicht.html")
    blockade_html = _lies("blockade_cloudflare.html")
    transport = _FakeTransport(
        {
            UEBERSICHT_URL: (UEBERSICHT_URL, uebersicht_html, 200),
            ARTIKEL_URL: (ARTIKEL_URL, blockade_html, 403),
        },
        screenshot_bytes=PNG,
    )
    browser = MoliBrowser(
        transport=transport, profile_dir=tmp_path / "profil", uhr=FIXE_UHR
    )

    ergebnis = erfasse_tagesvorschau(
        browser, BEZUGSDATUM, tmp_path, uhr=FIXE_UHR
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.bericht.fehler_code in ("http_403", "cloudflare_marker")
    roh = tmp_path / ROH
    assert (roh / "uebersicht.html").is_file()
    assert (roh / "artikel.html").read_bytes() == blockade_html.encode("utf-8")
    assert (roh / "blockade_artikel.png").read_bytes() == PNG
    assert not (roh / "artikel.txt").exists()
    assert transport.navigiert == [UEBERSICHT_URL, ARTIKEL_URL]
    assert transport.beendet == 1
    daten = json.loads((tmp_path / LAUFBERICHT).read_text(encoding="utf-8"))
    assert daten["status"] == "blockiert"


class _FakeTransportCdp:
    def __init__(self, antworten: list | None = None) -> None:
        self.antworten = deque(antworten or [])
        self.befehle: list[tuple[str, dict, float | None]] = []
        self.geschlossen = False

    def befehl(self, methode: str, params: dict | None = None, timeout=None):
        parameter = dict(params or {})
        self.befehle.append((methode, parameter, timeout))
        if not self.antworten:
            return {}
        antwort = self.antworten.popleft()
        if callable(antwort):
            antwort = antwort(methode, parameter, timeout)
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    def schliessen(self) -> None:
        self.geschlossen = True


def _transport_mit_cdp(
    cdp: _FakeTransportCdp,
    *,
    uhr=FIXE_UHR,
    poll_intervall: float = 0.0,
    timeout: float = 5.0,
) -> MoliServeTransport:
    transport = MoliServeTransport(
        moli_bin=MOLI_BIN,
        profile_dir=STANDARD_PROFIL_DIR,
        timeout=timeout,
        uhr=uhr,
        poll_intervall=poll_intervall,
    )
    transport._cdp = cdp
    transport._gestartet = True
    return transport


def _starte_transport_mit_layout(tmp_path: Path, layout: str | None) -> list[str]:
    profil = tmp_path / f"profil-{layout or 'default'}"
    prozess = _FakeProzess()
    gestartete_prozesse: list[list[str]] = []
    ws = _FakeWebSocket()

    def fake_http_get(url: str, timeout: float) -> bytes:
        if url.endswith("/status"):
            return json.dumps(
                {"value": {"ready": True, "message": ""}}
            ).encode("utf-8")
        if url.endswith("/json/list"):
            return json.dumps(
                [
                    {
                        "type": "page",
                        "url": "about:blank",
                        "webSocketDebuggerUrl": (
                            "ws://127.0.0.1:9540/devtools/page/abc"
                        ),
                    }
                ]
            ).encode("utf-8")
        raise AssertionError(f"Unerwarteter HTTP-Aufruf: {url}")

    def fake_prozess_start(args: list[str]):
        gestartete_prozesse.append(args)
        return prozess

    optionen = {} if layout is None else {"layout": layout}
    transport = MoliServeTransport(
        moli_bin=MOLI_BIN,
        profile_dir=profil,
        host="127.0.0.1",
        port=9540,
        timeout=5.0,
        prozess_start=fake_prozess_start,
        ws_connect=lambda url, timeout: ws,
        http_get=fake_http_get,
        uhr=FIXE_UHR,
        poll_intervall=0,
        **optionen,
    )
    transport.starte()
    transport.beende()
    return gestartete_prozesse[0]


def test_t70_moli_serve_transport_layout_option(tmp_path):
    realtime_argv = _starte_transport_mit_layout(tmp_path, "realtime")
    assert realtime_argv[:3] == [str(MOLI_BIN), "serve", "--realtime"]
    assert "--lazy" not in realtime_argv
    for flag in ("--host", "--port", "--profile-dir"):
        assert flag in realtime_argv

    default_argv = _starte_transport_mit_layout(tmp_path, None)
    assert default_argv[:3] == [str(MOLI_BIN), "serve", "--lazy"]
    assert "--realtime" not in default_argv

    mock_argv = _starte_transport_mit_layout(tmp_path, "mock")
    assert mock_argv[:2] == [str(MOLI_BIN), "serve"]
    assert "--lazy" not in mock_argv
    assert "--realtime" not in mock_argv
    for flag in ("--host", "--port", "--profile-dir"):
        assert flag in mock_argv

    gestartet: list[list[str]] = []
    with pytest.raises((ValueError, AbrufFehler)):
        transport = MoliServeTransport(
            moli_bin=MOLI_BIN,
            profile_dir=tmp_path / "ungueltig",
            layout="x",
            prozess_start=lambda args: gestartet.append(args),
            http_get=lambda url, timeout: pytest.fail(
                "HTTP darf bei ungültigem Layout nicht laufen"
            ),
            ws_connect=lambda url, timeout: pytest.fail(
                "WebSocket darf bei ungültigem Layout nicht laufen"
            ),
            uhr=FIXE_UHR,
        )
        transport.starte()
    assert gestartet == []


def test_t71_js_auswerten_und_html_auslesen():
    cdp = _FakeTransportCdp(
        [
            {"result": {"value": "ok"}},
            {"result": {"value": 42}},
            {"result": {"value": "<html><body>neu</body></html>"}},
            {"exceptionDetails": {"text": "ReferenceError: kaputt"}},
            RuntimeError("cdp weg"),
        ]
    )
    transport = _transport_mit_cdp(cdp, timeout=5.0)

    assert transport.js_auswerten("document.title") == "ok"
    assert transport.js_auswerten("Promise.resolve(42)", timeout=2.5) == 42
    assert transport.html_auslesen() == "<html><body>neu</body></html>"

    with pytest.raises(AbrufFehler):
        transport.js_auswerten("kaputt()")
    with pytest.raises(AbrufFehler):
        transport.js_auswerten("weg()")

    auswertungen = [
        (params, timeout)
        for methode, params, timeout in cdp.befehle
        if methode == "Runtime.evaluate"
    ]
    assert len(auswertungen) == 5
    assert all(
        params.get("returnByValue") is True for params, _timeout in auswertungen
    )
    assert all(
        params.get("awaitPromise") is True for params, _timeout in auswertungen
    )
    assert auswertungen[0][0]["expression"] == "document.title"
    assert auswertungen[0][1] == 5.0
    assert auswertungen[1][0]["expression"] == "Promise.resolve(42)"
    assert auswertungen[1][1] == 2.5
    assert "document.documentElement.outerHTML" in auswertungen[2][0][
        "expression"
    ]


def test_t72_warte_auf_bedingung_pollt_mit_timeout(monkeypatch):
    bedingung = "document.body && document.body.dataset.bereit === '1'"
    cdp_erfolg = _FakeTransportCdp(
        [
            {"result": {"value": False}},
            {"result": {"value": False}},
            {"result": {"value": True}},
        ]
    )
    transport_erfolg = _transport_mit_cdp(
        cdp_erfolg, uhr=FIXE_UHR, timeout=5.0
    )

    assert (
        transport_erfolg.warte_auf_bedingung(
            bedingung, timeout=5.0, poll_intervall=0
        )
        is True
    )
    auswertungen = [
        params
        for methode, params, _timeout in cdp_erfolg.befehle
        if methode == "Runtime.evaluate"
    ]
    assert len(auswertungen) == 3
    assert all(params["expression"] == bedingung for params in auswertungen)

    schlaf_aufrufe: list[float] = []
    monkeypatch.setattr(
        "aggregator.moli_browser.time.sleep",
        lambda sekunden: schlaf_aufrufe.append(sekunden),
    )
    uhr = _SteigendeUhr(schritt_sekunden=0.25)
    cdp_timeout = _FakeTransportCdp(
        [{"result": {"value": False}} for _ in range(50)]
    )
    transport_timeout = _transport_mit_cdp(
        cdp_timeout, uhr=uhr, timeout=1.0
    )

    assert (
        transport_timeout.warte_auf_bedingung(
            bedingung, timeout=1.0, poll_intervall=0.2
        )
        is False
    )
    assert 1 <= len(cdp_timeout.befehle) <= 10
    assert len(schlaf_aufrufe) <= 10
    assert all(0 < sekunden <= 0.2 for sekunden in schlaf_aufrufe)

    cdp_fehler = _FakeTransportCdp([RuntimeError("cdp weg")])
    transport_fehler = _transport_mit_cdp(cdp_fehler, uhr=FIXE_UHR)
    with pytest.raises(AbrufFehler):
        transport_fehler.warte_auf_bedingung(
            bedingung, timeout=1.0, poll_intervall=0
        )


def test_t73_klicke_text_klickt_sichtbaren_aktiven_button_per_maus():
    rechteck = {"x": 10.0, "y": 20.0, "breite": 100.0, "hoehe": 40.0}
    cdp = _FakeTransportCdp([{"result": {"value": rechteck}}])
    transport = _transport_mit_cdp(cdp, timeout=5.0)

    assert transport.klicke_text("  Weitere Finanznachrichten  ") is True

    methoden = [methode for methode, _params, _timeout in cdp.befehle]
    assert methoden == [
        "Runtime.evaluate",
        "Input.dispatchMouseEvent",
        "Input.dispatchMouseEvent",
    ]
    ausdruck = cdp.befehle[0][1]["expression"]
    assert "getBoundingClientRect" in ausdruck
    assert "disabled" in ausdruck
    assert "aria-disabled" in ausdruck
    assert "display" in ausdruck
    assert "visibility" in ausdruck
    assert ".click(" not in ausdruck
    assert json.dumps("weitere finanznachrichten") in ausdruck

    maus_befehle = [
        params
        for methode, params, _timeout in cdp.befehle
        if methode == "Input.dispatchMouseEvent"
    ]
    assert [befehl["type"] for befehl in maus_befehle] == [
        "mousePressed",
        "mouseReleased",
    ]
    for befehl in maus_befehle:
        assert befehl["x"] == 60.0
        assert befehl["y"] == 40.0
        assert befehl["button"] == "left"
        assert befehl["clickCount"] == 1


@pytest.mark.parametrize(
    "antwort",
    [
        None,
        {"x": 10.0, "y": 20.0, "breite": 0.0, "hoehe": 0.0},
        {"x": 10.0, "y": 20.0, "breite": 100.0, "hoehe": 0.0},
    ],
    ids=["fehlend_deaktiviert_unsichtbar", "groesse_0x0", "hoehe_0"],
)
def test_t73_klicke_text_ohne_klick_bei_fehlend_deaktiviert_unsichtbar(
    antwort,
):
    cdp = _FakeTransportCdp([{"result": {"value": antwort}}])
    transport = _transport_mit_cdp(cdp)

    assert transport.klicke_text("Weitere Finanznachrichten") is False

    methoden = [methode for methode, _params, _timeout in cdp.befehle]
    assert methoden == ["Runtime.evaluate"]
    ausdruck = cdp.befehle[0][1]["expression"]
    assert "disabled" in ausdruck
    assert "aria-disabled" in ausdruck
    assert "display" in ausdruck
    assert "visibility" in ausdruck
