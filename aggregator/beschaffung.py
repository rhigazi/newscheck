"""Schmale Browser-Schnittstelle für die Beschaffung (A1)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol, runtime_checkable
from zoneinfo import ZoneInfo

from aggregator.moli_browser import (
    MOLI_BIN,
    STANDARD_PROFIL_DIR,
    MoliServeTransport,
    MoliTransport,
)

BERLIN = ZoneInfo("Europe/Berlin")

# Kleines gültiges 1x1-PNG als Default-Screenshot des Fixture-Adapters.
_DEFAULT_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYGAAAAAEAAH2FzhVAAAAAElFTkSuQmCC"
)


@dataclass(frozen=True)
class Seitenabruf:
    """Ergebnis eines Seitenabrufs inklusive HTTP-Status und Abrufzeitpunkt."""

    url: str
    html: str
    status_code: int
    abgerufen_am: datetime


class AbrufFehler(Exception):
    """Transport- oder Navigationsfehler (nicht HTTP-Status)."""


@runtime_checkable
class Browser(Protocol):
    """Minimale Browser-Schnittstelle für die Tagesvorschau-Erfassung."""

    def lade(self, url: str) -> Seitenabruf:
        ...

    def screenshot(self) -> bytes:
        ...

    def schliesse(self) -> None:
        ...


class FixtureBrowser:
    """Deterministischer Testadapter mit konfigurierten Seiten und Fehlern."""

    def __init__(
        self,
        seiten: dict[str, Seitenabruf] | None = None,
        screenshot_bytes: bytes | None = None,
        lade_fehler: Exception | dict[str, Exception] | None = None,
        screenshot_fehler: Exception | None = None,
    ) -> None:
        self._seiten = dict(seiten or {})
        self._screenshot_bytes = (
            screenshot_bytes if screenshot_bytes is not None else _DEFAULT_PNG
        )
        self._lade_fehler = lade_fehler
        self._screenshot_fehler = screenshot_fehler
        self.geladene_urls: list[str] = []
        self.geschlossen = False

    def lade(self, url: str) -> Seitenabruf:
        self.geladene_urls.append(url)
        if isinstance(self._lade_fehler, dict):
            fehler = self._lade_fehler.get(url)
        else:
            fehler = self._lade_fehler
        if fehler is not None:
            raise fehler
        if url not in self._seiten:
            raise AbrufFehler(f"Für die URL {url} liegt kein Fixture-Abruf vor")
        return self._seiten[url]

    def screenshot(self) -> bytes:
        if self._screenshot_fehler is not None:
            raise self._screenshot_fehler
        return self._screenshot_bytes

    def schliesse(self) -> None:
        self.geschlossen = True


def uhr_jetzt() -> datetime:
    """Aktuelle Zeit in Europe/Berlin als injizierbare Default-Uhr."""

    return datetime.now(BERLIN)


class MoliBrowser:
    """Echter Moli-Browser-Adapter über `moli serve` und CDP."""

    def __init__(
        self,
        profile_dir: Path | str = STANDARD_PROFIL_DIR,
        moli_bin: Path | str = MOLI_BIN,
        host: str = "127.0.0.1",
        port: int | None = None,
        timeout: float = 30.0,
        transport: MoliTransport | None = None,
        uhr: Callable[[], datetime] = uhr_jetzt,
    ) -> None:
        self.profile_dir = Path(profile_dir)
        self.moli_bin = Path(moli_bin)
        self.host = host
        self.port = port
        self.timeout = timeout
        self._uhr = uhr
        self._gestartet = False
        self._geschlossen = False
        if transport is None:
            transport = MoliServeTransport(
                moli_bin=self.moli_bin,
                profile_dir=self.profile_dir,
                host=self.host,
                port=self.port,
                timeout=self.timeout,
                uhr=self._uhr,
            )
        self.transport = transport

    def _starte(self) -> None:
        if self._geschlossen:
            raise AbrufFehler("MoliBrowser wurde bereits geschlossen")
        if self._gestartet:
            return
        try:
            self.transport.starte()
        except AbrufFehler:
            raise
        except Exception as exc:
            raise AbrufFehler(
                f"moli serve konnte über {self.moli_bin} nicht gestartet werden: {exc}"
            ) from exc
        self._gestartet = True

    def lade(self, url: str) -> Seitenabruf:
        try:
            self._starte()
            finale_url, html, status_code = self.transport.navigiere(url)
        except AbrufFehler as exc:
            if url in str(exc):
                raise
            raise AbrufFehler(
                f"Navigation zu {url} fehlgeschlagen: {exc}"
            ) from exc
        except Exception as exc:
            raise AbrufFehler(
                f"Navigation zu {url} fehlgeschlagen: {exc}"
            ) from exc
        return Seitenabruf(
            url=finale_url or url,
            html=html,
            status_code=status_code,
            abgerufen_am=self._uhr(),
        )

    def screenshot(self) -> bytes:
        try:
            self._starte()
            return self.transport.screenshot()
        except AbrufFehler:
            raise
        except Exception as exc:
            raise AbrufFehler(f"Screenshot fehlgeschlagen: {exc}") from exc

    def schliesse(self) -> None:
        if self._geschlossen:
            return
        self._geschlossen = True
        self._gestartet = False
        try:
            self.transport.beende()
        except Exception:
            pass
