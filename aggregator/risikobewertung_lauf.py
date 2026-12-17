"""Risikobewertung aus Tages- und Wochenvorschau für den Handelstag (A12).

Additives eigenes Modul: Tages- und Wochenvorschau-Termine werden mit den
vorhandenen OKF-Kausalregeln bewertet und als zusätzliche Abschnitte
(``WOCHENVORSCHAU`` und ``RISIKOBEWERTUNG``) in die Zieldatei geschrieben.
Die A9/A11-Läufe und der Default des Aggregators bleiben unangetastet.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import tempfile
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from aggregator.parser import Termin as ParserTermin, berechne_termin_id as _parser_termin_id

QUELLE_STANDARD = "boerse-stuttgart"
WOCHENVORSCHAU_ABSCHNITT = "WOCHENVORSCHAU"
TAGESVORSCHAU_ABSCHNITT = "TAGESVORSCHAU (A11-Block, nur lesend übernommen)"
RISIKOBEWERTUNG_ABSCHNITT = "RISIKOBEWERTUNG"
ZIEL_DATEI = "donnerstag.txt"
MARKER = "NEWSCHECK-RISIKOBEWERTUNG"
ERWARTUNG_DATEI = "erwartung.md"

_ABSCHNITTE = {
    "TERMINE UNTERNEHMEN": "unternehmen",
    "TERMINE UNTERNEHMEN OHNE ZEITANGABE": "unternehmen",
    "TERMINE KONJUNKTUR": "konjunktur",
    "SONSTIGE TERMINE": "sonstiges",
    "HINWEIS": "sonstiges",
}

_MONATE = {
    "JANUAR": 1,
    "FEBRUAR": 2,
    "MAERZ": 3,
    "APRIL": 4,
    "MAI": 5,
    "JUNI": 6,
    "JULI": 7,
    "AUGUST": 8,
    "SEPTEMBER": 9,
    "OKTOBER": 10,
    "NOVEMBER": 11,
    "DEZEMBER": 12,
}

_TAG = re.compile(
    r"^(?P<tag>[A-Za-zÄÖÜäöüß]+),\s+DEN\s+"
    r"(?P<tagzahl>\d{1,2})\.\s+(?P<monat>[A-Za-zÄÖÜäöüß]+)$"
)
_TERMINZEILE = re.compile(
    r"^(?:(?P<uhrzeit>\d{1,2}:\d{2})\s+)?(?:(?P<land>[A-Z]{2,4}):\s*)?(?P<rest>.+)$"
)
_TEXT_SCHLUESSEL = (
    "text",
    "inhalt",
    "beschreibung",
    "body",
    "content",
    "text_auszug",
)
_A11_KATEGORIEN = {
    "[TERMINE UNTERNEHMEN]": "unternehmen",
    "[TERMINE KONJUNKTUR]": "konjunktur",
    "[SONSTIGE TERMINE]": "sonstiges",
}
_A11_KOPF = re.compile(
    r"^===== NEWSCHECK-AGGREGAT \| (?P<datum>\d{4}-\d{2}-\d{2}) \| "
    r"(?P<quelle>[^|]+) \| lauf=(?P<lauf>.+) =====$"
)
_URL = re.compile(r"https?://[^\s;]+")


@dataclass(frozen=True)
class ErwartungsBeleg:
    """Verifizierter Beleg aus erwartung.md (nur Kausalkette, keine Preisspanne)."""

    pfad: str
    bezugsregel: str | None
    datum: str | None
    richtung: str | None
    volumen: str | None
    konfidenz: str | None

    @property
    def gueltig(self) -> bool:
        return self.bezugsregel is not None


@dataclass(frozen=True)
class WochenvorschauTermin:
    """Strukturierter Termin aus einer Wochenvorschau mit eigenem Datum."""

    termin_id: str
    datum: str
    uhrzeit: str | None
    kategorie: str
    land: str | None
    titel: str
    beschreibung: str
    quelle: str
    quelle_url: str | None
    rohdaten_pfad: str | None
    nachrichten_id: str | None

    def als_dict(self) -> dict[str, str | None]:
        return {
            "termin_id": self.termin_id,
            "datum": self.datum,
            "uhrzeit": self.uhrzeit,
            "kategorie": self.kategorie,
            "land": self.land,
            "titel": self.titel,
            "beschreibung": self.beschreibung,
            "quelle": self.quelle,
            "quelle_url": self.quelle_url,
            "rohdaten_pfad": self.rohdaten_pfad,
            "nachrichten_id": self.nachrichten_id,
        }


@dataclass(frozen=True)
class WochenvorschauQuelle:
    """Beschaffte Wochenvorschau samt Beleg und Quervergleichs-Fassung."""

    gefunden: bool
    titel: str | None
    nachrichten_id: str | None
    url: str | None
    text: str
    rohdaten_pfad: str | None


@dataclass(frozen=True)
class RisikoBewertung:
    """Nachvollziehbare Bewertung eines Termins für eine offene Position."""

    termin_id: str
    datum: str
    uhrzeit: str | None
    titel: str
    marktrelevanz: str
    risiko: str
    marktstimmung: str
    regel: str | None
    begruendung: str
    quelle: str
    status: str

    def als_dict(self) -> dict[str, str | None]:
        return {
            "termin_id": self.termin_id,
            "datum": self.datum,
            "uhrzeit": self.uhrzeit,
            "titel": self.titel,
            "marktrelevanz": self.marktrelevanz,
            "risiko": self.risiko,
            "marktstimmung": self.marktstimmung,
            "regel": self.regel,
            "begruendung": self.begruendung,
            "quelle": self.quelle,
            "status": self.status,
        }


@dataclass(frozen=True)
class SchreibErgebnis:
    """Ergebnis des additiven Schreibens in die Zieldatei."""

    geschrieben: bool
    pfad: Path
    lauf_id: str
    wochenvorschau_count: int
    bewertung_count: int


@dataclass(frozen=True)
class RisikobewertungsErgebnis:
    """Gesamtergebnis eines Risikobewertungs-Laufs."""

    status: str
    quelle: WochenvorschauQuelle
    termine: tuple[WochenvorschauTermin, ...]
    tages_termine: tuple[ParserTermin, ...]
    bewertungen: tuple[RisikoBewertung, ...]
    quervergleich: tuple[dict[str, str], ...]
    bericht: str
    erwartung: ErwartungsBeleg | None
    schreib_ergebnis: SchreibErgebnis | None = None


@dataclass(frozen=True)
class _Regel:
    name: str
    suchbegriffe: tuple[str, ...]
    marktrelevanz: str
    risiko: str
    marktstimmung: str
    begruendung: str


_REGELN = (
    _Regel(
        name="okf-regeln/regel-zinsangst-good-news-bad-news",
        suchbegriffe=(
            "verbraucherpreise",
            "erzeugerpreise",
            "cpi",
            "ppi",
            "inflation",
            "zins",
            "ezb",
            "fed",
            "notenbank",
            "geldpolitik",
            "arbeitslosenzahlen",
            "beschäftigung",
            "beschaeftigung",
            "payroll",
            "nonfarm",
            "lohnstückkosten",
        ),
        marktrelevanz="hoch",
        risiko="hoch",
        marktstimmung="zinsangst",
        begruendung=(
            "Inflations- oder Zinstermin: Preiserwartungen reagieren unmittelbar "
            "auf die Veröffentlichung. Vorab herrscht Pre-Event-Paralyse mit "
            "Volatilitätskompression, danach kann die 'Good-News-is-Bad-News'-Logik "
            "die Richtung drehen. Die Uhrzeit ist handelsentscheidend."
        ),
    ),
    _Regel(
        name="okf-regeln/regel-pre-event-paralyse",
        suchbegriffe=(
            "zahlen",
            "tankan",
            "ifo",
            "zew",
            "sentix",
            "bruttoinlandsprodukt",
            "bip",
            "prognose",
            "hauptversammlung",
            "analystentag",
            "pressekonferenz",
            "konjunkturprognose",
            "capital markets day",
        ),
        marktrelevanz="hoch",
        risiko="hoch",
        marktstimmung="paralyse",
        begruendung=(
            "Erwartungsgetriebener Termin: Vorab sinkt die Handelsaktivität und "
            "die Volatilität komprimiert; nach der Bekanntgabe kann die Kota "
            "abrupt springen. Eine offene Position sollte vor der Uhrzeit "
            "abgesichert werden."
        ),
    ),
    _Regel(
        name="okf-regeln/regel-idiosynkratischer-schock-rotation",
        suchbegriffe=(
            "überrasch",
            "ueberrasch",
            "rücktritt",
            "ruecktritt",
            "übernahme",
            "uebernahme",
            "fusion",
            "insolvenz",
            "warnung",
        ),
        marktrelevanz="mittel",
        risiko="hoch",
        marktstimmung="rotation",
        begruendung=(
            "Idiosynkratischer Impuls kann eine Intra-Sektor-Rotation auslösen: "
            "Statt einer marktweiten Flucht rotationiert Kapital in "
            "Peer-Substitute; der betroffene Titel reagiert asymmetrisch."
        ),
    ),
    _Regel(
        name="okf-regeln/synthese-verhaltensregeln",
        suchbegriffe=(
            "gericht",
            "urteil",
            "entscheidet",
            "kartell",
            "zoll",
            "regulierung",
            "verfahren",
            "bundesgerichtshof",
            "supreme court",
            "compliance",
            "feiertag",
            "börse geschlossen",
            "boerse geschlossen",
        ),
        marktrelevanz="mittel",
        risiko="mittel",
        marktstimmung="ungewissheit",
        begruendung=(
            "Binäres Event-Ungewissheitsregime: Der Ausgang ist nicht "
            "vorhersehbar; bis zur Entscheidung bleibt die Richtung offen, "
            "danach kann die Reaktion sprunghaft erfolgen."
        ),
    ),
)

_REGEL_FALLBACK = _Regel(
    name="okf-regeln/synthese-verhaltensregeln",
    suchbegriffe=(),
    marktrelevanz="mittel",
    risiko="mittel",
    marktstimmung="neutral",
    begruendung=(
        "Allgemeiner Marktttermin mit vorhandenem Beleg; ohne spezifische "
        "Kausalregel nur allgemein als uhrzeitsensitiv einzustufen."
    ),
)


def _feld(obj: object, name: str, default: object = None) -> object:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        wert = obj.get(name, default)
    else:
        wert = getattr(obj, name, default)
    return default if wert is None else wert


def _normalisiere_text(wert: object | None) -> str:
    if wert is None:
        return ""
    return re.sub(r"\s+", " ", str(wert)).strip()


def _zu_datum(wert: object | None) -> date | None:
    if wert is None:
        return None
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    if isinstance(wert, str):
        text = wert.strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    return None


def _datum_text(wert: object | None) -> str:
    datum = _zu_datum(wert)
    return datum.isoformat() if datum is not None else ""


def berechne_termin_id(
    datum: str,
    kategorie: str,
    uhrzeit: str | None,
    titel: str,
    beschreibung: str,
) -> str:
    payload = {
        "datum": datum,
        "kategorie": kategorie,
        "uhrzeit": uhrzeit,
        "titel": titel,
        "beschreibung": beschreibung,
    }
    kanonisch = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(kanonisch.encode("utf-8")).hexdigest()


def _normalisiere_uhrzeit(uhrzeit: str) -> str:
    stunde, minute = uhrzeit.split(":")
    return f"{int(stunde):02d}:{minute}"


def _datum_aus_tagzeile(
    zeile: str, bezugsdatum: date, jahr: int | None = None
) -> date | None:
    treffer = _TAG.match(zeile.strip())
    if treffer is None:
        return None
    monat = _MONATE.get(
        treffer.group("monat").upper().replace("Ä", "AE")
    )
    if monat is None:
        return None
    basis = jahr if jahr is not None else bezugsdatum.year
    try:
        kandidat = date(basis, monat, int(treffer.group("tagzahl")))
    except ValueError:
        return None
    delta = (kandidat - bezugsdatum).days
    if delta < -200:
        kandidat = kandidat.replace(year=basis + 1)
    elif delta > 200:
        kandidat = kandidat.replace(year=basis - 1)
    return kandidat


def _parse_terminzeile(zeile: str) -> dict[str, Any] | None:
    treffer = _TERMINZEILE.match(zeile)
    if treffer is None:
        return None
    uhrzeit = treffer.group("uhrzeit")
    land = treffer.group("land")
    if uhrzeit is None and land is None:
        return None
    rest = treffer.group("rest").strip()
    if not rest:
        return None
    return {
        "uhrzeit": _normalisiere_uhrzeit(uhrzeit) if uhrzeit else None,
        "land": land,
        "rest": rest,
        "fortsetzungen": [],
    }


def extrahiere_wochenvorschau(
    text: str,
    bezugsdatum: date,
    *,
    jahr: int | None = None,
    quelle: str = QUELLE_STANDARD,
    quelle_url: str | None = None,
    rohdaten_pfad: str | None = None,
    nachrichten_id: str | None = None,
) -> list[WochenvorschauTermin]:
    """Extrahiert strukturierte Termine mit Datum, Uhrzeit und Titel.

    Die Tagesüberschriften (z. B. ``MONTAG, DEN 14. DEZEMBER``) liefern das
    Termindatum, die Kategorieüberschriften die Kategorie. Einleitung und
    Trennlinien werden ignoriert. Ohne Text entsteht keine erfundene Zahl.
    """

    termine: list[WochenvorschauTermin] = []
    aktuelles_datum: date | None = None
    kategorie: str | None = None
    aktueller_eintrag: dict[str, Any] | None = None

    def abschliessen() -> None:
        nonlocal aktueller_eintrag
        if aktueller_eintrag is None:
            return
        erste_zeile = aktueller_eintrag["rest"]
        beschreibung = " ".join(
            [erste_zeile, *aktueller_eintrag["fortsetzungen"]]
        )
        komma = erste_zeile.find(",")
        titel = erste_zeile[:komma].strip() if komma >= 0 else erste_zeile
        datum_iso = aktuelles_datum.isoformat() if aktuelles_datum else ""
        termine.append(
            WochenvorschauTermin(
                termin_id=berechne_termin_id(
                    datum=datum_iso,
                    kategorie=kategorie or "",
                    uhrzeit=aktueller_eintrag["uhrzeit"],
                    titel=titel,
                    beschreibung=beschreibung,
                ),
                datum=datum_iso,
                uhrzeit=aktueller_eintrag["uhrzeit"],
                kategorie=kategorie or "",
                land=aktueller_eintrag["land"],
                titel=titel,
                beschreibung=beschreibung,
                quelle=quelle,
                quelle_url=quelle_url,
                rohdaten_pfad=rohdaten_pfad,
                nachrichten_id=nachrichten_id,
            )
        )
        aktueller_eintrag = None

    for rohzeile in text.splitlines():
        zeile = " ".join(rohzeile.split())
        if not zeile:
            abschliessen()
            continue
        if zeile.startswith(("#", "---", "===")):
            abschliessen()
            continue
        tagesdatum = _datum_aus_tagzeile(zeile, bezugsdatum, jahr=jahr)
        if tagesdatum is not None:
            abschliessen()
            aktuelles_datum = tagesdatum
            kategorie = None
            continue
        neue_kategorie = _ABSCHNITTE.get(zeile.upper())
        if neue_kategorie is not None:
            abschliessen()
            kategorie = neue_kategorie
            continue
        if aktuelles_datum is None or kategorie is None:
            continue
        daten = _parse_terminzeile(zeile)
        if daten is not None:
            abschliessen()
            aktueller_eintrag = daten
            continue
        if aktueller_eintrag is not None:
            aktueller_eintrag["fortsetzungen"].append(zeile)

    abschliessen()
    return termine


def _titel_ohne_uhrzeit(wert: object) -> str:
    """Entfernt den führenden Sendezeitstempel der Börse-Stuttgart-Titel."""
    return re.sub(
        r"^\d{1,2}:\d{2}\s+", "", _normalisiere_text(wert)
    ).strip()


def finde_wochenvorschau_eintrag(
    eintraege: Iterable[Mapping[str, Any]],
    *,
    titel_praefix: str = "WOCHENVORSCHAU",
) -> dict[str, Any] | None:
    """Findet die neueste Wochenvorschau in den Rohdaten des Vortags.

    Die echten Titel tragen einen führenden Zeitstempel und weitere
    Kategorisierungstexte; daher wird der Kernbegriff im Titel gesucht und
    die letzte (späteste) Fassung bevorzugt.
    """

    treffer: dict[str, Any] | None = None
    for eintrag in eintraege:
        titel = _titel_ohne_uhrzeit(_feld(eintrag, "titel")).upper()
        if titel_praefix.upper() in titel:
            treffer = dict(eintrag)
    return treffer


def _text_aus_eintrag(eintrag: Mapping[str, Any]) -> str:
    for schluessel in _TEXT_SCHLUESSEL:
        wert = _feld(eintrag, schluessel)
        if isinstance(wert, str) and wert.strip():
            return wert.strip()
    return ""


def beschaffe_wochenvorschau(
    eintraege: Iterable[Mapping[str, Any]],
    *,
    bezugsdatum: date | None = None,
    rohdaten_pfad: str | None = None,
) -> WochenvorschauQuelle:
    """Beschafft die Wochenvorschau als eigene Quelle aus den Nachrichten."""
    eintrag = finde_wochenvorschau_eintrag(eintraege)
    if eintrag is None:
        return WochenvorschauQuelle(
            gefunden=False,
            titel=None,
            nachrichten_id=None,
            url=None,
            text="",
            rohdaten_pfad=rohdaten_pfad,
        )
    text = _text_aus_eintrag(eintrag)
    nachrichten_id = _feld(eintrag, "id")
    url = _normalisiere_text(_feld(eintrag, "url")) or None
    if nachrichten_id is None and url:
        treffer = re.search(r"[?&]id=(\d+)", url)
        if treffer is not None:
            nachrichten_id = treffer.group(1)
    return WochenvorschauQuelle(
        gefunden=bool(text),
        titel=_titel_ohne_uhrzeit(_feld(eintrag, "titel")) or None,
        nachrichten_id=str(nachrichten_id) if nachrichten_id is not None else None,
        url=url,
        text=text,
        rohdaten_pfad=rohdaten_pfad,
    )


def quervergleich_fassungen(
    projekt_root: Path,
    *,
    dateinamen: Sequence[str] | None = None,
) -> tuple[dict[str, str], ...]:
    """Findet vorhandene WOCHENVORSCHAU-Fassungen als Quervergleich."""
    root = Path(projekt_root)
    if dateinamen is None:
        dateinamen = tuple(
            p.name for p in sorted(root.iterdir()) if p.is_file()
        ) if root.exists() else ()
    fassungen: list[dict[str, str]] = []
    for name in dateinamen:
        pfad = root / name
        if not pfad.is_file():
            continue
        text = pfad.read_text(encoding="utf-8", errors="replace")
        for zeile in text.splitlines():
            if zeile.strip().upper().startswith("# WOCHENVORSCHAU"):
                fassungen.append(
                    {
                        "datei": name,
                        "titel": zeile.strip().lstrip("# ").strip(),
                        "pfad": name,
                    }
                )
    return tuple(fassungen)


def _parse_a11_block(
    zeilen: Sequence[str],
    *,
    datum_text: str,
    bezugsdatum: str,
    quelle: str,
    rohdaten_pfad: str,
    lauf_id: str,
) -> list[tuple[ParserTermin, str]]:
    """Wandelt die Terminzeilen eines A11-Blocks in ``(Termin, Status)`` um."""

    termine: list[tuple[ParserTermin, str]] = []
    kategorie = ""
    aktuell: dict[str, Any] | None = None

    def abschliessen() -> None:
        nonlocal aktuell
        if aktuell is None:
            return
        beschreibung = " ".join(
            [aktuell["beschreibung"], *aktuell["fortsetzungen"]]
        )
        subjekt = aktuell["subjekt"]
        urls = aktuell["quellen"]
        termine.append(
            (
                ParserTermin(
                    termin_id=_parser_termin_id(
                        quelle,
                        datum_text,
                        kategorie,
                        aktuell["uhrzeit"],
                        subjekt,
                        beschreibung,
                    ),
                    quelle=quelle,
                    bezugsdatum=bezugsdatum,
                    termin_datum=datum_text,
                    kategorie=kategorie,
                    uhrzeit=aktuell["uhrzeit"],
                    land=aktuell["land"],
                    subjekt=subjekt,
                    beschreibung=beschreibung,
                    quelle_url=urls[0] if urls else None,
                    rohdaten_pfad=(
                        f"{rohdaten_pfad}#lauf={lauf_id}" if urls else None
                    ),
                ),
                aktuell["status"] or "nicht_gefunden",
            )
        )
        aktuell = None

    for roh in zeilen:
        zeile = roh.strip()
        if zeile in _A11_KATEGORIEN:
            abschliessen()
            kategorie = _A11_KATEGORIEN[zeile]
            continue
        if zeile.startswith("Termin: "):
            abschliessen()
            teile = [t.strip() for t in zeile[len("Termin: ") :].split("|")]
            aktuell = {
                "uhrzeit": teile[0] if teile and teile[0] not in ("", "-") else None,
                "land": teile[1] if len(teile) > 1 and teile[1] not in ("", "-") else None,
                "subjekt": teile[2] if len(teile) > 2 else "",
                "beschreibung": "",
                "quellen": [],
                "fortsetzungen": [],
                "status": "",
            }
            continue
        if aktuell is None:
            continue
        if zeile.startswith("Beschreibung: "):
            aktuell["beschreibung"] = zeile[len("Beschreibung: ") :].strip()
        elif zeile.startswith("Quellen: "):
            aktuell["quellen"].extend(_URL.findall(zeile))
        elif zeile.startswith("Status: "):
            aktuell["status"] = zeile[len("Status: ") :].strip()
        elif zeile.startswith("Ergebnis:"):
            continue
        elif zeile:
            aktuell["fortsetzungen"].append(zeile)

    abschliessen()
    return termine


def _a11_wertigkeit(kandidat: tuple[ParserTermin, str]) -> int:
    """Rangiert Varianten desselben Termins nach Beleg und A11-Status."""

    termin, status = kandidat
    beleg = bool(termin.quelle_url or termin.rohdaten_pfad)
    if beleg and status == "veroeffentlicht":
        return 2
    if beleg or status == "veroeffentlicht":
        return 1
    return 0


def lies_tagesvorschau_aus_zieldatei(
    pfad: Path, *, bezugsdatum: date
) -> list[ParserTermin]:
    """Liest die A11-Termine der Zieldatei — strikt nur lesend.

    Es werden alle ``NEWSCHECK-AGGREGAT``-Blöcke berücksichtigt, pro
    Termin-ID dedupliziert und die Variante mit echtem Beleg bzw.
    ``Status: veroeffentlicht`` behalten. Ein jüngerer, unrecherchierter
    Block verdrängt damit keine ältere Fassung mit echten Quellen.
    """

    ziel = Path(pfad)
    if not ziel.is_file():
        return []
    zeilen = ziel.read_text(encoding="utf-8").splitlines()
    kandidaten: dict[str, tuple[ParserTermin, str]] = {}
    for start, zeile in enumerate(zeilen):
        kopf = _A11_KOPF.match(zeile)
        if kopf is None:
            continue
        ende = next(
            (
                i
                for i in range(start + 1, len(zeilen))
                if zeilen[i].startswith("===== ENDE NEWSCHECK-AGGREGAT |")
            ),
            len(zeilen),
        )
        for termin, status in _parse_a11_block(
            zeilen[start + 1 : ende],
            datum_text=kopf.group("datum"),
            bezugsdatum=bezugsdatum.isoformat(),
            quelle=kopf.group("quelle").strip(),
            rohdaten_pfad=ziel.as_posix(),
            lauf_id=kopf.group("lauf").strip(),
        ):
            bisher = kandidaten.get(termin.termin_id)
            if bisher is None or _a11_wertigkeit(
                (termin, status)
            ) > _a11_wertigkeit(bisher):
                kandidaten[termin.termin_id] = (termin, status)

    return sorted(
        (termin for termin, _ in kandidaten.values()),
        key=lambda t: (t.termin_datum, t.uhrzeit or "", t.subjekt),
    )


def lade_erwartung(
    projekt_root: Path,
    *,
    dateiname: str = ERWARTUNG_DATEI,
    regel_verzeichnis: Path | None = None,
) -> ErwartungsBeleg | None:
    """Liest erwartung.md als Beleg; nur existierende Bezugsregeln werden genannt.

    Gemäß Skill ``market-causal-patterns`` zählt die Kausalkette (Bezugsregel,
    Richtung, Volumen), nicht die veraltete Preisspanne — diese wird bewusst
    nicht als Risikomaß übernommen.
    """

    root = Path(projekt_root)
    pfad = root / dateiname
    if not pfad.is_file():
        return None
    zeilen = pfad.read_text(encoding="utf-8", errors="replace").splitlines()
    felder: dict[str, str] = {}
    if zeilen and zeilen[0].strip() == "---":
        for zeile in zeilen[1:]:
            if zeile.strip() == "---":
                break
            if ":" in zeile:
                schluessel, wert = zeile.split(":", 1)
                felder[schluessel.strip()] = wert.strip().strip('"').strip("'")

    bezugsregel: str | None = None
    regel_name = felder.get("bezugsregel", "")
    if regel_name:
        name = Path(regel_name).name.removesuffix(".md")
        basis = (
            Path(regel_verzeichnis)
            if regel_verzeichnis is not None
            else root / "okf-regeln"
        )
        if (basis / f"{name}.md").is_file():
            bezugsregel = f"okf-regeln/{name}"

    return ErwartungsBeleg(
        pfad=dateiname,
        bezugsregel=bezugsregel,
        datum=felder.get("datum") or None,
        richtung=felder.get("richtung") or None,
        volumen=felder.get("volumen") or None,
        konfidenz=felder.get("konfidenz") or None,
    )


def _finde_regel(suchtext: str) -> _Regel | None:
    for regel in _REGELN:
        if any(begriff in suchtext for begriff in regel.suchbegriffe):
            return regel
    return None


def bewerte_eintrag(
    termin: object,
    *,
    marktstimmung: str | None = None,
    erwartung: ErwartungsBeleg | None = None,
) -> RisikoBewertung:
    """Bewertet einen Termin nach dokumentierter Regel und benennt den Beleg.

    Akzeptiert sowohl :class:`WochenvorschauTermin` als auch ``parser.Termin``.
    Ohne Beleg wird der Eintrag als ``nicht_gefunden`` / ``nicht_bewertbar``
    markiert — es wird niemals eine Zahl erfunden.
    """

    beleg_pfad = _normalisiere_text(_feld(termin, "rohdaten_pfad")) or None
    quelle_url = _normalisiere_text(_feld(termin, "quelle_url")) or None
    nachrichten_id = _normalisiere_text(_feld(termin, "nachrichten_id")) or None
    quelle_name = _normalisiere_text(_feld(termin, "quelle")) or None
    # Ein bloßer Quellname (z. B. "boerse-stuttgart") ist kein konkreter Beleg.
    hat_beleg = bool(beleg_pfad or quelle_url or nachrichten_id)

    datum = _datum_text(
        _feld(termin, "termin_datum") or _feld(termin, "datum")
    )
    uhrzeit = _normalisiere_text(_feld(termin, "uhrzeit")) or None
    titel = (
        _normalisiere_text(_feld(termin, "titel"))
        or _normalisiere_text(_feld(termin, "subjekt"))
        or "-"
    )
    beschreibung = _normalisiere_text(_feld(termin, "beschreibung")) or titel
    kategorie = _normalisiere_text(_feld(termin, "kategorie"))
    termin_id = _normalisiere_text(_feld(termin, "termin_id"))

    if not hat_beleg:
        return RisikoBewertung(
            termin_id=termin_id,
            datum=datum,
            uhrzeit=uhrzeit,
            titel=titel,
            marktrelevanz="nicht_gefunden",
            risiko="nicht_bewertbar",
            marktstimmung="nicht_erfassbar",
            regel=None,
            begruendung=(
                "Kein Beleg und keine Quelle vorhanden – nicht bewertbar; "
                "es werden keine Fakten oder Zahlen erfunden."
            ),
            quelle="nicht_gefunden",
            status="nicht_gefunden",
        )

    suchtext = f"{titel} {beschreibung} {kategorie}".casefold()
    regel = _finde_regel(suchtext) or _REGEL_FALLBACK
    stimmung = marktstimmung or regel.marktstimmung
    begruendung = regel.begruendung
    if marktstimmung and marktstimmung != regel.marktstimmung:
        begruendung += f" Umgebungs-Regime: {marktstimmung}."

    quellen = [
        str(wert)
        for wert in (nachrichten_id, quelle_url, beleg_pfad, quelle_name)
        if wert
    ]
    if erwartung is not None and erwartung.gueltig:
        assert erwartung.bezugsregel is not None  # durch gueltig garantiert
        begruendung += (
            f" Erwartungsbeleg {erwartung.pfad}: Bezugsregel "
            f"{erwartung.bezugsregel}, Richtung {erwartung.richtung or 'offen'}, "
            f"Volumen {erwartung.volumen or 'offen'}; die historische "
            "Preisspanne wird nicht als Risikomaß verwendet."
        )
        quellen.append(f"{erwartung.pfad} ({erwartung.bezugsregel})")
    return RisikoBewertung(
        termin_id=termin_id,
        datum=datum,
        uhrzeit=uhrzeit,
        titel=titel,
        marktrelevanz=regel.marktrelevanz,
        risiko=regel.risiko,
        marktstimmung=stimmung,
        regel=regel.name,
        begruendung=begruendung,
        quelle="; ".join(quellen) or "nicht_gefunden",
        status="veroeffentlicht",
    )


def bewerte_termine(
    termine: Iterable[object],
    *,
    marktstimmung: str | None = None,
    erwartung: ErwartungsBeleg | None = None,
) -> list[RisikoBewertung]:
    """Bewertet Termine aus Tages- und Wochenvorschau mit derselben Regelmenge."""
    return [
        bewerte_eintrag(
            termin, marktstimmung=marktstimmung, erwartung=erwartung
        )
        for termin in termine
    ]


def _validiere_lauf_id(lauf_id: str) -> str:
    text = _normalisiere_text(lauf_id)
    if not text:
        raise ValueError("lauf_id darf nicht leer sein")
    if any(ord(zeichen) < 32 or ord(zeichen) == 127 for zeichen in text):
        raise ValueError("lauf_id darf keine Steuerzeichen enthalten")
    return text


def formatiere_block(
    termine: Sequence[object],
    bewertungen: Sequence[RisikoBewertung],
    *,
    datum: date,
    quelle: str,
    lauf_id: str,
    wochenvorschau_titel: str | None = None,
    quervergleich: Sequence[Mapping[str, str]] | None = None,
    tages_termine: Sequence[object] = (),
    erwartung: ErwartungsBeleg | None = None,
) -> str:
    """Formatiert die additiven Abschnitte als eigenen Block."""

    datum_text = _datum_text(datum)
    quelle_text = _normalisiere_text(quelle) or "unbekannt"
    lauf = _validiere_lauf_id(lauf_id)

    zeilen = [
        f"===== {MARKER} | {datum_text} | {quelle_text} | lauf={lauf} =====",
        f"# {WOCHENVORSCHAU_ABSCHNITT}",
    ]
    if wochenvorschau_titel:
        zeilen.append(f"Quelle: {wochenvorschau_titel}")
    if quervergleich:
        zeilen.append(
            "Quervergleich: "
            + "; ".join(
                f"{f['datei']}: {f['titel']}" for f in quervergleich
            )
        )
    if erwartung is not None and erwartung.gueltig:
        assert erwartung.bezugsregel is not None
        zeilen.append(
            f"Erwartungsbeleg: {erwartung.pfad} ({erwartung.bezugsregel}, "
            f"Richtung {erwartung.richtung or 'offen'}, "
            f"Volumen {erwartung.volumen or 'offen'})"
        )
    for termin in termine:
        titel = (
            _normalisiere_text(_feld(termin, "titel"))
            or _normalisiere_text(_feld(termin, "subjekt"))
            or "-"
        )
        zeilen.append(
            "Termin: "
            f"{_datum_text(_feld(termin, 'termin_datum') or _feld(termin, 'datum'))} "
            f"| {_normalisiere_text(_feld(termin, 'uhrzeit')) or '-'} "
            f"| {_normalisiere_text(_feld(termin, 'kategorie')) or '-'} "
            f"| {titel}"
        )
        zeilen.append(
            "Beschreibung: "
            + (_normalisiere_text(_feld(termin, "beschreibung")) or "-")
        )
        zeilen.append(
            "Beleg: "
            + (
                _normalisiere_text(_feld(termin, "quelle_url"))
                or _normalisiere_text(_feld(termin, "rohdaten_pfad"))
                or "nicht_gefunden"
            )
        )

    if tages_termine:
        zeilen.append(f"# {TAGESVORSCHAU_ABSCHNITT}")
        for termin in tages_termine:
            zeilen.append(
                "Termin: "
                f"{_datum_text(_feld(termin, 'termin_datum'))} "
                f"| {_normalisiere_text(_feld(termin, 'uhrzeit')) or '-'} "
                f"| {_normalisiere_text(_feld(termin, 'kategorie')) or '-'} "
                f"| {_normalisiere_text(_feld(termin, 'subjekt')) or '-'}"
            )
            zeilen.append(
                "Beleg: "
                + (
                    _normalisiere_text(_feld(termin, "quelle_url"))
                    or "nicht_gefunden"
                )
            )

    zeilen.append(f"# {RISIKOBEWERTUNG_ABSCHNITT}")
    for bewertung in bewertungen:
        zeilen.append(
            f"Termin: {bewertung.datum} | {bewertung.uhrzeit or '-'} "
            f"| {bewertung.titel}"
        )
        zeilen.append(f"Marktrelevanz: {bewertung.marktrelevanz}")
        zeilen.append(f"Risiko: {bewertung.risiko}")
        zeilen.append(f"Marktstimmung: {bewertung.marktstimmung}")
        zeilen.append(f"Regel: {bewertung.regel or 'nicht_gefunden'}")
        zeilen.append(f"Begründung: {bewertung.begruendung}")
        zeilen.append(f"Quelle: {bewertung.quelle}")
        zeilen.append(f"Status: {bewertung.status}")
    zeilen.append(f"===== ENDE {MARKER} | lauf={lauf} =====")
    return "\n".join(zeilen) + "\n"


def _enthaelt_laufmarker(inhalt: str, lauf_id: str) -> bool:
    footer = f"===== ENDE {MARKER} | lauf={lauf_id} ====="
    header_prefix = f"===== {MARKER} | "
    header_suffix = f"| lauf={lauf_id} ====="
    for zeile in inhalt.splitlines():
        zeile = zeile.rstrip("\r")
        if zeile == footer:
            return True
        if zeile.startswith(header_prefix) and zeile.endswith(header_suffix):
            return True
    return False


def _schreibe_bytes_atomar(ziel: Path, inhalt: bytes) -> None:
    ziel = Path(ziel)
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


def ergaenze_zieldatei(
    ziel: Path,
    *,
    termine: Sequence[object],
    bewertungen: Sequence[RisikoBewertung],
    datum: date,
    quelle: str,
    lauf_id: str,
    wochenvorschau_titel: str | None = None,
    quervergleich: Sequence[Mapping[str, str]] | None = None,
    tages_termine: Sequence[object] = (),
    erwartung: ErwartungsBeleg | None = None,
) -> SchreibErgebnis:
    """Hängt die Abschnitte am Dateiende an; Bestehendes bleibt erhalten.

    Lesen, Marker-Prüfung und Aufbau des neuen Inhalts passieren innerhalb
    derselben exklusiven Sperre wie das Schreiben — sonst könnte ein
    Parallel-Lauf dazwischen einen Block verlieren (TOCTOU).
    """

    ziel = Path(ziel)
    lauf = _validiere_lauf_id(lauf_id)
    lock_pfad = (
        ziel.parent / "daten" / "locks" / "risikobewertung" / f"{ziel.name}.lock"
    )
    lock_pfad.parent.mkdir(parents=True, exist_ok=True)
    with lock_pfad.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            alt = ziel.read_text(encoding="utf-8") if ziel.exists() else ""
            if _enthaelt_laufmarker(alt, lauf):
                return SchreibErgebnis(
                    geschrieben=False,
                    pfad=ziel,
                    lauf_id=lauf,
                    wochenvorschau_count=len(termine),
                    bewertung_count=len(bewertungen),
                )

            block = formatiere_block(
                termine,
                bewertungen,
                datum=datum,
                quelle=quelle,
                lauf_id=lauf,
                wochenvorschau_titel=wochenvorschau_titel,
                quervergleich=quervergleich,
                tages_termine=tages_termine,
                erwartung=erwartung,
            )
            inhalt = alt if not alt or alt.endswith("\n") else alt + "\n"
            inhalt += ("\n" if inhalt else "") + block
            _schreibe_bytes_atomar(ziel, inhalt.encode("utf-8"))
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    return SchreibErgebnis(
        geschrieben=True,
        pfad=ziel,
        lauf_id=lauf,
        wochenvorschau_count=len(termine),
        bewertung_count=len(bewertungen),
    )


def _lade_eintraege(pfad: Path) -> list[dict[str, Any]]:
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if isinstance(daten, list):
        return [e for e in daten if isinstance(e, dict)]
    if isinstance(daten, dict):
        kinder = daten.get("eintraege") or daten.get("nachrichten_eintraege")
        if isinstance(kinder, list):
            return [e for e in kinder if isinstance(e, dict)]
    return []


def fuehre_risikobewertung(
    projekt_root: Path,
    *,
    datum: date,
    lauf_id: str | None = None,
    schreiben: bool = False,
    eintraege_pfad: Path | None = None,
    ziel_dateiname: str = ZIEL_DATEI,
    zieldatei_pfad: Path | None = None,
    marktstimmung: str | None = None,
) -> RisikobewertungsErgebnis:
    """Orchestriert Beschaffung, Extraktion, Bewertung und optionales Schreiben.

    ``schreiben`` ist standardmäßig ``False``: Live-Proben bleiben trocken,
    bis der tester/master das Schreiben ausdrücklich anfordert. Die
    A11-Tagesvorschau wird ausschließlich gelesen.
    """

    root = Path(projekt_root)
    bezugsdatum = _zu_datum(datum)
    if bezugsdatum is None:
        raise ValueError("datum ist nicht als Datum lesbar")
    datum_text = bezugsdatum.isoformat()
    lauf = lauf_id or uuid.uuid4().hex[:12]
    if eintraege_pfad is None:
        eintraege_pfad = (
            root / "daten" / "roh" / datum_text / "nachrichten_eintraege.json"
        )
    zieldatei = (
        Path(zieldatei_pfad) if zieldatei_pfad is not None else root / ziel_dateiname
    )
    eintraege = _lade_eintraege(Path(eintraege_pfad))
    rohdaten_pfad = Path(eintraege_pfad).as_posix()

    quelle = beschaffe_wochenvorschau(
        eintraege, bezugsdatum=bezugsdatum, rohdaten_pfad=rohdaten_pfad
    )
    termine = (
        extrahiere_wochenvorschau(
            quelle.text,
            bezugsdatum=bezugsdatum,
            quelle_url=quelle.url,
            rohdaten_pfad=rohdaten_pfad,
            nachrichten_id=quelle.nachrichten_id,
        )
        if quelle.gefunden
        else []
    )
    tages_termine = lies_tagesvorschau_aus_zieldatei(
        zieldatei, bezugsdatum=bezugsdatum
    )
    erwartung = lade_erwartung(root)
    bewertungen = bewerte_termine(
        [*tages_termine, *termine],
        marktstimmung=marktstimmung,
        erwartung=erwartung,
    )
    quervergleich = quervergleich_fassungen(root)
    status = "erfolg" if (termine or tages_termine) else "nicht_gefunden"

    bericht = formatiere_block(
        termine,
        bewertungen,
        datum=bezugsdatum,
        quelle=QUELLE_STANDARD,
        lauf_id=lauf,
        wochenvorschau_titel=quelle.titel,
        quervergleich=quervergleich,
        tages_termine=tages_termine,
        erwartung=erwartung,
    )

    schreib_ergebnis: SchreibErgebnis | None = None
    if schreiben and status == "erfolg":
        schreib_ergebnis = ergaenze_zieldatei(
            zieldatei,
            termine=termine,
            bewertungen=bewertungen,
            datum=bezugsdatum,
            quelle=QUELLE_STANDARD,
            lauf_id=lauf,
            wochenvorschau_titel=quelle.titel,
            quervergleich=quervergleich,
            tages_termine=tages_termine,
            erwartung=erwartung,
        )

    return RisikobewertungsErgebnis(
        status=status,
        quelle=quelle,
        termine=tuple(termine),
        tages_termine=tuple(tages_termine),
        bewertungen=tuple(bewertungen),
        quervergleich=quervergleich,
        bericht=bericht,
        erwartung=erwartung,
        schreib_ergebnis=schreib_ergebnis,
    )


__all__ = [
    "QUELLE_STANDARD",
    "WOCHENVORSCHAU_ABSCHNITT",
    "TAGESVORSCHAU_ABSCHNITT",
    "RISIKOBEWERTUNG_ABSCHNITT",
    "ErwartungsBeleg",
    "WochenvorschauTermin",
    "WochenvorschauQuelle",
    "RisikoBewertung",
    "SchreibErgebnis",
    "RisikobewertungsErgebnis",
    "berechne_termin_id",
    "extrahiere_wochenvorschau",
    "finde_wochenvorschau_eintrag",
    "beschaffe_wochenvorschau",
    "quervergleich_fassungen",
    "lies_tagesvorschau_aus_zieldatei",
    "lade_erwartung",
    "bewerte_eintrag",
    "bewerte_termine",
    "formatiere_block",
    "ergaenze_zieldatei",
    "fuehre_risikobewertung",
]
