"""Normalisierung und Orchestrierung der Ergebnis-Recherche (A3)."""

from __future__ import annotations

import json
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from aggregator.laufbericht import Laufbericht

BERLIN = ZoneInfo("Europe/Berlin")

STATUS_WERTE = (
    "veroeffentlicht",
    "entschieden",
    "verschoben",
    "abgesagt",
    "kein_ergebnis",
    "nicht_gefunden",
)
KONFIDENZ_WERTE = ("hoch", "mittel", "niedrig")

OFFIZIELLE_DOMAINS = frozenset(
    {
        "destatis.de",
        "bundesbank.de",
        "bundesregierung.de",
        "ecb.europa.eu",
        "eurostat.ec.europa.eu",
        "*.europa.eu",
        "*.gov",
        "*.bund.de",
        "*.admin.ch",
    }
)
AGENTUR_DOMAINS = frozenset(
    {
        "reuters.com",
        "dpa.com",
        "dpa.de",
        "afp.com",
        "bloomberg.com",
        "apnews.com",
    }
)
QUELLEN_RANG = {"offiziell": 0, "agentur": 1, "sonstige": 2}

_STATUS_ALIASE = {
    "veroeffentlicht": "veroeffentlicht",
    "veröffentlicht": "veroeffentlicht",
    "entschieden": "entschieden",
    "verschoben": "verschoben",
    "abgesagt": "abgesagt",
    "kein_ergebnis": "kein_ergebnis",
    "nicht_gefunden": "nicht_gefunden",
}


def uhr_jetzt() -> datetime:
    """Aktuelle Zeit in Europe/Berlin als injizierbare Default-Uhr."""

    return datetime.now(BERLIN)


@dataclass(frozen=True)
class Quelle:
    url: str
    titel: str
    abgerufen_am: str

    def als_dict(self) -> dict[str, str]:
        return {
            "url": self.url,
            "titel": self.titel,
            "abgerufen_am": self.abgerufen_am,
        }


@dataclass(frozen=True)
class RechercheErgebnis:
    termin_id: str
    status: str
    ergebnis: str
    quellen: tuple[Quelle, ...]
    konfidenz: str
    hinweis: str | None = None

    def als_dict(self) -> dict[str, object]:
        daten: dict[str, object] = {
            "termin_id": self.termin_id,
            "status": self.status,
            "ergebnis": self.ergebnis,
            "quellen": [quelle.als_dict() for quelle in self.quellen],
            "konfidenz": self.konfidenz,
        }
        if self.hinweis:
            daten["hinweis"] = self.hinweis
        return daten


@dataclass(frozen=True)
class RechercheAuftrag:
    termin_id: str
    termin_datum: str
    kategorie: str
    uhrzeit: str | None
    land: str | None
    subjekt: str
    beschreibung: str
    quelle_url: str | None = None
    bezugsdatum: str | None = None


class RechercheRunner(Protocol):
    def __call__(self, auftrag: RechercheAuftrag) -> object:
        ...


@dataclass(frozen=True)
class RechercheLaufErgebnis:
    ergebnisse: tuple[RechercheErgebnis, ...]

    @property
    def recherchiert(self) -> int:
        return sum(
            1 for ergebnis in self.ergebnisse
            if ergebnis.status != "nicht_gefunden"
        )

    @property
    def nicht_gefunden(self) -> int:
        return sum(
            1 for ergebnis in self.ergebnisse
            if ergebnis.status == "nicht_gefunden"
        )

    def aktualisiere_laufbericht(self, bericht: Laufbericht) -> Laufbericht:
        bericht.recherchiert = self.recherchiert
        bericht.nicht_gefunden = self.nicht_gefunden
        return bericht


def _nicht_gefunden(termin_id: str, hinweis: str | None) -> RechercheErgebnis:
    return RechercheErgebnis(
        termin_id=termin_id,
        status="nicht_gefunden",
        ergebnis="",
        quellen=(),
        konfidenz="niedrig",
        hinweis=hinweis,
    )


def _text_wert(wert: object) -> str:
    return wert.strip() if isinstance(wert, str) else ""


def _normalisiere_status(roh_status: object) -> str | None:
    if not isinstance(roh_status, str):
        return None
    return _STATUS_ALIASE.get(roh_status.strip().lower())


def _parse_rohdaten(rohdaten: object) -> Mapping | None:
    daten = rohdaten
    if isinstance(daten, str):
        try:
            daten = json.loads(daten)
        except (TypeError, ValueError):
            return None
    if isinstance(daten, Mapping):
        return daten
    return None


def _ist_iso_zeit(wert: str) -> bool:
    """Prüft auf gültige ISO-8601-Angabe gemäß Plan Q5.

    Bewusst auch ohne Zeitzone bzw. als reines ISO-Datum zulässig, da der Plan
    nur ISO-8601-Gültigkeit verlangt; solche Angaben bleiben unverändert.
    """

    kandidat = wert[:-1] + "+00:00" if wert.endswith("Z") else wert
    try:
        datetime.fromisoformat(kandidat)
    except ValueError:
        return False
    return True


def _normalisiere_quelle(
    roh: object, uhr: Callable[[], datetime]
) -> Quelle | None:
    if not isinstance(roh, Mapping):
        return None
    url_wert = roh.get("url")
    if not isinstance(url_wert, str):
        return None
    url = url_wert.strip()
    try:
        teile = urlsplit(url)
        hostname = teile.hostname
    except ValueError:
        return None
    if teile.scheme.lower() not in ("http", "https") or not hostname:
        return None
    host = hostname.lower()
    titel = _text_wert(roh.get("titel"))
    if not titel:
        titel = host[4:] if host.startswith("www.") else host
    zeit_wert = roh.get("abgerufen_am")
    abgerufen_am = ""
    if isinstance(zeit_wert, str):
        kandidat = zeit_wert.strip()
        if kandidat and _ist_iso_zeit(kandidat):
            abgerufen_am = kandidat
    if not abgerufen_am:
        abgerufen_am = uhr().isoformat()
    return Quelle(url=url, titel=titel, abgerufen_am=abgerufen_am)


def _normalisiere_quellen(
    roh_quellen: object, uhr: Callable[[], datetime]
) -> tuple[Quelle, ...]:
    if not isinstance(roh_quellen, (list, tuple)):
        return ()
    quellen: list[Quelle] = []
    gesehen: set[str] = set()
    for roh in roh_quellen:
        quelle = _normalisiere_quelle(roh, uhr)
        if quelle is None or quelle.url in gesehen:
            continue
        gesehen.add(quelle.url)
        quellen.append(quelle)
    quellen.sort(key=lambda quelle: quellen_prioritaet(quelle.url))
    return tuple(quellen)


def _host_passt(host: str, domain: str) -> bool:
    domain = domain.strip().lower()
    if domain.startswith("*."):
        domain = domain[2:]
    return host == domain or host.endswith(f".{domain}")


def klassifiziere_quelle(
    url: str,
    *,
    offizielle_domains: Collection[str] | None = None,
    agentur_domains: Collection[str] | None = None,
) -> str:
    host = ""
    if isinstance(url, str):
        try:
            host = (urlsplit(url).hostname or "").lower()
        except ValueError:
            host = ""
    if not host:
        return "sonstige"
    offiziell = (
        OFFIZIELLE_DOMAINS if offizielle_domains is None else offizielle_domains
    )
    agentur = AGENTUR_DOMAINS if agentur_domains is None else agentur_domains
    if any(_host_passt(host, domain) for domain in offiziell):
        return "offiziell"
    if any(_host_passt(host, domain) for domain in agentur):
        return "agentur"
    return "sonstige"


def quellen_prioritaet(
    url: str,
    *,
    offizielle_domains: Collection[str] | None = None,
    agentur_domains: Collection[str] | None = None,
) -> int:
    klasse = klassifiziere_quelle(
        url,
        offizielle_domains=offizielle_domains,
        agentur_domains=agentur_domains,
    )
    return QUELLEN_RANG[klasse]


def bestimme_konfidenz(quellen: Sequence[Quelle]) -> str:
    if not quellen:
        return "niedrig"
    klassen = [klassifiziere_quelle(quelle.url) for quelle in quellen]
    if "offiziell" in klassen:
        return "hoch"
    if "agentur" in klassen:
        return "mittel"
    sonstige_urls = {
        quelle.url
        for quelle, klasse in zip(quellen, klassen)
        if klasse == "sonstige"
    }
    if len(sonstige_urls) >= 2:
        return "mittel"
    return "niedrig"


def normalisiere_rechercheergebnis(
    termin_id: str,
    rohdaten: object,
    uhr: Callable[[], datetime] = uhr_jetzt,
) -> RechercheErgebnis:
    daten = _parse_rohdaten(rohdaten)
    if daten is None:
        return _nicht_gefunden(
            termin_id,
            "Ungültige Agentenantwort: erwartet wird ein JSON-Objekt",
        )
    roh_hinweis = _text_wert(daten.get("hinweis")) or None
    roh_status = daten.get("status")
    status = _normalisiere_status(roh_status)
    if status is None:
        return _nicht_gefunden(
            termin_id,
            f"Fehlender oder unbekannter Status: {roh_status!r}",
        )
    if status == "nicht_gefunden":
        return _nicht_gefunden(termin_id, roh_hinweis)
    ergebnis = _text_wert(daten.get("ergebnis"))
    if not ergebnis:
        return _nicht_gefunden(
            termin_id,
            "Leeres Ergebnis ist keine zulässige Aussage ohne Ergebnistext",
        )
    quellen = _normalisiere_quellen(daten.get("quellen"), uhr)
    if not quellen:
        return _nicht_gefunden(
            termin_id,
            "Keine gültige Quelle angegeben",
        )
    return RechercheErgebnis(
        termin_id=termin_id,
        status=status,
        ergebnis=ergebnis,
        quellen=quellen,
        konfidenz=bestimme_konfidenz(quellen),
        hinweis=roh_hinweis,
    )


def _feld(termin: object, name: str) -> object:
    if isinstance(termin, Mapping):
        return termin.get(name)
    return getattr(termin, name, None)


def _text_oder_leer(wert: object) -> str:
    if wert is None:
        return ""
    return str(wert)


def _optionaler_text(wert: object) -> str | None:
    if wert is None:
        return None
    return str(wert)


def auftrag_aus_termin(termin: object) -> RechercheAuftrag:
    termin_id_wert = _feld(termin, "termin_id")
    if not isinstance(termin_id_wert, str) or not termin_id_wert.strip():
        raise ValueError(
            "Termin ohne gültige termin_id kann nicht recherchiert werden"
        )
    return RechercheAuftrag(
        termin_id=termin_id_wert.strip(),
        termin_datum=_text_oder_leer(_feld(termin, "termin_datum")),
        kategorie=_text_oder_leer(_feld(termin, "kategorie")),
        uhrzeit=_optionaler_text(_feld(termin, "uhrzeit")),
        land=_optionaler_text(_feld(termin, "land")),
        subjekt=_text_oder_leer(_feld(termin, "subjekt")),
        beschreibung=_text_oder_leer(_feld(termin, "beschreibung")),
        quelle_url=_optionaler_text(_feld(termin, "quelle_url")),
        bezugsdatum=_optionaler_text(_feld(termin, "bezugsdatum")),
    )


def _termin_id_best_effort(termin: object) -> str:
    wert = _feld(termin, "termin_id")
    if wert is None:
        return "unbekannt"
    text = str(wert).strip()
    return text or "unbekannt"


def recherchiere_termin(
    termin: object,
    runner: RechercheRunner,
    uhr: Callable[[], datetime] = uhr_jetzt,
) -> RechercheErgebnis:
    auftrag = auftrag_aus_termin(termin)
    try:
        rohdaten = runner(auftrag)
        return normalisiere_rechercheergebnis(
            auftrag.termin_id, rohdaten, uhr=uhr
        )
    except Exception as fehler:
        return _nicht_gefunden(
            auftrag.termin_id,
            f"Recherche fehlgeschlagen: {fehler}",
        )


def recherchiere_termine(
    termine: Iterable[object],
    runner: RechercheRunner,
    uhr: Callable[[], datetime] = uhr_jetzt,
) -> RechercheLaufErgebnis:
    ergebnisse: list[RechercheErgebnis] = []
    for termin in termine:
        try:
            ergebnisse.append(recherchiere_termin(termin, runner, uhr=uhr))
        except Exception as fehler:
            ergebnisse.append(
                _nicht_gefunden(
                    _termin_id_best_effort(termin),
                    f"Recherche fehlgeschlagen: {fehler}",
                )
            )
    return RechercheLaufErgebnis(ergebnisse=tuple(ergebnisse))
