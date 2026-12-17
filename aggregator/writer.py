"""Schreiber für die tagesgenauen Wochendateien (A4)."""

from __future__ import annotations

import fcntl
import os
import re
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

WOCHENDATEIEN = (
    "montag.txt",
    "dienstag.txt",
    "mittwoch.txt",
    "donnerstag.txt",
    "freitag.txt",
    "samstag.txt",
)
KATEGORIE_ABSCHNITTE = (
    ("unternehmen", "[TERMINE UNTERNEHMEN]"),
    ("konjunktur", "[TERMINE KONJUNKTUR]"),
    ("sonstiges", "[SONSTIGE TERMINE]"),
)
ARCHIV_UNTERPFAD = Path("daten/archiv/wochendateien")
LOCK_UNTERPFAD = Path("daten/locks/wochendateien")
DEFAULT_QUELLE = "boerse-stuttgart"

_AGGREGAT_MARKER = "NEWSCHECK-AGGREGAT"


class SchreibFehler(Exception):
    """Schreib-, Archiv- oder Lockfehler mit ursprünglicher Ausnahme als __cause__."""


@dataclass(frozen=True)
class SchreibErgebnis:
    geschrieben: tuple[Path, ...] = ()
    uebersprungen: tuple[Path, ...] = ()
    archiviert: tuple[Path, ...] = ()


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
            try:
                return datetime.fromisoformat(text).date()
            except ValueError:
                return None
    return None


def _ermittle_datum(termin: object, bezugsdatum: date) -> date:
    datum = _zu_datum(_feld(termin, "termin_datum"))
    return datum if datum is not None else bezugsdatum


def wochendatei_fuer(
    datum: date | datetime | str | None,
    bezugsdatum: date | datetime | str,
) -> str:
    bezug = _zu_datum(bezugsdatum)
    if bezug is None:
        raise ValueError("bezugsdatum ist nicht als Datum lesbar")
    tag = _zu_datum(datum)
    if tag is None:
        tag = bezug
    wochentag = tag.weekday()
    if wochentag >= 5:
        return WOCHENDATEIEN[5]
    return WOCHENDATEIEN[wochentag]


def _kategorie_key(termin: object) -> str:
    kategorie = _normalisiere_text(_feld(termin, "kategorie", "")).casefold()
    for key, _abschnitt in KATEGORIE_ABSCHNITTE:
        if kategorie == key:
            return key
    return "sonstiges"


def _ergebnis_lookup(
    ergebnisse: Mapping[str, object] | Iterable[object] | None,
) -> dict[str, object]:
    lookup: dict[str, object] = {}
    if ergebnisse is None:
        return lookup
    if isinstance(ergebnisse, Mapping):
        for schluessel, wert in ergebnisse.items():
            if schluessel is not None:
                lookup[str(schluessel)] = wert
        return lookup
    for eintrag in ergebnisse:
        termin_id = _feld(eintrag, "termin_id")
        if termin_id is not None:
            lookup[str(termin_id)] = eintrag
    return lookup


def _quellen_text(ergebnis: object) -> str:
    quellen = _feld(ergebnis, "quellen")
    if quellen is None:
        return "-"
    if isinstance(quellen, Mapping):
        quellen = [quellen]
    try:
        eintraege = list(quellen)
    except TypeError:
        return "-"
    teile: list[str] = []
    for eintrag in eintraege:
        url = _normalisiere_text(_feld(eintrag, "url"))
        if not url:
            continue
        abgerufen = _feld(eintrag, "abgerufen_am")
        if isinstance(abgerufen, datetime):
            abgerufen_text = abgerufen.isoformat()
        else:
            abgerufen_text = _normalisiere_text(abgerufen)
        if abgerufen_text:
            teile.append(f"{url} (abgerufen {abgerufen_text})")
        else:
            teile.append(url)
    return "; ".join(teile) if teile else "-"


def _validiere_lauf_id(lauf_id: object) -> str:
    if lauf_id is None:
        raise ValueError("lauf_id darf nicht leer sein")
    text = str(lauf_id).strip()
    if not text:
        raise ValueError("lauf_id darf nicht leer sein")
    if any(ord(zeichen) < 32 or ord(zeichen) == 127 for zeichen in text):
        raise ValueError(
            "lauf_id darf keine Steuerzeichen oder Zeilenumbrüche enthalten"
        )
    return text


def formatiere_block(
    termine: Sequence[object],
    ergebnisse: Mapping[str, object] | Iterable[object] | None,
    *,
    datum: date,
    quelle: str,
    lauf_id: str,
) -> str:
    tag = _zu_datum(datum)
    if tag is None:
        raise ValueError("datum ist nicht als Datum lesbar")
    quelle_text = _normalisiere_text(quelle) or "unbekannt"
    lauf = _validiere_lauf_id(lauf_id)
    lookup = _ergebnis_lookup(ergebnisse)

    gruppen: dict[str, list[object]] = {
        key: [] for key, _abschnitt in KATEGORIE_ABSCHNITTE
    }
    for termin in termine:
        gruppen[_kategorie_key(termin)].append(termin)

    kopf = (
        f"===== NEWSCHECK-AGGREGAT | {tag.isoformat()} | {quelle_text} "
        f"| lauf={lauf} ====="
    )
    zeilen = [kopf]
    for key, abschnitt in KATEGORIE_ABSCHNITTE:
        zeilen.append(abschnitt)
        for termin in gruppen[key]:
            termin_id = _feld(termin, "termin_id")
            ergebnis = lookup.get(str(termin_id)) if termin_id is not None else None
            uhrzeit = _normalisiere_text(_feld(termin, "uhrzeit")) or "-"
            land = _normalisiere_text(_feld(termin, "land")) or "-"
            subjekt = _normalisiere_text(_feld(termin, "subjekt")) or "-"
            beschreibung = _normalisiere_text(_feld(termin, "beschreibung")) or "-"
            ergebnis_text = _normalisiere_text(_feld(ergebnis, "ergebnis", ""))
            status = (
                _normalisiere_text(_feld(ergebnis, "status", "")) or "kein_ergebnis"
            )
            quellen_text = _quellen_text(ergebnis)
            zeilen.append(f"Termin: {uhrzeit} | {land} | {subjekt}")
            zeilen.append(f"Beschreibung: {beschreibung}")
            ergebnis_zeile = (
                f"Ergebnis: {ergebnis_text}" if ergebnis_text else "Ergebnis:"
            )
            zeilen.append(ergebnis_zeile)
            zeilen.append(f"Status: {status}")
            zeilen.append(f"Quellen: {quellen_text}")
    zeilen.append(f"===== ENDE NEWSCHECK-AGGREGAT | lauf={lauf} =====")
    return "\n".join(zeilen) + "\n"


def _enthaelt_laufmarker(inhalt: str, lauf_id: str) -> bool:
    footer = f"===== ENDE NEWSCHECK-AGGREGAT | lauf={lauf_id} ====="
    header_prefix = "===== NEWSCHECK-AGGREGAT | "
    header_suffix = f"| lauf={lauf_id} ====="
    for zeile in inhalt.splitlines():
        zeile = zeile.rstrip("\r")
        if zeile == footer:
            return True
        if zeile.startswith(header_prefix) and zeile.endswith(header_suffix):
            return True
    return False


def _sichere_lauf_id(lauf_id: str) -> str:
    sicher = re.sub(r"[^A-Za-z0-9._-]+", "_", str(lauf_id)).strip(".")
    return sicher or "_"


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


def _archiviere_altbestand(
    ziel: Path,
    alt_bytes: bytes,
    *,
    lauf_id: str,
    projekt_root: Path,
) -> Path:
    archiv_pfad = (
        Path(projekt_root)
        / ARCHIV_UNTERPFAD
        / _sichere_lauf_id(lauf_id)
        / ziel.name
    )
    _schreibe_bytes_atomar(archiv_pfad, alt_bytes)
    return archiv_pfad


class _DateiLocks:
    """Hält exklusive flock-Sperren in sortierter Dateinamen-Reihenfolge."""

    def __init__(self, ziele: Iterable[str | Path], projekt_root: Path) -> None:
        namen = sorted({Path(ziel).name for ziel in ziele})
        lock_verzeichnis = Path(projekt_root) / LOCK_UNTERPFAD
        self._pfade = [lock_verzeichnis / f"{name}.lock" for name in namen]
        self._dateien: list = []

    def __enter__(self) -> "_DateiLocks":
        try:
            if self._pfade:
                self._pfade[0].parent.mkdir(parents=True, exist_ok=True)
            for pfad in self._pfade:
                datei = open(pfad, "a+b")
                self._dateien.append(datei)
                fcntl.flock(datei.fileno(), fcntl.LOCK_EX)
        except BaseException:
            self._freigeben()
            raise
        return self

    def _freigeben(self) -> None:
        for datei in reversed(self._dateien):
            try:
                fcntl.flock(datei.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                datei.close()
            except OSError:
                pass
        self._dateien.clear()

    def __exit__(self, exc_type, exc, tb) -> bool:
        self._freigeben()
        return False


def _datei_locks(
    ziele: Iterable[str | Path], projekt_root: Path
) -> _DateiLocks:
    return _DateiLocks(ziele, projekt_root)


def schreibe_wochendateien(
    termine: Iterable[object],
    ergebnisse: Mapping[str, object] | Iterable[object] | None = None,
    *,
    lauf_id: str,
    quelle: str = DEFAULT_QUELLE,
    bezugsdatum: date | datetime | str,
    projekt_root: Path = Path("."),
) -> SchreibErgebnis:
    lauf = _validiere_lauf_id(lauf_id)
    bezug = _zu_datum(bezugsdatum)
    if bezug is None:
        raise ValueError("bezugsdatum ist nicht als Datum lesbar")

    termine_liste = list(termine)
    if not termine_liste:
        return SchreibErgebnis()

    root = Path(projekt_root)
    ergebnis_lookup = _ergebnis_lookup(ergebnisse)

    termine_je_tag: dict[date, list[object]] = {}
    for termin in termine_liste:
        tag = _ermittle_datum(termin, bezug)
        termine_je_tag.setdefault(tag, []).append(termin)

    dateiname_bloecke: dict[str, list[str]] = {}
    for tag in sorted(termine_je_tag):
        dateiname = wochendatei_fuer(tag, bezug)
        block = formatiere_block(
            termine_je_tag[tag],
            ergebnis_lookup,
            datum=tag,
            quelle=quelle,
            lauf_id=lauf,
        )
        dateiname_bloecke.setdefault(dateiname, []).append(block)

    ziel_namen = sorted(dateiname_bloecke)
    geschrieben: list[Path] = []
    uebersprungen: list[Path] = []
    archiviert: list[Path] = []

    try:
        with _datei_locks(ziel_namen, root):
            for dateiname in ziel_namen:
                ziel = root / dateiname
                bloecke = dateiname_bloecke[dateiname]
                neuer_inhalt = "\n\n".join(
                    block.rstrip("\n") for block in bloecke
                ) + "\n"

                if ziel.exists():
                    alt_bytes = ziel.read_bytes()
                    try:
                        alt_text = alt_bytes.decode("utf-8")
                    except UnicodeDecodeError as exc:
                        raise SchreibFehler(
                            f"Ziel {ziel} ist nicht UTF-8-dekodierbar"
                        ) from exc

                    if _enthaelt_laufmarker(alt_text, lauf):
                        uebersprungen.append(ziel)
                        continue

                    if alt_text.strip():
                        if _AGGREGAT_MARKER in alt_text:
                            basis = alt_text.rstrip("\r\n") + "\n"
                            neuer_inhalt = basis + "\n" + neuer_inhalt
                        else:
                            archiv_pfad = _archiviere_altbestand(
                                ziel,
                                alt_bytes,
                                lauf_id=lauf,
                                projekt_root=root,
                            )
                            archiviert.append(archiv_pfad)

                _schreibe_bytes_atomar(ziel, neuer_inhalt.encode("utf-8"))
                geschrieben.append(ziel)
    except SchreibFehler:
        raise
    except Exception as exc:
        raise SchreibFehler("Wochendateien konnten nicht geschrieben werden") from exc

    return SchreibErgebnis(
        tuple(geschrieben), tuple(uebersprungen), tuple(archiviert)
    )


NACHRICHTEN_ABSCHNITT = "# MORNING BRIEFING"
_NACHRICHTEN_MARKER = "<!-- NEWSCHECK-NACHRICHTENTEXTE lauf="


def _enthaelt_nachrichtentexte(inhalt: str, lauf_id: str) -> bool:
    return f"{_NACHRICHTEN_MARKER}{lauf_id} -->" in inhalt


def formatiere_nachrichtentexte(
    eintraege: Sequence[object],
    *,
    datum: date | datetime | str,
    lauf_id: str,
) -> str:
    """Formatiert den additiven Abschnitt — ausschließlich Text, keine URLs."""

    eintraege_liste = list(eintraege)
    if not eintraege_liste:
        return ""
    if _zu_datum(datum) is None:
        raise ValueError("datum ist nicht als Datum lesbar")
    lauf = _validiere_lauf_id(lauf_id)

    zeilen = [
        NACHRICHTEN_ABSCHNITT,
        "",
        f"{_NACHRICHTEN_MARKER}{lauf} -->",
        "",
    ]
    for eintrag in eintraege_liste:
        uhrzeit = _normalisiere_text(_feld(eintrag, "uhrzeit")) or "-"
        titel = _normalisiere_text(_feld(eintrag, "titel")) or "-"
        titel = re.sub(r"^\d{2}:\d{2}\s+", "", titel)
        zeilen.append(f"## {uhrzeit} {titel}")
        zeilen.append("")
        status = _normalisiere_text(_feld(eintrag, "status")) or "nicht_gefunden"
        if status == "gefunden":
            text = _normalisiere_text(_feld(eintrag, "text"))
            zeilen.append(text or "nicht_gefunden: leerer Artikeltext")
        else:
            hinweis = _normalisiere_text(_feld(eintrag, "hinweis")) or "kein Hinweis"
            zeilen.append(f"nicht_gefunden: {hinweis}")
        zeilen.append("")
    return "\n".join(zeilen).rstrip() + "\n"


def schreibe_nachrichtentexte(
    eintraege: Sequence[object],
    *,
    datum: date | datetime | str,
    ziel: str | Path,
    lauf_id: str,
    projekt_root: Path = Path("."),
) -> SchreibErgebnis:
    """Hängt den Abschnitt additiv an die Tagesdatei; bestehendes bleibt erhalten."""

    eintraege_liste = list(eintraege)
    if not eintraege_liste:
        return SchreibErgebnis()
    lauf = _validiere_lauf_id(lauf_id)
    ziel_pfad = Path(ziel)
    root = Path(projekt_root)
    block = formatiere_nachrichtentexte(eintraege_liste, datum=datum, lauf_id=lauf)

    try:
        with _datei_locks([ziel_pfad], root):
            alt_bytes = ziel_pfad.read_bytes() if ziel_pfad.exists() else b""
            try:
                alt_text = alt_bytes.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise SchreibFehler(f"Ziel {ziel_pfad} ist nicht UTF-8-dekodierbar") from exc

            if _enthaelt_nachrichtentexte(alt_text, lauf):
                return SchreibErgebnis(uebersprungen=(ziel_pfad,))

            if alt_text.strip():
                basis = alt_text if alt_text.endswith("\n") else alt_text + "\n"
                neuer_inhalt = basis + "\n" + block
            else:
                neuer_inhalt = block
            _schreibe_bytes_atomar(ziel_pfad, neuer_inhalt.encode("utf-8"))
    except SchreibFehler:
        raise
    except Exception as exc:
        raise SchreibFehler("Nachrichtentexte konnten nicht geschrieben werden") from exc

    return SchreibErgebnis(geschrieben=(ziel_pfad,))
