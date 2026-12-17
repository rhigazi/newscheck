"""Orchestrierung der täglichen Tagesvorschau-Erfassung (A1, P3/P4)."""

from __future__ import annotations

import os
import tempfile
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from aggregator.beschaffung import AbrufFehler, Browser, uhr_jetzt
from aggregator.laufbericht import Laufbericht, schreibe_laufbericht
from aggregator.quellen.boerse_stuttgart import (
    UEBERSICHT_URL,
    ArtikelRoh,
    LeererInhaltFehler,
    TagesvorschauEintrag,
    erkenne_blockade,
    extrahiere_artikeltext,
    finde_tagesvorschau,
)


@dataclass
class ErfassungsErgebnis:
    status: str
    artikel: ArtikelRoh | None
    eintrag: TagesvorschauEintrag | None
    bericht: Laufbericht
    belege: dict[str, Path]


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


def erfasse_tagesvorschau(
    browser: Browser,
    bezugsdatum: date,
    projekt_root: Path,
    uhr: Callable[[], datetime] = uhr_jetzt,
    quelle: str = "boerse-stuttgart",
    lauf_id: str | None = None,
) -> ErfassungsErgebnis:
    """Erfasst die Tagesvorschau für ein Bezugsdatum und schreibt Belege/Bericht."""

    projekt_root = Path(projekt_root)
    jetzt = uhr()
    if lauf_id is None:
        lauf_id = uuid.uuid4().hex[:12]

    datum_text = bezugsdatum.isoformat()
    roh_dir = projekt_root / "daten" / "roh" / datum_text
    lauf_dir = projekt_root / "daten" / "laeufe" / datum_text
    bericht_pfad = lauf_dir / "lauf.json"

    belege: dict[str, Path] = {}
    quellen_abrufe: list[dict] = []
    bericht = Laufbericht(
        lauf_id=lauf_id,
        datum=datum_text,
        quelle=quelle,
        status="fehler",
        artikel_url=None,
        abgerufen_am=jetzt.isoformat(),
        bezugsdatum=datum_text,
        belege=[],
        fehler=None,
        fehler_code=None,
        quellen_abrufe=quellen_abrufe,
    )
    eintrag: TagesvorschauEintrag | None = None
    artikel: ArtikelRoh | None = None

    def abschluss(status: str) -> ErfassungsErgebnis:
        bericht.status = status
        schreibe_laufbericht(bericht_pfad, bericht)
        return ErfassungsErgebnis(
            status=status,
            artikel=artikel,
            eintrag=eintrag,
            bericht=bericht,
            belege=belege,
        )

    def protokolliere(abruf, fallback_url: str) -> None:
        quellen_abrufe.append(
            {
                "url": abruf.url or fallback_url,
                "abgerufen_am": abruf.abgerufen_am.isoformat(),
                "status": abruf.status_code,
            }
        )

    def beleg_schreiben(key: str, pfad: Path, inhalt: bytes) -> None:
        _schreibe_bytes_atomar(pfad, inhalt)
        belege[key] = pfad
        bericht.belege.append(_relativ(pfad, projekt_root))

    def screenshot_sichern(key: str, dateiname: str) -> None:
        pfad = roh_dir / dateiname
        try:
            png = browser.screenshot()
        except AbrufFehler as exc:
            hinweis = f"Screenshot nicht verfügbar: {exc}"
            bericht.fehler = (
                f"{bericht.fehler}; {hinweis}" if bericht.fehler else hinweis
            )
            return
        beleg_schreiben(key, pfad, png)

    try:
        try:
            uebersicht_abruf = browser.lade(UEBERSICHT_URL)
        except AbrufFehler as exc:
            bericht.fehler_code = "abruf_fehler"
            bericht.fehler = f"Abruf der Übersicht fehlgeschlagen: {exc}"
            return abschluss("fehler")

        protokolliere(uebersicht_abruf, UEBERSICHT_URL)
        beleg_schreiben(
            "uebersicht",
            roh_dir / "uebersicht.html",
            uebersicht_abruf.html.encode("utf-8"),
        )

        blockade_code = erkenne_blockade(uebersicht_abruf)
        if blockade_code is not None:
            bericht.fehler_code = blockade_code
            bericht.fehler = f"Übersicht blockiert ({blockade_code})"
            screenshot_sichern("blockade_uebersicht", "blockade_uebersicht.png")
            return abschluss("blockiert")

        basis_url = uebersicht_abruf.url or UEBERSICHT_URL
        eintrag = finde_tagesvorschau(
            uebersicht_abruf.html, basis_url, bezugsdatum
        )
        if eintrag is None:
            bericht.artikel_url = None
            bericht.fehler_code = None
            bericht.fehler = (
                f"Kein TAGESVORSCHAU-Artikel für das Bezugsdatum {datum_text} gefunden"
            )
            return abschluss("nicht_gefunden")

        bericht.artikel_url = eintrag.url
        try:
            artikel_abruf = browser.lade(eintrag.url)
        except AbrufFehler as exc:
            bericht.fehler_code = "abruf_fehler"
            bericht.fehler = f"Abruf des Artikels fehlgeschlagen: {exc}"
            return abschluss("fehler")

        protokolliere(artikel_abruf, eintrag.url)
        beleg_schreiben(
            "artikel",
            roh_dir / "artikel.html",
            artikel_abruf.html.encode("utf-8"),
        )

        blockade_code = erkenne_blockade(artikel_abruf)
        if blockade_code is not None:
            bericht.fehler_code = blockade_code
            bericht.fehler = f"Artikel blockiert ({blockade_code})"
            screenshot_sichern("blockade_artikel", "blockade_artikel.png")
            return abschluss("blockiert")

        try:
            artikel = extrahiere_artikeltext(
                artikel_abruf.html, artikel_abruf.url or eintrag.url
            )
        except LeererInhaltFehler as exc:
            bericht.fehler_code = "leerer_inhalt"
            bericht.fehler = f"Artikelinhalt leer: {exc}"
            return abschluss("blockiert")

        beleg_schreiben(
            "artikel_text",
            roh_dir / "artikel.txt",
            artikel.text.encode("utf-8"),
        )
        bericht.fehler_code = None
        bericht.fehler = None
        return abschluss("erfolg")
    finally:
        browser.schliesse()
