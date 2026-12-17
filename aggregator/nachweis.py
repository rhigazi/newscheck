"""Laufnachweis, Fehlerklassifikation und manueller Nachlauf (A8)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, fields
from datetime import date, datetime
from pathlib import Path
from typing import Sequence, TextIO

from aggregator.laufbericht import Laufbericht

STATUS_ERFOLG = "erfolg"
STATUS_TEILWEISE = "teilweise"
STATUS_BLOCKIERT = "blockiert"
STATUS_FEHLER = "fehler"
STATUS_NICHT_GEFUNDEN = "nicht_gefunden"
GUELTIGE_STATUS = frozenset(
    {
        STATUS_ERFOLG,
        STATUS_TEILWEISE,
        STATUS_BLOCKIERT,
        STATUS_FEHLER,
        STATUS_NICHT_GEFUNDEN,
    }
)

EXIT_ERFOLG = 0
EXIT_FEHLER = 1
EXIT_AUFRUFFEHLER = 2
EXIT_BLOCKIERT = 3

STATUS_EXIT_CODES = {
    STATUS_ERFOLG: EXIT_ERFOLG,
    STATUS_TEILWEISE: EXIT_FEHLER,
    STATUS_FEHLER: EXIT_FEHLER,
    STATUS_NICHT_GEFUNDEN: EXIT_FEHLER,
    STATUS_BLOCKIERT: EXIT_BLOCKIERT,
}

BLOCKADE_FEHLER_CODES = frozenset(
    {
        "http_403",
        "http_429",
        "http_503",
        "cloudflare_marker",
        "captcha_marker",
        "leerer_inhalt",
    }
)


def exit_code(status: str) -> int:
    try:
        return STATUS_EXIT_CODES[status]
    except KeyError as exc:
        raise ValueError(f"Unbekannter Status: {status!r}") from exc


def klassifiziere_fehler(fehler_code: str | None) -> str | None:
    if not fehler_code:
        return None
    if fehler_code in BLOCKADE_FEHLER_CODES:
        return "blockade"
    return "fehler"


def effektiver_status(status: str, fehler_code: str | None = None) -> str:
    if status not in GUELTIGE_STATUS:
        return STATUS_FEHLER
    if status == STATUS_BLOCKIERT:
        return STATUS_BLOCKIERT
    klassifikation = klassifiziere_fehler(fehler_code)
    if klassifikation == "blockade":
        return STATUS_BLOCKIERT
    if klassifikation == "fehler" and status in (
        STATUS_ERFOLG,
        STATUS_NICHT_GEFUNDEN,
    ):
        return STATUS_FEHLER
    return status


@dataclass(frozen=True)
class Teilresultat:
    schritt: str
    status: str
    hinweis: str | None = None
    belege: list[str] = field(default_factory=list)

    def als_dict(self) -> dict:
        return {
            "schritt": self.schritt,
            "status": self.status,
            "hinweis": self.hinweis,
            "belege": list(self.belege),
        }


def status_aus_teilschritten(statusliste: Sequence[str]) -> str:
    if not statusliste:
        raise ValueError("Statusliste darf nicht leer sein")
    for status in statusliste:
        if status not in GUELTIGE_STATUS:
            raise ValueError(f"Unbekannter Teilschrittstatus: {status!r}")
    werte = set(statusliste)
    if STATUS_BLOCKIERT in werte:
        return STATUS_BLOCKIERT
    if werte == {STATUS_ERFOLG}:
        return STATUS_ERFOLG
    if STATUS_ERFOLG in werte:
        return STATUS_TEILWEISE
    for status in (STATUS_TEILWEISE, STATUS_FEHLER, STATUS_NICHT_GEFUNDEN):
        if status in werte:
            return status
    raise ValueError(f"Unbekannter Teilschrittstatus: {statusliste!r}")


def _datum_iso(text: str) -> date | None:
    if (
        not isinstance(text, str)
        or len(text) != 10
        or text[4] != "-"
        or text[7] != "-"
    ):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _zeitstempel(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def _datum_text(datum: date | str) -> str:
    return datum.isoformat() if isinstance(datum, date) else str(datum)


def pruefe_laufbericht(bericht: Laufbericht) -> list[str]:
    probleme: list[str] = []

    if not bericht.lauf_id:
        probleme.append("lauf_id: fehlt oder leer")
    if not bericht.datum:
        probleme.append("datum: fehlt oder leer")
    elif _datum_iso(bericht.datum) is None:
        probleme.append(f"datum: ungültiges ISO-Datum {bericht.datum!r}")
    if not bericht.quelle:
        probleme.append("quelle: fehlt oder leer")
    if not bericht.abgerufen_am:
        probleme.append("abgerufen_am: fehlt oder leer")
    elif _zeitstempel(bericht.abgerufen_am) is None:
        probleme.append(
            f"abgerufen_am: nicht parsebar {bericht.abgerufen_am!r}"
        )

    status_gueltig = bericht.status in GUELTIGE_STATUS
    if not status_gueltig:
        probleme.append(f"status: ungültiger Status {bericht.status!r}")
    else:
        wirksam = effektiver_status(bericht.status, bericht.fehler_code)
        if wirksam != bericht.status:
            probleme.append(
                f"status: widerspricht fehler_code "
                f"{bericht.fehler_code!r} (wirksamer Status {wirksam!r})"
            )

    belege = list(bericht.belege or [])
    if status_gueltig:
        if bericht.status == STATUS_ERFOLG and not belege:
            probleme.append(
                "belege: Status erfolg verlangt mindestens einen Beleg"
            )
        elif bericht.status == STATUS_BLOCKIERT:
            if not belege:
                probleme.append(
                    "belege: Status blockiert verlangt mindestens einen Beleg"
                )
            if not bericht.fehler_code:
                probleme.append(
                    "fehler_code: Status blockiert verlangt einen Blockade-Code"
                )
            elif bericht.fehler_code not in BLOCKADE_FEHLER_CODES:
                probleme.append(
                    "fehler_code: Status blockiert verlangt einen "
                    f"Blockade-Code, erhalten {bericht.fehler_code!r}"
                )
            if not bericht.fehler:
                probleme.append(
                    "fehler: Status blockiert verlangt eine Fehlerbegründung"
                )
        elif bericht.status == STATUS_FEHLER and not bericht.fehler:
            probleme.append(
                "fehler: Status fehler verlangt eine Fehlerbegründung"
            )
        elif bericht.status == STATUS_TEILWEISE and not bericht.fehler:
            probleme.append(
                "fehler: Status teilweise verlangt eine Fehlerbegründung"
            )

    gesehen: set[str] = set()
    duplikate: list[str] = []
    for pfad in belege:
        if pfad in gesehen and pfad not in duplikate:
            duplikate.append(pfad)
        gesehen.add(pfad)
    if duplikate:
        probleme.append(
            "belege: Duplikat(e) " + ", ".join(repr(d) for d in duplikate)
        )

    # Additive P4-Felder werden validiert, sobald sie am Bericht vorhanden sind.
    gestartet = getattr(bericht, "gestartet_am", "") or ""
    beendet = getattr(bericht, "beendet_am", "") or ""
    start_zeit = None
    ende_zeit = None
    if gestartet:
        start_zeit = _zeitstempel(gestartet)
        if start_zeit is None:
            probleme.append(f"gestartet_am: nicht parsebar {gestartet!r}")
    if beendet:
        ende_zeit = _zeitstempel(beendet)
        if ende_zeit is None:
            probleme.append(f"beendet_am: nicht parsebar {beendet!r}")
    if start_zeit is not None and ende_zeit is not None:
        try:
            if ende_zeit < start_zeit:
                probleme.append("beendet_am: liegt vor gestartet_am")
        except TypeError:
            probleme.append(
                "gestartet_am/beendet_am: Zeitstempel nicht vergleichbar "
                "(aware/naive gemischt)"
            )

    dauer = getattr(bericht, "dauer_sekunden", None)
    if dauer is not None:
        if isinstance(dauer, bool) or not isinstance(dauer, (int, float)):
            probleme.append(
                f"dauer_sekunden: muss eine Zahl sein, erhalten {dauer!r}"
            )
        elif dauer < 0:
            probleme.append("dauer_sekunden: darf nicht negativ sein")

    teilresultate = getattr(bericht, "teilresultate", None)
    if teilresultate is not None:
        if not isinstance(teilresultate, list):
            probleme.append("teilresultate: muss eine Liste sein")
        else:
            for index, teil in enumerate(teilresultate):
                if not isinstance(teil, dict):
                    probleme.append(
                        f"teilresultate[{index}]: muss ein Objekt sein"
                    )
                    continue
                if not teil.get("schritt"):
                    probleme.append(
                        f"teilresultate[{index}]: schritt fehlt"
                    )
                if teil.get("status") not in GUELTIGE_STATUS:
                    probleme.append(
                        f"teilresultate[{index}]: ungültiger status "
                        f"{teil.get('status')!r}"
                    )

    return probleme


def pruefe_belege(bericht: Laufbericht, projekt_root: Path) -> list[str]:
    probleme: list[str] = []
    root = Path(projekt_root)
    datum = bericht.datum
    if _datum_iso(datum) is None:
        return [f"datum: ungültiges Datum {datum!r} für Belegprüfung"]
    roh_basis = (root / "daten" / "roh").resolve()
    basis = (roh_basis / datum).resolve()
    if not basis.is_relative_to(roh_basis) or basis == roh_basis:
        return [
            f"datum: ungültiges Datum {datum!r} (außerhalb daten/roh/)"
        ]
    basis_rel = f"daten/roh/{datum}/"

    for beleg in bericht.belege or []:
        pfad = Path(str(beleg))
        if pfad.is_absolute():
            probleme.append(
                f"beleg außerhalb daten/roh/{datum}/: {beleg}"
            )
            continue
        if ".." in pfad.parts or not pfad.as_posix().startswith(basis_rel):
            probleme.append(
                f"beleg außerhalb daten/roh/{datum}/: {beleg}"
            )
            continue
        ziel = (root / pfad).resolve()
        if not ziel.is_relative_to(basis):
            probleme.append(
                f"beleg außerhalb daten/roh/{datum}/: {beleg}"
            )
            continue
        if not ziel.is_file():
            probleme.append(f"beleg fehlt: {beleg}")
            continue
        if ziel.stat().st_size <= 0:
            probleme.append(f"beleg leer: {beleg}")

    return probleme


def roh_beleg_bestand(projekt_root: Path, datum: date | str) -> list[str]:
    root = Path(projekt_root)
    basis = root / "daten" / "roh" / _datum_text(datum)
    if not basis.is_dir():
        return []
    return sorted(
        pfad.relative_to(root).as_posix()
        for pfad in basis.rglob("*")
        if pfad.is_file()
    )


@dataclass
class NachweisPruefung:
    datum: str
    laufbericht_pfad: Path
    vorhanden: bool
    status: str | None
    exit_code: int | None
    belege_geprueft: int
    beleg_bestand: list[str]
    bericht_probleme: list[str]
    beleg_probleme: list[str]

    @property
    def ok(self) -> bool:
        return (
            self.vorhanden
            and not self.bericht_probleme
            and not self.beleg_probleme
        )


def _text_feld(daten: dict, name: str) -> str:
    wert = daten.get(name, "")
    return wert if isinstance(wert, str) else ""


def _int_feld(daten: dict, name: str) -> int:
    wert = daten.get(name, 0)
    return wert if isinstance(wert, int) and not isinstance(wert, bool) else 0


def pruefe_nachweis(
    projekt_root: Path, datum: date | str
) -> NachweisPruefung:
    root = Path(projekt_root)
    datum_text = _datum_text(datum)
    bericht_pfad = root / "daten" / "laeufe" / datum_text / "lauf.json"
    beleg_bestand = roh_beleg_bestand(root, datum_text)
    bericht_probleme: list[str] = []
    beleg_probleme: list[str] = []

    def ergebnis(
        vorhanden: bool,
        status: str | None = None,
        exit_code_wert: int | None = None,
        belege_geprueft: int = 0,
    ) -> NachweisPruefung:
        return NachweisPruefung(
            datum=datum_text,
            laufbericht_pfad=bericht_pfad,
            vorhanden=vorhanden,
            status=status,
            exit_code=exit_code_wert,
            belege_geprueft=belege_geprueft,
            beleg_bestand=beleg_bestand,
            bericht_probleme=bericht_probleme,
            beleg_probleme=beleg_probleme,
        )

    if not bericht_pfad.is_file():
        bericht_probleme.append(
            "laufbericht fehlt: "
            f"daten/laeufe/{datum_text}/lauf.json"
        )
        return ergebnis(False)

    try:
        daten = json.loads(bericht_pfad.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        bericht_probleme.append(f"laufbericht nicht lesbar: {exc}")
        return ergebnis(True)

    if not isinstance(daten, dict):
        bericht_probleme.append("laufbericht: JSON-Objekt erwartet")
        return ergebnis(True)

    belege_roh = daten.get("belege", [])
    if isinstance(belege_roh, list):
        belege = [str(eintrag) for eintrag in belege_roh]
    else:
        bericht_probleme.append("belege: muss eine Liste sein")
        belege = []

    quellen = daten.get("quellen_abrufe", [])
    if not isinstance(quellen, list):
        quellen = []

    schreibziele_roh = daten.get("schreibziele", [])
    if isinstance(schreibziele_roh, list):
        schreibziele = [str(eintrag) for eintrag in schreibziele_roh]
    else:
        schreibziele = []

    teilresultate = daten.get("teilresultate", [])

    artikel_url = daten.get("artikel_url")
    fehler = daten.get("fehler")
    fehler_code = daten.get("fehler_code")
    session_id = daten.get("session_id")
    vorlauf_lauf_id = daten.get("vorlauf_lauf_id")
    gestartet_am = daten.get("gestartet_am", "")
    beendet_am = daten.get("beendet_am", "")
    dauer_sekunden = daten.get("dauer_sekunden")

    bekannte_felder = {feld.name for feld in fields(Laufbericht)}
    werte = {
        "lauf_id": _text_feld(daten, "lauf_id"),
        "datum": _text_feld(daten, "datum"),
        "quelle": _text_feld(daten, "quelle"),
        "status": _text_feld(daten, "status"),
        "artikel_url": (
            artikel_url if isinstance(artikel_url, str) else None
        ),
        "abgerufen_am": _text_feld(daten, "abgerufen_am"),
        "bezugsdatum": _text_feld(daten, "bezugsdatum"),
        "belege": belege,
        "fehler": fehler if isinstance(fehler, str) else None,
        "fehler_code": (
            fehler_code if isinstance(fehler_code, str) else None
        ),
        "quellen_abrufe": quellen,
        "recherchiert": _int_feld(daten, "recherchiert"),
        "nicht_gefunden": _int_feld(daten, "nicht_gefunden"),
        "gestartet_am": gestartet_am,
        "beendet_am": beendet_am,
        "dauer_sekunden": dauer_sekunden,
        "session_id": session_id if isinstance(session_id, str) else None,
        "terminanzahl": _int_feld(daten, "terminanzahl"),
        "schreibziele": schreibziele,
        "teilresultate": teilresultate,
        "vorlauf_lauf_id": (
            vorlauf_lauf_id
            if isinstance(vorlauf_lauf_id, str)
            else None
        ),
    }
    bericht = Laufbericht(
        **{
            name: wert
            for name, wert in werte.items()
            if name in bekannte_felder
        }
    )

    status = bericht.status or None
    exit_code_wert = STATUS_EXIT_CODES.get(status) if status else None
    belege_geprueft = len(bericht.belege)
    if bericht.datum != datum_text:
        bericht_probleme.append(
            f"datum: Bericht weicht vom Prüfdatum ab "
            f"({bericht.datum!r} != {datum_text!r})"
        )
    bericht_probleme.extend(pruefe_laufbericht(bericht))
    beleg_probleme.extend(pruefe_belege(bericht, root))

    return ergebnis(
        True, status, exit_code_wert, belege_geprueft
    )


@dataclass(frozen=True)
class NachlaufEntscheidung:
    aktion: str
    force: bool
    angefragte_lauf_id: str | None
    vorherige_lauf_id: str | None
    vorheriger_status: str | None
    vorheriger_bericht_unlesbar: bool = False


def entscheide_nachlauf(
    projekt_root: Path,
    datum: date | str,
    *,
    lauf_id: str | None = None,
    force: bool = False,
    quelle: str = "boerse-stuttgart",
) -> NachlaufEntscheidung:
    root = Path(projekt_root)
    datum_text = _datum_text(datum)
    lauf_pfad = root / "daten" / "laeufe" / datum_text / "lauf.json"

    def entscheidung(
        aktion: str,
        vorherige_lauf_id: str | None = None,
        vorheriger_status: str | None = None,
        unlesbar: bool = False,
    ) -> NachlaufEntscheidung:
        return NachlaufEntscheidung(
            aktion=aktion,
            force=force,
            angefragte_lauf_id=lauf_id,
            vorherige_lauf_id=vorherige_lauf_id,
            vorheriger_status=vorheriger_status,
            vorheriger_bericht_unlesbar=unlesbar,
        )

    if not lauf_pfad.is_file():
        return entscheidung("ausfuehren")

    try:
        daten = json.loads(lauf_pfad.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return entscheidung("nacharbeiten", unlesbar=True)

    if not isinstance(daten, dict):
        return entscheidung("nacharbeiten", unlesbar=True)

    vorherige_lauf_id = daten.get("lauf_id")
    vorheriger_status = daten.get("status")
    vorherige_quelle = daten.get("quelle")
    if (
        not isinstance(vorherige_lauf_id, str)
        or not vorherige_lauf_id
        or not isinstance(vorheriger_status, str)
        or not vorheriger_status
    ):
        return entscheidung("nacharbeiten", unlesbar=True)

    if vorherige_quelle != quelle:
        return entscheidung(
            "nacharbeiten", vorherige_lauf_id, vorheriger_status
        )
    if vorheriger_status != STATUS_ERFOLG:
        return entscheidung(
            "nacharbeiten", vorherige_lauf_id, vorheriger_status
        )
    if force:
        return entscheidung(
            "nacharbeiten", vorherige_lauf_id, vorheriger_status
        )
    if lauf_id is not None and lauf_id != vorherige_lauf_id:
        return entscheidung(
            "nacharbeiten", vorherige_lauf_id, vorheriger_status
        )
    return entscheidung(
        "ueberspringen", vorherige_lauf_id, vorheriger_status
    )


def belege_zusammenfuehren(
    alt: Sequence[str], neu: Sequence[str]
) -> list[str]:
    ergebnis: list[str] = []
    gesehen: set[str] = set()
    for pfad in list(alt) + list(neu):
        if pfad not in gesehen:
            gesehen.add(pfad)
            ergebnis.append(pfad)
    return ergebnis


def _archiv_name(lauf_id: str | None) -> str:
    text = lauf_id if isinstance(lauf_id, str) else ""
    bereinigt = re.sub(r"[^A-Za-z0-9._-]", "_", text)
    if bereinigt in ("", ".", ".."):
        return "unbekannt"
    return bereinigt


@dataclass
class NachlaufVorbereitung:
    entscheidung: NachlaufEntscheidung
    archiv_pfad: Path | None
    beleg_bestand: list[str]


def vorbereiten_nachlauf(
    projekt_root: Path,
    datum: date | str,
    *,
    lauf_id: str | None = None,
    force: bool = False,
    quelle: str = "boerse-stuttgart",
) -> NachlaufVorbereitung:
    root = Path(projekt_root)
    datum_text = _datum_text(datum)
    entscheidung = entscheide_nachlauf(
        root,
        datum_text,
        lauf_id=lauf_id,
        force=force,
        quelle=quelle,
    )
    lauf_pfad = root / "daten" / "laeufe" / datum_text / "lauf.json"
    archiv_pfad: Path | None = None
    if entscheidung.aktion == "nacharbeiten" and lauf_pfad.is_file():
        name = _archiv_name(entscheidung.vorherige_lauf_id)
        kandidat = lauf_pfad.parent / f"lauf_{name}.json"
        if kandidat.resolve().parent == lauf_pfad.parent.resolve():
            try:
                inhalt = lauf_pfad.read_bytes()
                with open(kandidat, "xb") as datei:
                    datei.write(inhalt)
                archiv_pfad = kandidat
            except FileExistsError:
                if kandidat.is_file():
                    archiv_pfad = kandidat
            except BaseException:
                kandidat.unlink(missing_ok=True)
                raise
    beleg_bestand = roh_beleg_bestand(root, datum_text)
    return NachlaufVorbereitung(
        entscheidung=entscheidung,
        archiv_pfad=archiv_pfad,
        beleg_bestand=beleg_bestand,
    )


def _relativ(pfad: Path, projekt_root: Path) -> str:
    try:
        return pfad.relative_to(projekt_root).as_posix()
    except ValueError:
        return pfad.as_posix()


class _AufrufFehler(Exception):
    """Fehlerhafte Kommandozeilenargumente."""


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _AufrufFehler(message)


def _datum_argument(text: str) -> date:
    datum = _datum_iso(text)
    if datum is None:
        raise argparse.ArgumentTypeError(
            f"Ungültiges Datum {text!r} (erwartet YYYY-MM-DD)"
        )
    return datum


def _erstelle_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="python3 -m aggregator.nachweis",
        description=(
            "Prüft Laufbericht und Belege eines Tages rein lesend "
            "(manueller Nachweis-Fallback)."
        ),
    )
    subparser = parser.add_subparsers(dest="befehl", required=True)
    pruefen = subparser.add_parser(
        "pruefen",
        help="Prüft Laufbericht und Belege für ein Datum",
    )
    pruefen.add_argument(
        "--datum",
        required=True,
        type=_datum_argument,
        metavar="YYYY-MM-DD",
        help="Prüfdatum (Bezugsdatum des Laufs)",
    )
    pruefen.add_argument(
        "--projekt-root",
        default=None,
        metavar="PFAD",
        help="Projektwurzel (Standard: aktuelles Verzeichnis)",
    )
    pruefen.add_argument(
        "--json",
        action="store_true",
        help="Ergebnis als JSON ausgeben",
    )
    return parser


def haupt(
    argv: Sequence[str] | None = None,
    *,
    ausgabe: TextIO = sys.stdout,
    fehler_ausgabe: TextIO = sys.stderr,
    projekt_root: Path | None = None,
) -> int:
    parser = _erstelle_parser()
    try:
        args = parser.parse_args(
            list(argv) if argv is not None else None
        )
    except _AufrufFehler as exc:
        print(f"Fehler: {exc}", file=fehler_ausgabe)
        return EXIT_AUFRUFFEHLER

    if args.projekt_root is not None:
        root = Path(args.projekt_root)
    elif projekt_root is not None:
        root = Path(projekt_root)
    else:
        root = Path.cwd()

    ergebnis = pruefe_nachweis(root, args.datum)
    laufbericht_rel = _relativ(ergebnis.laufbericht_pfad, root)

    if args.json:
        daten = {
            "datum": ergebnis.datum,
            "laufbericht": laufbericht_rel,
            "vorhanden": ergebnis.vorhanden,
            "status": ergebnis.status,
            "exit_code": ergebnis.exit_code,
            "belege_geprueft": ergebnis.belege_geprueft,
            "beleg_bestand": ergebnis.beleg_bestand,
            "bericht_probleme": ergebnis.bericht_probleme,
            "beleg_probleme": ergebnis.beleg_probleme,
            "ok": ergebnis.ok,
        }
        print(
            json.dumps(daten, ensure_ascii=False, indent=2),
            file=ausgabe,
        )
    else:
        print(f"datum={ergebnis.datum}", file=ausgabe)
        print(f"laufbericht={laufbericht_rel}", file=ausgabe)
        print(
            f"vorhanden={'ja' if ergebnis.vorhanden else 'nein'}",
            file=ausgabe,
        )
        print(f"status={ergebnis.status or '-'}", file=ausgabe)
        print(
            "exit_code="
            + (
                str(ergebnis.exit_code)
                if ergebnis.exit_code is not None
                else "-"
            ),
            file=ausgabe,
        )
        print(
            f"belege_geprueft={ergebnis.belege_geprueft}",
            file=ausgabe,
        )
        bestand = (
            ",".join(ergebnis.beleg_bestand)
            if ergebnis.beleg_bestand
            else "-"
        )
        print(f"beleg_bestand={bestand}", file=ausgabe)
        for problem in ergebnis.bericht_probleme:
            print(f"problem={problem}", file=ausgabe)
        for problem in ergebnis.beleg_probleme:
            print(f"problem={problem}", file=ausgabe)
        print(
            f"pruefung={'ok' if ergebnis.ok else 'fehlerhaft'}",
            file=ausgabe,
        )

    return EXIT_ERFOLG if ergebnis.ok else EXIT_FEHLER


if __name__ == "__main__":
    raise SystemExit(haupt())
