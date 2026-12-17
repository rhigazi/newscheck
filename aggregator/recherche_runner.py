"""Gebündelter Internet-Recherche-Runner über einen opencode-Agenten (A11)."""

from __future__ import annotations

import functools
import json
import os
import re
import subprocess
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from aggregator.beschaffung import MoliBrowser, uhr_jetzt
from aggregator.moli_browser import MOLI_BIN, STANDARD_PROFIL_DIR
from aggregator.quellen.boerse_stuttgart import (
    LeererInhaltFehler,
    erkenne_blockade,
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
WARNUNGEN_DATEINAME = "recherche_warnungen.json"
ARTIKEL_TIMEOUT_SEKUNDEN = 15.0

# Der Agent meldet „gefunden"; A3 kennt diesen Status nicht und erwartet einen
# seiner STATUS_WERTE. „veroeffentlicht" ist die passende Entsprechung.
_STATUS_UMSETZUNG = {"gefunden": "veroeffentlicht"}


@dataclass(frozen=True)
class AgentenErgebnis:
    """Ausgang eines Agentendurchlaufs (nur für Fail-closed relevant)."""

    erfolg: bool
    fehler: str | None = None


@dataclass(frozen=True)
class RechercheLaufMitWarnung(RechercheLaufErgebnis):
    """Laufbericht mit nicht-fatalen Hinweisen (z. B. Agenten-Exit-Code)."""

    warnungen: tuple[str, ...] = ()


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
        "allgemein im Internet (z. B. dpa-AFX, Finanzportale). Lies den gesamten "
        "Artikel, nicht nur die Schlagzeile, und nenne die konkreten "
        "veröffentlichten Zahlen mit Einheit und Vergleich "
        "(Prognose/Vormonat/Vorjahr): Indexwerte, Inflationsrate, Umsatz, "
        "Gewinn, EPS, Marge oder Prognosen; keine generischen Stimmungsurteile "
        "ohne Zahlen. Enthält der Artikel keine belastbaren Zahlen, gilt "
        "nicht_gefunden mit Hinweis. Zahlen und Interpretation stammen "
        "ausschließlich aus den gefundenen Nachrichten. "
        "Schreibe die Ergebnisdatei früh und vollständig: Sobald zu jedem "
        "Termin ein Eintrag vorliegt – gefunden mit Quelle oder nicht_gefunden "
        "ohne Quelle –, schreibe das JSON-Array "
        f"nach daten/laeufe/{bezug}/{ERGEBNISSE_DATEINAME} und beende danach; "
        "keine weitere Suche und kein endloser Weiter-Such-Loop. Jeder Eintrag "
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
) -> RechercheLaufMitWarnung:
    return RechercheLaufMitWarnung(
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
_ZAHL_TOKEN_MUSTER = re.compile(r"[+-]?\d[\d.,]*")
_BOILERPLATE_MUSTER = re.compile(
    r"\b(?:Wertpapiere im Kontext|Weitere relevante Nachrichten|"
    r"Aktuelle Videos|Videos)\b",
    re.IGNORECASE,
)
_DAUER_MUSTER = re.compile(r"\b\d{1,3}:\d{2}(?::\d{2})?\b")
_AUTOREN_MUSTER = re.compile(
    r"(?<![A-Za-z0-9])/[a-z]{2,}(?:/[a-z]{2,})+(?:/)?(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_TAGESVORSCHAU_MUSTER = re.compile(r"TAGESVORSCHAU\s*/", re.IGNORECASE)
_EINHEITEN = (
    "prozent", "%", "euro", "eur", "dollar", "$", "mrd", "mio",
    "milliard", "million", "punkte", "pkt", "basispunkte", "bps",
    "cent", "ct", "indexpunkte",
)
_BEZUGS_GROESSEN = (
    "umsatz", "gewinn", "marge", "eps", "dividende", "index", "rate",
    "inflation", "prognose", "vormonat", "vorjahr", "vorwoche",
    "erwartet", "schätzung", "vergleich", "jahreszahlen", "quartalszahlen",
)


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


def _schreibe_warnungen(
    lauf_dir: Path, bezug: str, warnungen: tuple[str, ...]
) -> None:
    """Persistiert nicht-fatale Agentenhinweise als runnerseitigen Bericht."""

    if not warnungen:
        return
    inhalt = (
        json.dumps(
            {"bezug": bezug, "warnungen": list(warnungen)},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    try:
        lauf_dir.mkdir(parents=True, exist_ok=True)
        (lauf_dir / WARNUNGEN_DATEINAME).write_text(inhalt, encoding="utf-8")
    except OSError:
        pass


def _ist_frische_ergebnisdatei(
    ergebnisse_pfad: Path, auftrag_pfad: Path
) -> bool:
    """Die Ergebnisdatei muss nach dem geschriebenen Auftrag entstanden sein."""

    try:
        return ergebnisse_pfad.stat().st_mtime_ns > auftrag_pfad.stat().st_mtime_ns
    except OSError:
        return False


def _standard_artikel_lader(
    url: str,
    *,
    projekt_root: Path | None = None,
    browser_fabrik: Callable[..., object] = MoliBrowser,
) -> str | None:
    """Holt den Artikeltext über die vorhandene Moli-Browser-Anbindung.

    Es gibt bewusst keinen HTTP-Fallback: boerse-stuttgart.de liefert auf
    direkte urllib-Anfragen HTTP 403, der hydratisierte Browser hingegen die
    echte Seite.
    """

    root = Path(projekt_root) if projekt_root is not None else Path.cwd()
    browser = browser_fabrik(
        profile_dir=root / STANDARD_PROFIL_DIR,
        moli_bin=MOLI_BIN,
        timeout=ARTIKEL_TIMEOUT_SEKUNDEN,
    )
    try:
        abruf = browser.lade(url)
        if not (200 <= abruf.status_code < 300):
            return None
        if erkenne_blockade(abruf) is not None:
            return None
        return abruf.html
    except Exception:
        return None
    finally:
        try:
            browser.schliesse()
        except Exception:
            pass


def _hat_konkrete_zahl(satz: str) -> bool:
    """Erkennt eine Kennzahl mit Einheit oder Bezugsgröße, kein Jahresdatum."""

    hat_zahl = False
    for token in _ZAHL_TOKEN_MUSTER.findall(satz):
        ziffern = re.sub(r"\D", "", token)
        if not ziffern:
            continue
        if len(ziffern) == 4 and 1900 <= int(ziffern) <= 2100:
            continue
        hat_zahl = True
        break
    if not hat_zahl:
        return False
    text = satz.casefold()
    return any(einheit in text for einheit in _EINHEITEN) or any(
        bezug in text for bezug in _BEZUGS_GROESSEN
    )


def _ist_selbstreferenz(text: object) -> bool:
    """Erkennt TAGESVORSCHAU-Meldungen, die kein Terminergebnis sind."""

    return _TAGESVORSCHAU_MUSTER.search(str(text or "")) is not None


def _hat_kennzahl(text: object) -> bool:
    return any(
        _hat_konkrete_zahl(satz) for satz in _SATZ_MUSTER.split(str(text or ""))
    )


def _hat_echte_url(roh: object) -> bool:
    if not isinstance(roh, Mapping):
        return False
    quellen = roh.get("quellen")
    if isinstance(quellen, Mapping):
        quellen = [quellen]
    if not isinstance(quellen, (list, tuple)):
        return False
    return any(
        _gueltige_url(quelle.get("url") if isinstance(quelle, Mapping) else quelle)
        for quelle in quellen
    )


def _ist_gefunden_status(roh: object) -> bool:
    return isinstance(roh, Mapping) and str(roh.get("status") or "").strip().lower() in (
        "gefunden",
        "veroeffentlicht",
    )


def _ist_verwertbares_ergebnis(roh: object) -> bool:
    """Gefunden-Eintrag mit echter Quelle und belastbarer Kennzahl."""

    return (
        _ist_gefunden_status(roh)
        and _hat_echte_url(roh)
        and isinstance(roh, Mapping)
        and _hat_kennzahl(roh.get("ergebnis"))
    )


def _lade_cache(pfad: Path, bezug: str) -> dict[str, Mapping]:
    """Liest frühere Ergebnisse ausschließlich aus dem eigenen Bezugsordner."""

    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    if isinstance(daten, Mapping):
        cache_bezug = str(daten.get("bezug") or "").strip()
        if cache_bezug and cache_bezug != bezug:
            return {}
        daten = daten.get("ergebnisse")
    if not isinstance(daten, list):
        return {}
    eintraege: dict[str, Mapping] = {}
    for roh in daten:
        if not isinstance(roh, Mapping):
            continue
        termin_id = roh.get("termin_id")
        if not (isinstance(termin_id, str) and termin_id.strip()):
            continue
        fremd = roh.get("bezugsdatum")
        if isinstance(fremd, str) and fremd.strip() and fremd.strip() != bezug:
            continue
        eintraege[termin_id.strip()] = roh
    return eintraege


def _mtime_ns(pfad: Path) -> int | None:
    try:
        return pfad.stat().st_mtime_ns
    except OSError:
        return None


def _schreibe_ergebnisdatei(pfad: Path, eintraege: Sequence[object]) -> None:
    inhalt = (
        json.dumps(list(eintraege), ensure_ascii=False, indent=2) + "\n"
    )
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(inhalt, encoding="utf-8")
    except OSError:
        pass


def _ergebnis_aus_artikel(text: object) -> str:
    """Wertet den gesamten Artikel aus und liefert Sätze mit konkreten Zahlen.

    Boilerplate (Wertpapiere im Kontext, Weitere relevante Nachrichten,
    Videos), Video-Dauerzeilen und Autorenkürzel werden entfernt; der
    eigentliche Artikeltext bleibt vollständig. Reine Headlines,
    Stimmungsurteile und Artikel ohne belastbare Kennzahl liefern einen
    leeren Text.
    """

    roh = str(text or "")
    roh = _BOILERPLATE_MUSTER.split(roh, maxsplit=1)[0]
    roh = _DAUER_MUSTER.sub(" ", roh)
    roh = _AUTOREN_MUSTER.sub(" ", roh)
    normalisiert = " ".join(roh.split())
    if not normalisiert:
        return ""
    saetze = [satz.strip() for satz in _SATZ_MUSTER.split(normalisiert) if satz.strip()]
    treffer = {index for index, satz in enumerate(saetze) if _hat_konkrete_zahl(satz)}
    if not treffer:
        return ""
    auswahl = set(treffer)
    for index in treffer:
        if index > 0:
            auswahl.add(index - 1)
    return " ".join(satz for index, satz in enumerate(saetze) if index in auswahl)


def _lokale_ergebnisse(
    auftraege: Sequence[RechercheAuftrag],
    root: Path,
    bezug: str,
    artikel_lader: Callable[[str], str | None],
    uhr: Callable[[], datetime],
) -> dict[str, RechercheErgebnis]:
    """Stufe 1: Treffer aus den lokal gesammelten Börse-Stuttgart-Einträgen."""

    eintraege = _lade_eintraege(root, bezug)
    try:
        bezug_datum = date.fromisoformat(bezug)
    except ValueError:
        bezug_datum = None
    gefunden: dict[str, RechercheErgebnis] = {}
    for auftrag in auftraege:
        for eintrag in eintraege:
            if not _passt_eintrag(auftrag, eintrag):
                continue
            titel = str(eintrag.get("titel") or "").strip()
            if _ist_selbstreferenz(titel):
                gefunden[auftrag.termin_id] = normalisiere_rechercheergebnis(
                    auftrag.termin_id,
                    {
                        "status": "nicht_gefunden",
                        "hinweis": (
                            f"TAGESVORSCHAU-Selbstreferenz '{titel}' "
                            f"für Suchbegriff '{auftrag.subjekt}'"
                        ),
                    },
                    uhr=uhr,
                )
                break
            url = _gueltige_url(eintrag.get("url"))
            if url is None:
                continue
            try:
                html = artikel_lader(url)
                if not html:
                    continue
                artikel = extrahiere_artikeltext(html, url)
                if _ist_selbstreferenz(f"{artikel.titel} {artikel.text}"):
                    gefunden[auftrag.termin_id] = normalisiere_rechercheergebnis(
                        auftrag.termin_id,
                        {
                            "status": "nicht_gefunden",
                            "hinweis": (
                                "TAGESVORSCHAU-Selbstreferenz "
                                f"'{artikel.titel}' "
                                f"für Suchbegriff '{auftrag.subjekt}'"
                            ),
                        },
                        uhr=uhr,
                    )
                    break
                veroeffentlicht = artikel.veroeffentlicht_am
                if (
                    bezug_datum is not None
                    and veroeffentlicht is not None
                    and veroeffentlicht.date() != bezug_datum
                ):
                    continue
                ergebnis_text = _ergebnis_aus_artikel(artikel.text)
            except (LeererInhaltFehler, OSError, ValueError, TypeError):
                continue
            if not ergebnis_text:
                gefunden[auftrag.termin_id] = normalisiere_rechercheergebnis(
                    auftrag.termin_id,
                    {
                        "status": "nicht_gefunden",
                        "hinweis": (
                            "Keine belastbaren Zahlen im Treffer "
                            f"'{str(eintrag.get('titel') or '').strip()}' "
                            f"für Suchbegriff '{auftrag.subjekt}'"
                        ),
                    },
                    uhr=uhr,
                )
                break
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
    warnungen: tuple[str, ...] = (),
) -> RechercheLaufMitWarnung:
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
    return RechercheLaufMitWarnung(
        ergebnisse=tuple(ergebnisse), warnungen=warnungen
    )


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
    lauf_dir = (
        Path(ziel_verzeichnis)
        if ziel_verzeichnis is not None
        else root / "daten" / "laeufe" / bezug_text
    )

    lader = (
        artikel_lader
        if artikel_lader is not None
        else functools.partial(_standard_artikel_lader, projekt_root=root)
    )
    try:
        lokale = _lokale_ergebnisse(auftraege, root, bezug_text, lader, uhr)
    except Exception:
        lokale = {}
    verbleibende = [
        auftrag for auftrag in auftraege if auftrag.termin_id not in lokale
    ]
    if not verbleibende:
        return _kombiniere(termin_ids, lokale, uhr)

    auftrag_pfad = lauf_dir / AUFTRAG_DATEINAME
    ergebnisse_pfad = lauf_dir / ERGEBNISSE_DATEINAME
    cache = _lade_cache(ergebnisse_pfad, bezug_text)
    cache_mtime = _mtime_ns(ergebnisse_pfad)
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
        # Dateisysteme haben oft nur Millisekunden-Auflösung: ohne diesen
        # Versatz wäre eine unmittelbar danach geschriebene Ergebnisdatei
        # nicht strikt neuer als der Auftrag und würde fälschlich verworfen.
        try:
            zeit = auftrag_pfad.stat().st_mtime_ns - 1_000_000_000
            os.utime(auftrag_pfad, ns=(zeit, zeit))
        except OSError:
            pass
    except OSError as exc:
        return _kombiniere(
            termin_ids,
            lokale,
            uhr,
            hinweis=f"Rechercheauftrag konnte nicht geschrieben werden: {exc}",
        )

    runner = agent_runner if agent_runner is not None else _subprocess_agent_runner
    agenten_fehler: str | None = None
    try:
        agenten_ergebnis = runner(
            befehl, cwd=root, timeout_sekunden=timeout_sekunden
        )
    except Exception as exc:
        agenten_fehler = f"Agentenfehler: {type(exc).__name__}: {exc}"
    else:
        if (
            isinstance(agenten_ergebnis, AgentenErgebnis)
            and not agenten_ergebnis.erfolg
        ):
            agenten_fehler = (
                agenten_ergebnis.fehler or "Agentendurchlauf fehlgeschlagen"
            )
    warnungen: tuple[str, ...] = (
        (f"Hinweis zum Agentendurchlauf: {agenten_fehler}",)
        if agenten_fehler
        else ()
    )

    def warnungen_sichern() -> None:
        _schreibe_warnungen(lauf_dir, bezug_text, warnungen)

    # Ein Agenten-Exit-Code ist nicht fatal: Frische Agentenergebnisse
    # gewinnen, sonst greift der Cache desselben Bezugsdatums. Nur wenn
    # beides nicht verwertbar ist, wird fail-closed nicht_gefunden gesetzt.
    frisch = False
    try:
        rohdaten = json.loads(ergebnisse_pfad.read_text(encoding="utf-8"))
        mtime = _mtime_ns(ergebnisse_pfad)
        frisch = (
            isinstance(rohdaten, list)
            and mtime is not None
            and (cache_mtime is None or mtime > cache_mtime)
            and _ist_frische_ergebnisdatei(ergebnisse_pfad, auftrag_pfad)
        )
        if not isinstance(rohdaten, list):
            rohdaten = []
    except (OSError, ValueError, TypeError):
        rohdaten = []
    if not frisch:
        rohdaten = []

    neue_eintraege: dict[str, Mapping] = {}
    for roh in rohdaten:
        if isinstance(roh, Mapping):
            termin_id = roh.get("termin_id")
            if isinstance(termin_id, str) and termin_id.strip():
                neue_eintraege[termin_id.strip()] = roh

    gemischt: dict[str, object] = {
        termin_id: roh
        for termin_id, roh in cache.items()
        if _ist_verwertbares_ergebnis(roh)
    }
    agent_ergebnisse: dict[str, RechercheErgebnis] = {}
    for auftrag in verbleibende:
        termin_id = auftrag.termin_id
        neu = neue_eintraege.get(termin_id)
        alt = cache.get(termin_id)
        if _ist_verwertbares_ergebnis(neu):
            gewaehlt = neu
        elif _ist_verwertbares_ergebnis(alt):
            gewaehlt = alt
        elif neu is not None and _ist_gefunden_status(neu) and _hat_echte_url(neu):
            # Ohne verwertbaren Cache-Konkurrenten bleibt das bisherige
            # Übernahmeverhalten erhalten (Quellenpflicht gilt weiterhin).
            gewaehlt = neu
        elif (
            isinstance(neu, Mapping)
            and str(neu.get("status") or "").strip().lower() == "nicht_gefunden"
        ):
            gewaehlt = neu
        else:
            gewaehlt = {
                "termin_id": termin_id,
                "status": "nicht_gefunden",
                "ergebnis": "",
                "quellen": [],
                "hinweis": (
                    "Kein verwertbares Ergebnis mit Quelle und Kennzahl "
                    f"für Suchbegriff '{auftrag.subjekt}'"
                ),
            }
        gemischt[termin_id] = gewaehlt
        agent_ergebnisse[termin_id] = normalisiere_rechercheergebnis(
            termin_id, _bereite_eintrag_vor(gewaehlt), uhr=uhr
        )

    _schreibe_ergebnisdatei(ergebnisse_pfad, list(gemischt.values()))
    if warnungen:
        agent_ergebnisse = {
            termin_id: replace(
                ergebnis,
                hinweis=(
                    (f"{ergebnis.hinweis}; " if ergebnis.hinweis else "")
                    + warnungen[0]
                ),
            )
            for termin_id, ergebnis in agent_ergebnisse.items()
        }
    warnungen_sichern()
    return _kombiniere(
        termin_ids,
        lokale,
        uhr,
        agent_ergebnisse=agent_ergebnisse,
        warnungen=warnungen,
    )
