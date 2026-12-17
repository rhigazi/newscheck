"""Parser für Tagesvorschauen (A2)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date

QUELLE_STANDARD = "boerse-stuttgart"

_ABSCHNITTE = {
    "TERMINE UNTERNEHMEN": "unternehmen",
    "TERMINE UNTERNEHMEN OHNE ZEITANGABE": "unternehmen",
    "TERMINE KONJUNKTUR": "konjunktur",
    "SONSTIGE TERMINE": "sonstiges",
}

_TERMINZEILE = re.compile(
    r"^(?:(?P<uhrzeit>\d{1,2}:\d{2})\s+)?(?:(?P<land>[A-Z]{2,4}):\s*)?(?P<rest>.+)$"
)


@dataclass(frozen=True)
class Termin:
    termin_id: str
    quelle: str
    bezugsdatum: str
    termin_datum: str
    kategorie: str
    uhrzeit: str | None
    land: str | None
    subjekt: str
    beschreibung: str
    quelle_url: str | None
    rohdaten_pfad: str | None

    def als_dict(self) -> dict[str, str | None]:
        return {
            "termin_id": self.termin_id,
            "quelle": self.quelle,
            "bezugsdatum": self.bezugsdatum,
            "termin_datum": self.termin_datum,
            "kategorie": self.kategorie,
            "uhrzeit": self.uhrzeit,
            "land": self.land,
            "subjekt": self.subjekt,
            "beschreibung": self.beschreibung,
            "quelle_url": self.quelle_url,
            "rohdaten_pfad": self.rohdaten_pfad,
        }


def berechne_termin_id(
    quelle: str,
    termin_datum: str,
    kategorie: str,
    uhrzeit: str | None,
    subjekt: str,
    beschreibung: str,
) -> str:
    payload = {
        "quelle": quelle,
        "termin_datum": termin_datum,
        "kategorie": kategorie,
        "uhrzeit": uhrzeit,
        "subjekt": subjekt,
        "beschreibung": beschreibung,
    }
    kanonisch = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(kanonisch.encode("utf-8")).hexdigest()


def _normalisiere_uhrzeit(uhrzeit: str) -> str:
    stunde, minute = uhrzeit.split(":")
    return f"{int(stunde):02d}:{minute}"


def _parse_terminzeile(zeile: str) -> dict | None:
    treffer = _TERMINZEILE.match(zeile)
    if not treffer:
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


def parse_tagesvorschau(
    text: str,
    bezugsdatum: date,
    *,
    quelle: str = QUELLE_STANDARD,
    termin_datum: date | None = None,
    quelle_url: str | None = None,
    rohdaten_pfad: str | None = None,
) -> list[Termin]:
    effektives_datum = termin_datum or bezugsdatum
    bezugsdatum_iso = bezugsdatum.isoformat()
    termin_datum_iso = effektives_datum.isoformat()

    termine: list[Termin] = []
    kategorie: str | None = None
    aktueller_eintrag: dict | None = None

    def abschliessen() -> None:
        nonlocal aktueller_eintrag
        if aktueller_eintrag is None:
            return
        erste_zeile = aktueller_eintrag["rest"]
        beschreibung = " ".join(
            [erste_zeile, *aktueller_eintrag["fortsetzungen"]]
        )
        komma = erste_zeile.find(",")
        subjekt = erste_zeile[:komma].strip() if komma >= 0 else erste_zeile
        termin = Termin(
            termin_id=berechne_termin_id(
                quelle=quelle,
                termin_datum=termin_datum_iso,
                kategorie=kategorie or "",
                uhrzeit=aktueller_eintrag["uhrzeit"],
                subjekt=subjekt,
                beschreibung=beschreibung,
            ),
            quelle=quelle,
            bezugsdatum=bezugsdatum_iso,
            termin_datum=termin_datum_iso,
            kategorie=kategorie or "",
            uhrzeit=aktueller_eintrag["uhrzeit"],
            land=aktueller_eintrag["land"],
            subjekt=subjekt,
            beschreibung=beschreibung,
            quelle_url=quelle_url,
            rohdaten_pfad=rohdaten_pfad,
        )
        termine.append(termin)
        aktueller_eintrag = None

    for rohzeile in text.splitlines():
        zeile = " ".join(rohzeile.split())
        if not zeile:
            abschliessen()
            continue
        neue_kategorie = _ABSCHNITTE.get(zeile.upper())
        if neue_kategorie is not None:
            abschliessen()
            kategorie = neue_kategorie
            continue
        if kategorie is None:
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
