"""Quellen-Adapter für die Börse-Stuttgart-Nachrichtenübersicht (A1)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from aggregator.beschaffung import Seitenabruf

QUELLE_ID = "boerse-stuttgart"
UEBERSICHT_URL = "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/"
TITEL_PRAEFIX = "TAGESVORSCHAU:"

BERLIN = ZoneInfo("Europe/Berlin")

_DE_MONATE = {
    "januar": 1,
    "februar": 2,
    "märz": 3,
    "maerz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}
_DE_DATUM_RE = re.compile(
    r"(\d{1,2})\.\s*(" + "|".join(_DE_MONATE) + r")\s+(\d{4})\b",
    re.IGNORECASE,
)

_DATUM_RE = re.compile(
    r"(\d{1,2})\.(\d{1,2})\.(\d{4})(?:[ ,|]*(\d{1,2}):(\d{2}))?"
)
_DATUM_AM_ENDE_RE = re.compile(
    r"(?:\s|[|,–-])*(?:\d{1,2}\.\d{1,2}\.\d{4}|\d{4}-\d{2}-\d{2})"
    r"(?:[ ,|T]+\d{1,2}:\d{2}(?::\d{2})?)?\s*$"
)

_CLOUDFLARE_TITEL_MARKER = (
    "just a moment",
    "cloudflare",
    "cf-chl",
    "access denied",
    "sicherheitsüberprüfung",
)
_CAPTCHA_TITEL_MARKER = (
    "captcha",
    "recaptcha",
    "hcaptcha",
    "ich bin kein roboter",
)
_CLOUDFLARE_TEXT_MARKER = (
    "just a moment",
    "access denied",
    "sicherheitsüberprüfung",
    "cloudflare prüft",
)
_CAPTCHA_TEXT_MARKER = (
    "bitte bestätigen sie, dass sie ein mensch sind",
    "captcha-überprüfung",
    "ich bin kein roboter",
)


class LeererInhaltFehler(Exception):
    """Der Hauptinhalt einer Seite fehlt oder enthält keinen verwertbaren Text."""


@dataclass(frozen=True)
class TagesvorschauEintrag:
    titel: str
    url: str
    veroeffentlicht_am: datetime | None


@dataclass(frozen=True)
class ArtikelRoh:
    titel: str
    url: str
    text: str
    veroeffentlicht_am: datetime | None


def _normalisiere_zeile(text: str) -> str:
    return " ".join(text.split())


def _normalisiere_mehrzeilig(text: str) -> str:
    zeilen = []
    for zeile in text.splitlines():
        normalisiert = _normalisiere_zeile(zeile)
        if normalisiert:
            zeilen.append(normalisiert)
    return "\n".join(zeilen)


def _parse_datum_zeit(text: str) -> tuple[date, datetime | None] | None:
    treffer = _DATUM_RE.search(text)
    if treffer is None:
        return None
    tag, monat, jahr = (
        int(treffer.group(1)),
        int(treffer.group(2)),
        int(treffer.group(3)),
    )
    try:
        datum = date(jahr, monat, tag)
    except ValueError:
        return None
    if treffer.group(4) is not None and treffer.group(5) is not None:
        try:
            zeitpunkt = datetime(
                jahr,
                monat,
                tag,
                int(treffer.group(4)),
                int(treffer.group(5)),
                tzinfo=BERLIN,
            )
        except ValueError:
            zeitpunkt = None
    else:
        zeitpunkt = None
    return datum, zeitpunkt


def _parse_deutsches_datum(text: str) -> date | None:
    for treffer in _DE_DATUM_RE.finditer(text):
        tag = int(treffer.group(1))
        monat = _DE_MONATE[treffer.group(2).lower()]
        jahr = int(treffer.group(3))
        try:
            return date(jahr, monat, tag)
        except ValueError:
            continue
    return None


def _parse_iso_zeitpunkt(wert: str) -> datetime | None:
    wert = wert.strip()
    if not wert:
        return None
    if wert.endswith("Z"):
        wert = wert[:-1] + "+00:00"
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", wert):
            jahr, monat, tag = (int(teil) for teil in wert.split("-"))
            return datetime(jahr, monat, tag, tzinfo=BERLIN)
        zeitpunkt = datetime.fromisoformat(wert)
    except ValueError:
        return None
    if zeitpunkt.tzinfo is None:
        return zeitpunkt.replace(tzinfo=BERLIN)
    return zeitpunkt.astimezone(BERLIN)


def bezugsdatum_standard(jetzt: datetime) -> date:
    """Kalendertäglicher Vortag in Europe/Berlin; naive Werte gelten als Berliner Zeit."""

    if jetzt.tzinfo is None:
        jetzt = jetzt.replace(tzinfo=BERLIN)
    berliner_zeit = jetzt.astimezone(BERLIN)
    return berliner_zeit.date() - timedelta(days=1)


def _titel_bereinigen(text: str) -> str:
    titel = _normalisiere_zeile(text)
    datum_am_ende = _DATUM_AM_ENDE_RE.search(titel)
    if datum_am_ende is not None and datum_am_ende.start() > 0:
        titel = titel[: datum_am_ende.start()].rstrip(" |,–-")
    return titel


def _titel_aus_link(link) -> str:
    titel = _titel_bereinigen(link.get_text(" ", strip=True))
    praefix = re.search(re.escape(TITEL_PRAEFIX), titel, re.IGNORECASE)
    if praefix is not None and praefix.start() > 0:
        titel = _titel_bereinigen(titel[praefix.start() :])
    return titel


def _eintrag_container(link):
    """Engster Container um den Link, der Datum oder <time> enthält."""

    container = link
    for kandidat in [link, *link.parents]:
        name = getattr(kandidat, "name", None)
        if name in {"body", "html", "main", "ul", "ol"}:
            break
        container = kandidat
        if kandidat.find("time") is not None or _DATUM_RE.search(
            kandidat.get_text(" ", strip=True)
        ):
            return kandidat
    return container


def _datum_aus_container(link, container) -> tuple[date, datetime | None] | None:
    time_tag = container.find("time")
    if time_tag is not None:
        attribut = time_tag.get("datetime")
        if attribut:
            zeitpunkt = _parse_iso_zeitpunkt(attribut)
            if zeitpunkt is not None:
                return zeitpunkt.date(), zeitpunkt
        geparst = _parse_datum_zeit(time_tag.get_text(" ", strip=True))
        if geparst is not None:
            return geparst

    for kandidat in [link, *link.find_next_siblings(), *link.find_previous_siblings()]:
        if hasattr(kandidat, "get_text"):
            text = kandidat.get_text(" ", strip=True)
        else:
            text = str(kandidat)
        geparst = _parse_datum_zeit(text)
        if geparst is not None:
            return geparst
    return _parse_datum_zeit(container.get_text(" ", strip=True))


def finde_tagesvorschau(
    html: str, basis_url: str, bezugsdatum: date
) -> TagesvorschauEintrag | None:
    """Findet den passenden TAGESVORSCHAU-Eintrag zum Bezugsdatum."""

    soup = BeautifulSoup(html, "html.parser")
    treffer: list[tuple[datetime, TagesvorschauEintrag]] = []

    for link in soup.find_all("a", href=True):
        titel = _titel_aus_link(link)
        if not titel.lower().startswith(TITEL_PRAEFIX.lower()):
            continue
        container = _eintrag_container(link)
        geparst = _datum_aus_container(link, container)
        if geparst is None:
            termin_datum = _parse_deutsches_datum(titel)
            if termin_datum != bezugsdatum + timedelta(days=1):
                continue
            datum = bezugsdatum
            zeitpunkt = None
        else:
            datum, zeitpunkt = geparst
            if datum != bezugsdatum:
                continue
        url = urljoin(basis_url, link["href"])
        eintrag = TagesvorschauEintrag(
            titel=titel, url=url, veroeffentlicht_am=zeitpunkt
        )
        sortier_key = (
            zeitpunkt
            if zeitpunkt is not None
            else datetime(datum.year, datum.month, datum.day, tzinfo=BERLIN)
        )
        treffer.append((sortier_key, eintrag))

    bester: TagesvorschauEintrag | None = None
    bester_key: datetime | None = None
    for sortier_key, eintrag in treffer:
        if bester is None or sortier_key > bester_key:
            bester = eintrag
            bester_key = sortier_key
    return bester


def extrahiere_termin_datum(html: str, titel: str | None = None) -> date | None:
    """Terminsdatum aus der TAGESVORSCHAU-Überschrift (``h1``/Titel), sonst ``None``."""

    if titel is not None:
        return _parse_deutsches_datum(titel)
    soup = BeautifulSoup(html, "html.parser")
    ueberschrift = soup.find("h1")
    if ueberschrift is not None:
        datum = _parse_deutsches_datum(ueberschrift.get_text(" ", strip=True))
        if datum is not None:
            return datum
    if soup.title is not None:
        return _parse_deutsches_datum(soup.title.get_text(" ", strip=True))
    return None


def _finde_veroeffentlicht_am(root) -> datetime | None:
    time_tag = root.find("time")
    if time_tag is not None:
        attribut = time_tag.get("datetime")
        if attribut:
            zeitpunkt = _parse_iso_zeitpunkt(attribut)
            if zeitpunkt is not None:
                return zeitpunkt
    geparst = _parse_datum_zeit(root.get_text(" ", strip=True))
    if geparst is not None:
        return geparst[1]
    return None


def _artikel_titel(soup, root) -> str:
    ueberschrift = root.find("h1") or soup.find("h1")
    if ueberschrift is not None:
        titel = _normalisiere_zeile(ueberschrift.get_text(" ", strip=True))
        if titel:
            return titel
    if soup.title is not None:
        titel = _normalisiere_zeile(soup.title.get_text(" ", strip=True))
        if titel:
            return titel.split(" | ")[0].strip()
    return ""


def _artikel_roh(root, soup, url: str) -> ArtikelRoh | None:
    text = _normalisiere_mehrzeilig(root.get_text("\n"))
    if not text:
        return None
    return ArtikelRoh(
        titel=_artikel_titel(soup, root),
        url=url,
        text=text,
        veroeffentlicht_am=_finde_veroeffentlicht_am(root),
    )


def extrahiere_artikeltext(html: str, url: str) -> ArtikelRoh:
    """Extrahiert den Hauptinhalt eines Artikels ohne Navigations-/Footer-Rauschen."""

    soup = BeautifulSoup(html, "html.parser")
    for stoerer in soup(["script", "style", "nav", "footer", "header"]):
        stoerer.decompose()

    for artikel in soup.find_all("article"):
        roh = _artikel_roh(artikel, soup, url)
        if roh is not None:
            return roh

    for main in soup.find_all("main"):
        roh = _artikel_roh(main, soup, url)
        if roh is not None:
            return roh

    kandidaten = soup.find_all(["article", "main"])
    if kandidaten:
        bester = max(
            kandidaten,
            key=lambda tag: len(_normalisiere_mehrzeilig(tag.get_text("\n"))),
        )
        roh = _artikel_roh(bester, soup, url)
        if roh is not None:
            return roh

    raise LeererInhaltFehler("Artikel enthält keinen verwertbaren Hauptinhalt")


def _spezifischer_blockade_marker(soup) -> str | None:
    if soup.title is not None:
        titel = _normalisiere_zeile(soup.title.get_text(" ", strip=True)).lower()
        if any(marker in titel for marker in _CLOUDFLARE_TITEL_MARKER):
            return "cloudflare_marker"
        if any(marker in titel for marker in _CAPTCHA_TITEL_MARKER):
            return "captcha_marker"

    for tag in soup.find_all(True):
        attribute: list[str] = []
        for name in ("id", "class", "name", "action"):
            wert = tag.get(name)
            if wert is None:
                continue
            if isinstance(wert, (list, tuple)):
                attribute.extend(str(teil) for teil in wert)
            else:
                attribute.append(str(wert))
        attribute_text = " ".join(attribute).lower()
        if "cf-chl" in attribute_text or "challenge-form" in attribute_text:
            return "cloudflare_marker"
        if "captcha" in attribute_text:
            return "captcha_marker"

    koerper = soup.body or soup
    sichtbarer_text = _normalisiere_zeile(koerper.get_text(" ", strip=True)).lower()
    if any(marker in sichtbarer_text for marker in _CLOUDFLARE_TEXT_MARKER):
        return "cloudflare_marker"
    if any(marker in sichtbarer_text for marker in _CAPTCHA_TEXT_MARKER):
        return "captcha_marker"
    return None


def erkenne_blockade(abruf: Seitenabruf) -> str | None:
    """Liefert einen Blockade-`fehler_code` oder `None` für normale Seiten."""

    if abruf.status_code == 403:
        return "http_403"
    if abruf.status_code == 429:
        return "http_429"
    if abruf.status_code == 503:
        return "http_503"

    html = abruf.html or ""
    ohne_kommentare = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
    soup = BeautifulSoup(ohne_kommentare, "html.parser")
    for stoerer in soup(["script", "style"]):
        stoerer.decompose()

    marker = _spezifischer_blockade_marker(soup)
    if marker is not None:
        return marker

    for stoerer in soup(["nav", "footer", "header"]):
        stoerer.decompose()
    hauptbereiche = soup.find_all(["article", "main"])
    if not hauptbereiche:
        return "leerer_inhalt"
    if not any(
        _normalisiere_mehrzeilig(bereich.get_text("\n")) for bereich in hauptbereiche
    ):
        return "leerer_inhalt"
    return None
