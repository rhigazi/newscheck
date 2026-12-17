"""Schmale Browser-Schnittstelle für die Beschaffung (A1).

Die echte Moli-Anbindung folgt in A5/A6; A1 liefert nur das Protocol, einen
deterministischen Fixture-Adapter und einen abgegrenzten Live-Stub.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable
from zoneinfo import ZoneInfo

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


class MoliBrowser:
    """Abgegrenzter Live-Stub; der echte Moli-Adapter wird in A5/A6 verdrahtet."""

    def lade(self, url: str) -> Seitenabruf:
        raise NotImplementedError("Moli-Adapter wird in A5/A6 verdrahtet")

    def screenshot(self) -> bytes:
        raise NotImplementedError("Moli-Adapter wird in A5/A6 verdrahtet")

    def schliesse(self) -> None:
        return None


def uhr_jetzt() -> datetime:
    """Aktuelle Zeit in Europe/Berlin als injizierbare Default-Uhr."""

    return datetime.now(BERLIN)
