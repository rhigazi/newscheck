"""Laufbericht und atomarer JSON-Schreiber (A1, P4)."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Laufbericht:
    lauf_id: str
    datum: str
    quelle: str
    status: str
    artikel_url: str | None = None
    abgerufen_am: str = ""
    bezugsdatum: str = ""
    belege: list[str] = field(default_factory=list)
    fehler: str | None = None
    fehler_code: str | None = None
    quellen_abrufe: list[dict] = field(default_factory=list)
    recherchiert: int = 0
    nicht_gefunden: int = 0
    gestartet_am: str = ""
    beendet_am: str = ""
    dauer_sekunden: float | None = None
    session_id: str | None = None
    terminanzahl: int = 0
    schreibziele: list[str] = field(default_factory=list)
    teilresultate: list[dict] = field(default_factory=list)
    vorlauf_lauf_id: str | None = None


def schreibe_laufbericht(pfad: Path, bericht: Laufbericht) -> None:
    """Schreibt den Laufbericht atomar als UTF-8-JSON (Temp-Datei + os.replace)."""

    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(asdict(bericht), ensure_ascii=False, indent=2) + "\n"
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
