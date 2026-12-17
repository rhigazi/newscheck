"""Gebündelter Internet-Recherche-Runner über einen opencode-Agenten (A11)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from aggregator.beschaffung import uhr_jetzt
from aggregator.recherche import (
    RechercheAuftrag,
    RechercheErgebnis,
    RechercheLaufErgebnis,
    normalisiere_rechercheergebnis,
)

OPENCODE_BIN = "opencode"
STANDARD_AGENT = "rechercheur"
STANDARD_MODELL = "opencode-go/hy4-flash"
STANDARD_TIMEOUT_SEKUNDEN = 1200.0
AUFTRAG_DATEINAME = "recherche_auftrag.json"
ERGEBNISSE_DATEINAME = "recherche_ergebnisse.json"

# Der Agent meldet „gefunden"; A3 kennt diesen Status nicht und erwartet einen
# seiner STATUS_WERTE. „veroeffentlicht" ist die passende Entsprechung.
_STATUS_UMSETZUNG = {"gefunden": "veroeffentlicht"}


@dataclass(frozen=True)
class AgentenErgebnis:
    """Ausgang eines Agentendurchlaufs (nur für Fail-closed relevant)."""

    erfolg: bool
    fehler: str | None = None


class AgentRunner(Protocol):
    def __call__(
        self,
        befehl: Sequence[str],
        *,
        cwd: Path,
        timeout_sekunden: float,
    ) -> object: ...


def baue_recherche_befehl(
    auftrag_pfad: str | Path,
    prompt: str,
    *,
    opencode_bin: str = OPENCODE_BIN,
    agent: str = STANDARD_AGENT,
    modell: str = STANDARD_MODELL,
) -> list[str]:
    """Baut das exakte argv für den gebündelten Recherche-Agenten."""

    return [
        opencode_bin,
        "run",
        "--standalone",
        "--agent",
        agent,
        "--format",
        "json",
        "--auto",
        "--model",
        modell,
        "--file",
        str(auftrag_pfad),
        prompt,
    ]


def _baue_prompt(bezug: str, anzahl: int) -> str:
    return (
        f"Lies den angehängten Rechercheauftrag (Bezug {bezug}, {anzahl} Termine) "
        "und recherchiere zu JEDEM Termin im Internet das Ergebnis: Zahlen und "
        "deren Interpretation aus Nachrichten (z. B. dpa-AFX, Börse Stuttgart, "
        "Finanzportale). Schreibe das Ergebnis als JSON-Array mit einem Objekt je "
        f"Termin nach daten/laeufe/{bezug}/{ERGEBNISSE_DATEINAME}. Jeder Eintrag "
        "enthält termin_id, status, ergebnis, quellen (URL-Liste), hinweis und "
        "konfidenz. Bei keinem Fund: status 'nicht_gefunden', leeres ergebnis, "
        "keine Quelle und ein hinweis mit dem verwendeten Suchbegriff. "
        "Nie Zahlen oder Quellen erfinden."
    )


def _subprocess_agent_runner(
    befehl: Sequence[str],
    *,
    cwd: Path,
    timeout_sekunden: float,
) -> AgentenErgebnis:
    """Default-Runner: exakt das gebaute argv via subprocess ausführen."""

    try:
        prozess = subprocess.run(
            list(befehl),
            cwd=cwd,
            timeout=timeout_sekunden,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return AgentenErgebnis(
            False, f"Agenten-Timeout nach {timeout_sekunden}s: {exc}"
        )
    except FileNotFoundError as exc:
        return AgentenErgebnis(False, f"opencode-Binary nicht gefunden: {exc}")
    except OSError as exc:
        return AgentenErgebnis(False, f"Agentenstart fehlgeschlagen: {exc}")
    if prozess.returncode != 0:
        stderr = (prozess.stderr or "").strip()
        return AgentenErgebnis(
            False, f"Agentenfehler (exit {prozess.returncode}): {stderr}"
        )
    return AgentenErgebnis(True)


def _termin_id(termin: object) -> str:
    if isinstance(termin, RechercheAuftrag):
        return termin.termin_id.strip() or "unbekannt"
    wert = getattr(termin, "termin_id", None)
    if isinstance(termin, Mapping):
        wert = termin.get("termin_id")
    text = str(wert).strip() if wert is not None else ""
    return text or "unbekannt"


def _zu_auftrag(termin: object) -> RechercheAuftrag:
    """Akzeptiert RechercheAufträge wie auch beliebige Termin-Objekte (A3)."""

    from aggregator.recherche import auftrag_aus_termin

    return termin if isinstance(termin, RechercheAuftrag) else auftrag_aus_termin(termin)


def _nicht_gefunden(
    termin_id: str, hinweis: str, uhr: Callable[[], datetime]
) -> RechercheErgebnis:
    return normalisiere_rechercheergebnis(
        termin_id,
        {"status": "nicht_gefunden", "hinweis": hinweis},
        uhr=uhr,
    )


def _alle_nicht_gefunden(
    termin_ids: Sequence[str],
    hinweis: str,
    uhr: Callable[[], datetime],
) -> RechercheLaufErgebnis:
    return RechercheLaufErgebnis(
        ergebnisse=tuple(_nicht_gefunden(tid, hinweis, uhr) for tid in termin_ids)
    )


def _bereite_eintrag_vor(roh: object) -> object:
    """Mappt den Agenten-Status und die URL-Liste auf das A3-Format."""

    if not isinstance(roh, Mapping):
        return roh
    daten = dict(roh)
    status = daten.get("status")
    if isinstance(status, str):
        daten["status"] = _STATUS_UMSETZUNG.get(status.strip().lower(), status.strip())
    quellen = daten.get("quellen")
    if isinstance(quellen, (list, tuple)):
        daten["quellen"] = [
            {"url": quelle} if isinstance(quelle, str) else quelle
            for quelle in quellen
        ]
    return daten


def recherchiere_gebuendelt(
    termine: Iterable[object],
    *,
    bezug: str | None = None,
    projekt_root: Path | None = None,
    ziel_verzeichnis: Path | None = None,
    agent_runner: AgentRunner | None = None,
    opencode_bin: str = OPENCODE_BIN,
    agent: str = STANDARD_AGENT,
    modell: str = STANDARD_MODELL,
    timeout_sekunden: float = STANDARD_TIMEOUT_SEKUNDEN,
    uhr: Callable[[], datetime] = uhr_jetzt,
) -> RechercheLaufErgebnis:
    """Gibt alle Termine gebündelt an einen Agenten und normalisiert die Results.

    Bei jedem Fehler (Auftrag, Agent, Zeitüberschreitung, Ergebnisdatei) fallen
    alle Termine fail-closed auf ``nicht_gefunden`` zurück; es gibt keine
    Exception nach außen.
    """

    termin_liste = list(termine)
    termin_ids = [_termin_id(termin) for termin in termin_liste]
    root = Path(projekt_root) if projekt_root is not None else Path.cwd()

    try:
        auftraege = [_zu_auftrag(termin) for termin in termin_liste]
    except Exception as exc:
        return _alle_nicht_gefunden(
            termin_ids, f"Ungültiger Rechercheauftrag: {exc}", uhr
        )

    bezug_text = (bezug or "").strip()
    if not bezug_text:
        bezug_text = next(
            (
                (auftrag.bezugsdatum or "").strip()
                for auftrag in auftraege
                if auftrag.bezugsdatum and auftrag.bezugsdatum.strip()
            ),
            "unbekannt",
        )

    lauf_dir = (
        Path(ziel_verzeichnis)
        if ziel_verzeichnis is not None
        else root / "daten" / "laeufe" / bezug_text
    )
    auftrag_pfad = lauf_dir / AUFTRAG_DATEINAME
    ergebnisse_pfad = lauf_dir / ERGEBNISSE_DATEINAME
    auftrag_daten = {
        "bezug": bezug_text,
        "termine": [asdict(auftrag) for auftrag in auftraege],
    }
    befehl = baue_recherche_befehl(
        auftrag_pfad,
        _baue_prompt(bezug_text, len(auftraege)),
        opencode_bin=opencode_bin,
        agent=agent,
        modell=modell,
    )

    try:
        lauf_dir.mkdir(parents=True, exist_ok=True)
        auftrag_pfad.write_text(
            json.dumps(auftrag_daten, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        return _alle_nicht_gefunden(
            termin_ids, f"Rechercheauftrag konnte nicht geschrieben werden: {exc}", uhr
        )

    runner = agent_runner if agent_runner is not None else _subprocess_agent_runner
    try:
        agenten_ergebnis = runner(
            befehl, cwd=root, timeout_sekunden=timeout_sekunden
        )
    except Exception as exc:
        return _alle_nicht_gefunden(
            termin_ids, f"Agentenfehler: {type(exc).__name__}: {exc}", uhr
        )
    if isinstance(agenten_ergebnis, AgentenErgebnis) and not agenten_ergebnis.erfolg:
        return _alle_nicht_gefunden(
            termin_ids,
            agenten_ergebnis.fehler or "Agentendurchlauf fehlgeschlagen",
            uhr,
        )

    try:
        rohdaten = json.loads(ergebnisse_pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        return _alle_nicht_gefunden(
            termin_ids, f"Ergebnisdatei nicht lesbar: {exc}", uhr
        )
    if not isinstance(rohdaten, list):
        return _alle_nicht_gefunden(
            termin_ids, "Ergebnisdatei enthält kein JSON-Array", uhr
        )

    eintraege: dict[str, object] = {}
    for roh in rohdaten:
        if isinstance(roh, Mapping):
            termin_id = roh.get("termin_id")
            if isinstance(termin_id, str) and termin_id.strip():
                eintraege[termin_id.strip()] = roh

    ergebnisse: list[RechercheErgebnis] = []
    for termin_id in termin_ids:
        roh = eintraege.get(termin_id)
        if roh is None:
            ergebnisse.append(
                _nicht_gefunden(
                    termin_id, "Kein Agenteneintrag für diesen Termin", uhr
                )
            )
            continue
        ergebnisse.append(
            normalisiere_rechercheergebnis(
                termin_id, _bereite_eintrag_vor(roh), uhr=uhr
            )
        )
    return RechercheLaufErgebnis(ergebnisse=tuple(ergebnisse))
