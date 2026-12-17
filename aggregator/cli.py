"""CLI für den OpenCode-Tageslauf (A6, P3)."""

from __future__ import annotations

import argparse
import contextlib
import re
import sys
from datetime import date
from pathlib import Path
from typing import Callable, TextIO

from aggregator.beschaffung import uhr_jetzt
from aggregator.lauf import (
    STANDARD_TIMEOUT_SEKUNDEN,
    fuehre_tageslauf_aus,
)
from aggregator.quellen.boerse_stuttgart import bezugsdatum_standard

DATUM_MUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _datum_wert(text: str) -> str:
    if not DATUM_MUSTER.fullmatch(text):
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum '{text}': erwartet YYYY-MM-DD"
        )
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum '{text}': {exc}"
        ) from exc
    return text


def _timeout_wert(text: str) -> int:
    try:
        wert = int(text)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Timeout '{text}': erwartet ganze Zahl > 0"
        ) from exc
    if wert <= 0:
        raise argparse.ArgumentTypeError(
            f"Ungültiger Timeout '{text}': erwartet ganze Zahl > 0"
        )
    return wert


def _baue_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m aggregator",
        description="Steuert den Newscheck-Tageslauf über OpenCode.",
    )
    subparsers = parser.add_subparsers(dest="befehl", required=True)

    run_parser = subparsers.add_parser(
        "run",
        help="Führt den Tageslauf aus",
        description="Führt den Newscheck-Tageslauf nicht-interaktiv aus.",
    )
    run_parser.add_argument(
        "--datum",
        type=_datum_wert,
        default=None,
        metavar="YYYY-MM-DD",
        help="Bezugsdatum (Default: Vortag in Europe/Berlin)",
    )
    run_parser.add_argument(
        "--quelle",
        default="boerse-stuttgart",
        metavar="ID",
        help="Quellen-ID (Default: boerse-stuttgart)",
    )
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Zeigt den geplanten Lauf ohne Seiteneffekte",
    )
    run_parser.add_argument(
        "--force",
        action="store_true",
        help="Überspringt die Idempotenzprüfung für erfolgreiche Altläufe",
    )
    run_parser.add_argument(
        "--timeout",
        type=_timeout_wert,
        default=int(STANDARD_TIMEOUT_SEKUNDEN),
        metavar="SEKUNDEN",
        help=(
            "Timeout in Sekunden als ganze Zahl > 0 "
            f"(Default: {int(STANDARD_TIMEOUT_SEKUNDEN)})"
        ),
    )
    return parser


def _formatiere_befehl(befehl: object) -> str:
    if isinstance(befehl, (list, tuple)):
        return " ".join(str(teil) for teil in befehl)
    return str(befehl)


def _relativer_pfad(pfad: Path | None, projekt_root: Path) -> str:
    if pfad is None:
        return "-"
    try:
        return Path(pfad).resolve().relative_to(
            Path(projekt_root).resolve()
        ).as_posix()
    except ValueError:
        return Path(pfad).as_posix()


def _schreibe_zeile(stream: TextIO, text: str) -> None:
    stream.write(text)
    if not text.endswith("\n"):
        stream.write("\n")


def _gib_dry_run_plan_aus(plan: dict, ausgabe: TextIO) -> None:
    zeilen = [
        "dry-run",
        f"datum={plan['datum']}",
        f"quelle={plan['quelle']}",
        f"befehl={_formatiere_befehl(plan['opencode_befehl'])}",
        f"auftrag={plan['auftrag']}",
        f"laufbericht={plan['laufbericht']}",
        f"ereignisse={plan['ereignisse']}",
        f"belege={plan['belege']}",
    ]
    _schreibe_zeile(ausgabe, "\n".join(zeilen))


def _gib_zusammenfassung_aus(
    ergebnis,
    *,
    datum: str,
    quelle: str,
    projekt_root: Path,
    ausgabe: TextIO,
    fehler_ausgabe: TextIO,
) -> None:
    bericht = ergebnis.bericht
    bericht_datum = (
        bericht.datum if bericht is not None and bericht.datum else datum
    )
    bericht_quelle = (
        bericht.quelle if bericht is not None and bericht.quelle else quelle
    )
    session_id = (
        bericht.session_id
        if bericht is not None and bericht.session_id
        else "-"
    )
    terminanzahl = bericht.terminanzahl if bericht is not None else 0
    dauer = bericht.dauer_sekunden if bericht is not None else 0.0
    laufbericht = _relativer_pfad(
        ergebnis.laufbericht_pfad, projekt_root
    )
    if bericht is not None and bericht.schreibziele:
        schreibziele = ",".join(bericht.schreibziele)
    else:
        schreibziele = "-"
    fehler_text = (
        bericht.fehler if bericht is not None and bericht.fehler else "-"
    )
    fehler_text = " ".join(str(fehler_text).split())

    teile = [
        f"status={ergebnis.status}",
        f"datum={bericht_datum}",
        f"quelle={bericht_quelle}",
        f"session_id={session_id}",
        f"terminanzahl={terminanzahl}",
        f"dauer={dauer}",
        f"laufbericht={laufbericht}",
        f"schreibziele={schreibziele}",
        f"fehler={fehler_text}",
    ]
    if ergebnis.uebersprungen:
        teile.append("hinweis=alt_lauf_erfolgreich_uebersprungen")
    _schreibe_zeile(ausgabe, " ".join(teile))

    if ergebnis.status == "fehler" and bericht is not None and bericht.fehler:
        _schreibe_zeile(
            fehler_ausgabe, f"fehler: {str(bericht.fehler).strip()}"
        )


def haupt(
    argv: list[str] | None = None,
    *,
    projekt_root: Path | None = None,
    runner=None,
    writer=None,
    uhr: Callable[[], object] = uhr_jetzt,
    ausgabe: TextIO = sys.stdout,
    fehler_ausgabe: TextIO = sys.stderr,
) -> int:
    parser = _baue_parser()
    try:
        with contextlib.redirect_stdout(ausgabe), contextlib.redirect_stderr(
            fehler_ausgabe
        ):
            args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code is None:
            return 0
        if isinstance(exc.code, int):
            return exc.code
        return 2

    if args.befehl != "run":
        _schreibe_zeile(fehler_ausgabe, f"Unbekannter Befehl: {args.befehl}")
        return 2

    datum = args.datum
    if datum is None:
        datum = bezugsdatum_standard(uhr()).isoformat()

    root = Path(projekt_root) if projekt_root is not None else Path.cwd()

    try:
        ergebnis = fuehre_tageslauf_aus(
            datum=datum,
            projekt_root=root,
            quelle=args.quelle,
            dry_run=args.dry_run,
            force=args.force,
            runner=runner,
            writer=writer,
            uhr=uhr,
            timeout_sekunden=float(args.timeout),
        )
    except Exception as exc:
        _schreibe_zeile(
            fehler_ausgabe,
            f"Fehler beim Tageslauf: {type(exc).__name__}: {exc}",
        )
        return 1

    if args.dry_run or ergebnis.plan is not None:
        if ergebnis.plan is not None:
            _gib_dry_run_plan_aus(ergebnis.plan, ausgabe)
        return 0

    _gib_zusammenfassung_aus(
        ergebnis,
        datum=datum,
        quelle=args.quelle,
        projekt_root=root,
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )
    return int(ergebnis.exit_code)
