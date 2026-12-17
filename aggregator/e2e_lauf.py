"""End-to-End-Pipeline A2 → A3 → A4 mit CLI (A9, P13)."""

from __future__ import annotations

import argparse
import functools
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Sequence, TextIO

from aggregator import opencode_runner
from aggregator.beschaffung import uhr_jetzt
from aggregator.opencode_runner import run_opencode
from aggregator.parser import parse_tagesvorschau
from aggregator.quellen.boerse_stuttgart import (
    bezugsdatum_standard,
    extrahiere_termin_datum,
)
from aggregator.recherche import (
    RechercheAuftrag,
    recherchiere_termine,
)
from aggregator.nachrichten_texte import sammle_nachrichtentexte
from aggregator.recherche_runner import recherchiere_gebuendelt
from aggregator.writer import (
    SchreibFehler,
    schreibe_nachrichtentexte,
    schreibe_wochendateien,
    wochendatei_fuer,
)

STANDARD_QUELLE = "boerse-stuttgart"
STANDARD_AGENT = "news-browser"
STANDARD_MODELL = "opencode-go/hy4-flash"
KEIN_ERGEBNIS_HINWEIS = "Keine Ergebnisrecherche im A9-Browser-Live-Nachweis"
_DATUM_MUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ORIGINAL_RUN_OPENCODE = run_opencode

EXIT_ERFOLG = 0
EXIT_FEHLER = 1
EXIT_AUFRUFFEHLER = 2
EXIT_BLOCKIERT = 3
_STATUS_EXIT_CODES = {
    "erfolg": EXIT_ERFOLG,
    "blockiert": EXIT_BLOCKIERT,
}


def _baue_prozess_start_mit_modell(modell: str, popen=None) -> Callable:
    """prozess_start-Wrapper: fügt --model <modell> genau einmal in argv ein.

    Der Wrapper wird an opencode_runner.run_opencode übergeben; die
    Prozesslogik bleibt dort (A6). Die Reihenfolge der übrigen Argumente
    bleibt unverändert.
    """

    def prozess_start(befehl, **kwargs):
        argv = list(befehl)
        if not any(
            arg == "--model" or arg.startswith("--model=") for arg in argv
        ):
            einfg_index = next(
                (
                    i
                    for i, arg in enumerate(argv)
                    if arg in ("--agent", "--format")
                ),
                None,
            )
            if einfg_index is None:
                einfg_index = next(
                    (
                        i + 1
                        for i, arg in enumerate(argv)
                        if arg == "--standalone"
                    ),
                    len(argv),
                )
            argv[einfg_index:einfg_index] = ["--model", modell]
        return (popen if popen is not None else subprocess.Popen)(argv, **kwargs)

    return prozess_start


class KeinErgebnisRunner:
    """Nicht erfindender Standard-Recherche-Runner für den Live-Nachweis."""

    def __call__(self, auftrag: RechercheAuftrag) -> dict[str, str]:
        del auftrag
        return {
            "status": "nicht_gefunden",
            "hinweis": KEIN_ERGEBNIS_HINWEIS,
        }


@dataclass
class E2ELaufErgebnis:
    status: str
    datum: str
    bezugsdatum: str
    termin_datum: str | None
    quelle: str
    lauf_id: str
    artikel_url: str | None = None
    terminanzahl: int = 0
    recherchiert: int = 0
    nicht_gefunden: int = 0
    schreibziele: list[str] = field(default_factory=list)
    archiviert: list[str] = field(default_factory=list)
    uebersprungen: list[str] = field(default_factory=list)
    belege: list[str] = field(default_factory=list)
    laufbericht_pfad: Path | None = None
    e2e_bericht_pfad: Path | None = None
    fehler: str | None = None
    fehler_code: str | None = None

    @property
    def exit_code(self) -> int:
        return _STATUS_EXIT_CODES.get(self.status, EXIT_FEHLER)


class _AufrufFehler(Exception):
    """Fehlerhafte Kommandozeilenargumente."""


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _AufrufFehler(message)


def _datum_parsen(text: str) -> date:
    if not isinstance(text, str) or not _DATUM_MUSTER.fullmatch(text):
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum {text!r} (erwartet YYYY-MM-DD)"
        )
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum {text!r} (erwartet YYYY-MM-DD)"
        ) from exc


def _zu_datum(wert: object, feld: str) -> date:
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str) and _DATUM_MUSTER.fullmatch(wert):
        try:
            return date.fromisoformat(wert)
        except ValueError as exc:
            raise ValueError(
                f"Ungültiges {feld} {wert!r} (erwartet YYYY-MM-DD)"
            ) from exc
    raise ValueError(f"Ungültiges {feld} {wert!r} (erwartet YYYY-MM-DD)")


def _optional_datum(wert: object, feld: str) -> date | None:
    if wert is None:
        return None
    return _zu_datum(wert, feld)


def _erstelle_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="python3 -m aggregator.e2e_lauf",
        description=(
            "Führt die A9-End-to-End-Pipeline A2 → A3 → A4 aus den "
            "Beschaffungsbelegen aus und schreibt die Wochendatei."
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
        "--termin-datum",
        dest="termin_datum",
        type=_datum_parsen,
        default=None,
        metavar="YYYY-MM-DD",
        help=(
            "Terminsdatum als expliziter Override; ohne Override ist das "
            "Schreibziel der Folgetag des Bezugsdatums und das Datum aus der "
            "Artikelüberschrift muss exakt dem Bezugsdatum entsprechen"
        ),
    )
    parser.add_argument(
        "--quelle",
        default=STANDARD_QUELLE,
        metavar="ID",
        help=f"Quellen-ID (Default: {STANDARD_QUELLE})",
    )
    parser.add_argument(
        "--model",
        default=STANDARD_MODELL,
        metavar="ID",
        help=f"OpenCode-Modell (Default: {STANDARD_MODELL})",
    )
    parser.add_argument(
        "--mit-agent",
        dest="mit_agent",
        action="store_true",
        help="Startet zuerst den OpenCode-Agenten news-browser",
    )
    parser.add_argument(
        "--mit-recherche",
        dest="mit_recherche",
        action="store_true",
        help=(
            "Recherchiert die Termine gebündelt mit dem Agenten rechercheur "
            "(Default: KeinErgebnisRunner, also keine Ergebnisrecherche)"
        ),
    )
    parser.add_argument(
        "--mit-nachrichtentexten",
        dest="mit_nachrichtentexten",
        action="store_true",
        help=(
            "Ergänzt die Tagesdatei additiv um vollständige Morning-Briefing- und "
            "PRESSESPIEGEL-Artikeltexte (opt-in, Default unverändert)"
        ),
    )
    return parser


def _relativ(pfad: Path, projekt_root: Path) -> str:
    pfad = Path(pfad)
    try:
        return pfad.relative_to(Path(projekt_root)).as_posix()
    except ValueError:
        return pfad.as_posix()


def _schreibe_text_atomar(ziel: Path, inhalt: str) -> None:
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{ziel.name}.", suffix=".tmp", dir=ziel.parent
    )
    tmp_pfad = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp_pfad, ziel)
    except BaseException:
        tmp_pfad.unlink(missing_ok=True)
        raise


def _schreibe_json_atomar(ziel: Path, daten: dict) -> None:
    inhalt = json.dumps(daten, ensure_ascii=False, indent=2) + "\n"
    _schreibe_text_atomar(ziel, inhalt)


def _events_zu_jsonl(ereignisse: Sequence[object]) -> str:
    zeilen: list[str] = []
    for event in ereignisse:
        try:
            zeilen.append(json.dumps(event, ensure_ascii=False))
        except (TypeError, ValueError):
            zeilen.append(json.dumps(str(event), ensure_ascii=False))
    return "\n".join(zeilen) + ("\n" if zeilen else "")


def _titel_aus_text(text: str) -> str | None:
    for rohzeile in text.splitlines():
        zeile = rohzeile.strip().lstrip("#").strip()
        if not zeile:
            continue
        gross = zeile.upper()
        if "TAGESVORSCHAU" in gross or "TERMINE AM" in gross:
            return zeile
    for rohzeile in text.splitlines():
        zeile = rohzeile.strip().lstrip("#").strip()
        if zeile:
            return zeile
    return None


def _ermittle_termin_datum(text: str, html_pfad: Path) -> date | None:
    if html_pfad.is_file():
        try:
            html = html_pfad.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            html = ""
        if html:
            datum = extrahiere_termin_datum(html)
            if datum is not None:
                return datum
    titel = _titel_aus_text(text)
    if titel is None:
        return None
    return extrahiere_termin_datum("", titel=titel)


def fuehre_e2e_aus(
    *,
    bezugsdatum: date | str,
    projekt_root: Path,
    termin_datum: date | None = None,
    quelle: str = STANDARD_QUELLE,
    lauf_id: str | None = None,
    runner=None,
    agent_runner=None,
    mit_recherche: bool = False,
    recherche_agent_runner=None,
    uhr: Callable[[], datetime] = uhr_jetzt,
    opencode_bin: str = "opencode",
    modell: str = STANDARD_MODELL,
) -> E2ELaufErgebnis:
    """Liest die Beschaffungsbelege und führt A2 → A3 → A4 aus."""

    bezug = _zu_datum(bezugsdatum, "bezugsdatum")
    termin_override = _optional_datum(termin_datum, "termin_datum")
    root = Path(projekt_root)
    quelle_text = quelle or STANDARD_QUELLE
    datum_text = bezug.isoformat()
    lauf_id_text = (
        str(lauf_id).strip()
        if lauf_id is not None and str(lauf_id).strip()
        else uuid.uuid4().hex[:12]
    )

    lauf_dir = root / "daten" / "laeufe" / datum_text
    roh_dir = root / "daten" / "roh" / datum_text
    laufbericht_pfad = lauf_dir / "lauf.json"
    artikel_pfad = roh_dir / "artikel.txt"
    artikel_html_pfad = roh_dir / "artikel.html"
    e2e_pfad = lauf_dir / "e2e.json"
    auftrag_pfad = lauf_dir / "auftrag.json"
    events_pfad = lauf_dir / "opencode_events.jsonl"
    antwort_pfad = lauf_dir / "agent_antwort.txt"

    jetzt = uhr()
    bericht: dict = {
        "lauf_id": lauf_id_text,
        "datum": datum_text,
        "bezugsdatum": datum_text,
        "termin_datum": (
            termin_override.isoformat() if termin_override is not None else None
        ),
        "quelle": quelle_text,
        "status": "fehler",
        "artikel_url": None,
        "terminanzahl": 0,
        "recherchiert": 0,
        "nicht_gefunden": 0,
        "schreibziele": [],
        "archiviert": [],
        "uebersprungen": [],
        "belege": [],
        "laufbericht": _relativ(laufbericht_pfad, root),
        "e2e_bericht": _relativ(e2e_pfad, root),
        "auftrag": None,
        "opencode_events": None,
        "agent_antwort": None,
        "session_id": None,
        "fehler": None,
        "fehler_code": None,
        "erstellt_am": jetzt.isoformat(),
    }

    def beleg_hinzufuegen(pfad_text: str | None) -> None:
        if pfad_text and pfad_text not in bericht["belege"]:
            bericht["belege"].append(pfad_text)

    def abschluss(
        status: str,
        *,
        fehler: str | None = None,
        fehler_code: str | None = None,
    ) -> E2ELaufErgebnis:
        bericht["status"] = status
        bericht["fehler"] = fehler
        bericht["fehler_code"] = fehler_code
        _schreibe_json_atomar(e2e_pfad, bericht)
        return E2ELaufErgebnis(
            status=status,
            datum=datum_text,
            bezugsdatum=datum_text,
            termin_datum=bericht["termin_datum"],
            quelle=quelle_text,
            lauf_id=lauf_id_text,
            artikel_url=bericht["artikel_url"],
            terminanzahl=bericht["terminanzahl"],
            recherchiert=bericht["recherchiert"],
            nicht_gefunden=bericht["nicht_gefunden"],
            schreibziele=list(bericht["schreibziele"]),
            archiviert=list(bericht["archiviert"]),
            uebersprungen=list(bericht["uebersprungen"]),
            belege=list(bericht["belege"]),
            laufbericht_pfad=laufbericht_pfad,
            e2e_bericht_pfad=e2e_pfad,
            fehler=fehler,
            fehler_code=fehler_code,
        )

    if agent_runner is not None and (
        agent_runner is opencode_runner.run_opencode
        or agent_runner is _ORIGINAL_RUN_OPENCODE
    ):
        # Default-Runner: --model via prozess_start, A6 bleibt unverändert.
        agent_runner = functools.partial(
            agent_runner,
            prozess_start=_baue_prozess_start_mit_modell(modell),
        )
    if agent_runner is not None:
        belegpfad_rel = _relativ(artikel_pfad, root)
        prompt = (
            f"Führe den Newscheck-Browser-Lauf für {datum_text} "
            f"(Quelle: {quelle_text}) aus. Rufe exakt "
            f"`python3 -m aggregator.recherche_lauf --datum {datum_text}` auf "
            "(ohne --layout; Standardmodus ist der echte Moli-Browser, kein "
            "Fixture). Bei status != erfolg keine Umgehungs-/Layout-Versuche. "
            f"Lege den Laufbericht unter daten/laeufe/{datum_text}/lauf.json "
            f"und die Belege unter daten/roh/{datum_text}/ ab."
        )
        auftrag = {
            "lauf_id": lauf_id_text,
            "datum": datum_text,
            "bezugsdatum": datum_text,
            "quelle": quelle_text,
            "agent": STANDARD_AGENT,
            "belegpfad": belegpfad_rel,
            "artikel_pfad": belegpfad_rel,
            "laufbericht": _relativ(laufbericht_pfad, root),
            "prompt": prompt,
        }
        try:
            _schreibe_json_atomar(auftrag_pfad, auftrag)
        except OSError as exc:
            return abschluss(
                "fehler",
                fehler=f"Auftrag konnte nicht geschrieben werden: {exc}",
                fehler_code="auftrag_fehler",
            )
        bericht["auftrag"] = _relativ(auftrag_pfad, root)
        beleg_hinzufuegen(bericht["auftrag"])

        roh_ergebnis = None
        agent_ausnahme: Exception | None = None
        try:
            roh_ergebnis = agent_runner(
                datum=datum_text,
                auftrag_pfad=auftrag_pfad,
                prompt=prompt,
                opencode_bin=opencode_bin,
                agent=STANDARD_AGENT,
                cwd=root,
            )
        except Exception as exc:
            agent_ausnahme = exc

        ereignisse: list = []
        letzte_antwort = None
        session_id = None
        if agent_ausnahme is None:
            ereignisse = list(getattr(roh_ergebnis, "ereignisse", None) or [])
            letzte_antwort = getattr(roh_ergebnis, "letzte_antwort", None)
            session_id = getattr(roh_ergebnis, "session_id", None)
        try:
            _schreibe_text_atomar(events_pfad, _events_zu_jsonl(ereignisse))
            _schreibe_text_atomar(
                antwort_pfad,
                letzte_antwort if isinstance(letzte_antwort, str) else "",
            )
        except OSError as exc:
            return abschluss(
                "fehler",
                fehler=f"Agent-Protokoll konnte nicht geschrieben werden: {exc}",
                fehler_code="protokoll_fehler",
            )
        bericht["opencode_events"] = _relativ(events_pfad, root)
        bericht["agent_antwort"] = _relativ(antwort_pfad, root)
        bericht["session_id"] = session_id
        beleg_hinzufuegen(bericht["opencode_events"])
        beleg_hinzufuegen(bericht["agent_antwort"])

        if agent_ausnahme is not None:
            return abschluss(
                "fehler",
                fehler=(
                    "Agent-Runner-Fehler: "
                    f"{type(agent_ausnahme).__name__}: {agent_ausnahme}"
                ),
                fehler_code="runner_fehler",
            )

        exit_code_agent = getattr(roh_ergebnis, "exit_code", None)
        timed_out = bool(getattr(roh_ergebnis, "timed_out", False))
        agent_fehler = getattr(roh_ergebnis, "fehler", None)
        agent_fehler_code = getattr(roh_ergebnis, "fehler_code", None)
        if (
            timed_out
            or agent_fehler
            or agent_fehler_code
            or exit_code_agent != 0
        ):
            code = agent_fehler_code
            if code is None:
                if timed_out:
                    code = "timeout"
                elif exit_code_agent not in (0, None):
                    code = "opencode_exitcode"
                else:
                    code = "runner_fehler"
            if agent_fehler:
                text = str(agent_fehler)
            elif timed_out:
                text = "OpenCode-Lauf hat das Zeitlimit überschritten"
            else:
                text = (
                    "OpenCode-Lauf fehlgeschlagen "
                    f"(exit_code={exit_code_agent}, fehler_code={code})"
                )
            return abschluss("fehler", fehler=text, fehler_code=code)

    laufbericht_rel = _relativ(laufbericht_pfad, root)
    rohdaten_rel = _relativ(artikel_pfad, root)
    beleg_hinzufuegen(laufbericht_rel)
    beleg_hinzufuegen(rohdaten_rel)

    if not laufbericht_pfad.is_file():
        return abschluss(
            "fehler",
            fehler=f"Beschaffungsbericht fehlt: {laufbericht_rel}",
            fehler_code="laufbericht_fehlt",
        )
    try:
        lauf_daten = json.loads(laufbericht_pfad.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return abschluss(
            "fehler",
            fehler=f"Beschaffungsbericht nicht lesbar: {exc}",
            fehler_code="laufbericht_ungueltig",
        )
    if not isinstance(lauf_daten, dict):
        return abschluss(
            "fehler",
            fehler="Beschaffungsbericht ist kein JSON-Objekt",
            fehler_code="laufbericht_ungueltig",
        )

    vorhandene_belege = lauf_daten.get("belege")
    if isinstance(vorhandene_belege, list):
        for eintrag in vorhandene_belege:
            if isinstance(eintrag, str) and eintrag.strip():
                beleg_hinzufuegen(eintrag.strip())

    roh_url = lauf_daten.get("artikel_url")
    artikel_url = (
        roh_url if isinstance(roh_url, str) and roh_url.strip() else None
    )
    bericht["artikel_url"] = artikel_url

    lauf_status = lauf_daten.get("status")
    if lauf_status != "erfolg":
        lauf_fehler = lauf_daten.get("fehler")
        lauf_code = lauf_daten.get("fehler_code")
        if lauf_status == "blockiert":
            status = "blockiert"
            code = (
                lauf_code
                if isinstance(lauf_code, str) and lauf_code
                else "beschaffung_blockiert"
            )
            text = (
                lauf_fehler
                if isinstance(lauf_fehler, str) and lauf_fehler
                else "Beschaffung blockiert"
            )
        else:
            status = (
                lauf_status
                if lauf_status in ("nicht_gefunden", "fehler")
                else "fehler"
            )
            code = (
                lauf_code
                if isinstance(lauf_code, str) and lauf_code
                else f"beschaffung_{status}"
            )
            text = (
                lauf_fehler
                if isinstance(lauf_fehler, str) and lauf_fehler
                else f"Beschaffung nicht erfolgreich: status={lauf_status!r}"
            )
        return abschluss(status, fehler=text, fehler_code=code)

    if not artikel_pfad.is_file():
        return abschluss(
            "fehler",
            fehler=f"Artikeltext-Beleg fehlt: {rohdaten_rel}",
            fehler_code="artikeltext_fehlt",
        )
    try:
        artikel_text = artikel_pfad.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return abschluss(
            "fehler",
            fehler=f"Artikeltext-Beleg nicht lesbar: {exc}",
            fehler_code="artikeltext_ungueltig",
        )

    titel_datum = (
        _ermittle_termin_datum(artikel_text, artikel_html_pfad)
        if termin_override is None
        else None
    )
    if termin_override is None:
        if titel_datum is None:
            return abschluss(
                "fehler",
                fehler=(
                    "Terminsdatum aus der Artikelüberschrift nicht verifizierbar "
                    f"(Bezugsdatum {bezug.isoformat()})"
                ),
                fehler_code="termin_datum_abweichung",
            )
        if titel_datum != bezug:
            return abschluss(
                "fehler",
                fehler=(
                    "Terminsdatum aus der Artikelüberschrift "
                    f"{titel_datum.isoformat()} weicht vom Bezugsdatum "
                    f"{bezug.isoformat()} ab"
                ),
                fehler_code="termin_datum_abweichung",
            )
    effektives_termin_datum = termin_override or bezug + timedelta(days=1)
    bericht["termin_datum"] = effektives_termin_datum.isoformat()

    try:
        termine = parse_tagesvorschau(
            artikel_text,
            bezug,
            quelle=quelle_text,
            termin_datum=effektives_termin_datum,
            quelle_url=artikel_url,
            rohdaten_pfad=rohdaten_rel,
        )
    except Exception as exc:
        return abschluss(
            "fehler",
            fehler=f"Parser-Fehler: {type(exc).__name__}: {exc}",
            fehler_code="parser_fehler",
        )
    bericht["terminanzahl"] = len(termine)
    if not termine:
        return abschluss(
            "keine_termine",
            fehler="Keine Termine im Artikeltext gefunden",
            fehler_code="keine_termine",
        )

    runner_effektiv = runner if runner is not None else KeinErgebnisRunner()
    try:
        if mit_recherche:
            recherche_lauf = recherchiere_gebuendelt(
                termine,
                bezug=datum_text,
                projekt_root=root,
                ziel_verzeichnis=lauf_dir,
                uhr=uhr,
                agent_runner=recherche_agent_runner,
            )
        else:
            recherche_lauf = recherchiere_termine(
                termine, runner_effektiv, uhr=uhr
            )
    except Exception as exc:
        return abschluss(
            "fehler",
            fehler=f"Recherche-Fehler: {type(exc).__name__}: {exc}",
            fehler_code="recherche_fehler",
        )
    bericht["recherchiert"] = recherche_lauf.recherchiert
    bericht["nicht_gefunden"] = recherche_lauf.nicht_gefunden

    try:
        schreibergebnis = schreibe_wochendateien(
            termine,
            recherche_lauf.ergebnisse,
            lauf_id=lauf_id_text,
            quelle=quelle_text,
            bezugsdatum=bezug,
            projekt_root=root,
        )
    except SchreibFehler as exc:
        return abschluss(
            "fehler",
            fehler=f"Writer-Fehler: {exc}",
            fehler_code="writer_fehler",
        )
    except Exception as exc:
        return abschluss(
            "fehler",
            fehler=f"Writer-Fehler: {type(exc).__name__}: {exc}",
            fehler_code="writer_fehler",
        )

    bericht["schreibziele"] = [
        _relativ(pfad, root)
        for pfad in (getattr(schreibergebnis, "geschrieben", ()) or ())
    ]
    bericht["archiviert"] = [
        _relativ(pfad, root)
        for pfad in (getattr(schreibergebnis, "archiviert", ()) or ())
    ]
    bericht["uebersprungen"] = [
        _relativ(pfad, root)
        for pfad in (getattr(schreibergebnis, "uebersprungen", ()) or ())
    ]
    return abschluss("erfolg")


def _gib_zusammenfassung_aus(
    ergebnis: E2ELaufErgebnis,
    projekt_root: Path,
    ausgabe: TextIO,
) -> None:
    def pfad_text(pfad: Path | None) -> str:
        if pfad is None:
            return "-"
        return _relativ(pfad, projekt_root)

    schreibziele = (
        ",".join(ergebnis.schreibziele) if ergebnis.schreibziele else "-"
    )
    fehler_text = (
        " ".join(str(ergebnis.fehler).split()) if ergebnis.fehler else "-"
    )
    teile = [
        f"status={ergebnis.status}",
        f"datum={ergebnis.datum}",
        f"termin_datum={ergebnis.termin_datum or '-'}",
        f"terminanzahl={ergebnis.terminanzahl}",
        f"recherchiert={ergebnis.recherchiert}",
        f"nicht_gefunden={ergebnis.nicht_gefunden}",
        f"schreibziele={schreibziele}",
        f"laufbericht={pfad_text(ergebnis.laufbericht_pfad)}",
        f"e2e_bericht={pfad_text(ergebnis.e2e_bericht_pfad)}",
        f"fehler={fehler_text}",
    ]
    print(" ".join(teile), file=ausgabe)


def haupt(
    argv: Sequence[str] | None = None,
    *,
    projekt_root: Path | None = None,
    runner=None,
    agent_runner=None,
    recherche_agent_runner=None,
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
    bezug = (
        args.datum if args.datum is not None else bezugsdatum_standard(uhr())
    )
    agent_effektiv = None
    if args.mit_agent:
        if agent_runner is not None:
            agent_effektiv = agent_runner
        elif run_opencode is not _ORIGINAL_RUN_OPENCODE:
            agent_effektiv = run_opencode
        else:
            agent_effektiv = opencode_runner.run_opencode

    try:
        ergebnis = fuehre_e2e_aus(
            bezugsdatum=bezug,
            projekt_root=root,
            termin_datum=args.termin_datum,
            quelle=args.quelle,
            runner=runner,
            agent_runner=agent_effektiv,
            mit_recherche=args.mit_recherche,
            recherche_agent_runner=recherche_agent_runner,
            uhr=uhr,
            modell=args.model,
        )
        if args.mit_nachrichtentexten:
            ziel_datum = bezug + timedelta(days=1)
            if args.termin_datum is not None and ergebnis.termin_datum:
                effektiv = _optional_datum(ergebnis.termin_datum, "termin_datum")
                if effektiv is not None:
                    ziel_datum = effektiv
            eintraege = sammle_nachrichtentexte(
                root, ziel_datum.isoformat(), projekt_root=root
            )
            schreibe_nachrichtentexte(
                eintraege,
                datum=ziel_datum,
                ziel=root / wochendatei_fuer(ziel_datum, bezug),
                lauf_id=ergebnis.lauf_id,
                projekt_root=root,
            )
    except ValueError as exc:
        print(f"Fehler: {exc}", file=fehler_ausgabe)
        return EXIT_AUFRUFFEHLER
    except Exception as exc:
        print(
            f"Fehler beim E2E-Lauf: {type(exc).__name__}: {exc}",
            file=fehler_ausgabe,
        )
        return EXIT_FEHLER

    _gib_zusammenfassung_aus(ergebnis, root, ausgabe)
    return ergebnis.exit_code


if __name__ == "__main__":
    raise SystemExit(haupt())
