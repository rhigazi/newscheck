"""Gebündelter Internet-Recherche-Runner über einen opencode-Agenten (A11)."""

from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from aggregator.beschaffung import uhr_jetzt
from aggregator.quellen.boerse_stuttgart import (
    LeererInhaltFehler,
    extrahiere_artikeltext,
)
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
EINTRAEGE_DATEINAME = "nachrichten_eintraege.json"
ARTIKEL_TIMEOUT_SEKUNDEN = 15.0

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
        "und recherchiere zu JEDEM Termin das Ergebnis. Suche zuerst mit "
        f"site:boerse-stuttgart.de und dem Vortagsdatum; erst bei keinem Treffer "
        "allgemein im Internet (z. B. dpa-AFX, Finanzportale). Zahlen und deren "
        "Interpretation stammen ausschließlich aus den gefundenen Nachrichten. "
        "Schreibe das Ergebnis als JSON-Array mit einem Objekt je "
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


_STOPWORTER = frozenset(
    {
        "und", "der", "die", "das", "den", "dem", "des", "mit", "von", "vom",
        "zum", "zur", "im", "in", "am", "an", "auf", "bei", "für", "aus",
        "neu", "neue", "nach", "sich", "ist", "sind", "wird", "werden",
    }
)
_TOKEN_MUSTER = re.compile(r"[^a-z0-9äöüß]+")
_SATZ_MUSTER = re.compile(r"(?<=[.!?])\s+")


def _tokens(text: object) -> set[str]:
    if not isinstance(text, str):
        return set()
    return {
        token
        for token in _TOKEN_MUSTER.split(text.casefold())
        if len(token) >= 4 and token not in _STOPWORTER
    }


def _gueltige_url(wert: object) -> str | None:
    if not isinstance(wert, str):
        return None
    url = wert.strip()
    try:
        teile = urlsplit(url)
    except ValueError:
        return None
    if teile.scheme.lower() not in ("http", "https") or not teile.hostname:
        return None
    return url


def _passt_eintrag(auftrag: RechercheAuftrag, eintrag: Mapping) -> bool:
    titel_tokens = _tokens(eintrag.get("titel"))
    subjekt_tokens = _tokens(auftrag.subjekt)
    if not titel_tokens or not subjekt_tokens:
        return False
    treffer = len(subjekt_tokens & titel_tokens)
    if len(subjekt_tokens) == 1:
        return treffer == 1
    if treffer >= max(2, len(subjekt_tokens) - 1):
        return True
    return treffer >= 1 and bool(_tokens(auftrag.beschreibung) & titel_tokens)


def _lade_eintraege(root: Path, bezug: str) -> list[Mapping]:
    pfad = root / "daten" / "roh" / bezug / EINTRAEGE_DATEINAME
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if isinstance(daten, Mapping):
        daten = daten.get("eintraege")
    if not isinstance(daten, list):
        return []
    return [eintrag for eintrag in daten if isinstance(eintrag, Mapping)]


def _standard_artikel_lader(url: str) -> str | None:
    try:
        with urllib.request.urlopen(
            url, timeout=ARTIKEL_TIMEOUT_SEKUNDEN
        ) as antwort:
            return antwort.read().decode("utf-8", errors="replace")
    except Exception:
        return None


def _ergebnis_aus_artikel(text: object) -> str:
    """Übernimmt Zahlen und Interpretation aus dem Artikeltext (ohne Zusatz)."""

    normalisiert = " ".join(str(text or "").split())
    if not normalisiert:
        return ""
    auswahl: list[str] = []
    laenge = 0
    for satz in _SATZ_MUSTER.split(normalisiert):
        if auswahl and laenge + len(satz) > 600:
            break
        auswahl.append(satz)
        laenge += len(satz)
    return " ".join(auswahl)


def _lokale_ergebnisse(
    auftraege: Sequence[RechercheAuftrag],
    root: Path,
    bezug: str,
    artikel_lader: Callable[[str], str | None],
    uhr: Callable[[], datetime],
) -> dict[str, RechercheErgebnis]:
    """Stufe 1: Treffer aus den lokal gesammelten Börse-Stuttgart-Einträgen."""

    eintraege = _lade_eintraege(root, bezug)
    gefunden: dict[str, RechercheErgebnis] = {}
    for auftrag in auftraege:
        for eintrag in eintraege:
            if not _passt_eintrag(auftrag, eintrag):
                continue
            url = _gueltige_url(eintrag.get("url"))
            if url is None:
                continue
            try:
                html = artikel_lader(url)
                if not html:
                    continue
                artikel = extrahiere_artikeltext(html, url)
                ergebnis_text = _ergebnis_aus_artikel(artikel.text)
            except (LeererInhaltFehler, OSError, ValueError, TypeError):
                continue
            if not ergebnis_text:
                continue
            roh = {
                "termin_id": auftrag.termin_id,
                "status": "veroeffentlicht",
                "ergebnis": ergebnis_text,
                "quellen": [url],
                "hinweis": f"Lokaler Treffer: {str(eintrag.get('titel') or '').strip()}",
            }
            gefunden[auftrag.termin_id] = normalisiere_rechercheergebnis(
                auftrag.termin_id, _bereite_eintrag_vor(roh), uhr=uhr
            )
            break
    return gefunden


def _kombiniere(
    termin_ids: Sequence[str],
    lokale: Mapping[str, RechercheErgebnis],
    uhr: Callable[[], datetime],
    *,
    agent_ergebnisse: Mapping[str, RechercheErgebnis] | None = None,
    hinweis: str | None = None,
) -> RechercheLaufErgebnis:
    """Führt Stufe 1 und 2 in der ursprünglichen Terminreihenfolge zusammen."""

    agent_ergebnisse = agent_ergebnisse or {}
    ergebnisse: list[RechercheErgebnis] = []
    for termin_id in termin_ids:
        if termin_id in lokale:
            ergebnisse.append(lokale[termin_id])
        elif termin_id in agent_ergebnisse:
            ergebnisse.append(agent_ergebnisse[termin_id])
        else:
            ergebnisse.append(
                _nicht_gefunden(termin_id, hinweis or "Kein Ergebnis", uhr)
            )
    return RechercheLaufErgebnis(ergebnisse=tuple(ergebnisse))


def recherchiere_gebuendelt(
    termine: Iterable[object],
    *,
    bezug: str | None = None,
    projekt_root: Path | None = None,
    ziel_verzeichnis: Path | None = None,
    agent_runner: AgentRunner | None = None,
    artikel_lader: Callable[[str], str | None] | None = None,
    opencode_bin: str = OPENCODE_BIN,
    agent: str = STANDARD_AGENT,
    modell: str = STANDARD_MODELL,
    timeout_sekunden: float = STANDARD_TIMEOUT_SEKUNDEN,
    uhr: Callable[[], datetime] = uhr_jetzt,
) -> RechercheLaufErgebnis:
    """Erst lokale Börse-Stuttgart-Treffer, dann der Agent für den Rest.

    Fehler in Stufe 1 oder 2 erzeugen keine erfundenen Ergebnisse; betroffene
    Termine werden fail-closed auf ``nicht_gefunden`` gesetzt.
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

    lader = artikel_lader if artikel_lader is not None else _standard_artikel_lader
    try:
        lokale = _lokale_ergebnisse(auftraege, root, bezug_text, lader, uhr)
    except Exception:
        lokale = {}
    verbleibende = [
        auftrag for auftrag in auftraege if auftrag.termin_id not in lokale
    ]
    if not verbleibende:
        return _kombiniere(termin_ids, lokale, uhr)

    lauf_dir = (
        Path(ziel_verzeichnis)
        if ziel_verzeichnis is not None
        else root / "daten" / "laeufe" / bezug_text
    )
    auftrag_pfad = lauf_dir / AUFTRAG_DATEINAME
    ergebnisse_pfad = lauf_dir / ERGEBNISSE_DATEINAME
    auftrag_daten = {
        "bezug": bezug_text,
        "termine": [asdict(auftrag) for auftrag in verbleibende],
    }
    befehl = baue_recherche_befehl(
        auftrag_pfad,
        _baue_prompt(bezug_text, len(verbleibende)),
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
        return _kombiniere(
            termin_ids,
            lokale,
            uhr,
            hinweis=f"Rechercheauftrag konnte nicht geschrieben werden: {exc}",
        )

    runner = agent_runner if agent_runner is not None else _subprocess_agent_runner
    try:
        agenten_ergebnis = runner(
            befehl, cwd=root, timeout_sekunden=timeout_sekunden
        )
    except Exception as exc:
        return _kombiniere(
            termin_ids,
            lokale,
            uhr,
            hinweis=f"Agentenfehler: {type(exc).__name__}: {exc}",
        )
    if isinstance(agenten_ergebnis, AgentenErgebnis) and not agenten_ergebnis.erfolg:
        return _kombiniere(
            termin_ids,
            lokale,
            uhr,
            hinweis=agenten_ergebnis.fehler or "Agentendurchlauf fehlgeschlagen",
        )

    try:
        rohdaten = json.loads(ergebnisse_pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        return _kombiniere(
            termin_ids,
            lokale,
            uhr,
            hinweis=f"Ergebnisdatei nicht lesbar: {exc}",
        )
    if not isinstance(rohdaten, list):
        return _kombiniere(
            termin_ids,
            lokale,
            uhr,
            hinweis="Ergebnisdatei enthält kein JSON-Array",
        )

    eintraege: dict[str, object] = {}
    for roh in rohdaten:
        if isinstance(roh, Mapping):
            termin_id = roh.get("termin_id")
            if isinstance(termin_id, str) and termin_id.strip():
                eintraege[termin_id.strip()] = roh

    agent_ergebnisse: dict[str, RechercheErgebnis] = {}
    for auftrag in verbleibende:
        termin_id = auftrag.termin_id
        roh = eintraege.get(termin_id)
        if roh is None:
            agent_ergebnisse[termin_id] = _nicht_gefunden(
                termin_id, "Kein Agenteneintrag für diesen Termin", uhr
            )
        else:
            agent_ergebnisse[termin_id] = normalisiere_rechercheergebnis(
                termin_id, _bereite_eintrag_vor(roh), uhr=uhr
            )
    return _kombiniere(
        termin_ids, lokale, uhr, agent_ergebnisse=agent_ergebnisse
    )
