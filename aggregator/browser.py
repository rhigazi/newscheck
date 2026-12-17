"""Agentischer Browser-Worker mit menschenähnlicher Navigation (A5)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import tempfile
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Iterator, Protocol, Sequence
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")


@dataclass(frozen=True)
class ZeitKonfig:
    """Validierte Grenzen für menschliche Pausen und den Zeitrahmen pro Lauf."""

    aktion_min_s: float = 0.4
    aktion_max_s: float = 1.5
    lesepause_min_s: float = 2.0
    lesepause_max_s: float = 5.0
    obergrenze_s: float = 30.0

    def __post_init__(self) -> None:
        for name in (
            "aktion_min_s",
            "aktion_max_s",
            "lesepause_min_s",
            "lesepause_max_s",
            "obergrenze_s",
        ):
            wert = getattr(self, name)
            if wert < 0:
                raise ValueError(f"{name} darf nicht negativ sein: {wert}")
        if self.aktion_min_s > self.aktion_max_s:
            raise ValueError(
                "aktion_min_s darf nicht größer als aktion_max_s sein"
            )
        if self.lesepause_min_s > self.lesepause_max_s:
            raise ValueError(
                "lesepause_min_s darf nicht größer als lesepause_max_s sein"
            )
        if self.obergrenze_s <= 0:
            raise ValueError("obergrenze_s muss positiv sein")


def _standard_sleep(sekunden: float) -> None:
    time.sleep(sekunden)


class Zeitsteuerung:
    """Reproduzierbare Aktions-/Lesepausen mit injizierbarem RNG, Sleep und Uhr."""

    def __init__(
        self,
        konfig: ZeitKonfig | None = None,
        *,
        rng: random.Random | None = None,
        sleep: Callable[[float], None] | None = None,
        obergrenze_s: float | None = None,
        uhr: Callable[[], float] | None = None,
    ) -> None:
        self._konfig = konfig or ZeitKonfig()
        if obergrenze_s is not None:
            if obergrenze_s <= 0:
                raise ValueError("obergrenze_s muss positiv sein")
            self._konfig = replace(self._konfig, obergrenze_s=float(obergrenze_s))
        self._rng = rng or random.Random()
        self._sleep = sleep or _standard_sleep
        self._uhr = uhr or time.monotonic
        self._verbraucht_s = 0.0

    @property
    def konfig(self) -> ZeitKonfig:
        return self._konfig

    @property
    def rng(self) -> random.Random:
        return self._rng

    @property
    def uhr(self) -> Callable[[], float]:
        return self._uhr

    @property
    def verbraucht_s(self) -> float:
        return self._verbraucht_s

    @property
    def rest_s(self) -> float:
        return max(0.0, self._konfig.obergrenze_s - self._verbraucht_s)

    def starte_neu(self) -> None:
        """Setzt das Zeitbudget für eine neue Navigation zurück (Q2)."""

        self._verbraucht_s = 0.0

    def ziehe_aktionspause(self) -> float:
        return self._rng.uniform(
            self._konfig.aktion_min_s, self._konfig.aktion_max_s
        )

    def ziehe_lesepause(self) -> float:
        return self._rng.uniform(
            self._konfig.lesepause_min_s, self._konfig.lesepause_max_s
        )

    def schlafe(self, sekunden: float) -> float:
        """Schläft höchstens bis zur Obergrenze und liefert die Dauer zurück."""

        if sekunden <= 0:
            return 0.0
        rest = self.rest_s
        if rest <= 0:
            return 0.0
        dauer = min(float(sekunden), rest)
        self._sleep(dauer)
        self._verbraucht_s += dauer
        return dauer

    def aktionspause(self) -> float:
        return self.schlafe(self.ziehe_aktionspause())

    def lesepause(self) -> float:
        return self.schlafe(self.ziehe_lesepause())


@dataclass(frozen=True)
class Rechteck:
    """Sichtbares Element-Rechteck im Browser-Viewport.

    `navigiert=True` markiert ein Element, dessen Klick die Seite wechselt.
    Solche Elemente werden nicht geklickt, damit HTML/URL/Status des
    ausgelesenen Belegs und der danach erstellte Screenshot zur selben Seite
    gehören.
    """

    x: float
    y: float
    breite: float
    hoehe: float
    sichtbar: bool = True
    navigiert: bool = False

    def enthaelt(self, px: float, py: float) -> bool:
        return (
            self.sichtbar
            and self.breite > 0
            and self.hoehe > 0
            and self.x <= px <= self.x + self.breite
            and self.y <= py <= self.y + self.hoehe
        )

    @property
    def mitte(self) -> tuple[float, float]:
        return (self.x + self.breite / 2.0, self.y + self.hoehe / 2.0)


def _normalisiere_rechteck(wert: object) -> Rechteck | None:
    if wert is None:
        return None
    if isinstance(wert, Rechteck):
        return wert
    if isinstance(wert, dict):
        breite = wert.get("breite", wert.get("width", 0.0))
        hoehe = wert.get("hoehe", wert.get("height", 0.0))
        sichtbar = wert.get("sichtbar", wert.get("visible", True))
        navigiert = wert.get("navigiert", wert.get("navigates", False))
        return Rechteck(
            x=float(wert.get("x", 0.0)),
            y=float(wert.get("y", 0.0)),
            breite=float(breite),
            hoehe=float(hoehe),
            sichtbar=bool(sichtbar),
            navigiert=bool(navigiert),
        )
    if isinstance(wert, (tuple, list)) and len(wert) >= 4:
        return Rechteck(
            x=float(wert[0]),
            y=float(wert[1]),
            breite=float(wert[2]),
            hoehe=float(wert[3]),
            sichtbar=bool(wert[4]) if len(wert) > 4 else True,
            navigiert=bool(wert[5]) if len(wert) > 5 else False,
        )
    try:
        return Rechteck(
            x=float(getattr(wert, "x")),
            y=float(getattr(wert, "y")),
            breite=float(getattr(wert, "breite")),
            hoehe=float(getattr(wert, "hoehe")),
            sichtbar=bool(getattr(wert, "sichtbar", True)),
            navigiert=bool(getattr(wert, "navigiert", False)),
        )
    except (AttributeError, TypeError, ValueError):
        return None


class BrowserTransport(Protocol):
    """Injizierbare Transport-Schnittstelle des Browser-Workers (A5-intern)."""

    def starte(self) -> None:
        ...

    def oeffne(self, url: str) -> tuple[str, str, int]:
        ...

    def zurueck(self) -> tuple[str, str, int]:
        ...

    def finde_element(self, selektor: str) -> Rechteck | None:
        ...

    def rad(self, richtung: str, delta_px: int) -> None:
        ...

    def maus_bewegen(self, x: float, y: float) -> None:
        ...

    def hover(self, x: float, y: float) -> None:
        ...

    def klick(self, x: float, y: float) -> None:
        ...

    def screenshot(self) -> bytes:
        ...

    def beende(self) -> None:
        ...


class BrowserFehler(Exception):
    """Start-, Navigations- oder Belegfehler des Browser-Workers."""


class MenschlicheNavigation:
    """Menschenähnliche Navigationsprimitive auf Basis eines BrowserTransports."""

    def __init__(
        self,
        transport: BrowserTransport,
        zeit: Zeitsteuerung | None = None,
        *,
        max_delta_px: int = 120,
        maus_schritte: int = 4,
        rueckwaerts_wahrscheinlichkeit: float = 0.15,
    ) -> None:
        if not 0.0 <= rueckwaerts_wahrscheinlichkeit <= 1.0:
            raise ValueError(
                "rueckwaerts_wahrscheinlichkeit muss zwischen 0 und 1 liegen"
            )
        self.transport = transport
        self.zeit = zeit or Zeitsteuerung()
        self._rng = self.zeit.rng
        self.max_delta_px = max(1, int(max_delta_px))
        self._maus_schritte = max(2, int(maus_schritte))
        self._rueckwaerts_wahrscheinlichkeit = float(
            rueckwaerts_wahrscheinlichkeit
        )
        self._maus_position = (0.0, 0.0)
        self._rueckwaerts_erledigt = False

    def beginne_navigation(self) -> None:
        self._rueckwaerts_erledigt = False

    def schrittweise_scrollen(
        self, richtung: str = "unten", schritte: int = 4
    ) -> list[int]:
        anzahl = max(1, int(schritte))
        minimum = max(1, self.max_delta_px // 2)
        deltas: list[int] = []
        for index in range(anzahl):
            delta = self._rng.randint(minimum, self.max_delta_px)
            self.transport.rad(richtung, delta)
            deltas.append(delta)
            if index < anzahl - 1:
                self.zeit.aktionspause()
        return deltas

    def mausbewegen_zu(self, ziel_x: float, ziel_y: float) -> None:
        start_x, start_y = self._maus_position
        schritte = self._maus_schritte
        for schritt in range(1, schritte):
            anteil = schritt / schritte
            zwischen_x = start_x + (ziel_x - start_x) * anteil
            zwischen_y = start_y + (ziel_y - start_y) * anteil
            self.transport.maus_bewegen(zwischen_x, zwischen_y)
            self.zeit.aktionspause()
        self.transport.maus_bewegen(ziel_x, ziel_y)
        self.transport.hover(ziel_x, ziel_y)
        self.zeit.aktionspause()
        self._maus_position = (ziel_x, ziel_y)

    def klicke_sichtbares_element(self, selektor: str) -> bool:
        """Klickt nur sichtbare, nicht navigierende Elemente.

        Ein Element mit `navigiert=True` würde die Seite wechseln; es bleibt
        unangetastet, damit der anschließende Beleg-Screenshot zur
        ausgelesenen Seite passt.
        """

        rechteck = _normalisiere_rechteck(
            self.transport.finde_element(selektor)
        )
        if (
            rechteck is None
            or not rechteck.sichtbar
            or rechteck.breite <= 0
            or rechteck.hoehe <= 0
            or rechteck.navigiert
        ):
            return False
        ziel_x = rechteck.x + rechteck.breite * self._rng.uniform(0.3, 0.7)
        ziel_y = rechteck.y + rechteck.hoehe * self._rng.uniform(0.3, 0.7)
        self.mausbewegen_zu(ziel_x, ziel_y)
        self.transport.klick(ziel_x, ziel_y)
        return True

    def warten_auf_element(
        self,
        selektor: str,
        timeout_s: float = 10.0,
        intervall_s: float | None = None,
    ) -> bool:
        deadline = self.zeit.uhr() + max(0.0, float(timeout_s))
        versuche = 0
        while True:
            versuche += 1
            rechteck = _normalisiere_rechteck(
                self.transport.finde_element(selektor)
            )
            if (
                rechteck is not None
                and rechteck.sichtbar
                and rechteck.breite > 0
                and rechteck.hoehe > 0
            ):
                return True
            jetzt = self.zeit.uhr()
            rest = deadline - jetzt
            if rest <= 0 or versuche > 1000:
                return False
            if intervall_s is not None:
                pause = min(float(intervall_s), rest)
            else:
                pause = min(self.zeit.ziehe_aktionspause(), rest)
            if pause <= 0:
                return False
            geschlafen = self.zeit.schlafe(pause)
            if geschlafen <= 0:
                return False

    def vielleicht_rueckwaerts(self, verlauf: Sequence[str]) -> bool:
        if self._rueckwaerts_erledigt:
            return False
        if len(verlauf) < 2:
            return False
        if self._rueckwaerts_wahrscheinlichkeit <= 0:
            return False
        if self._rng.random() >= self._rueckwaerts_wahrscheinlichkeit:
            return False
        self._rueckwaerts_erledigt = True
        return True

    def zurueck_navigieren(
        self, verlauf: Sequence[str]
    ) -> tuple[str, str, int] | None:
        """Führt die gewürfelte Rückwärtsbewegung tatsächlich aus (max. 1x)."""

        if not self.vielleicht_rueckwaerts(verlauf):
            return None
        return self.transport.zurueck()


class QuellenSperre:
    """Serielle Sperre je Quelle/Host; unterschiedliche Quellen laufen parallel."""

    def __init__(self) -> None:
        self._locks: dict[str, threading.Lock] = {}
        self._wache = threading.Lock()

    def _lock_fuer(self, quelle: str) -> threading.Lock:
        with self._wache:
            lock = self._locks.get(quelle)
            if lock is None:
                lock = threading.Lock()
                self._locks[quelle] = lock
            return lock

    @contextmanager
    def halte(self, quelle: str) -> Iterator[None]:
        lock = self._lock_fuer(quelle)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()


def quelle_aus_url(url: str) -> str:
    teile = urlsplit(url)
    host = teile.hostname or teile.netloc
    return (host or url).lower()


STANDARD_QUELLEN_SPERRE = QuellenSperre()


def uhr_jetzt() -> datetime:
    return datetime.now(BERLIN)


class BrowserWorker:
    """Kapselt Transport, Zeitsteuerung, Quellen-Sperre und Session-Lebenszyklus."""

    def __init__(
        self,
        transport: BrowserTransport,
        *,
        zeit: Zeitsteuerung | None = None,
        zeitkonfig: ZeitKonfig | None = None,
        projekt_root: Path | str = ".",
        uhr: Callable[[], datetime] | None = None,
        bezugsdatum: date | str | None = None,
        sperre: QuellenSperre | None = None,
        max_delta_px: int = 120,
        rueckwaerts_wahrscheinlichkeit: float = 0.15,
        scroll_schritte: int = 4,
        klick_selektor: str | None = "a",
        profilpfad: Path | str | None = None,
        wait_timeout_s: float = 10.0,
    ) -> None:
        self.transport = transport
        self.zeit = zeit or Zeitsteuerung(zeitkonfig)
        self.navigation = MenschlicheNavigation(
            transport,
            self.zeit,
            max_delta_px=max_delta_px,
            rueckwaerts_wahrscheinlichkeit=rueckwaerts_wahrscheinlichkeit,
        )
        self.projekt_root = Path(projekt_root)
        self._uhr = uhr or uhr_jetzt
        self.bezugsdatum = _validiere_bezugsdatum(bezugsdatum)
        self._sperre = sperre if sperre is not None else STANDARD_QUELLEN_SPERRE
        self.scroll_schritte = scroll_schritte
        self.klick_selektor = klick_selektor
        self.profilpfad = Path(profilpfad) if profilpfad is not None else None
        self.wait_timeout_s = wait_timeout_s
        self._gestartet = False
        self._geschlossen = False
        self._verlauf: list[str] = []

    def _starte(self) -> None:
        if self._geschlossen:
            raise BrowserFehler(
                "BrowserWorker wurde bereits geschlossen; "
                "moli serve wird nicht neu gestartet"
            )
        if self._gestartet:
            return
        try:
            self.transport.starte()
        except Exception as exc:
            self._geschlossen = True
            try:
                self.transport.beende()
            except Exception:
                pass
            raise BrowserFehler(
                f"moli serve konnte nicht gestartet werden: {exc}"
            ) from exc
        self._gestartet = True

    def navigiere_wie_mensch(
        self, url: str, *, erwartete_elemente: Sequence[str] = ()
    ) -> NavigationErgebnis:
        if self._geschlossen:
            raise BrowserFehler(
                f"BrowserWorker wurde bereits geschlossen; "
                f"Navigation zu {url} nicht möglich"
            )
        with self._sperre.halte(quelle_aus_url(url)):
            if self._geschlossen:
                raise BrowserFehler(
                    f"BrowserWorker wurde bereits geschlossen; "
                    f"Navigation zu {url} nicht möglich"
                )
            self.zeit.starte_neu()
            self._starte()
            self.navigation.beginne_navigation()
            try:
                finale_url, html, status_code = self.transport.oeffne(url)
            except Exception as exc:
                self._fatal_aufraeumen()
                raise BrowserFehler(
                    f"Navigation zu {url} fehlgeschlagen: {exc}"
                ) from exc

            abgerufen_am = self._uhr()
            blockade_code = erkenne_blockade(
                status_code=status_code,
                html=html,
                erwartete_elemente=erwartete_elemente,
            )
            wirksame_url = finale_url or url
            self._verlauf.append(wirksame_url)
            if len(self._verlauf) > 20:
                del self._verlauf[:-20]

            if blockade_code is None:
                try:
                    (
                        blockade_code,
                        neue_url,
                        neues_html,
                        neuer_status,
                    ) = self._menschliche_sequenz(erwartete_elemente)
                except Exception as exc:
                    self._fatal_aufraeumen()
                    raise BrowserFehler(
                        f"Navigation zu {url} fehlgeschlagen: {exc}"
                    ) from exc
                if (
                    neue_url is not None
                    and neues_html is not None
                    and neuer_status is not None
                ):
                    wirksame_url = neue_url or url
                    html = neues_html
                    status_code = neuer_status
                    abgerufen_am = self._uhr()

            screenshot: bytes | None = None
            screenshot_fehler = False
            hinweis: str | None = None
            try:
                screenshot = self.transport.screenshot()
            except Exception as exc:
                screenshot_fehler = True
                hinweis = f"Screenshot nicht verfügbar: {exc}"

            status = "blockiert" if blockade_code else "erfolg"
            beleg = schreibe_belege(
                self.projekt_root,
                url=wirksame_url,
                html=html,
                status_code=status_code,
                status=status,
                screenshot=screenshot,
                abgerufen_am=abgerufen_am,
                fehler_code=blockade_code,
                hinweis=hinweis,
                bezugsdatum=self.bezugsdatum,
            )
            return NavigationErgebnis(
                status=status,
                url=wirksame_url,
                status_code=status_code,
                fehler_code=blockade_code,
                hinweis=hinweis,
                beleg=beleg,
                screenshot_fehler=screenshot_fehler,
            )

    def _menschliche_sequenz(
        self, erwartete_elemente: Sequence[str]
    ) -> tuple[str | None, str | None, str | None, int | None]:
        for selektor in erwartete_elemente:
            if not self.navigation.warten_auf_element(
                selektor, timeout_s=self.wait_timeout_s
            ):
                return ("element_fehlt", None, None, None)
        self.zeit.lesepause()
        self.navigation.schrittweise_scrollen(
            "unten", schritte=self.scroll_schritte
        )
        neue_seite: tuple[str, str, int] | None = None
        blockade_code: str | None = None
        seite_zurueck = self.navigation.zurueck_navigieren(self._verlauf)
        if seite_zurueck is not None:
            finale_url, html, status_code = seite_zurueck
            if len(self._verlauf) > 1:
                self._verlauf.pop()
            neue_seite = (finale_url, html, status_code)
            blockade_code = erkenne_blockade(
                status_code=status_code,
                html=html,
                erwartete_elemente=erwartete_elemente,
            )
        if blockade_code is None and self.klick_selektor:
            self.navigation.klicke_sichtbares_element(self.klick_selektor)
        if blockade_code is None:
            self.zeit.aktionspause()
        if neue_seite is not None:
            return (
                blockade_code,
                neue_seite[0],
                neue_seite[1],
                neue_seite[2],
            )
        return (blockade_code, None, None, None)

    def _fatal_aufraeumen(self) -> None:
        self._geschlossen = True
        self._beende_transport()

    def _beende_transport(self) -> None:
        if not self._gestartet:
            return
        self._gestartet = False
        try:
            self.transport.beende()
        except Exception:
            pass

    def schliesse(self) -> None:
        if self._geschlossen:
            return
        self._geschlossen = True
        self._beende_transport()


_CLOUDFLARE_TITEL_MARKER = (
    "just a moment",
    "cloudflare",
    "cf-chl",
    "access denied",
    "sicherheitsüberprüfung",
)
_CAPTCHA_TITEL_MARKER = (
    "captcha",
    "recaptcha",
    "hcaptcha",
    "ich bin kein roboter",
)
_CLOUDFLARE_TEXT_MARKER = (
    "just a moment",
    "access denied",
    "sicherheitsüberprüfung",
    "cloudflare prüft",
    "checking your browser",
)
_CAPTCHA_TEXT_MARKER = (
    "bitte bestätigen sie, dass sie ein mensch sind",
    "captcha-überprüfung",
    "ich bin kein roboter",
    "verify you are human",
)
_VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


def _normalisiere_zeile(text: str) -> str:
    return " ".join(text.split())


class _SeitenParser(HTMLParser):
    """Kleine HTML-Analyse mit Standardbibliothek für Inhalte und Marker."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.titel: list[str] = []
        self.text: list[str] = []
        self.inhalt_text: list[str] = []
        self._stack: list[str] = []
        self._in_titel = 0
        self._in_script_style = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        attribute = {name.lower(): (wert or "") for name, wert in attrs}
        self.tags.append((tag, attribute))
        if tag in _VOID_TAGS:
            return
        self._stack.append(tag)
        if tag == "title":
            self._in_titel += 1
        if tag in ("script", "style"):
            self._in_script_style += 1

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag not in self._stack:
            return
        while self._stack:
            popped = self._stack.pop()
            if popped == "title":
                self._in_titel = max(0, self._in_titel - 1)
            if popped in ("script", "style"):
                self._in_script_style = max(0, self._in_script_style - 1)
            if popped == tag:
                break

    def handle_data(self, data: str) -> None:
        if self._in_script_style > 0:
            return
        if self._in_titel > 0:
            self.titel.append(data)
            return
        self.text.append(data)
        if any(tag in ("main", "article") for tag in self._stack) and not any(
            tag in ("nav", "footer", "header") for tag in self._stack
        ):
            self.inhalt_text.append(data)


def _analysiere_html(html: str) -> _SeitenParser:
    parser = _SeitenParser()
    parser.feed(html or "")
    parser.close()
    return parser


def _blockade_marker(analyse: _SeitenParser) -> str | None:
    titel = _normalisiere_zeile(" ".join(analyse.titel)).lower()
    if any(marker in titel for marker in _CLOUDFLARE_TITEL_MARKER):
        return "cloudflare_marker"
    if any(marker in titel for marker in _CAPTCHA_TITEL_MARKER):
        return "captcha_marker"

    attribut_text = " ".join(
        wert.lower()
        for _tag, attribute in analyse.tags
        for name, wert in attribute.items()
        if name in ("id", "class", "name", "action")
    )
    if "cf-chl" in attribut_text or "challenge-form" in attribut_text:
        return "cloudflare_marker"
    if "captcha" in attribut_text:
        return "captcha_marker"

    sichtbarer_text = _normalisiere_zeile(" ".join(analyse.text)).lower()
    if any(marker in sichtbarer_text for marker in _CLOUDFLARE_TEXT_MARKER):
        return "cloudflare_marker"
    if any(marker in sichtbarer_text for marker in _CAPTCHA_TEXT_MARKER):
        return "captcha_marker"
    return None


_EINFACHER_SELEKTOR_RE = re.compile(
    r"^(?P<tag>[a-zA-Z][\w-]*)?"
    r"(?P<rest>(?:#[\w-]+|\.[\w-]+|\[[^\]]+\])*)$"
)


def _teile_selektor_liste(selektor: str) -> list[str]:
    """Teilt eine Selektorliste nur an Kommas außerhalb von [] und Quotes."""

    teile: list[str] = []
    aktuell: list[str] = []
    tiefe = 0
    quote: str | None = None
    for zeichen in selektor:
        if quote is not None:
            aktuell.append(zeichen)
            if zeichen == quote:
                quote = None
            continue
        if zeichen in ("'", '"'):
            quote = zeichen
            aktuell.append(zeichen)
            continue
        if zeichen == "[":
            tiefe += 1
            aktuell.append(zeichen)
            continue
        if zeichen == "]":
            if tiefe > 0:
                tiefe -= 1
            aktuell.append(zeichen)
            continue
        if zeichen == "," and tiefe == 0:
            teile.append("".join(aktuell).strip())
            aktuell = []
            continue
        aktuell.append(zeichen)
    teile.append("".join(aktuell).strip())
    return teile


def _selektor_zerlegen(
    teil: str,
) -> (
    tuple[str | None, list[str], list[str], list[tuple[str, str | None]]]
    | None
):
    treffer = _EINFACHER_SELEKTOR_RE.match(teil.strip())
    if treffer is None:
        return None
    tag = treffer.group("tag").lower() if treffer.group("tag") else None
    rest = treffer.group("rest") or ""
    ids: list[str] = []
    klassen: list[str] = []
    attribute: list[tuple[str, str | None]] = []
    position = 0
    for treffer_token in re.finditer(
        r"#([\w-]+)|\.([\w-]+)|\[([^\]]+)\]", rest
    ):
        if treffer_token.start() != position:
            return None
        position = treffer_token.end()
        if treffer_token.group(1) is not None:
            ids.append(treffer_token.group(1))
        elif treffer_token.group(2) is not None:
            klassen.append(treffer_token.group(2))
        else:
            roh_attr = treffer_token.group(3).strip()
            name, trenner, wert = roh_attr.partition("=")
            name = name.strip()
            if not re.fullmatch(r"[a-zA-Z_:][\w:.-]*", name):
                return None
            if trenner:
                wert = wert.strip()
                if not wert:
                    return None
                if wert[0] in ("'", '"'):
                    if len(wert) < 2 or wert[-1] != wert[0]:
                        return None
                    wert = wert[1:-1]
                attribute.append((name.lower(), wert))
            else:
                attribute.append((name.lower(), None))
    if position != len(rest):
        return None
    if tag is None and not ids and not klassen and not attribute:
        return None
    return tag, ids, klassen, attribute


def _selektor_passt_zerlegt(
    tags: list[tuple[str, dict[str, str]]],
    zerlegt: tuple[
        str | None, list[str], list[str], list[tuple[str, str | None]]
    ],
) -> bool:
    tag, ids, klassen, attribute = zerlegt
    for tag_name, attr in tags:
        if tag and tag_name != tag:
            continue
        if ids and not all(attr.get("id", "") == id_ for id_ in ids):
            continue
        if klassen:
            vorhandene = set(attr.get("class", "").split())
            if not all(klasse in vorhandene for klasse in klassen):
                continue
        if any(name not in attr for name, _wert in attribute):
            continue
        if any(
            wert is not None and attr.get(name) != wert
            for name, wert in attribute
        ):
            continue
        return True
    return False


def _selektor_passt(tags: list[tuple[str, dict[str, str]]], teil: str) -> bool:
    zerlegt = _selektor_zerlegen(teil)
    if zerlegt is None:
        return False
    return _selektor_passt_zerlegt(tags, zerlegt)


def _html_hat_selektor(analyse: _SeitenParser, selektor: str) -> bool:
    """Unterstützt einfache Compound-Selektoren, ODER nur über Komma.

    Unterstützt werden Tag, `#id`, `.klasse`, `[attr]` und `[attr=wert]`.
    Kombinatoren (Leerzeichen, `>`, `+`, `~`) und Pseudoselektoren gelten als
    nicht unterstützt und liefern fail-closed `False`.
    """

    selektor = (selektor or "").strip()
    if not selektor:
        return False
    zerlegte = []
    for teil in _teile_selektor_liste(selektor):
        if not teil:
            return False
        zerlegt = _selektor_zerlegen(teil)
        if zerlegt is None:
            return False
        zerlegte.append(zerlegt)
    return any(
        _selektor_passt_zerlegt(analyse.tags, zerlegt)
        for zerlegt in zerlegte
    )


def _hat_hauptinhalt(analyse: _SeitenParser) -> bool:
    if not any(tag in ("main", "article") for tag, _ in analyse.tags):
        return False
    return bool(_normalisiere_zeile(" ".join(analyse.inhalt_text)))


def erkenne_blockade(
    *,
    status_code: int,
    html: str,
    erwartete_elemente: Sequence[str] = (),
) -> str | None:
    """Quellunabhängige Blockadeerkennung; liefert Code oder `None`."""

    if status_code == 403:
        return "http_403"
    if status_code == 429:
        return "http_429"
    if status_code == 503:
        return "http_503"

    analyse = _analysiere_html(html)
    marker = _blockade_marker(analyse)
    if marker is not None:
        return marker
    for selektor in erwartete_elemente:
        if not _html_hat_selektor(analyse, selektor):
            return "element_fehlt"
    if not _hat_hauptinhalt(analyse):
        return "leerer_inhalt"
    return None


def _schreibe_bytes_atomar(pfad: Path, inhalt: bytes) -> None:
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{ziel.name}.", suffix=".tmp", dir=ziel.parent
    )
    tmp_pfad = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp_pfad, ziel)
    except BaseException:
        tmp_pfad.unlink(missing_ok=True)
        raise


def _relativ(pfad: Path, projekt_root: Path) -> str:
    try:
        return pfad.relative_to(projekt_root).as_posix()
    except ValueError:
        return pfad.as_posix()


def _html_zu_markdown(html: str) -> str:
    analyse = _analysiere_html(html)
    titel = _normalisiere_zeile(" ".join(analyse.titel))
    text = _normalisiere_zeile(" ".join(analyse.text))
    zeilen = []
    if titel:
        zeilen.append(f"# {titel}")
    if text:
        zeilen.append(text)
    if not zeilen:
        return ""
    return "\n\n".join(zeilen) + "\n"


def _beleg_basis(url: str) -> str:
    teile = urlsplit(url)
    roh = f"{teile.netloc}{teile.path}"
    slug = re.sub(r"[^a-z0-9]+", "-", roh.lower()).strip("-") or "seite"
    slug = slug[:40].strip("-")
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:10]
    return f"browser_{slug}_{digest}"


def _validiere_bezugsdatum(wert: date | str | None) -> date | None:
    if wert is None:
        return None
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str):
        text = wert.strip()
        if not text:
            raise ValueError("bezugsdatum darf nicht leer sein")
        try:
            return date.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"ungültiges bezugsdatum: {wert!r}") from exc
    raise ValueError(f"ungültiges bezugsdatum: {wert!r}")


def _datum_iso(bezugsdatum: date | str | None, abgerufen_am: datetime) -> str:
    datum = _validiere_bezugsdatum(bezugsdatum)
    if datum is None:
        return abgerufen_am.date().isoformat()
    return datum.isoformat()


@dataclass(frozen=True)
class Beleg:
    """Pfade und Metadaten eines geschriebenen Belegsatzes."""

    url: str
    abgerufen_am: datetime
    status: str
    status_code: int
    fehler_code: str | None
    hinweis: str | None
    html_pfad: Path
    markdown_pfad: Path
    screenshot_pfad: Path | None
    manifest_pfad: Path


@dataclass(frozen=True)
class NavigationErgebnis:
    """Ergebnis einer menschenähnlichen Navigation inklusive Belegsatz."""

    status: str
    url: str
    status_code: int
    fehler_code: str | None
    hinweis: str | None
    beleg: Beleg
    screenshot_fehler: bool = False


def schreibe_belege(
    projekt_root: Path | str,
    *,
    url: str,
    html: str,
    status_code: int,
    status: str,
    screenshot: bytes | None,
    abgerufen_am: datetime,
    fehler_code: str | None = None,
    hinweis: str | None = None,
    bezugsdatum: date | str | None = None,
) -> Beleg:
    """Schreibt HTML, Markdown, PNG und Manifest atomar unter daten/roh/<datum>.

    Kanonisches Manifest je Belegsatz ist `<basis>.beleg.json`; die Datei
    `beleg.json` im Datumsordner ist nur ein Index des zuletzt geschriebenen
    Laufs und wird bei jedem Lauf aktualisiert.
    """

    basis = Path(projekt_root)
    datum = _datum_iso(bezugsdatum, abgerufen_am)
    roh_dir = basis / "daten" / "roh" / datum
    basisname = _beleg_basis(url)

    html_pfad = roh_dir / f"{basisname}.html"
    markdown_pfad = roh_dir / f"{basisname}.md"
    screenshot_pfad = roh_dir / f"{basisname}.png" if screenshot is not None else None
    manifest_pfad = roh_dir / f"{basisname}.beleg.json"

    _schreibe_bytes_atomar(html_pfad, (html or "").encode("utf-8"))
    _schreibe_bytes_atomar(
        markdown_pfad, _html_zu_markdown(html).encode("utf-8")
    )
    if screenshot_pfad is not None and screenshot is not None:
        _schreibe_bytes_atomar(screenshot_pfad, screenshot)

    manifest = {
        "url": url,
        "abgerufen_am": abgerufen_am.isoformat(),
        "status": status,
        "status_code": status_code,
        "fehler_code": fehler_code,
        "hinweis": hinweis,
        "bezugsdatum": datum,
        "belege": {
            "html": _relativ(html_pfad, basis),
            "markdown": _relativ(markdown_pfad, basis),
            "screenshot": (
                _relativ(screenshot_pfad, basis)
                if screenshot_pfad is not None
                else None
            ),
        },
    }
    manifest_bytes = (
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    _schreibe_bytes_atomar(manifest_pfad, manifest_bytes)
    _schreibe_bytes_atomar(roh_dir / "beleg.json", manifest_bytes)

    return Beleg(
        url=url,
        abgerufen_am=abgerufen_am,
        status=status,
        status_code=status_code,
        fehler_code=fehler_code,
        hinweis=hinweis,
        html_pfad=html_pfad,
        markdown_pfad=markdown_pfad,
        screenshot_pfad=screenshot_pfad,
        manifest_pfad=manifest_pfad,
    )


class MoliNavigationsTransport:
    """Moli-Transport über `moli serve`/CDP für den Browser-Worker (P6).

    Delegiert Start/Stop/Navigation/Screenshot an `MoliServeTransport` und
    nutzt dessen CDP-Client (`_transport._cdp`) für die menschlichen
    Primitive. Der optionale Parameter `transport` erlaubt das Injizieren
    eines kompatiblen Transports/Fakes für Tests ohne echten Moli-Prozess.
    """

    def __init__(
        self,
        *,
        profile_dir: Path | str,
        moli_bin: Path | str | None = None,
        host: str = "127.0.0.1",
        port: int | None = None,
        timeout: float = 30.0,
        uhr: Callable[[], datetime] | None = None,
        transport: object | None = None,
    ) -> None:
        self.timeout = float(timeout)
        if transport is not None:
            self._transport = transport
        else:
            from aggregator.moli_browser import MOLI_BIN, MoliServeTransport

            self._transport = MoliServeTransport(
                moli_bin=moli_bin if moli_bin is not None else MOLI_BIN,
                profile_dir=profile_dir,
                host=host,
                port=port,
                timeout=timeout,
                uhr=uhr,
            )
        self._verlauf: list[str] = []

    def _cdp(self):
        cdp = getattr(self._transport, "_cdp", None)
        if cdp is None:
            raise BrowserFehler(
                "moli serve ist nicht gestartet (kein CDP-Client verfügbar)"
            )
        return cdp

    def _befehl(self, methode: str, params: dict | None = None) -> dict:
        cdp = self._cdp()
        try:
            return cdp.befehl(methode, params, timeout=self.timeout)
        except BrowserFehler:
            raise
        except Exception as exc:
            raise BrowserFehler(
                f"CDP-Befehl {methode} fehlgeschlagen: {exc}"
            ) from exc

    def starte(self) -> None:
        self._transport.starte()

    def oeffne(self, url: str) -> tuple[str, str, int]:
        ergebnis = self._transport.navigiere(url)
        self._verlauf.append(ergebnis[0] or url)
        return ergebnis

    def zurueck(self) -> tuple[str, str, int]:
        if len(self._verlauf) < 2:
            raise BrowserFehler(
                "Rückwärtsbewegung ohne Verlauf nicht möglich"
            )
        ziel = self._verlauf[-2]
        try:
            ergebnis = self._transport.navigiere(ziel)
        except BrowserFehler:
            raise
        except Exception as exc:
            raise BrowserFehler(
                f"Rückwärtsbewegung zu {ziel} fehlgeschlagen: {exc}"
            ) from exc
        self._verlauf.pop()
        self._verlauf[-1] = ergebnis[0] or ziel
        return ergebnis

    def finde_element(self, selektor: str) -> Rechteck | None:
        selektor_js = json.dumps(str(selektor))
        ausdruck = (
            "(function(){"
            "try{"
            f"var el=document.querySelector({selektor_js});"
            "if(!el)return null;"
            "var style=window.getComputedStyle?window.getComputedStyle(el):null;"
            "if(style&&(style.display==='none'||style.visibility==='hidden'"
            "||style.visibility==='collapse'))return null;"
            "if(el.hidden===true)return null;"
            "var rect=el.getBoundingClientRect();"
            "if(!rect||rect.width<=0||rect.height<=0)return null;"
            "var link=(el.tagName==='A'&&el.getAttribute('href'))?el:"
            "(el.closest?el.closest('a[href]'):null);"
            "var navigiert=false;"
            "if(link){"
            "var roh=String(link.getAttribute('href')||'').trim();"
            "var klein=roh.toLowerCase();"
            "if(roh&&!klein.startsWith('#')&&!klein.startsWith('javascript:')){"
            "var ziel=String(link.href||roh).split('#')[0];"
            "var aktuell=String((window.location&&window.location.href)||'')"
            ".split('#')[0];"
            "navigiert=ziel!==aktuell;"
            "}"
            "}"
            "return {x:rect.left,y:rect.top,breite:rect.width,"
            "hoehe:rect.height,navigiert:navigiert};"
            "}catch(e){return null;}"
            "})()"
        )
        try:
            antwort = self._cdp().befehl(
                "Runtime.evaluate",
                {"expression": ausdruck, "returnByValue": True},
                timeout=self.timeout,
            )
        except BrowserFehler:
            raise
        except Exception as exc:
            raise BrowserFehler(
                f"CDP-Auswertung für Selektor {selektor!r} fehlgeschlagen: {exc}"
            ) from exc
        if "exceptionDetails" in antwort:
            return None
        wert = antwort.get("result", {}).get("value")
        if not isinstance(wert, dict):
            return None
        return _normalisiere_rechteck(wert)

    def rad(self, richtung: str, delta_px: int) -> None:
        if richtung == "unten":
            delta_y = abs(int(delta_px))
        elif richtung == "oben":
            delta_y = -abs(int(delta_px))
        else:
            raise BrowserFehler(f"Unbekannte Scrollrichtung: {richtung}")
        self._befehl(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseWheel",
                "x": 0,
                "y": 0,
                "deltaX": 0,
                "deltaY": delta_y,
                "button": "none",
                "buttons": 0,
            },
        )

    def _mausbewegt(self, x: float, y: float) -> None:
        self._befehl(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseMoved",
                "x": float(x),
                "y": float(y),
                "button": "none",
                "buttons": 0,
            },
        )

    def maus_bewegen(self, x: float, y: float) -> None:
        self._mausbewegt(x, y)

    def hover(self, x: float, y: float) -> None:
        self._mausbewegt(x, y)

    def klick(self, x: float, y: float) -> None:
        self._befehl(
            "Input.dispatchMouseEvent",
            {
                "type": "mousePressed",
                "x": float(x),
                "y": float(y),
                "button": "left",
                "buttons": 1,
                "clickCount": 1,
            },
        )
        self._befehl(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseReleased",
                "x": float(x),
                "y": float(y),
                "button": "left",
                "buttons": 0,
                "clickCount": 1,
            },
        )

    def screenshot(self) -> bytes:
        return self._transport.screenshot()

    def beende(self) -> None:
        self._transport.beende()
        self._verlauf.clear()


def _baue_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m aggregator.browser",
        description="Agentischer Browser-Worker mit menschenähnlicher Navigation",
    )
    parser.add_argument("--url", required=True, help="Ziel-URL")
    parser.add_argument(
        "--bezugsdatum",
        default=None,
        help="Bezugsdatum im Format YYYY-MM-DD",
    )
    parser.add_argument(
        "--erwartetes-element",
        action="append",
        default=[],
        help="Erwarteter Selektor (mehrfach angebbar)",
    )
    parser.add_argument(
        "--projekt-root",
        default=None,
        help="Projektwurzel für Belege",
    )
    return parser


def haupt(
    argv: Sequence[str] | None = None,
    *,
    transport_fabrik: Callable[[], BrowserTransport] | None = None,
    projekt_root: Path | str | None = None,
    uhr: Callable[[], datetime] | None = None,
    zeit: Zeitsteuerung | None = None,
) -> int:
    """CLI-Einstieg: 0 Erfolg, 3 blockiert, 1 Fehler."""

    parser = _baue_parser()
    argumente = parser.parse_args(list(argv) if argv is not None else None)
    root = (
        Path(projekt_root)
        if projekt_root is not None
        else Path(argumente.projekt_root or ".")
    )
    uhr_funktion = uhr or uhr_jetzt
    bezugsdatum: date | None = None
    if argumente.bezugsdatum:
        try:
            bezugsdatum = date.fromisoformat(argumente.bezugsdatum)
        except ValueError:
            print(
                f"fehler: ungültiges Bezugsdatum {argumente.bezugsdatum!r} "
                "(erwartet YYYY-MM-DD)"
            )
            return 1

    profilpfad = root / ".browser-profile"
    if transport_fabrik is None:

        def transport_fabrik() -> BrowserTransport:
            return MoliNavigationsTransport(
                profile_dir=profilpfad,
                uhr=uhr_funktion,
            )

    try:
        transport = transport_fabrik()
        worker = BrowserWorker(
            transport,
            zeit=zeit,
            projekt_root=root,
            uhr=uhr_funktion,
            bezugsdatum=bezugsdatum,
            profilpfad=profilpfad,
        )
        try:
            ergebnis = worker.navigiere_wie_mensch(
                argumente.url,
                erwartete_elemente=tuple(argumente.erwartetes_element),
            )
        finally:
            worker.schliesse()
    except BrowserFehler as exc:
        print(f"fehler: {exc}")
        return 1
    except Exception as exc:
        print(f"fehler: {exc}")
        return 1

    if ergebnis.status == "blockiert":
        screenshot = (
            ergebnis.beleg.screenshot_pfad.as_posix()
            if ergebnis.beleg.screenshot_pfad is not None
            else "-"
        )
        print(
            f"status=blockiert fehler_code={ergebnis.fehler_code} "
            f"beleg={ergebnis.beleg.manifest_pfad.as_posix()} "
            f"screenshot={screenshot}"
        )
        return 3
    print(
        f"status=erfolg beleg={ergebnis.beleg.manifest_pfad.as_posix()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(haupt())
