"""Moli-Browser-Transport über `moli serve`/CDP (A9, P1)."""

from __future__ import annotations

import base64
import json
import socket
import subprocess
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Protocol

import websocket

MOLI_BIN = Path("/root/.local/bin/moli")
STANDARD_PROFIL_DIR = Path(".browser-profile")
LAYOUT_OPTIONEN = ("lazy", "realtime", "mock")


def _abruffehler_klasse():
    from aggregator.beschaffung import AbrufFehler

    return AbrufFehler


class MoliTransport(Protocol):
    """Transport-Schnittstelle unterhalb von `MoliBrowser`."""

    def starte(self) -> None:
        ...

    def navigiere(self, url: str) -> tuple[str, str, int]:
        ...

    def screenshot(self) -> bytes:
        ...

    def beende(self) -> None:
        ...


class _CdpFehler(RuntimeError):
    """Fehler einer CDP-Kommunikation."""


class _CdpClient:
    """Kleiner CDP-Client über eine WebSocket-Verbindung."""

    def __init__(
        self, ws: object, timeout: float, uhr: Callable[[], datetime]
    ) -> None:
        self.ws = ws
        self.timeout = timeout
        self.uhr = uhr
        self._naechste_id = 0
        self._ereignisse: list[dict] = []
        self._antworten: dict[int, dict] = {}

    @property
    def ereignisse(self) -> list[dict]:
        return self._ereignisse

    def ereignisse_leeren(self) -> None:
        self._ereignisse.clear()

    def schliessen(self) -> None:
        try:
            self.ws.close()
        except Exception:
            pass

    def _empfange(self, deadline: datetime, kontext: str) -> dict:
        while True:
            rest = (deadline - self.uhr()).total_seconds()
            if rest <= 0:
                raise _CdpFehler(f"Timeout beim Warten auf {kontext}")
            if hasattr(self.ws, "settimeout"):
                self.ws.settimeout(max(0.001, rest))
            try:
                roh = self.ws.recv()
            except (websocket.WebSocketTimeoutException, TimeoutError):
                continue
            except Exception as exc:
                raise _CdpFehler(
                    f"CDP-Verbindungsfehler beim Warten auf {kontext}: {exc}"
                ) from exc
            if not roh:
                raise _CdpFehler(
                    f"CDP-Verbindung wurde geschlossen (während {kontext})"
                )
            if isinstance(roh, bytes):
                roh = roh.decode("utf-8")
            try:
                return json.loads(roh)
            except ValueError as exc:
                raise _CdpFehler(
                    f"Ungültige CDP-Nachricht beim Warten auf {kontext}: {exc}"
                ) from exc

    def befehl(
        self,
        methode: str,
        params: dict | None = None,
        timeout: float | None = None,
    ) -> dict:
        self._naechste_id += 1
        befehl_id = self._naechste_id
        nachricht: dict = {"id": befehl_id, "method": methode}
        if params is not None:
            nachricht["params"] = params
        self.ws.send(json.dumps(nachricht))

        deadline = self.uhr() + timedelta(
            seconds=self.timeout if timeout is None else timeout
        )
        while True:
            if befehl_id in self._antworten:
                antwort = self._antworten.pop(befehl_id)
                break
            meldung = self._empfange(deadline, f"Antwort auf {methode}")
            if "id" in meldung:
                if meldung.get("id") == befehl_id:
                    antwort = meldung
                    break
                self._antworten[meldung["id"]] = meldung
            elif "method" in meldung:
                self._ereignisse.append(meldung)
        if "error" in antwort:
            fehler = antwort["error"]
            if isinstance(fehler, dict):
                meldung = fehler.get("message") or str(fehler)
            else:
                meldung = str(fehler)
            raise _CdpFehler(f"CDP-Fehler bei {methode}: {meldung}")
        return antwort.get("result", {})

    def warte_auf_event(self, methode: str, timeout: float | None = None) -> dict:
        for index, ereignis in enumerate(self._ereignisse):
            if ereignis.get("method") == methode:
                return self._ereignisse.pop(index)

        deadline = self.uhr() + timedelta(
            seconds=self.timeout if timeout is None else timeout
        )
        while True:
            meldung = self._empfange(deadline, f"Ereignis {methode}")
            if "method" in meldung:
                if meldung.get("method") == methode:
                    return meldung
                self._ereignisse.append(meldung)
            elif "id" in meldung:
                self._antworten[meldung["id"]] = meldung


def _standard_prozess_start(args: list[str]):
    return subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _standard_http_get(url: str, timeout: float) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as antwort:
        return antwort.read()


def _standard_ws_connect(url: str, timeout: float):
    return websocket.create_connection(url, timeout=timeout)


def _freier_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


class MoliServeTransport:
    """Steuert `moli serve` über lokale HTTP-Endpunkte und CDP."""

    def __init__(
        self,
        moli_bin: Path | str = MOLI_BIN,
        profile_dir: Path | str = STANDARD_PROFIL_DIR,
        host: str = "127.0.0.1",
        port: int | None = None,
        timeout: float = 30.0,
        prozess_start: Callable[[list[str]], object] | None = None,
        ws_connect: Callable[[str, float], object] | None = None,
        http_get: Callable[[str, float], bytes] | None = None,
        uhr: Callable[[], datetime] | None = None,
        poll_intervall: float = 0.1,
        layout: str = "lazy",
    ) -> None:
        if layout not in LAYOUT_OPTIONEN:
            raise ValueError(
                f"Ungültiges Layout {layout!r} für moli serve "
                f"(erlaubt: {', '.join(LAYOUT_OPTIONEN)})"
            )
        if uhr is None:
            from aggregator.beschaffung import uhr_jetzt

            uhr = uhr_jetzt
        self.moli_bin = Path(moli_bin)
        self.profile_dir = Path(profile_dir)
        self.host = host
        self.port = port
        self.timeout = timeout
        self.layout = layout
        self._prozess_start = prozess_start or _standard_prozess_start
        self._ws_connect = ws_connect or _standard_ws_connect
        self._http_get = http_get or _standard_http_get
        self._uhr = uhr
        self._poll_intervall = poll_intervall
        self._prozess: object | None = None
        self._cdp: _CdpClient | None = None
        self._haupt_frame_id: str | None = None
        self._gestartet = False

    def starte(self) -> None:
        if self._gestartet:
            return
        AbrufFehler = _abruffehler_klasse()
        try:
            self._starte_prozess()
            self._warte_auf_bereitschaft()
            self._verbinde_cdp()
        except AbrufFehler:
            self.beende()
            raise
        except Exception as exc:
            self.beende()
            raise AbrufFehler(
                f"moli serve konnte nicht gestartet werden ({self.moli_bin}): {exc}"
            ) from exc
        self._gestartet = True

    def _starte_prozess(self) -> None:
        if self.port is None:
            self.port = _freier_port(self.host)
        args = [str(self.moli_bin), "serve"]
        if self.layout == "lazy":
            args.append("--lazy")
        elif self.layout == "realtime":
            args.append("--realtime")
        args.extend(
            [
                "--host",
                self.host,
                "--port",
                str(self.port),
                "--profile-dir",
                str(self.profile_dir),
            ]
        )
        self._prozess = self._prozess_start(args)

    def _prozess_laueft(self) -> bool:
        if self._prozess is None:
            return False
        poll = getattr(self._prozess, "poll", None)
        if poll is None:
            return True
        return poll() is None

    def _ist_bereit(self, roh: bytes) -> bool:
        try:
            daten = json.loads(roh.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return False
        if not isinstance(daten, dict):
            return False
        wert = daten.get("value")
        if isinstance(wert, dict):
            daten = wert
        return daten.get("ready") is True

    def _warte_auf_bereitschaft(self) -> None:
        AbrufFehler = _abruffehler_klasse()
        status_url = f"http://{self.host}:{self.port}/status"
        deadline = self._uhr() + timedelta(seconds=self.timeout)
        letzter_fehler: object = None

        while True:
            rest = (deadline - self._uhr()).total_seconds()
            if rest <= 0:
                hinweis = f" (letzter Fehler: {letzter_fehler})" if letzter_fehler else ""
                raise AbrufFehler(
                    f"moli serve unter {status_url} wurde nicht rechtzeitig bereit"
                    f"{hinweis}"
                )
            try:
                roh = self._http_get(status_url, min(self.timeout, rest))
                if self._ist_bereit(roh):
                    return
                letzter_fehler = None
            except (OSError, ValueError) as exc:
                letzter_fehler = exc
            if not self._prozess_laueft():
                poll = getattr(self._prozess, "poll", None)
                exit_code = poll() if poll is not None else None
                raise AbrufFehler(
                    f"moli serve wurde vorzeitig beendet (Exit-Code {exit_code})"
                )
            if self._uhr() >= deadline:
                hinweis = f" (letzter Fehler: {letzter_fehler})" if letzter_fehler else ""
                raise AbrufFehler(
                    f"moli serve unter {status_url} wurde nicht rechtzeitig bereit"
                    f"{hinweis}"
                )
            if self._poll_intervall > 0:
                time.sleep(self._poll_intervall)

    def _verbinde_cdp(self) -> None:
        AbrufFehler = _abruffehler_klasse()
        json_url = f"http://{self.host}:{self.port}/json/list"
        roh = self._http_get(json_url, self.timeout)
        try:
            ziele = json.loads(roh.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise AbrufFehler(
                f"moli serve lieferte keine gültige Target-Liste unter {json_url}: {exc}"
            ) from exc
        if not isinstance(ziele, list):
            raise AbrufFehler(
                f"moli serve lieferte keine Target-Liste unter {json_url}"
            )
        ziel = next(
            (
                eintrag
                for eintrag in ziele
                if isinstance(eintrag, dict)
                and eintrag.get("type") == "page"
                and eintrag.get("webSocketDebuggerUrl")
            ),
            None,
        )
        if ziel is None:
            raise AbrufFehler(
                f"moli serve lieferte kein Page-Target mit WebSocket-URL unter {json_url}"
            )

        ws_url = str(ziel["webSocketDebuggerUrl"])
        try:
            ws = self._ws_connect(ws_url, self.timeout)
        except Exception as exc:
            raise AbrufFehler(
                f"CDP-WebSocket zu moli serve konnte nicht verbunden werden"
                f" ({ws_url}): {exc}"
            ) from exc
        self._cdp = _CdpClient(ws=ws, timeout=self.timeout, uhr=self._uhr)
        try:
            self._cdp.befehl("Page.enable")
            self._cdp.befehl("Network.enable")
            antwort = self._cdp.befehl("Page.getFrameTree")
        except Exception as exc:
            raise AbrufFehler(
                f"CDP-Initialisierung von moli serve fehlgeschlagen: {exc}"
            ) from exc
        frame_tree = antwort.get("frameTree", {})
        frame = frame_tree.get("frame", {}) if isinstance(frame_tree, dict) else {}
        if isinstance(frame, dict):
            self._haupt_frame_id = frame.get("id")

    def _cdp_verbindung(self) -> _CdpClient:
        if not self._gestartet or self._cdp is None:
            raise _abruffehler_klasse()("moli serve ist nicht gestartet")
        return self._cdp

    def _letzte_dokument_antwort(
        self, cdp: _CdpClient, fallback_url: str
    ) -> tuple[str, int] | None:
        treffer: tuple[str, int] | None = None
        for ereignis in cdp.ereignisse:
            if ereignis.get("method") != "Network.responseReceived":
                continue
            params = ereignis.get("params", {})
            if params.get("type") != "Document":
                continue
            frame_id = params.get("frameId")
            if self._haupt_frame_id is not None and frame_id != self._haupt_frame_id:
                continue
            antwort = params.get("response", {})
            status = antwort.get("status")
            if isinstance(status, (int, float)):
                treffer = (
                    str(antwort.get("url") or fallback_url),
                    int(status),
                )
        return treffer

    def _evaluiere(self, cdp: _CdpClient, ausdruck: str):
        antwort = cdp.befehl(
            "Runtime.evaluate",
            {"expression": ausdruck, "returnByValue": True},
            timeout=self.timeout,
        )
        if "exceptionDetails" in antwort:
            raise _CdpFehler(
                f"Runtime.evaluate meldete einen Fehler: {antwort['exceptionDetails']}"
            )
        return antwort.get("result", {}).get("value")

    def navigiere(self, url: str) -> tuple[str, str, int]:
        AbrufFehler = _abruffehler_klasse()
        cdp = self._cdp_verbindung()
        try:
            cdp.ereignisse_leeren()
            antwort = cdp.befehl("Page.navigate", {"url": url}, timeout=self.timeout)
            fehler_text = antwort.get("errorText")
            if fehler_text:
                raise AbrufFehler(
                    f"Navigation zu {url} fehlgeschlagen: {fehler_text}"
                )
            cdp.warte_auf_event("Page.loadEventFired", timeout=self.timeout)

            dokument = self._letzte_dokument_antwort(cdp, url)
            if dokument is None:
                raise AbrufFehler(
                    f"Navigation zu {url} fehlgeschlagen: kein HTTP-Status empfangen"
                )
            finale_url, status_code = dokument

            html = self._evaluiere(
                cdp,
                "document.documentElement ? document.documentElement.outerHTML : ''",
            )
            if html is None:
                html = ""
            aktuelle_url = self._evaluiere(cdp, "location.href")
            if not aktuelle_url:
                aktuelle_url = finale_url
            return str(aktuelle_url), str(html), status_code
        except AbrufFehler:
            raise
        except Exception as exc:
            raise AbrufFehler(
                f"Navigation zu {url} fehlgeschlagen: {exc}"
            ) from exc

    def js_auswerten(
        self, ausdruck: str, timeout: float | None = None
    ) -> object:
        AbrufFehler = _abruffehler_klasse()
        cdp = self._cdp_verbindung()
        befehl_timeout = self.timeout if timeout is None else timeout
        try:
            antwort = cdp.befehl(
                "Runtime.evaluate",
                {
                    "expression": ausdruck,
                    "returnByValue": True,
                    "awaitPromise": True,
                },
                timeout=befehl_timeout,
            )
        except AbrufFehler:
            raise
        except Exception as exc:
            raise AbrufFehler(
                f"JavaScript-Auswertung fehlgeschlagen: {exc}"
            ) from exc
        if "exceptionDetails" in antwort:
            raise AbrufFehler(
                "JavaScript-Auswertung meldete einen Fehler: "
                f"{antwort['exceptionDetails']}"
            )
        ergebnis = antwort.get("result", {})
        if not isinstance(ergebnis, dict):
            return None
        return ergebnis.get("value")

    def html_auslesen(self) -> str:
        wert = self.js_auswerten("document.documentElement.outerHTML")
        if wert is None:
            return ""
        return str(wert)

    def warte_auf_bedingung(
        self,
        ausdruck: str,
        timeout: float | None = None,
        poll_intervall: float | None = None,
    ) -> bool:
        gesamt_timeout = self.timeout if timeout is None else timeout
        intervall = (
            self._poll_intervall if poll_intervall is None else poll_intervall
        )
        deadline = self._uhr() + timedelta(seconds=gesamt_timeout)
        while True:
            rest = (deadline - self._uhr()).total_seconds()
            if rest <= 0:
                return False
            if self.js_auswerten(ausdruck, timeout=rest):
                return True
            rest = (deadline - self._uhr()).total_seconds()
            if rest <= 0:
                return False
            if intervall > 0:
                time.sleep(min(intervall, rest))

    @staticmethod
    def _normalisiere_text(text: str) -> str:
        return " ".join(str(text or "").split()).lower()

    def klicke_text(
        self, text: str, timeout: float | None = None
    ) -> bool:
        AbrufFehler = _abruffehler_klasse()
        ziel = json.dumps(self._normalisiere_text(text))
        ausdruck = (
            "(function(){"
            f"var ziel={ziel};"
            "function normalisiere(wert){"
            "return String(wert==null?'':wert)"
            ".replace(/\\s+/g,' ').trim().toLowerCase();"
            "}"
            "var kandidaten=document.querySelectorAll("
            "'button, a, [role=\"button\"], [role=\"link\"], "
            "input[type=\"button\"], input[type=\"submit\"]');"
            "for(var i=0;i<kandidaten.length;i++){"
            "var el=kandidaten[i];"
            "var text=normalisiere("
            "el.innerText!==undefined?el.innerText:el.textContent);"
            "if(text!==ziel)continue;"
            "if(el.disabled===true"
            "||el.getAttribute('aria-disabled')==='true')continue;"
            "if(el.hidden===true)continue;"
            "var style=window.getComputedStyle"
            "?window.getComputedStyle(el):null;"
            "if(style&&(style.display==='none'"
            "||style.visibility==='hidden'"
            "||style.visibility==='collapse'))continue;"
            "var rect=el.getBoundingClientRect();"
            "if(!rect||rect.width<=0||rect.height<=0)continue;"
            "return {x:rect.left,y:rect.top,"
            "breite:rect.width,hoehe:rect.height};"
            "}"
            "return null;"
            "})()"
        )
        wert = self.js_auswerten(ausdruck, timeout=timeout)
        if not isinstance(wert, dict):
            return False
        try:
            x = float(wert["x"])
            y = float(wert["y"])
            breite = float(wert["breite"])
            hoehe = float(wert["hoehe"])
        except (KeyError, TypeError, ValueError):
            return False
        if breite <= 0 or hoehe <= 0:
            return False
        mitte_x = x + breite / 2.0
        mitte_y = y + hoehe / 2.0
        cdp = self._cdp_verbindung()
        befehl_timeout = self.timeout if timeout is None else timeout
        try:
            cdp.befehl(
                "Input.dispatchMouseEvent",
                {
                    "type": "mousePressed",
                    "x": mitte_x,
                    "y": mitte_y,
                    "button": "left",
                    "buttons": 1,
                    "clickCount": 1,
                },
                timeout=befehl_timeout,
            )
            cdp.befehl(
                "Input.dispatchMouseEvent",
                {
                    "type": "mouseReleased",
                    "x": mitte_x,
                    "y": mitte_y,
                    "button": "left",
                    "buttons": 0,
                    "clickCount": 1,
                },
                timeout=befehl_timeout,
            )
        except AbrufFehler:
            raise
        except Exception as exc:
            raise AbrufFehler(
                f"Text-Klick auf {text!r} fehlgeschlagen: {exc}"
            ) from exc
        return True

    def screenshot(self) -> bytes:
        AbrufFehler = _abruffehler_klasse()
        cdp = self._cdp_verbindung()
        try:
            antwort = cdp.befehl(
                "Page.captureScreenshot",
                {"format": "png"},
                timeout=self.timeout,
            )
            daten = antwort.get("data")
            if not daten:
                raise AbrufFehler("moli serve lieferte keinen Screenshot")
            return base64.b64decode(daten)
        except AbrufFehler:
            raise
        except Exception as exc:
            raise AbrufFehler(
                f"Screenshot über moli serve fehlgeschlagen: {exc}"
            ) from exc

    def beende(self) -> None:
        if self._cdp is not None:
            self._cdp.schliessen()
            self._cdp = None
        self._haupt_frame_id = None
        prozess = self._prozess
        self._prozess = None
        if prozess is not None:
            try:
                poll = getattr(prozess, "poll", None)
                if poll is not None and poll() is not None:
                    pass
                else:
                    prozess.terminate()
                    try:
                        prozess.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        prozess.kill()
                        try:
                            prozess.wait(timeout=2.0)
                        except Exception:
                            pass
            except Exception:
                pass
        self._gestartet = False
