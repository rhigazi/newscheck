"""Orchestrierung des OpenCode-Tageslaufs (A6, P2)."""

from __future__ import annotations

import importlib
import json
import os
import re
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Protocol

from aggregator.beschaffung import uhr_jetzt

STANDARD_AGENT = "news-browser"
STANDARD_TIMEOUT_SEKUNDEN = 1200.0
_DATUM_MUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validiere_datum(datum: str) -> str:
    if not isinstance(datum, str) or not _DATUM_MUSTER.fullmatch(datum):
        raise ValueError(
            f"Ungültiges Datum {datum!r} (erwartet YYYY-MM-DD)"
        )
    try:
        geprueft = date.fromisoformat(datum)
    except ValueError as exc:
        raise ValueError(
            f"Ungültiges Datum {datum!r} (erwartet YYYY-MM-DD)"
        ) from exc
    if geprueft.isoformat() != datum:
        raise ValueError(
            f"Ungültiges Datum {datum!r} (erwartet YYYY-MM-DD)"
        )
    return datum

ERLAUBTE_AGENTENSTATUS = (
    "erfolg",
    "teilweise",
    "blockiert",
    "nicht_gefunden",
    "fehler",
)
PFLICHTFELDER_TERMIN = (
    "termin_id",
    "quelle",
    "bezugsdatum",
    "termin_datum",
    "kategorie",
    "subjekt",
    "beschreibung",
)
_STATUS_ZU_EXIT = {
    "erfolg": 0,
    "teilweise": 1,
    "blockiert": 3,
    "nicht_gefunden": 1,
    "fehler": 1,
}

_ZIELSTRUKTUR = {
    "status": "erfolg | teilweise | blockiert | nicht_gefunden | fehler",
    "artikel_url": "string | null",
    "termine": [
        {
            "termin_id": "string",
            "quelle": "string",
            "bezugsdatum": "YYYY-MM-DD",
            "termin_datum": "YYYY-MM-DD",
            "kategorie": "unternehmen | konjunktur | sonstiges",
            "uhrzeit": "HH:MM | null",
            "land": "string | null",
            "subjekt": "string",
            "beschreibung": "string",
            "quelle_url": "string | null",
            "rohdaten_pfad": "string | null",
        }
    ],
    "recherchiert": "int",
    "nicht_gefunden": "int",
    "belege": ["string"],
    "fehler": "string | null",
}


@dataclass
class AgentErgebnis:
    status: str
    artikel_url: str | None
    termine: list[dict]
    recherchiert: int
    nicht_gefunden: int
    belege: list[str]
    fehler: str | None = None
    fehler_code: str | None = None


class AgentErgebnisFehler(Exception):
    def __init__(self, code: str, meldung: str) -> None:
        super().__init__(meldung)
        self.code = code
        self.meldung = meldung


def _ist_int(wert: object) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool)


def _optional_text(wert: object, feld: str) -> str | None:
    if wert is None or isinstance(wert, str):
        return wert
    raise AgentErgebnisFehler(
        "agent_json_ungueltig", f"Feld '{feld}' muss String oder null sein"
    )


def validiere_agent_ergebnis(roh: object) -> AgentErgebnis:
    if not isinstance(roh, dict):
        raise AgentErgebnisFehler(
            "agent_json_ungueltig",
            "Agentenantwort ist kein JSON-Objekt",
        )

    status = roh.get("status")
    if not isinstance(status, str) or status not in ERLAUBTE_AGENTENSTATUS:
        raise AgentErgebnisFehler(
            "agent_json_ungueltig",
            f"Feld 'status' fehlt oder ist unbekannt: {status!r}",
        )

    artikel_url = _optional_text(roh.get("artikel_url"), "artikel_url")

    termine_roh = roh.get("termine")
    if not isinstance(termine_roh, list):
        raise AgentErgebnisFehler(
            "agent_json_ungueltig",
            "Feld 'termine' muss eine Liste sein",
        )
    termine: list[dict] = []
    for index, termin in enumerate(termine_roh):
        if not isinstance(termin, dict):
            raise AgentErgebnisFehler(
                "agent_json_ungueltig",
                f"Termin {index} ist kein JSON-Objekt",
            )
        for feld in PFLICHTFELDER_TERMIN:
            if feld not in termin or termin[feld] is None:
                raise AgentErgebnisFehler(
                    "agent_json_ungueltig",
                    f"Termin {index} fehlt Pflichtfeld '{feld}'",
                )
        termine.append(termin)

    recherchiert_roh = roh.get("recherchiert", 0)
    if not _ist_int(recherchiert_roh):
        raise AgentErgebnisFehler(
            "agent_json_ungueltig",
            "Feld 'recherchiert' muss int sein",
        )
    nicht_gefunden_roh = roh.get("nicht_gefunden", 0)
    if not _ist_int(nicht_gefunden_roh):
        raise AgentErgebnisFehler(
            "agent_json_ungueltig",
            "Feld 'nicht_gefunden' muss int sein",
        )

    if "belege" in roh:
        belege_roh = roh["belege"]
        if not isinstance(belege_roh, list) or not all(
            isinstance(eintrag, str) for eintrag in belege_roh
        ):
            raise AgentErgebnisFehler(
                "agent_json_ungueltig",
                "Feld 'belege' muss eine Liste von Strings sein",
            )
        belege = list(belege_roh)
    else:
        belege = []

    fehler = _optional_text(roh.get("fehler"), "fehler")
    fehler_code = _optional_text(roh.get("fehler_code"), "fehler_code")

    return AgentErgebnis(
        status=status,
        artikel_url=artikel_url,
        termine=termine,
        recherchiert=recherchiert_roh,
        nicht_gefunden=nicht_gefunden_roh,
        belege=belege,
        fehler=fehler,
        fehler_code=fehler_code,
    )


@dataclass
class TageslaufBericht:
    lauf_id: str
    datum: str
    quelle: str
    status: str
    session_id: str | None
    startzeit: str
    endzeit: str
    dauer_sekunden: float
    artikel_url: str | None
    terminanzahl: int
    recherchiert: int
    nicht_gefunden: int
    schreibziele: list[str]
    belege: list[str]
    ereignis_log: str | None
    agent_antwort_pfad: str | None
    fehler: str | None
    fehler_code: str | None
    dry_run: bool

    def als_dict(self) -> dict:
        return asdict(self)


def _schreibe_text_atomar(ziel: Path, inhalt: str) -> None:
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{ziel.name}.", suffix=".tmp", dir=ziel.parent
    )
    tmp_pfad = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp_pfad, ziel)
    except BaseException:
        tmp_pfad.unlink(missing_ok=True)
        raise


def schreibe_tageslaufbericht(pfad: Path, bericht: TageslaufBericht) -> None:
    inhalt = json.dumps(bericht.als_dict(), ensure_ascii=False, indent=2) + "\n"
    _schreibe_text_atomar(Path(pfad), inhalt)


class TerminWriter(Protocol):
    def schreibe(
        self,
        termine: list[dict],
        *,
        datum: str,
        quelle: str,
        lauf_id: str,
        projekt_root: Path,
        force: bool = False,
    ) -> list[str]: ...


class WriterNichtVerfuegbar(Exception):
    pass


class StandardWriterAdapter:
    def schreibe(
        self,
        termine: list[dict],
        *,
        datum: str,
        quelle: str,
        lauf_id: str,
        projekt_root: Path,
        force: bool = False,
    ) -> list[str]:
        try:
            modul = importlib.import_module("aggregator.writer")
        except ImportError as exc:
            raise WriterNichtVerfuegbar(
                f"Writer-Modul aggregator.writer nicht verfügbar: {exc}"
            ) from exc
        schreibe_termine = getattr(modul, "schreibe_termine", None)
        if callable(schreibe_termine):
            ergebnis = schreibe_termine(
                termine,
                datum=datum,
                quelle=quelle,
                lauf_id=lauf_id,
                projekt_root=projekt_root,
                force=force,
            )
            return list(ergebnis or [])
        schreibe_wochendateien = getattr(
            modul, "schreibe_wochendateien", None
        )
        if not callable(schreibe_wochendateien):
            raise WriterNichtVerfuegbar(
                "aggregator.writer bietet weder schreibe_termine noch "
                "schreibe_wochendateien"
            )
        root = Path(projekt_root)
        ergebnis = schreibe_wochendateien(
            termine,
            lauf_id=lauf_id,
            quelle=quelle,
            bezugsdatum=datum,
            projekt_root=root,
        )
        geschrieben = getattr(ergebnis, "geschrieben", ())
        return [_relativ_posix(pfad, root) for pfad in geschrieben]


def _relativ_posix(pfad: Path, projekt_root: Path) -> str:
    pfad = Path(pfad)
    try:
        return pfad.relative_to(projekt_root).as_posix()
    except ValueError:
        return pfad.as_posix()


def _prompt(datum: str, quelle: str) -> str:
    return (
        f"Führe den Newscheck-Tageslauf für {datum} (Quelle: {quelle}) aus. "
        "Beachte den angehängten Auftrag (--file) und antworte ausschließlich "
        "mit dem geforderten JSON-Objekt."
    )


def _baue_opencode_befehl(
    *,
    datum: str,
    auftrag: str,
    prompt: str,
    opencode_bin: str,
    agent: str,
) -> list[str]:
    return [
        str(opencode_bin),
        "run",
        "--standalone",
        "--agent",
        str(agent),
        "--format",
        "json",
        "--auto",
        "--title",
        f"Newscheck {datum}",
        "--file",
        auftrag,
        prompt,
    ]


def plane_lauf(
    *,
    datum: str,
    quelle: str,
    projekt_root: Path,
    lauf_id: str,
    opencode_bin: str = "opencode",
    agent: str = STANDARD_AGENT,
    dry_run: bool = True,
) -> dict:
    datum = _validiere_datum(datum)
    del projekt_root
    lauf_rel = f"daten/laeufe/{datum}"
    auftrag_rel = f"{lauf_rel}/auftrag.json"
    prompt = _prompt(datum, quelle)
    return {
        "lauf_id": lauf_id,
        "datum": datum,
        "quelle": quelle,
        "dry_run": bool(dry_run),
        "opencode_befehl": _baue_opencode_befehl(
            datum=datum,
            auftrag=auftrag_rel,
            prompt=prompt,
            opencode_bin=opencode_bin,
            agent=agent,
        ),
        "auftrag": auftrag_rel,
        "laufbericht": f"{lauf_rel}/lauf.json",
        "ereignisse": f"{lauf_rel}/opencode_events.jsonl",
        "belege": f"daten/roh/{datum}/",
    }


@dataclass
class TageslaufErgebnis:
    status: str
    exit_code: int
    bericht: TageslaufBericht | None = None
    laufbericht_pfad: Path | None = None
    uebersprungen: bool = False
    plan: dict | None = None


def _parse_json_antwort(text: str | None) -> object:
    if not text:
        return None
    inhalt = text.strip()
    zeilen = inhalt.splitlines()
    if zeilen and zeilen[0].strip().startswith("```"):
        zeilen = zeilen[1:]
    if zeilen and zeilen[-1].strip().startswith("```"):
        zeilen = zeilen[:-1]
    inhalt = "\n".join(zeilen).strip()
    if not inhalt:
        return None
    try:
        return json.loads(inhalt)
    except (json.JSONDecodeError, TypeError):
        return None


def _str_oder_none(wert: object) -> str | None:
    return wert if isinstance(wert, str) else None


def _str_liste(wert: object) -> list[str]:
    if not isinstance(wert, list):
        return []
    return [str(eintrag) for eintrag in wert]


def _int_wert(wert: object, standard: int = 0) -> int:
    if _ist_int(wert):
        return wert
    try:
        return int(wert)
    except (TypeError, ValueError):
        return standard


def _float_wert(wert: object, standard: float = 0.0) -> float:
    try:
        return float(wert)
    except (TypeError, ValueError):
        return standard


def _bericht_aus_dict(
    daten: dict, *, datum: str, quelle: str
) -> TageslaufBericht:
    return TageslaufBericht(
        lauf_id=str(daten.get("lauf_id") or ""),
        datum=str(daten.get("datum") or datum),
        quelle=str(daten.get("quelle") or quelle),
        status=str(daten.get("status") or "erfolg"),
        session_id=_str_oder_none(daten.get("session_id")),
        startzeit=str(daten.get("startzeit") or ""),
        endzeit=str(daten.get("endzeit") or ""),
        dauer_sekunden=_float_wert(daten.get("dauer_sekunden"), 0.0),
        artikel_url=_str_oder_none(daten.get("artikel_url")),
        terminanzahl=_int_wert(daten.get("terminanzahl"), 0),
        recherchiert=_int_wert(daten.get("recherchiert"), 0),
        nicht_gefunden=_int_wert(daten.get("nicht_gefunden"), 0),
        schreibziele=_str_liste(daten.get("schreibziele")),
        belege=_str_liste(daten.get("belege")),
        ereignis_log=_str_oder_none(daten.get("ereignis_log")),
        agent_antwort_pfad=_str_oder_none(daten.get("agent_antwort_pfad")),
        fehler=_str_oder_none(daten.get("fehler")),
        fehler_code=_str_oder_none(daten.get("fehler_code")),
        dry_run=bool(daten.get("dry_run", False)),
    )


def _schreibe_events(pfad: Path, ereignisse: list) -> None:
    zeilen = [json.dumps(event, ensure_ascii=False) for event in ereignisse]
    inhalt = "\n".join(zeilen) + ("\n" if zeilen else "")
    pfad.write_text(inhalt, encoding="utf-8")


def fuehre_tageslauf_aus(
    *,
    datum: str,
    projekt_root: Path,
    quelle: str = "boerse-stuttgart",
    dry_run: bool = False,
    force: bool = False,
    lauf_id: str | None = None,
    runner=None,
    writer: TerminWriter | None = None,
    uhr: Callable[[], datetime] = uhr_jetzt,
    opencode_bin: str = "opencode",
    agent: str = STANDARD_AGENT,
    timeout_sekunden: float = STANDARD_TIMEOUT_SEKUNDEN,
) -> TageslaufErgebnis:
    datum = _validiere_datum(datum)
    projekt_root = Path(projekt_root)
    if lauf_id is None:
        lauf_id = uuid.uuid4().hex

    if dry_run:
        plan = plane_lauf(
            datum=datum,
            quelle=quelle,
            projekt_root=projekt_root,
            lauf_id=lauf_id,
            opencode_bin=opencode_bin,
            agent=agent,
            dry_run=True,
        )
        return TageslaufErgebnis(
            status="geplant",
            exit_code=0,
            bericht=None,
            laufbericht_pfad=None,
            uebersprungen=False,
            plan=plan,
        )

    lauf_rel = f"daten/laeufe/{datum}"
    lauf_verzeichnis = projekt_root / "daten" / "laeufe" / datum
    laufbericht_pfad = lauf_verzeichnis / "lauf.json"
    lock_pfad = lauf_verzeichnis / ".lauf.lock"
    auftrag_pfad = lauf_verzeichnis / "auftrag.json"
    events_pfad = lauf_verzeichnis / "opencode_events.jsonl"
    antwort_pfad = lauf_verzeichnis / "agent_antwort.txt"
    beleg_verzeichnis = projekt_root / "daten" / "roh" / datum
    events_rel = f"{lauf_rel}/opencode_events.jsonl"
    antwort_rel = f"{lauf_rel}/agent_antwort.txt"

    lock_gehalten = False
    try:
        lauf_verzeichnis.mkdir(parents=True, exist_ok=True)
        try:
            lock_fd = os.open(
                lock_pfad,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o644,
            )
        except FileExistsError:
            jetzt = uhr()
            bericht = TageslaufBericht(
                lauf_id=lauf_id,
                datum=datum,
                quelle=quelle,
                status="fehler",
                session_id=None,
                startzeit=jetzt.isoformat(),
                endzeit=jetzt.isoformat(),
                dauer_sekunden=0.0,
                artikel_url=None,
                terminanzahl=0,
                recherchiert=0,
                nicht_gefunden=0,
                schreibziele=[],
                belege=[],
                ereignis_log=None,
                agent_antwort_pfad=None,
                fehler=f"Lauf für {datum} ist gesperrt: {lock_pfad.name} existiert",
                fehler_code="lauf_gesperrt",
                dry_run=False,
            )
            return TageslaufErgebnis(
                status="fehler",
                exit_code=1,
                bericht=bericht,
                laufbericht_pfad=None,
                uebersprungen=False,
                plan=None,
            )

        lock_gehalten = True
        with os.fdopen(lock_fd, "w", encoding="utf-8") as lock_datei:
            lock_datei.write(f"{lauf_id}\n")

        if not force and laufbericht_pfad.exists():
            try:
                vorhanden = json.loads(
                    laufbericht_pfad.read_text(encoding="utf-8")
                )
            except (OSError, json.JSONDecodeError):
                vorhanden = None
            if isinstance(vorhanden, dict) and vorhanden.get("status") == "erfolg":
                bericht = _bericht_aus_dict(
                    vorhanden, datum=datum, quelle=quelle
                )
                return TageslaufErgebnis(
                    status="erfolg",
                    exit_code=0,
                    bericht=bericht,
                    laufbericht_pfad=laufbericht_pfad,
                    uebersprungen=True,
                    plan=None,
                )

        startzeit = uhr()
        beleg_verzeichnis.mkdir(parents=True, exist_ok=True)
        prompt = _prompt(datum, quelle)
        auftrag = {
            "lauf_id": lauf_id,
            "datum": datum,
            "bezugsdatum": datum,
            "quelle": quelle,
            "zielstruktur": _ZIELSTRUKTUR,
            "ausgabepfad": f"{lauf_rel}/agent_antwort.json",
            "belegverzeichnis": f"daten/roh/{datum}/",
        }
        _schreibe_text_atomar(
            auftrag_pfad,
            json.dumps(auftrag, ensure_ascii=False, indent=2) + "\n",
        )

        session_id: str | None = None
        artikel_url: str | None = None
        termine: list[dict] = []
        recherchiert = 0
        nicht_gefunden = 0
        belege: list[str] = []
        schreibziele: list[str] = []
        fehler: str | None = None
        fehler_code: str | None = None
        status = "fehler"
        ereignis_log: str | None = None
        agent_antwort_pfad: str | None = None

        roh_ergebnis = None
        runner_ausnahme: Exception | None = None
        try:
            if runner is None:
                from aggregator import opencode_runner

                roh_ergebnis = opencode_runner.run_opencode(
                    datum=datum,
                    auftrag_pfad=auftrag_pfad,
                    prompt=prompt,
                    timeout_sekunden=timeout_sekunden,
                    cwd=projekt_root,
                    opencode_bin=opencode_bin,
                    agent=agent,
                )
            else:
                roh_ergebnis = runner(
                    datum=datum,
                    auftrag_pfad=auftrag_pfad,
                    prompt=prompt,
                    timeout_sekunden=timeout_sekunden,
                    cwd=projekt_root,
                )
        except Exception as exc:
            runner_ausnahme = exc

        if runner_ausnahme is not None:
            status = "fehler"
            fehler_code = "runner_fehler"
            fehler = (
                f"Runner-Fehler: {type(runner_ausnahme).__name__}: "
                f"{runner_ausnahme}"
            )
        else:
            session_id = getattr(roh_ergebnis, "session_id", None)
            letzte_antwort = getattr(roh_ergebnis, "letzte_antwort", None)
            antwort_json = getattr(roh_ergebnis, "antwort_json", None)
            ereignisse = getattr(roh_ergebnis, "ereignisse", None) or []
            exit_code_runner = getattr(roh_ergebnis, "exit_code", None)
            timed_out = bool(getattr(roh_ergebnis, "timed_out", False))
            runner_fehler = getattr(roh_ergebnis, "fehler", None)
            runner_fehler_code = getattr(roh_ergebnis, "fehler_code", None)
            stderr = getattr(roh_ergebnis, "stderr", "") or ""

            _schreibe_events(events_pfad, list(ereignisse))
            antwort_pfad.write_text(
                letzte_antwort if letzte_antwort is not None else "",
                encoding="utf-8",
            )
            ereignis_log = events_rel
            agent_antwort_pfad = antwort_rel

            if (
                runner_fehler_code is not None
                or timed_out
                or runner_fehler is not None
                or exit_code_runner != 0
            ):
                status = "fehler"
                fehler_code = runner_fehler_code
                if fehler_code is None:
                    if timed_out:
                        fehler_code = "timeout"
                    elif exit_code_runner not in (0, None):
                        fehler_code = "opencode_exitcode"
                    else:
                        fehler_code = "runner_fehler"
                teile: list[str] = []
                if runner_fehler:
                    teile.append(str(runner_fehler))
                if stderr.strip():
                    teile.append(stderr.strip())
                if not teile:
                    if timed_out:
                        teile.append(
                            "OpenCode-Lauf hat das Zeitlimit überschritten"
                        )
                    else:
                        teile.append(
                            "OpenCode-Lauf fehlgeschlagen "
                            f"(exit_code={exit_code_runner}, "
                            f"fehler_code={fehler_code})"
                        )
                fehler = ": ".join(teile)
            else:
                roh_json = antwort_json
                if roh_json is None and letzte_antwort is not None:
                    roh_json = _parse_json_antwort(letzte_antwort)
                try:
                    agent_ergebnis = validiere_agent_ergebnis(roh_json)
                except AgentErgebnisFehler as exc:
                    status = "fehler"
                    fehler_code = exc.code
                    fehler = exc.meldung
                else:
                    status = agent_ergebnis.status
                    artikel_url = agent_ergebnis.artikel_url
                    termine = agent_ergebnis.termine
                    recherchiert = agent_ergebnis.recherchiert
                    nicht_gefunden = agent_ergebnis.nicht_gefunden
                    belege = agent_ergebnis.belege
                    fehler = agent_ergebnis.fehler
                    fehler_code = agent_ergebnis.fehler_code
                    if status in ("erfolg", "teilweise"):
                        writer_instanz = (
                            writer
                            if writer is not None
                            else StandardWriterAdapter()
                        )
                        try:
                            ergebnis_writer = writer_instanz.schreibe(
                                termine,
                                datum=datum,
                                quelle=quelle,
                                lauf_id=lauf_id,
                                projekt_root=projekt_root,
                                force=force,
                            )
                            schreibziele = list(ergebnis_writer or [])
                        except WriterNichtVerfuegbar as exc:
                            status = "teilweise"
                            fehler_code = "writer_nicht_verfuegbar"
                            schreibziele = []
                            fehler = (
                                str(exc)
                                or "Termin-Writer ist nicht verfügbar"
                            )
                        except Exception as exc:
                            status = "fehler"
                            fehler_code = "writer_fehler"
                            schreibziele = []
                            fehler = (
                                f"Writer-Fehler: {type(exc).__name__}: {exc}"
                            )

        endzeit = uhr()
        dauer_sekunden = (endzeit - startzeit).total_seconds()
        bericht = TageslaufBericht(
            lauf_id=lauf_id,
            datum=datum,
            quelle=quelle,
            status=status,
            session_id=session_id,
            startzeit=startzeit.isoformat(),
            endzeit=endzeit.isoformat(),
            dauer_sekunden=float(dauer_sekunden),
            artikel_url=artikel_url,
            terminanzahl=len(termine),
            recherchiert=recherchiert,
            nicht_gefunden=nicht_gefunden,
            schreibziele=list(schreibziele),
            belege=list(belege),
            ereignis_log=ereignis_log,
            agent_antwort_pfad=agent_antwort_pfad,
            fehler=fehler,
            fehler_code=fehler_code,
            dry_run=False,
        )
        schreibe_tageslaufbericht(laufbericht_pfad, bericht)
        return TageslaufErgebnis(
            status=status,
            exit_code=_STATUS_ZU_EXIT.get(status, 1),
            bericht=bericht,
            laufbericht_pfad=laufbericht_pfad,
            uebersprungen=False,
            plan=None,
        )
    finally:
        if lock_gehalten:
            try:
                lock_pfad.unlink()
            except FileNotFoundError:
                pass
