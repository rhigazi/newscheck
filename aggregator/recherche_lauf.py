"""CLI für die hydratisierte Tagesvorschau-Recherche über Moli (A9, P11)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Sequence, TextIO

from bs4 import BeautifulSoup

from aggregator.beschaffung import AbrufFehler, uhr_jetzt
from aggregator.laufbericht import Laufbericht, schreibe_laufbericht
from aggregator.moli_browser import MOLI_BIN, STANDARD_PROFIL_DIR
from aggregator.quellen.boerse_stuttgart import UEBERSICHT_URL, bezugsdatum_standard
from aggregator.recherche_browser import (
    Blaetterergebnis,
    MoliPagingBrowser,
    suche_und_extrahiere,
)

EXIT_ERFOLG = 0
EXIT_FEHLER = 1
EXIT_AUFRUFFEHLER = 2
EXIT_BLOCKIERT = 3

_STATUS_EXIT_CODES = {
    "erfolg": EXIT_ERFOLG,
    "nicht_gefunden": EXIT_FEHLER,
    "fehler": EXIT_FEHLER,
    "blockiert": EXIT_BLOCKIERT,
}

PNG_SIGNATUR = b"\x89PNG\r\n\x1a\n"
# Kein Layout-Flag an `moli serve`: der echte Browser-Standardmodus hydratisiert
# die Finanznachrichten-Liste. Über die CLI ist die Wahl bewusst nicht erreichbar.
_STANDARD_LAYOUT = "mock"


class _AufrufFehler(Exception):
    """Fehlerhafte Kommandozeilenargumente."""


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _AufrufFehler(message)


def _datum_parsen(text: str) -> date:
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum {text!r} (erwartet YYYY-MM-DD)"
        )
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum {text!r} (erwartet YYYY-MM-DD)"
        ) from exc


def _port_parsen(text: str) -> int:
    try:
        port = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Port {text!r} (erwartet 1-65535)"
        ) from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Port {text!r} (erwartet 1-65535)"
        )
    return port


def _positive_int(text: str, name: str) -> int:
    try:
        wert = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Wert für {name} {text!r} (erwartet positive Zahl)"
        ) from exc
    if wert <= 0:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Wert für {name} {text!r} (erwartet positive Zahl)"
        )
    return wert


def _positive_float(text: str, name: str) -> float:
    try:
        wert = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Wert für {name} {text!r} (erwartet positive Zahl)"
        ) from exc
    if wert <= 0:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Wert für {name} {text!r} (erwartet positive Zahl)"
        )
    return wert


def _max_klicks_parsen(text: str) -> int:
    return _positive_int(text, "max-klicks")


def _timeout_parsen(text: str) -> float:
    return _positive_float(text, "timeout")


def _erstelle_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="python3 -m aggregator.recherche_lauf",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Erfasst die Tagesvorschau per Rückwärtsblättern über den\n"
            "echten Moli-Browser im Standardmodus (kein Fixture, kein "
            "Mock-Ersatz).\n"
            "Aufruf: python3 -m aggregator.recherche_lauf --datum YYYY-MM-DD\n"
            "Es gibt keine --layout-Option; die Finanznachrichten-Liste wird "
            "im\n"
            "Standardmodus hydratisiert. Belege und Laufbericht unter daten/."
        ),
    )
    parser.add_argument(
        "--datum",
        type=_datum_parsen,
        default=None,
        metavar="YYYY-MM-DD",
        help="Bezugsdatum (Standard: Vortag in Europe/Berlin)",
    )
    parser.add_argument(
        "--profil",
        default=None,
        metavar="PFAD",
        help=f"Moli-Browserprofil (Standard: {STANDARD_PROFIL_DIR})",
    )
    parser.add_argument(
        "--uebersicht-url",
        default=UEBERSICHT_URL,
        metavar="URL",
        help="URL der Nachrichtenübersicht (Standard: Börse Stuttgart)",
    )
    parser.add_argument(
        "--port",
        type=_port_parsen,
        default=None,
        metavar="N",
        help="Port für moli serve (Standard: freier Port)",
    )
    parser.add_argument(
        "--moli-bin",
        default=str(MOLI_BIN),
        metavar="PFAD",
        help=f"Pfad zur Moli-Binary (Standard: {MOLI_BIN})",
    )
    parser.add_argument(
        "--max-klicks",
        type=_max_klicks_parsen,
        default=15,
        metavar="N",
        help="Maximale Anzahl Rückwärts-Klicks (Standard: 15)",
    )
    parser.add_argument(
        "--timeout",
        type=_timeout_parsen,
        default=60.0,
        metavar="S",
        help="Gesamt-Timeout je Lauf in Sekunden (Standard: 60)",
    )
    return parser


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


def _ist_gueltiges_png(inhalt: bytes) -> bool:
    return bool(inhalt) and inhalt.startswith(PNG_SIGNATUR)


def _zaehle_eintraege(html: str) -> int:
    soup = BeautifulSoup(html or "", "html.parser")
    return sum(
        1
        for link in soup.find_all("a", href=True)
        if "/nachrichten/detail/" in str(link.get("href") or "")
    )


def _relativ(pfad: Path, projekt_root: Path) -> str:
    try:
        return pfad.relative_to(projekt_root).as_posix()
    except ValueError:
        return pfad.as_posix()


def haupt(
    argv: Sequence[str] | None = None,
    *,
    browser_fabrik: Callable[..., object] | None = MoliPagingBrowser,
    projekt_root: Path | None = None,
    uhr: Callable[[], datetime] = uhr_jetzt,
    ausgabe: TextIO = sys.stdout,
    fehler_ausgabe: TextIO = sys.stderr,
) -> int:
    parser = _erstelle_parser()
    try:
        args = parser.parse_args(argv)
    except _AufrufFehler as exc:
        print(f"Fehler: {exc}", file=fehler_ausgabe)
        return EXIT_AUFRUFFEHLER

    root = Path(projekt_root) if projekt_root is not None else Path.cwd()
    bezugsdatum = (
        args.datum if args.datum is not None else bezugsdatum_standard(uhr())
    )
    if args.profil is None:
        profil = root / STANDARD_PROFIL_DIR
    else:
        profil = Path(args.profil)
        if not profil.is_absolute():
            profil = root / profil

    fabrik = MoliPagingBrowser if browser_fabrik is None else browser_fabrik
    browser = fabrik(
        profile_dir=profil,
        moli_bin=Path(args.moli_bin),
        host="127.0.0.1",
        port=args.port,
        timeout=args.timeout,
        layout=_STANDARD_LAYOUT,
        uhr=uhr,
    )

    datum_text = bezugsdatum.isoformat()
    roh_dir = root / "daten" / "roh" / datum_text
    bericht_pfad = root / "daten" / "laeufe" / datum_text / "lauf.json"
    belege: dict[str, Path] = {}
    bericht = Laufbericht(
        lauf_id=uuid.uuid4().hex[:12],
        datum=datum_text,
        quelle="boerse-stuttgart",
        status="fehler",
        artikel_url=None,
        abgerufen_am=uhr().isoformat(),
        bezugsdatum=datum_text,
        belege=[],
        fehler=None,
        fehler_code=None,
        quellen_abrufe=[],
    )
    ergebnis: Blaetterergebnis | None = None

    def beleg_schreiben(key: str, dateiname: str, inhalt: bytes) -> None:
        pfad = roh_dir / dateiname
        _schreibe_bytes_atomar(pfad, inhalt)
        belege[key] = pfad
        bericht.belege.append(_relativ(pfad, root))

    def screenshot_sichern(
        key: str, dateiname: str, *, strikt: bool = False
    ) -> bool:
        try:
            png = browser.screenshot()
        except AbrufFehler as exc:
            hinweis = f"Screenshot nicht verfügbar: {exc}"
            bericht.fehler = (
                f"{bericht.fehler}; {hinweis}" if bericht.fehler else hinweis
            )
            if strikt:
                bericht.fehler_code = "screenshot_fehler"
            return False
        if strikt and not _ist_gueltiges_png(png):
            hinweis = "Screenshot ungültig (keine gültigen PNG-Bytes)"
            bericht.fehler = (
                f"{bericht.fehler}; {hinweis}" if bericht.fehler else hinweis
            )
            bericht.fehler_code = "screenshot_fehler"
            return False
        beleg_schreiben(key, dateiname, png)
        return True

    def abschluss(status: str) -> int:
        bericht.status = status
        schreibe_laufbericht(bericht_pfad, bericht)
        print(f"status={status}", file=ausgabe)
        print(f"artikel_url={bericht.artikel_url or '-'}", file=ausgabe)
        print(f"klicks={ergebnis.klicks if ergebnis is not None else 0}", file=ausgabe)
        print(f"laufbericht={_relativ(bericht_pfad, root)}", file=ausgabe)
        for key in sorted(belege):
            print(f"beleg_{key}={_relativ(belege[key], root)}", file=ausgabe)
        if bericht.fehler_code:
            print(f"fehler_code={bericht.fehler_code}", file=ausgabe)
        if bericht.fehler:
            print(f"fehler={bericht.fehler}", file=ausgabe)
        return _STATUS_EXIT_CODES.get(status, EXIT_FEHLER)

    try:
        try:
            ergebnis = suche_und_extrahiere(
                browser,
                bezugsdatum,
                args.uebersicht_url,
                max_klicks=args.max_klicks,
                timeout_s=args.timeout,
                uhr=uhr,
            )
        except Exception as exc:
            ergebnis = Blaetterergebnis(
                status="fehler",
                fehler=f"Recherche fehlgeschlagen: {exc}",
                fehler_code="abruf_fehler",
            )

        bericht.quellen_abrufe = list(ergebnis.quellen_abrufe)
        bericht.artikel_url = ergebnis.artikel_url
        bericht.fehler = ergebnis.fehler
        bericht.fehler_code = ergebnis.fehler_code

        klick_daten = {
            "bezugsdatum": datum_text,
            "klicks": ergebnis.klicks,
            "eintraege": _zaehle_eintraege(ergebnis.uebersicht_html),
            "filter_versuch": ergebnis.filter_versuch,
            "hydration": any(
                eintrag.get("ereignis") == "hydration"
                and eintrag.get("erfolg") is True
                for eintrag in ergebnis.klick_protokoll
            ),
            "layout": _STANDARD_LAYOUT,
            "max_klicks": args.max_klicks,
            "timeout_s": args.timeout,
            "protokoll": list(ergebnis.klick_protokoll),
        }
        beleg_schreiben(
            "uebersicht_klicks",
            "uebersicht_klicks.json",
            (json.dumps(klick_daten, ensure_ascii=False, indent=2) + "\n").encode(
                "utf-8"
            ),
        )
        if ergebnis.uebersicht_html:
            beleg_schreiben(
                "uebersicht",
                "uebersicht.html",
                ergebnis.uebersicht_html.encode("utf-8"),
            )

        if ergebnis.status == "blockiert":
            if ergebnis.artikel_url is None:
                screenshot_sichern("blockade_uebersicht", "blockade_uebersicht.png")
            else:
                screenshot_sichern("blockade_artikel", "blockade_artikel.png")
            return abschluss("blockiert")

        if ergebnis.status == "erfolg" and ergebnis.artikel is not None:
            # Nach erfolgreicher Suche zeigt der Browser auf den Artikel; `html()`
            # liefert dessen Seitenquelle als Beleg.
            beleg_schreiben("artikel", "artikel.html", browser.html().encode("utf-8"))
            beleg_schreiben(
                "artikel_text", "artikel.txt", ergebnis.artikel.text.encode("utf-8")
            )
            if not screenshot_sichern(
                "artikel_screenshot", "artikel.png", strikt=True
            ):
                return abschluss("fehler")
            bericht.fehler = None
            bericht.fehler_code = None
            return abschluss("erfolg")

        return abschluss(ergebnis.status)
    finally:
        browser.schliesse()


if __name__ == "__main__":
    raise SystemExit(haupt())
