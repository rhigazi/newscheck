"""Erkennung und vollständige Texte der Morgen-Meldungen (A13).

Die Meldungstitel in der Börse-Stuttgart-Nachrichtenliste beginnen mit einer
Uhrzeit (``HH:MM ``) und erst danach mit ``MORNING BRIEFING`` bzw.
``PRESSESPIEGEL/``. Die A11-Bausteine werden importiert, nicht kopiert.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Protocol

from aggregator.quellen.boerse_stuttgart import (
    ArtikelRoh,
    LeererInhaltFehler,
    extrahiere_artikeltext,
)
from aggregator.recherche_runner import (
    _AUTOREN_MUSTER,
    _BOILERPLATE_MUSTER,
    _DAUER_MUSTER,
    _gueltige_url,
    _lade_eintraege,
    _standard_artikel_lader,
)

MORNING_PREFIX = "MORNING BRIEFING"
PRESSESPIEGEL_PREFIX = "PRESSESPIEGEL/"
STATUS_GEFUNDEN = "gefunden"
STATUS_NICHT_GEFUNDEN = "nicht_gefunden"

_UHRZEIT_MUSTER = re.compile(r"^(\d{2}:\d{2})\s+(.+)$")
_FORTSETZUNG_MUSTER = re.compile(r"\s+-(\d+)-\s*$")
_VIDEO_MUSTER = re.compile(r"\bvideo[s]?\b", re.IGNORECASE)
# Quellenangaben am Titelende haben die Form ``Kategorie/Sub / Anbieter``.
_QUELLEN_SUFFIX_MUSTER = re.compile(r"\s+\S+/\S+\s+/\s+.+$")


class ArtikelExtraktor(Protocol):
    def __call__(self, html: str, url: str) -> ArtikelRoh: ...


@dataclass(frozen=True)
class NachrichtenEintrag:
    """Ein erkannter Morgen-Meldungs-Eintrag samt intern geprüfter Quelle."""

    titel: str
    uhrzeit: str
    kategorie: str
    teil: int
    index: int
    url: str = ""
    text: str = ""
    status: str = STATUS_NICHT_GEFUNDEN
    hinweis: str | None = None


def erkenne_eintrag(titel: str, index: int = 0) -> NachrichtenEintrag | None:
    """Erkennt Morgen-Meldungen trotz vorangestellter Uhrzeit im Titel."""

    text = str(titel or "").strip()
    treffer = _UHRZEIT_MUSTER.match(text)
    if treffer is None:
        return None
    uhrzeit, rest = treffer.group(1), treffer.group(2).strip()
    rest = _QUELLEN_SUFFIX_MUSTER.sub("", rest).strip()
    if _VIDEO_MUSTER.search(rest) is not None:
        return None

    teil = 1
    fortsetzung = _FORTSETZUNG_MUSTER.search(rest)
    if fortsetzung is not None:
        teil = int(fortsetzung.group(1))
        rest = rest[: fortsetzung.start()].strip()

    if rest.startswith(MORNING_PREFIX):
        if "USA/Asien" in rest:
            kategorie = "usa_asien"
        elif "Deutschland/Europa" in rest:
            kategorie = "deutschland_europa"
        else:
            kategorie = "morning_briefing"
    elif rest.startswith(PRESSESPIEGEL_PREFIX):
        kategorie = rest[len(PRESSESPIEGEL_PREFIX) :].strip().rstrip("-").strip()
        if not kategorie:
            return None
    else:
        return None

    return NachrichtenEintrag(
        titel=text,
        uhrzeit=uhrzeit,
        kategorie=kategorie,
        teil=teil,
        index=index,
    )


def erkenne_eintraege(
    eintraege: Sequence[object], *, index_offset: int = 0
) -> list[NachrichtenEintrag]:
    """Erkennt alle Morgen-Meldungen einer Nachrichtenliste, ohne Dedup."""

    erkannt: list[NachrichtenEintrag] = []
    for index, roh in enumerate(eintraege, start=index_offset):
        if not isinstance(roh, Mapping):
            continue
        eintrag = erkenne_eintrag(str(roh.get("titel") or ""), index)
        if eintrag is None:
            continue
        erkannt.append(replace(eintrag, url=str(roh.get("url") or "").strip()))
    return erkannt


def sortiere_eintraege(
    eintraege: Sequence[NachrichtenEintrag],
) -> list[NachrichtenEintrag]:
    """Stabile Reihenfolge: Uhrzeit, Teilnummer, Position in der Liste."""

    return sorted(eintraege, key=lambda e: (e.uhrzeit, e.teil, e.index))


def lade_nachrichten_eintraege(
    root: Path, bezug: date | str
) -> list[Mapping]:
    """Liest ausschließlich den Bezugsordner — ohne Vortags-Fallback."""

    bezug_text = bezug.isoformat() if isinstance(bezug, date) else str(bezug)
    return _lade_eintraege(Path(root), bezug_text)


def vollstaendiger_artikeltext(text: object) -> str:
    """Vollständiger Artikeltext mit Boilerplate-Schnitt, ohne A11-Zahlenfilter."""

    roh = str(text or "")
    roh = _BOILERPLATE_MUSTER.split(roh, maxsplit=1)[0]
    roh = _DAUER_MUSTER.sub(" ", roh)
    roh = _AUTOREN_MUSTER.sub(" ", roh)
    return " ".join(roh.split())


def _nicht_gefunden(eintrag: NachrichtenEintrag, hinweis: str) -> NachrichtenEintrag:
    return replace(
        eintrag,
        url="",
        text="",
        status=STATUS_NICHT_GEFUNDEN,
        hinweis=hinweis,
    )


def beschaffe_eintrag(
    eintrag: NachrichtenEintrag,
    *,
    artikel_lader: Callable[[str], str | None] | None = None,
    html_extraktor: ArtikelExtraktor = extrahiere_artikeltext,
    projekt_root: Path | None = None,
) -> NachrichtenEintrag:
    """Liest den vollständigen Artikel; ohne echten Fund fail-closed."""

    url = _gueltige_url(eintrag.url)
    if url is None:
        return _nicht_gefunden(eintrag, "keine gültige Quell-URL")

    laden = artikel_lader
    if laden is None:
        root = Path(projekt_root) if projekt_root is not None else Path.cwd()

        def laden(url: str) -> str | None:
            return _standard_artikel_lader(url, projekt_root=root)

    try:
        html = laden(url)
    except Exception:
        return _nicht_gefunden(eintrag, "Artikelabruf fehlgeschlagen")
    if not html:
        return _nicht_gefunden(eintrag, "Artikel nicht geladen (Blockade oder leere Seite)")

    try:
        artikel = html_extraktor(html, url)
    except LeererInhaltFehler:
        return _nicht_gefunden(eintrag, "Artikel enthält keinen verwertbaren Hauptinhalt")
    except Exception:
        return _nicht_gefunden(eintrag, "Artikeltext konnte nicht extrahiert werden")

    text = vollstaendiger_artikeltext(artikel.text)
    if not text:
        return _nicht_gefunden(eintrag, "Artikeltext ist leer")

    return replace(
        eintrag,
        url=url,
        text=text,
        status=STATUS_GEFUNDEN,
        hinweis=None,
    )


def sammle_nachrichtentexte(
    root: Path,
    bezug: date | str,
    *,
    artikel_lader: Callable[[str], str | None] | None = None,
    html_extraktor: ArtikelExtraktor = extrahiere_artikeltext,
    projekt_root: Path | None = None,
) -> list[NachrichtenEintrag]:
    """Erkennt, sortiert und beschafft alle Morgen-Meldungen eines Tages."""

    erkannt = sortiere_eintraege(
        erkenne_eintraege(lade_nachrichten_eintraege(root, bezug))
    )
    return [
        beschaffe_eintrag(
            eintrag,
            artikel_lader=artikel_lader,
            html_extraktor=html_extraktor,
            projekt_root=projekt_root,
        )
        for eintrag in erkannt
    ]
