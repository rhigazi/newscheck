"""Nicht-interaktiver OpenCode-Runner für den Tageslauf (A6)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from aggregator.beschaffung import uhr_jetzt

OPENCODE_BIN = "opencode"
STANDARD_AGENT = "news-browser"
STANDARD_TIMEOUT_SEKUNDEN = 1200.0


@dataclass
class OpenCodeStream:
    """Aus dem JSON-Event-Stream geparste OpenCode-Ausgabe."""

    ereignisse: list[dict]
    session_id: str | None
    letzte_antwort: str | None
    ungueltige_zeilen: int = 0


@dataclass
class RunnerErgebnis:
    """Ergebnis eines OpenCode-Laufs inklusive Fehler- und Zeitinformationen."""

    exit_code: int | None
    session_id: str | None
    letzte_antwort: str | None
    antwort_json: dict | None
    ereignisse: list[dict]
    ungueltige_zeilen: int
    timed_out: bool
    dauer_sekunden: float
    stderr: str
    fehler: str | None
    fehler_code: str | None


def baue_opencode_befehl(
    datum: str,
    auftrag_pfad: str | Path,
    prompt: str,
    *,
    opencode_bin: str = OPENCODE_BIN,
    agent: str = STANDARD_AGENT,
    session_id: str | None = None,
) -> list[str]:
    """Baut das exakte argv für den nicht-interaktiven OpenCode-Aufruf."""

    befehl = [
        opencode_bin,
        "run",
        "--standalone",
    ]
    if session_id is not None:
        befehl.extend(["--session", session_id])
    befehl.extend(
        [
            "--agent",
            agent,
            "--format",
            "json",
            "--auto",
            "--title",
            f"Newscheck {datum}",
            "--file",
            str(auftrag_pfad),
            prompt,
        ]
    )
    return befehl


def parse_opencode_stream(stdout: str) -> OpenCodeStream:
    """Parst JSONL-Events zeilenweise und sammelt Session-ID und Textteile."""

    ereignisse: list[dict] = []
    texte: list[str] = []
    session_id: str | None = None
    ungueltige_zeilen = 0

    for rohzeile in (stdout or "").splitlines():
        zeile = rohzeile.strip()
        if not zeile:
            continue
        try:
            event = json.loads(zeile)
        except (json.JSONDecodeError, TypeError, ValueError):
            ungueltige_zeilen += 1
            continue
        if not isinstance(event, dict):
            ungueltige_zeilen += 1
            continue
        ereignisse.append(event)
        if session_id is None:
            session_id = _finde_session_id(event)
        text = _extrahiere_text(event)
        if text is not None:
            texte.append(text)

    return OpenCodeStream(
        ereignisse=ereignisse,
        session_id=session_id,
        letzte_antwort="".join(texte) if texte else None,
        ungueltige_zeilen=ungueltige_zeilen,
    )


def parse_letzte_json_antwort(text: str | None) -> dict | None:
    """Parst die letzte Agentenantwort als JSON-Objekt (optional mit Fence)."""

    if not isinstance(text, str):
        return None
    roh = text.strip()
    if roh.startswith("```"):
        zeilen = roh.splitlines()
        if len(zeilen) == 1:
            inhalt = zeilen[0][3:]
            if inhalt.lower().startswith("json"):
                inhalt = inhalt[4:]
            if inhalt.endswith("```"):
                inhalt = inhalt[:-3]
            roh = inhalt.strip()
        else:
            zeilen = zeilen[1:]
            if zeilen and zeilen[-1].strip().startswith("```"):
                zeilen = zeilen[:-1]
            roh = "\n".join(zeilen).strip()
    if not roh:
        return None
    try:
        objekt = json.loads(roh)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
    if not isinstance(objekt, dict):
        return None
    return objekt


def run_opencode(
    datum: str,
    auftrag_pfad: str | Path,
    prompt: str,
    *,
    opencode_bin: str = OPENCODE_BIN,
    agent: str = STANDARD_AGENT,
    timeout_sekunden: float = STANDARD_TIMEOUT_SEKUNDEN,
    session_id: str | None = None,
    cwd: Path | None = None,
    prozess_start=subprocess.Popen,
    uhr=uhr_jetzt,
) -> RunnerErgebnis:
    """Startet OpenCode, erzwingt den Timeout und liefert ein RunnerErgebnis."""

    befehl = baue_opencode_befehl(
        datum,
        auftrag_pfad,
        prompt,
        opencode_bin=opencode_bin,
        agent=agent,
        session_id=session_id,
    )
    start = uhr()

    def _dauer_sekunden() -> float:
        return max(0.0, (uhr() - start).total_seconds())

    try:
        prozess = prozess_start(
            befehl,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            cwd=cwd,
        )
    except FileNotFoundError as exc:
        return RunnerErgebnis(
            exit_code=None,
            session_id=session_id,
            letzte_antwort=None,
            antwort_json=None,
            ereignisse=[],
            ungueltige_zeilen=0,
            timed_out=False,
            dauer_sekunden=_dauer_sekunden(),
            stderr="",
            fehler=f"opencode-Binary nicht gefunden: {exc}",
            fehler_code="opencode_nicht_gefunden",
        )
    except OSError as exc:
        return RunnerErgebnis(
            exit_code=None,
            session_id=session_id,
            letzte_antwort=None,
            antwort_json=None,
            ereignisse=[],
            ungueltige_zeilen=0,
            timed_out=False,
            dauer_sekunden=_dauer_sekunden(),
            stderr="",
            fehler=f"opencode konnte nicht gestartet werden: {exc}",
            fehler_code="start_fehler",
        )

    timed_out = False
    stdout = ""
    stderr = ""
    try:
        stdout, stderr = prozess.communicate(timeout=timeout_sekunden)
    except subprocess.TimeoutExpired:
        timed_out = True
        stdout, stderr = _beende_prozess(prozess)
    except OSError as exc:
        _beende_prozess(prozess)
        return RunnerErgebnis(
            exit_code=None,
            session_id=session_id,
            letzte_antwort=None,
            antwort_json=None,
            ereignisse=[],
            ungueltige_zeilen=0,
            timed_out=False,
            dauer_sekunden=_dauer_sekunden(),
            stderr="",
            fehler=f"opencode-Prozess fehlgeschlagen: {exc}",
            fehler_code="start_fehler",
        )

    dauer = _dauer_sekunden()
    stdout = stdout if isinstance(stdout, str) else ""
    stderr = stderr if isinstance(stderr, str) else ""
    stream = parse_opencode_stream(stdout)
    antwort_json = parse_letzte_json_antwort(stream.letzte_antwort)
    exit_code = getattr(prozess, "returncode", None)
    ergebnis_session_id = (
        stream.session_id if stream.session_id is not None else session_id
    )

    if timed_out:
        fehler = f"opencode-Timeout nach {timeout_sekunden:.1f} Sekunden"
        fehler_code = "timeout"
    elif exit_code == 0:
        fehler = None
        fehler_code = None
    else:
        if stderr.strip():
            fehler = (
                f"opencode beendete mit Exit-Code {exit_code}: {stderr.strip()}"
            )
        else:
            fehler = f"opencode beendete mit Exit-Code {exit_code}"
        fehler_code = "opencode_exitcode"

    return RunnerErgebnis(
        exit_code=exit_code,
        session_id=ergebnis_session_id,
        letzte_antwort=stream.letzte_antwort,
        antwort_json=antwort_json,
        ereignisse=stream.ereignisse,
        ungueltige_zeilen=stream.ungueltige_zeilen,
        timed_out=timed_out,
        dauer_sekunden=dauer,
        stderr=stderr,
        fehler=fehler,
        fehler_code=fehler_code,
    )


def _finde_session_id(wert: object) -> str | None:
    """Sucht rekursiv die erste Session-ID in einem Event."""

    if isinstance(wert, dict):
        for schluessel in ("sessionID", "session_id"):
            kandidat = wert.get(schluessel)
            if isinstance(kandidat, str) and kandidat:
                return kandidat
        for kind in wert.values():
            gefunden = _finde_session_id(kind)
            if gefunden is not None:
                return gefunden
    elif isinstance(wert, list):
        for kind in wert:
            gefunden = _finde_session_id(kind)
            if gefunden is not None:
                return gefunden
    return None


def _extrahiere_text(event: dict) -> str | None:
    """Liest Text aus `event["text"]` oder `event["part"]["text"]`."""

    text = event.get("text")
    if isinstance(text, str):
        return text
    part = event.get("part")
    if isinstance(part, dict):
        part_text = part.get("text")
        if isinstance(part_text, str):
            return part_text
    return None


def _beende_prozess(prozess) -> tuple[str, str]:
    """Beendet einen hängenden Prozess (terminate, bei Fehler kill) und räumt auf."""

    try:
        prozess.terminate()
    except OSError:
        try:
            prozess.kill()
        except OSError:
            pass
    try:
        ausgabe = prozess.communicate()
    except Exception:
        return "", ""
    if isinstance(ausgabe, tuple) and len(ausgabe) >= 2:
        stdout = ausgabe[0] if isinstance(ausgabe[0], str) else ""
        stderr = ausgabe[1] if isinstance(ausgabe[1], str) else ""
        return stdout, stderr
    return "", ""
