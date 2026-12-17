"""Rückwärtsblättern über die Börse-Stuttgart-Nachrichtenübersicht (A9, P10)."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Protocol, runtime_checkable
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from aggregator.beschaffung import (
    AbrufFehler,
    MoliBrowser,
    Seitenabruf,
    uhr_jetzt,
)
from aggregator.moli_browser import (
    MOLI_BIN,
    STANDARD_PROFIL_DIR,
    MoliServeTransport,
)
from aggregator.quellen.boerse_stuttgart import (
    UEBERSICHT_URL,
    ArtikelRoh,
    LeererInhaltFehler,
    TagesvorschauEintrag,
    erkenne_blockade,
    extrahiere_artikeltext,
    extrahiere_termin_datum,
    finde_tagesvorschau,
)

WEITERE_TEXT = "Weitere Finanznachrichten"
FILTER_TEXT = "Termine"

# Statische Detail-Artikel und dynamisch nachgeladene dpa-AFX-Einträge sind
# beide Listeneinträge. Die Marker kommen in relativen wie absoluten URLs vor.
# JS und Python verwenden dieselben Marker für Erkennung und Signatur.
_LISTENEINTRAG_MARKER = (
    "/nachrichten/detail/",
    "/nachrichten/uebersicht/nachricht/?id=",
)

_JS_IST_LISTENEINTRAG = (
    "function istListeneintrag(href){"
    f"var marker={json.dumps(list(_LISTENEINTRAG_MARKER))};"
    "for(var i=0;i<marker.length;i++){"
    "if(href.indexOf(marker[i])!==-1)return true;"
    "}"
    "return false;"
    "}"
)

_JS_HYDRATION = "(function(){" + _JS_IST_LISTENEINTRAG + (
    "function normalisiere(wert){"
    "return String(wert||'').replace(/\\s+/g,' ').trim().toLowerCase();"
    "}"
    "function hatEintraege(scope){"
    "var links=scope.querySelectorAll('a[href*=\"/nachrichten/\"]');"
    "for(var i=0;i<links.length;i++){"
    "if(istListeneintrag(links[i].getAttribute('href')||''))return true;"
    "}"
    "return false;"
    "}"
    "var bereich=null;"
    "var kandidaten=document.querySelectorAll('section, div, main');"
    "for(var i=0;i<kandidaten.length;i++){"
    "var el=kandidaten[i];"
    "if(normalisiere(el.textContent).indexOf('finanznachrichten')===-1)continue;"
    "if(bereich===null||el.textContent.length<bereich.textContent.length){"
    "bereich=el;"
    "}"
    "}"
    "if(bereich!==null){"
    "if(bereich.querySelectorAll('[aria-busy=\"true\"]').length>0)return false;"
    "if(hatEintraege(bereich))return true;"
    "}"
    "if(document.querySelectorAll('[aria-busy=\"true\"]').length>0)return false;"
    "return hatEintraege(document);"
    "})()"
)


def _js_eintraege_geaendert(alte_signatur: str) -> str:
    ziel = json.dumps(alte_signatur)
    return "(function(){" + _JS_IST_LISTENEINTRAG + (
        f"var alt={ziel};"
        "var teile=[];"
        "var links=document.querySelectorAll('a[href*=\"/nachrichten/\"]');"
        "for(var i=0;i<links.length;i++){"
        "var a=links[i];"
        "var href=a.getAttribute('href')||'';"
        "if(!istListeneintrag(href))continue;"
        "var text=String(a.textContent||'').replace(/\\s+/g,' ').trim();"
        "teile.push(href+'|'+text);"
        "}"
        "return teile.join('\\n')!==alt;"
        "})()"
    )


def _ist_listeneintrag(href: str) -> bool:
    return any(marker in href for marker in _LISTENEINTRAG_MARKER)


def _eintraege_info(html: str) -> tuple[int, str]:
    soup = BeautifulSoup(html or "", "html.parser")
    teile: list[str] = []
    for link in soup.find_all("a", href=True):
        href = str(link.get("href") or "")
        if not _ist_listeneintrag(href):
            continue
        text = " ".join(link.get_text(" ", strip=True).split())
        teile.append(f"{href}|{text}")
    return len(teile), "\n".join(teile)


def _eintraege_als_daten(html: str, basis_url: str) -> list[dict]:
    """Strukturiert die im DOM gesehenen Nachrichten-Links (Titel + absolute URL)."""

    _anzahl, signatur = _eintraege_info(html)
    eintraege: list[dict] = []
    gesehen: set[str] = set()
    for zeile in signatur.splitlines():
        if "|" not in zeile:
            continue
        href, titel = zeile.split("|", 1)
        if not titel:
            continue
        url = urljoin(basis_url, href)
        if url in gesehen:
            continue
        gesehen.add(url)
        eintraege.append({"titel": titel, "url": url})
    return eintraege


def _normalisiere_text(text: str) -> str:
    return " ".join((text or "").split())


def _schritt_metadaten(html: str) -> tuple[str, str]:
    """Titel und sichtbaren Textauszug eines echten Live-DOM-Standes."""

    soup = BeautifulSoup(html or "", "html.parser")
    titel_knoten = soup.find("title")
    titel = (
        _normalisiere_text(titel_knoten.get_text(" ", strip=True))
        if titel_knoten is not None
        else ""
    )
    for knot in soup(["script", "style"]):
        knot.decompose()
    body = soup.body or soup
    text_auszug = _normalisiere_text(body.get_text(" ", strip=True))[:300]
    return titel, text_auszug


@dataclass
class Blaetterergebnis:
    """Ergebnis des hydrierten Rückwärtsblätterns samt Belegdaten."""

    status: str
    artikel_url: str | None = None
    artikel: ArtikelRoh | None = None
    eintrag: TagesvorschauEintrag | None = None
    klicks: int = 0
    filter_versuch: bool = False
    uebersicht_html: str = ""
    klick_protokoll: list[dict] = field(default_factory=list)
    fehler: str | None = None
    fehler_code: str | None = None
    quellen_abrufe: list[dict] = field(default_factory=list)
    schritte: list[dict] = field(default_factory=list)
    nachrichten_eintraege: list[dict] = field(default_factory=list)


def schreibe_nachrichten_eintraege(
    ergebnis: Blaetterergebnis,
    bezugsdatum: date | str,
    projekt_root: Path | None = None,
) -> Path | None:
    """Legt die beim Blättern gesehenen Nachrichten als Beleg ab (best effort)."""

    datum_text = (
        bezugsdatum if isinstance(bezugsdatum, str) else bezugsdatum.isoformat()
    )
    root = Path(projekt_root) if projekt_root is not None else Path.cwd()
    ziel = root / "daten" / "roh" / datum_text / "nachrichten_eintraege.json"
    inhalt = (
        json.dumps(ergebnis.nachrichten_eintraege, ensure_ascii=False, indent=2)
        + "\n"
    )
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(inhalt, encoding="utf-8")
    except OSError:
        return None
    return ziel


@runtime_checkable
class PagingBrowser(Protocol):
    """Browser-Schnittstelle für Hydration, Klicks und Rückwärtsblättern."""

    def lade(self, url: str) -> Seitenabruf:
        ...

    def html(self) -> str:
        ...

    def warte_auf(self, js_ausdruck: str, timeout: float) -> bool:
        ...

    def klicke_text(self, text: str) -> bool:
        ...

    def screenshot(self) -> bytes:
        ...

    def schliesse(self) -> None:
        ...


def _standard_fetch(args: list[str]):
    return subprocess.run(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


class MoliPagingBrowser:
    """Echter Paging-Adapter über `MoliServeTransport` (Layout `mock`)."""

    def __init__(
        self,
        profile_dir: Path | str = STANDARD_PROFIL_DIR,
        moli_bin: Path | str = MOLI_BIN,
        host: str = "127.0.0.1",
        port: int | None = None,
        timeout: float = 30.0,
        transport: MoliServeTransport | None = None,
        uhr: Callable[[], datetime] = uhr_jetzt,
        layout: str = "mock",
        fetch_runner: Callable[[list[str]], object] | None = None,
    ) -> None:
        self.profile_dir = Path(profile_dir)
        self.moli_bin = Path(moli_bin)
        self.host = host
        self.port = port
        self.timeout = timeout
        self.layout = layout
        self._uhr = uhr
        if transport is None:
            transport = MoliServeTransport(
                moli_bin=self.moli_bin,
                profile_dir=self.profile_dir,
                host=self.host,
                port=self.port,
                timeout=self.timeout,
                uhr=self._uhr,
                layout=self.layout,
            )
        self.transport = transport
        self._browser = MoliBrowser(
            profile_dir=self.profile_dir,
            moli_bin=self.moli_bin,
            host=self.host,
            port=self.port,
            timeout=self.timeout,
            transport=self.transport,
            uhr=self._uhr,
        )
        self._fetch_runner = fetch_runner or _standard_fetch
        self._aktuelle_url: str | None = None
        self._geschlossen = False

    def lade(self, url: str) -> Seitenabruf:
        abruf = self._browser.lade(url)
        self._aktuelle_url = abruf.url or url
        return abruf

    def html(self) -> str:
        return self.transport.html_auslesen()

    def warte_auf(self, js_ausdruck: str, timeout: float) -> bool:
        return self.transport.warte_auf_bedingung(js_ausdruck, timeout=timeout)

    def klicke_text(self, text: str) -> bool:
        return self.transport.klicke_text(text)

    def screenshot(self) -> bytes:
        if not self._aktuelle_url:
            raise AbrufFehler("Kein geladener Seitenstand für den Screenshot")
        self._browser.schliesse()
        args = [
            str(self.moli_bin),
            "fetch",
            "--lazy",
            "-d",
            "screenshot",
            "--profile-dir",
            str(self.profile_dir),
            self._aktuelle_url,
        ]
        try:
            ergebnis = self._fetch_runner(args)
        except Exception as exc:
            raise AbrufFehler(f"moli fetch Screenshot fehlgeschlagen: {exc}") from exc
        returncode = getattr(ergebnis, "returncode", 0)
        if returncode:
            stderr = getattr(ergebnis, "stderr", b"") or b""
            if isinstance(stderr, bytes):
                stderr_text = stderr.decode("utf-8", errors="replace")
            else:
                stderr_text = str(stderr)
            raise AbrufFehler(
                f"moli fetch Screenshot fehlgeschlagen (Exit-Code {returncode})"
                f": {stderr_text.strip()}"
            )
        stdout = getattr(ergebnis, "stdout", b"") or b""
        return bytes(stdout)

    @staticmethod
    def _html_mit_basis(html: str, basis_url: str) -> str:
        """Injiziert `<base href="...">` in den `<head>` des Live-DOM-HTML."""

        basis = (
            basis_url.replace("&", "&amp;")
            .replace('"', "&quot;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        tag = f'<base href="{basis}">'
        for ausdruck in (r"(<head\b[^>]*>)", r"(<html\b[^>]*>)", r"(<!doctype\b[^>]*>)"):
            treffer = re.search(ausdruck, html or "", flags=re.IGNORECASE)
            if treffer is not None:
                position = treffer.end()
                return html[:position] + tag + html[position:]
        return tag + (html or "")

    def screenshot_html(self, html: str, basis_url: str) -> bytes:
        """Echter Moli-Screenshot des übergebenen Live-DOM-Zustands per `file://`.

        `moli serve` im Standardmodus beherrscht kein `Page.captureScreenshot`;
        die Layout-Modi hydratisieren die Finanznachrichten nicht. Daher wird
        der aktuelle DOM-Stand als HTML-Datei mit Basis-URL gespeichert und
        davon ein Fullpage-Screenshot erzeugt.
        """

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".html", encoding="utf-8", delete=False
        ) as temporaer:
            temporaer.write(self._html_mit_basis(html, basis_url))
            pfad = Path(temporaer.name)
        try:
            args = [
                str(self.moli_bin),
                "fetch",
                pfad.as_uri(),
                "--lazy",
                "--disable-js",
                "--force-device-scale-factor",
                "0.5",
                "-d",
                "screenshot_full",
            ]
            try:
                ergebnis = self._fetch_runner(args)
            except Exception as exc:
                raise AbrufFehler(f"moli fetch DOM-Screenshot fehlgeschlagen: {exc}") from exc
            returncode = getattr(ergebnis, "returncode", 0)
            if returncode:
                stderr = getattr(ergebnis, "stderr", b"") or b""
                if isinstance(stderr, bytes):
                    stderr_text = stderr.decode("utf-8", errors="replace")
                else:
                    stderr_text = str(stderr)
                raise AbrufFehler(
                    f"moli fetch DOM-Screenshot fehlgeschlagen "
                    f"(Exit-Code {returncode}): {stderr_text.strip()}"
                )
            stdout = getattr(ergebnis, "stdout", b"") or b""
            png = bytes(stdout)
            if not png.startswith(b"\x89PNG\r\n\x1a\n"):
                raise AbrufFehler("moli fetch DOM-Screenshot lieferte kein gültiges PNG")
            return png
        finally:
            pfad.unlink(missing_ok=True)

    def schliesse(self) -> None:
        if self._geschlossen:
            return
        self._geschlossen = True
        try:
            self._browser.schliesse()
        except Exception:
            pass


def suche_und_extrahiere(
    browser: PagingBrowser,
    bezugsdatum: date,
    uebersicht_url: str = UEBERSICHT_URL,
    *,
    max_klicks: int = 40,
    timeout_s: float = 180.0,
    uhr: Callable[[], datetime] = uhr_jetzt,
) -> Blaetterergebnis:
    """Blättert die Übersicht rückwärts bis zum TAGESVORSCHAU-Treffer."""
    deadline = uhr() + timedelta(seconds=timeout_s)
    ergebnis = Blaetterergebnis(status="fehler")
    protokoll = ergebnis.klick_protokoll
    quellen_abrufe = ergebnis.quellen_abrufe

    def restzeit() -> float:
        return max(0.0, (deadline - uhr()).total_seconds())

    def protokolliere_abruf(abruf: Seitenabruf, fallback_url: str) -> None:
        quellen_abrufe.append(
            {
                "url": abruf.url or fallback_url,
                "abgerufen_am": abruf.abgerufen_am.isoformat(),
                "status": abruf.status_code,
            }
        )

    def beende(status: str, code: str | None, meldung: str | None) -> Blaetterergebnis:
        ergebnis.status = status
        ergebnis.fehler_code = code
        ergebnis.fehler = meldung
        return ergebnis

    def sammle_eintraege(html: str, url: str | None) -> None:
        vorhanden = {eintrag["url"] for eintrag in ergebnis.nachrichten_eintraege}
        for eintrag in _eintraege_als_daten(html, url or ""):
            if eintrag["url"] not in vorhanden:
                ergebnis.nachrichten_eintraege.append(eintrag)
                vorhanden.add(eintrag["url"])

    def erfasse_schritt(name: str, html: str, url: str | None) -> None:
        sammle_eintraege(html, url)
        titel, text_auszug = _schritt_metadaten(html)
        eintrag: dict = {
            "schritt": name,
            "titel": titel,
            "url": url or "",
            "text_auszug": text_auszug,
            "screenshot": None,
        }
        screenshot_fn = getattr(browser, "screenshot_html", None)
        if callable(screenshot_fn):
            try:
                eintrag["screenshot"] = screenshot_fn(html, url or "")
            except Exception as exc:
                eintrag["screenshot_fehler"] = str(exc)
        ergebnis.schritte.append(eintrag)

    def warte_hydration() -> bool:
        rest = restzeit()
        if rest <= 0:
            return False
        if not browser.warte_auf(_JS_HYDRATION, rest):
            return False
        aktuelles_html = browser.html()
        if aktuelles_html:
            ergebnis.uebersicht_html = aktuelles_html
        return True

    def filter_versuchen() -> tuple[bool, bool]:
        if ergebnis.filter_versuch:
            return False, False
        if not browser.klicke_text(FILTER_TEXT):
            protokoll.append(
                {
                    "ereignis": "filter",
                    "text": FILTER_TEXT,
                    "erfolg": False,
                    "filter_versuch": False,
                    "hydration": False,
                    "eintraege": _eintraege_info(ergebnis.uebersicht_html)[0],
                }
            )
            return False, False
        ergebnis.filter_versuch = True
        hydriert = warte_hydration()
        protokoll.append(
            {
                "ereignis": "filter",
                "text": FILTER_TEXT,
                "erfolg": True,
                "filter_versuch": True,
                "hydration": bool(hydriert),
                "eintraege": _eintraege_info(ergebnis.uebersicht_html)[0],
            }
        )
        return True, hydriert

    def lade_artikel(treffer: TagesvorschauEintrag) -> Blaetterergebnis:
        ergebnis.eintrag = treffer
        ergebnis.artikel_url = treffer.url
        try:
            artikel_abruf = browser.lade(treffer.url)
        except AbrufFehler as exc:
            return beende(
                "fehler",
                "abruf_fehler",
                f"Abruf des Artikels fehlgeschlagen: {exc}",
            )
        protokolliere_abruf(artikel_abruf, treffer.url)
        blockade_code = erkenne_blockade(artikel_abruf)
        if blockade_code is not None:
            erfasse_schritt(
                "blockade", artikel_abruf.html or "", artikel_abruf.url or treffer.url
            )
            return beende(
                "blockiert",
                blockade_code,
                f"Artikel blockiert ({blockade_code})",
            )
        try:
            artikel = extrahiere_artikeltext(
                artikel_abruf.html, artikel_abruf.url or treffer.url
            )
        except LeererInhaltFehler as exc:
            erfasse_schritt(
                "blockade", artikel_abruf.html or "", artikel_abruf.url or treffer.url
            )
            return beende(
                "blockiert",
                "leerer_inhalt",
                f"Artikelinhalt leer: {exc}",
            )
        ergebnis.artikel = artikel
        erfasse_schritt(
            "artikel", artikel_abruf.html or "", artikel_abruf.url or treffer.url
        )
        artikel_html = artikel_abruf.html or ""
        termin_datum = extrahiere_termin_datum(artikel_html, artikel.titel)
        if termin_datum is None:
            termin_datum = extrahiere_termin_datum(artikel_html)
        if termin_datum is None:
            return beende(
                "fehler",
                "termin_datum_abweichung",
                f"Terminsdatum im Artikel nicht verifizierbar "
                f"(Bezugsdatum {bezugsdatum.isoformat()})",
            )
        if termin_datum != bezugsdatum:
            return beende(
                "fehler",
                "termin_datum_abweichung",
                f"Terminsdatum im Artikel {termin_datum.isoformat()} weicht vom "
                f"Bezugsdatum {bezugsdatum.isoformat()} ab",
            )
        return beende("erfolg", None, None)

    try:
        uebersicht_abruf = browser.lade(uebersicht_url)
    except AbrufFehler as exc:
        return beende(
            "fehler",
            "abruf_fehler",
            f"Abruf der Übersicht fehlgeschlagen: {exc}",
        )
    protokolliere_abruf(uebersicht_abruf, uebersicht_url)
    ergebnis.uebersicht_html = uebersicht_abruf.html or ""
    basis_url = uebersicht_abruf.url or uebersicht_url
    sammle_eintraege(ergebnis.uebersicht_html, basis_url)
    blockade_code = erkenne_blockade(uebersicht_abruf)
    if blockade_code is not None:
        erfasse_schritt("blockade", ergebnis.uebersicht_html, basis_url)
        return beende(
            "blockiert",
            blockade_code,
            f"Übersicht blockiert ({blockade_code})",
        )

    hydriert = warte_hydration()
    protokoll.append(
        {
            "ereignis": "hydration",
            "erfolg": bool(hydriert),
            "eintraege": _eintraege_info(ergebnis.uebersicht_html)[0],
            "zustand": "hydriert" if hydriert else "hydration_timeout",
        }
    )
    if not hydriert:
        geklickt, filter_hydriert = filter_versuchen()
        if not geklickt or not filter_hydriert:
            return beende(
                "fehler",
                "hydration_timeout",
                "Finanznachrichten-Liste nicht hydratisiert (hydration_timeout)",
            )
    erfasse_schritt("hydration", ergebnis.uebersicht_html, basis_url)

    treffer = finde_tagesvorschau(
        ergebnis.uebersicht_html, basis_url, bezugsdatum
    )
    if treffer is not None:
        return lade_artikel(treffer)

    letzte_anzahl, letzte_signatur = _eintraege_info(ergebnis.uebersicht_html)
    abbruch_code: str | None = None
    while treffer is None:
        if ergebnis.klicks >= max_klicks:
            abbruch_code = "max_klicks_erreicht"
            break
        if restzeit() <= 0:
            abbruch_code = "timeout"
            break
        if not browser.klicke_text(WEITERE_TEXT):
            protokoll.append(
                {
                    "ereignis": "stopp",
                    "grund": "kein_weiterer_button",
                    "klicks": ergebnis.klicks,
                    "eintraege": letzte_anzahl,
                }
            )
            abbruch_code = "kein_weiterer_button"
            break
        ergebnis.klicks += 1
        rest = restzeit()
        geaendert = (
            browser.warte_auf(_js_eintraege_geaendert(letzte_signatur), rest)
            if rest > 0
            else False
        )
        neues_html = browser.html()
        if neues_html:
            ergebnis.uebersicht_html = neues_html
        neue_anzahl, neue_signatur = _eintraege_info(ergebnis.uebersicht_html)
        if neue_signatur == letzte_signatur:
            protokoll.append(
                {
                    "ereignis": "klick",
                    "schritt": ergebnis.klicks,
                    "text": WEITERE_TEXT,
                    "eintraege_vorher": letzte_anzahl,
                    "eintraege_nachher": neue_anzahl,
                    "hydration": bool(geaendert),
                    "zustand": "keine_neuen_eintraege",
                }
            )
            letzte_anzahl, letzte_signatur = neue_anzahl, neue_signatur
            abbruch_code = "keine_neuen_eintraege"
            break
        protokoll.append(
            {
                "ereignis": "klick",
                "schritt": ergebnis.klicks,
                "text": WEITERE_TEXT,
                "eintraege_vorher": letzte_anzahl,
                "eintraege_nachher": neue_anzahl,
                "hydration": bool(geaendert),
                "zustand": "neue_eintraege",
            }
        )
        erfasse_schritt(
            f"seite_{ergebnis.klicks}", ergebnis.uebersicht_html, basis_url
        )
        letzte_anzahl, letzte_signatur = neue_anzahl, neue_signatur
        treffer = finde_tagesvorschau(
            ergebnis.uebersicht_html, basis_url, bezugsdatum
        )

    if treffer is not None:
        return lade_artikel(treffer)

    if abbruch_code is None:
        abbruch_code = "kein_weiterer_button"
    if abbruch_code in ("kein_weiterer_button", "keine_neuen_eintraege"):
        geklickt, filter_hydriert = filter_versuchen()
        if geklickt and not filter_hydriert:
            return beende(
                "fehler",
                "hydration_timeout",
                "Finanznachrichten-Liste nach Filter nicht hydratisiert "
                "(hydration_timeout)",
            )
        if filter_hydriert:
            treffer = finde_tagesvorschau(
                ergebnis.uebersicht_html, basis_url, bezugsdatum
            )
            if treffer is not None:
                return lade_artikel(treffer)

    return beende(
        "nicht_gefunden",
        abbruch_code,
        f"Kein TAGESVORSCHAU-Artikel für das Bezugsdatum "
        f"{bezugsdatum.isoformat()} gefunden ({abbruch_code})",
    )
