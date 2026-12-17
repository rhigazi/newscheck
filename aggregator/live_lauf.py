"""Dokumentierter Live-Einstieg für die Tagesvorschau-Erfassung (A9, P3)."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Sequence, TextIO

from aggregator.beschaffung import Browser, MoliBrowser, uhr_jetzt
from aggregator.moli_browser import MOLI_BIN, STANDARD_PROFIL_DIR
from aggregator.quellen.boerse_stuttgart import (
    UEBERSICHT_URL,
    bezugsdatum_standard,
)
from aggregator.tagesvorschau import erfasse_tagesvorschau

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


def _erstelle_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="python3 -m aggregator.live_lauf",
        description=(
            "Führt den A1-Ablauf (Tagesvorschau-Erfassung) über Moli aus und "
            "legt Belege sowie den Laufbericht unter daten/ ab."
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
    return parser


def _relativ(pfad: Path, projekt_root: Path) -> str:
    try:
        return pfad.relative_to(projekt_root).as_posix()
    except ValueError:
        return pfad.as_posix()


def haupt(
    argv: Sequence[str] | None = None,
    *,
    browser_fabrik: Callable[..., Browser] = MoliBrowser,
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

    browser = browser_fabrik(
        profile_dir=profil,
        moli_bin=Path(args.moli_bin),
        port=args.port,
        uhr=uhr,
    )
    ergebnis = erfasse_tagesvorschau(
        browser,
        bezugsdatum,
        root,
        uhr=uhr,
        uebersicht_url=args.uebersicht_url,
    )
    laufbericht_pfad = (
        root / "daten" / "laeufe" / bezugsdatum.isoformat() / "lauf.json"
    )

    print(f"status={ergebnis.status}", file=ausgabe)
    print(
        f"artikel_url={ergebnis.bericht.artikel_url or '-'}", file=ausgabe
    )
    print(
        f"laufbericht={_relativ(laufbericht_pfad, root)}", file=ausgabe
    )
    for key in sorted(ergebnis.belege):
        print(
            f"beleg_{key}={_relativ(ergebnis.belege[key], root)}",
            file=ausgabe,
        )
    if ergebnis.bericht.fehler_code:
        print(f"fehler_code={ergebnis.bericht.fehler_code}", file=ausgabe)
    if ergebnis.bericht.fehler:
        print(f"fehler={ergebnis.bericht.fehler}", file=ausgabe)

    return _STATUS_EXIT_CODES.get(ergebnis.status, EXIT_FEHLER)


if __name__ == "__main__":
    raise SystemExit(haupt())
