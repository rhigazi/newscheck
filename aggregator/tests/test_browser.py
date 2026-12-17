"""Tests für den agentischen Browser-Worker (A5, P1–P4)."""

from __future__ import annotations

import inspect
import json
import os
import random
import re
import subprocess
import threading
import time
import typing
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from aggregator.browser import (
    BrowserFehler,
    BrowserWorker,
    MenschlicheNavigation,
    MoliNavigationsTransport,
    Rechteck,
    ZeitKonfig,
    Zeitsteuerung,
    erkenne_blockade,
    haupt,
    schreibe_belege,
)

BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
BEZUGSDATUM = date(2026, 12, 16)
PNG = b"\x89PNG\r\n\x1a\nbrowser-beleg"


def test_t37_zeitkonfig_defaults_und_validierung():
    konfig = ZeitKonfig()

    assert (konfig.aktion_min_s, konfig.aktion_max_s) == (0.4, 1.5)
    assert (konfig.lesepause_min_s, konfig.lesepause_max_s) == (2.0, 5.0)
    assert konfig.obergrenze_s == 30.0

    with pytest.raises(ValueError):
        ZeitKonfig(aktion_min_s=2.0, aktion_max_s=1.0)
    with pytest.raises(ValueError):
        ZeitKonfig(aktion_min_s=-0.1)
    with pytest.raises(ValueError):
        ZeitKonfig(aktion_max_s=-0.1)
    with pytest.raises(ValueError):
        ZeitKonfig(lesepause_min_s=6.0, lesepause_max_s=5.0)
    with pytest.raises(ValueError):
        ZeitKonfig(lesepause_min_s=-1.0)
    with pytest.raises(ValueError):
        ZeitKonfig(obergrenze_s=0.0)
    with pytest.raises(ValueError):
        ZeitKonfig(obergrenze_s=-1.0)


def test_t38_aktionspausen_im_bereich_und_reproduzierbar():
    def ziehe(seed: int) -> list[float]:
        zeit = Zeitsteuerung(rng=random.Random(seed), sleep=lambda _s: None)
        return [zeit.ziehe_aktionspause() for _ in range(200)]

    erste = ziehe(42)
    zweite = ziehe(42)

    assert all(0.4 <= wert <= 1.5 for wert in erste)
    assert len(set(erste)) > 1
    assert erste == zweite


def test_t39_lesepausen_2_bis_5_sekunden_konfigurierbar():
    zeit = Zeitsteuerung(rng=random.Random(7), sleep=lambda _s: None)
    werte = [zeit.ziehe_lesepause() for _ in range(50)]
    assert all(2.0 <= wert <= 5.0 for wert in werte)

    eigene = ZeitKonfig(
        aktion_min_s=0.5,
        aktion_max_s=1.0,
        lesepause_min_s=3.0,
        lesepause_max_s=4.0,
    )
    zeit2 = Zeitsteuerung(eigene, rng=random.Random(7), sleep=lambda _s: None)
    werte2 = [zeit2.ziehe_lesepause() for _ in range(50)]
    assert all(3.0 <= wert <= 4.0 for wert in werte2)

    reproduziert = Zeitsteuerung(eigene, rng=random.Random(7), sleep=lambda _s: None)
    assert werte2 == [reproduziert.ziehe_lesepause() for _ in range(50)]

    zeit3 = Zeitsteuerung(eigene, rng=random.Random(9), sleep=lambda _s: None)
    aktionen = [zeit3.ziehe_aktionspause() for _ in range(50)]
    assert all(0.5 <= wert <= 1.0 for wert in aktionen)


def test_t40_pausen_respektieren_obergrenze():
    geschlafen: list[float] = []
    zeit = Zeitsteuerung(
        obergrenze_s=5.0,
        rng=random.Random(1),
        sleep=geschlafen.append,
    )

    ergebnisse = [zeit.aktionspause() for _ in range(100)]

    assert sum(geschlafen) <= 5.0 + 1e-9
    assert zeit.verbraucht_s <= 5.0 + 1e-9
    assert len(geschlafen) < 100
    assert zeit.schlafe(1.0) == 0.0
    assert zeit.aktionspause() == 0.0
    assert sum(geschlafen) <= 5.0 + 1e-9
    assert ergebnisse[-1] == 0.0


def test_t41_injizierter_schlaf_statt_time_sleep(monkeypatch):
    aufrufe: list[float] = []

    def fake_sleep(sekunden: float) -> None:
        aufrufe.append(sekunden)

    def verboten(_sekunden: float) -> None:
        raise AssertionError("time.sleep darf nicht aufgerufen werden")

    monkeypatch.setattr(time, "sleep", verboten)
    zeit = Zeitsteuerung(rng=random.Random(3), sleep=fake_sleep)

    aktion = zeit.aktionspause()
    lese = zeit.lesepause()
    einzeln = zeit.schlafe(0.25)

    assert len(aufrufe) == 3
    assert aufrufe[0] == pytest.approx(aktion)
    assert aufrufe[1] == pytest.approx(lese)
    assert aufrufe[2] == pytest.approx(0.25)
    assert einzeln == pytest.approx(0.25)
    assert 0.4 <= aufrufe[0] <= 1.5
    assert 2.0 <= aufrufe[1] <= 5.0


class _FakeTransport:
    """Fake-Transport ohne Netzwerk; protokolliert alle Aufrufe."""

    def __init__(
        self,
        *,
        seiten: dict[str, tuple[str, str, int]] | None = None,
        rechtecke: dict[str, object] | None = None,
        screenshot_bytes: bytes = PNG,
        screenshot_fehler: Exception | None = None,
        start_fehler: Exception | None = None,
        oeffne_fehler: Exception | None = None,
        rad_fehler: Exception | None = None,
        hover_fehler: Exception | None = None,
        zurueck_antwort: tuple[str, str, int] | None = None,
        ereignisse: list[tuple] | None = None,
    ) -> None:
        self.seiten = dict(seiten or {})
        self.rechtecke = dict(rechtecke or {})
        self.screenshot_bytes = screenshot_bytes
        self.screenshot_fehler = screenshot_fehler
        self.start_fehler = start_fehler
        self.oeffne_fehler = oeffne_fehler
        self.rad_fehler = rad_fehler
        self.hover_fehler = hover_fehler
        self.zurueck_antwort = zurueck_antwort
        self.ereignisse = ereignisse if ereignisse is not None else []
        self.gestartet = 0
        self.beendet = 0
        self.oeffne_aufrufe: list[str] = []
        self.finde_aufrufe: list[str] = []
        self.rad_aufrufe: list[tuple[str, int]] = []
        self.maus_aufrufe: list[tuple[float, float]] = []
        self.hover_aufrufe: list[tuple[float, float]] = []
        self.klick_aufrufe: list[tuple[float, float]] = []
        self.zurueck_aufrufe = 0
        self.screenshot_aufrufe = 0
        self._aktiv = 0
        self.max_parallel = 0
        self._wache = threading.Lock()

    def starte(self) -> None:
        self.ereignisse.append(("starte",))
        if self.start_fehler is not None:
            raise self.start_fehler
        self.gestartet += 1

    def oeffne(self, url: str) -> tuple[str, str, int]:
        with self._wache:
            self._aktiv += 1
            self.max_parallel = max(self.max_parallel, self._aktiv)
        self.oeffne_aufrufe.append(url)
        self.ereignisse.append(("oeffne", url))
        try:
            if self.oeffne_fehler is not None:
                raise self.oeffne_fehler
            if url not in self.seiten:
                raise RuntimeError(f"Keine Testseite für {url}")
            return self.seiten[url]
        finally:
            with self._wache:
                self._aktiv -= 1

    def finde_element(self, selektor: str):
        self.finde_aufrufe.append(selektor)
        self.ereignisse.append(("finde", selektor))
        return self.rechtecke.get(selektor)

    def rad(self, richtung: str, delta_px: int) -> None:
        self.rad_aufrufe.append((richtung, delta_px))
        self.ereignisse.append(("rad", richtung, delta_px))
        if self.rad_fehler is not None:
            raise self.rad_fehler

    def maus_bewegen(self, x: float, y: float) -> None:
        self.maus_aufrufe.append((x, y))
        self.ereignisse.append(("maus", x, y))

    def hover(self, x: float, y: float) -> None:
        self.hover_aufrufe.append((x, y))
        self.ereignisse.append(("hover", x, y))
        if self.hover_fehler is not None:
            raise self.hover_fehler

    def klick(self, x: float, y: float) -> None:
        self.klick_aufrufe.append((x, y))
        self.ereignisse.append(("klick", x, y))

    def zurueck(self) -> tuple[str, str, int]:
        self.zurueck_aufrufe += 1
        self.ereignisse.append(("zurueck",))
        if self.zurueck_antwort is None:
            raise BrowserFehler("Keine Rückwärts-Testantwort konfiguriert")
        return self.zurueck_antwort

    def screenshot(self) -> bytes:
        self.screenshot_aufrufe += 1
        self.ereignisse.append(("screenshot",))
        if self.screenshot_fehler is not None:
            raise self.screenshot_fehler
        return self.screenshot_bytes

    def beende(self) -> None:
        self.beendet += 1
        self.ereignisse.append(("beende",))


def _fake_zeit(
    ereignisse: list[tuple], *, seed: int = 42, obergrenze_s: float | None = None
) -> Zeitsteuerung:
    def schlaf(dauer: float) -> None:
        ereignisse.append(("sleep", dauer))

    return Zeitsteuerung(
        rng=random.Random(seed), sleep=schlaf, obergrenze_s=obergrenze_s
    )


def test_t42_schrittweises_scrollen_mit_pausen():
    ereignisse: list[tuple] = []
    transport = _FakeTransport(ereignisse=ereignisse)
    zeit = _fake_zeit(ereignisse, seed=5)
    navigation = MenschlicheNavigation(transport, zeit, max_delta_px=80)

    deltas = navigation.schrittweise_scrollen("unten", schritte=4)

    assert len(deltas) == 4
    assert all(0 < delta <= 80 for delta in deltas)
    assert len(transport.rad_aufrufe) == 4
    assert all(richtung == "unten" for richtung, _ in transport.rad_aufrufe)
    assert all(delta <= 80 for _, delta in transport.rad_aufrufe)
    rad_indizes = [i for i, e in enumerate(ereignisse) if e[0] == "rad"]
    schlaf_indizes = [i for i, e in enumerate(ereignisse) if e[0] == "sleep"]
    assert len(schlaf_indizes) >= 3
    for vorher, nachher in zip(rad_indizes, rad_indizes[1:]):
        assert any(vorher < i < nachher for i in schlaf_indizes)


def test_t43_mausbewegung_vor_klick_auf_sichtbares_ziel():
    ereignisse: list[tuple] = []
    rechteck = Rechteck(x=100, y=200, breite=120, hoehe=40, sichtbar=True)
    transport = _FakeTransport(rechtecke={"#link": rechteck}, ereignisse=ereignisse)
    zeit = _fake_zeit(ereignisse, seed=11)
    navigation = MenschlicheNavigation(transport, zeit, maus_schritte=4)

    assert navigation.klicke_sichtbares_element("#link") is True

    assert len(transport.maus_aufrufe) >= 2
    letzter_x, letzter_y = transport.maus_aufrufe[-1]
    assert rechteck.x <= letzter_x <= rechteck.x + rechteck.breite
    assert rechteck.y <= letzter_y <= rechteck.y + rechteck.hoehe
    assert len(transport.klick_aufrufe) == 1
    klick_x, klick_y = transport.klick_aufrufe[0]
    assert rechteck.x <= klick_x <= rechteck.x + rechteck.breite
    assert rechteck.y <= klick_y <= rechteck.y + rechteck.hoehe
    maus_indizes = [i for i, e in enumerate(ereignisse) if e[0] == "maus"]
    klick_index = next(i for i, e in enumerate(ereignisse) if e[0] == "klick")
    assert any(
        maus_indizes[-1] < i < klick_index and ereignisse[i][0] == "sleep"
        for i in range(len(ereignisse))
    )


def test_t44_klick_nur_auf_sichtbares_element():
    unsichtbare_faelle = [
        None,
        Rechteck(x=0, y=0, breite=10, hoehe=10, sichtbar=False),
        Rechteck(x=0, y=0, breite=0, hoehe=0, sichtbar=True),
    ]
    for fall in unsichtbare_faelle:
        transport = _FakeTransport(rechtecke={"#ziel": fall})
        navigation = MenschlicheNavigation(transport, _fake_zeit([], seed=1))

        assert navigation.klicke_sichtbares_element("#ziel") is False
        assert transport.klick_aufrufe == []
        assert transport.maus_aufrufe == []

    sichtbar = Rechteck(x=5, y=6, breite=20, hoehe=10, sichtbar=True)
    transport = _FakeTransport(rechtecke={"#ziel": sichtbar})
    navigation = MenschlicheNavigation(transport, _fake_zeit([], seed=1))

    assert navigation.klicke_sichtbares_element("#ziel") is True
    assert len(transport.klick_aufrufe) == 1
    assert len(transport.maus_aufrufe) >= 2


def test_t45_warten_auf_element_mit_timeout():
    ziel = Rechteck(x=1, y=2, breite=30, hoehe=20, sichtbar=True)

    class _WaitTransport:
        def __init__(self, antworten):
            self._antworten = list(antworten)
            self.finde_aufrufe: list[str] = []

        def finde_element(self, selektor: str):
            self.finde_aufrufe.append(selektor)
            if not self._antworten:
                return None
            return self._antworten.pop(0)

        # übrige Protocol-Methoden werden hier nicht genutzt
        def starte(self):
            pass

        def oeffne(self, url):
            return (url, "", 200)

        def rad(self, richtung, delta_px):
            pass

        def maus_bewegen(self, x, y):
            pass

        def klick(self, x, y):
            pass

        def screenshot(self):
            return PNG

        def beende(self):
            pass

    def baue_zeit(ereignisse):
        stand = [0.0]

        def schlaf(dauer: float) -> None:
            ereignisse.append(("sleep", dauer))
            stand[0] += dauer

        def uhr() -> float:
            return stand[0]

        return Zeitsteuerung(
            rng=random.Random(2), sleep=schlaf, uhr=uhr
        )

    ereignisse: list[tuple] = []
    transport = _WaitTransport([None, None, None, ziel])
    navigation = MenschlicheNavigation(transport, baue_zeit(ereignisse))

    assert navigation.warten_auf_element("#main", timeout_s=10.0) is True
    assert len(transport.finde_aufrufe) == 4
    assert len(ereignisse) == 3
    assert all(e[0] == "sleep" and 0 < e[1] <= 1.5 for e in ereignisse)

    ereignisse2: list[tuple] = []
    transport2 = _WaitTransport([])
    navigation2 = MenschlicheNavigation(transport2, baue_zeit(ereignisse2))
    assert navigation2.warten_auf_element("#main", timeout_s=3.0) is False
    geschlafen = [e[1] for e in ereignisse2 if e[0] == "sleep"]
    assert sum(geschlafen) <= 3.0 + 1e-9
    assert len(geschlafen) < 20
    assert all(0 < dauer <= 1.5 for dauer in geschlafen)


def test_t46_gelegentliche_rueckbewegung_reproduzierbar():
    verlauf = ["https://boerse.test/", "https://boerse.test/zwei"]

    navigation0 = MenschlicheNavigation(
        _FakeTransport(),
        _fake_zeit([], seed=1),
        rueckwaerts_wahrscheinlichkeit=0.0,
    )
    assert [navigation0.vielleicht_rueckwaerts(verlauf) for _ in range(20)] == [
        False
    ] * 20

    navigation_hoch = MenschlicheNavigation(
        _FakeTransport(),
        _fake_zeit([], seed=3),
        rueckwaerts_wahrscheinlichkeit=1.0,
    )
    assert navigation_hoch.vielleicht_rueckwaerts([]) is False
    assert navigation_hoch.vielleicht_rueckwaerts(["https://boerse.test/"]) is False
    navigation_hoch.beginne_navigation()
    assert navigation_hoch.vielleicht_rueckwaerts(verlauf) is True
    assert navigation_hoch.vielleicht_rueckwaerts(verlauf) is False
    assert navigation_hoch.vielleicht_rueckwaerts(verlauf) is False

    def sequenz(seed: int) -> list[bool]:
        navigation = MenschlicheNavigation(
            _FakeTransport(),
            _fake_zeit([], seed=seed),
            rueckwaerts_wahrscheinlichkeit=0.5,
        )
        ergebnisse = []
        for _ in range(30):
            navigation.beginne_navigation()
            ergebnisse.append(navigation.vielleicht_rueckwaerts(verlauf))
        return ergebnisse

    erste = sequenz(7)
    assert erste == sequenz(7)
    assert any(erste)
    assert not all(erste)


def test_t47_keine_parallelen_abrufe_derselben_quelle(tmp_path):
    from aggregator.browser import BrowserWorker

    url_a1 = "https://quelle-a.test/erste"
    url_a2 = "https://quelle-a.test/zweite"
    url_b1 = "https://quelle-b.test/erste"
    html = "<html><body><main>Inhalt</main></body></html>"

    wache = threading.Lock()
    aktiv: dict[str, int] = {}
    max_parallel: dict[str, int] = {}
    eintritt_a1 = threading.Event()
    freigabe_a1 = threading.Event()
    fertig_a2 = threading.Event()
    fertig_b1 = threading.Event()

    class _BlockierTransport(_FakeTransport):
        def oeffne(self, url: str) -> tuple[str, str, int]:
            host = url.split("/")[2]
            with wache:
                aktiv[host] = aktiv.get(host, 0) + 1
                max_parallel[host] = max(
                    max_parallel.get(host, 0), aktiv[host]
                )
            try:
                if url == url_a1:
                    eintritt_a1.set()
                    freigabe_a1.wait(timeout=5.0)
                elif url == url_a2:
                    fertig_a2.set()
                elif url == url_b1:
                    fertig_b1.set()
                self.oeffne_aufrufe.append(url)
                self.ereignisse.append(("oeffne", url))
                return (url, html, 200)
            finally:
                with wache:
                    aktiv[host] -= 1

    def baue_worker():
        transport = _BlockierTransport()
        return BrowserWorker(
            transport,
            zeit=Zeitsteuerung(rng=random.Random(1), sleep=lambda _s: None),
            projekt_root=tmp_path,
            uhr=FIXE_UHR,
            bezugsdatum=BEZUGSDATUM,
            rueckwaerts_wahrscheinlichkeit=0.0,
        )

    worker_a = baue_worker()
    worker_a2 = baue_worker()
    worker_b = baue_worker()

    ergebnisse: list[object] = []

    def navigiere(worker, url, sammle=True):
        ergebnis = worker.navigiere_wie_mensch(url)
        if sammle:
            ergebnisse.append(ergebnis)

    thread_a1 = threading.Thread(
        target=navigiere, args=(worker_a, url_a1, False), daemon=True
    )
    thread_a1.start()
    assert eintritt_a1.wait(timeout=2.0)

    thread_a2 = threading.Thread(
        target=navigiere, args=(worker_a2, url_a2, False), daemon=True
    )
    thread_a2.start()
    # Zweiter Abruf derselben Quelle darf nicht in oeffne eintreten.
    assert fertig_a2.wait(timeout=0.15) is False

    thread_b1 = threading.Thread(
        target=navigiere, args=(worker_b, url_b1, False), daemon=True
    )
    thread_b1.start()
    # Andere Quelle wird nicht durch die Sperre der ersten blockiert.
    assert fertig_b1.wait(timeout=2.0) is True

    freigabe_a1.set()
    for thread in (thread_a1, thread_a2, thread_b1):
        thread.join(timeout=5.0)
        assert not thread.is_alive()

    assert max_parallel.get("quelle-a.test") == 1
    for worker in (worker_a, worker_a2, worker_b):
        worker.schliesse()


NORMALE_SEITE = (
    "<html><head><title>Nachrichten</title></head>"
    "<body><main><p>Normale Nachricht mit Inhalt.</p></main></body></html>"
)


def test_t48_http_blockade_403_429_503():
    for status_code, code in (
        (403, "http_403"),
        (429, "http_429"),
        (503, "http_503"),
    ):
        assert (
            erkenne_blockade(status_code=status_code, html=NORMALE_SEITE)
            == code
        )


def test_t49_cloudflare_und_captcha_marker_bei_http_200():
    cloudflare_html = (
        "<html><head><title>Just a moment...</title></head>"
        "<body><main>Bitte warten, Cloudflare prüft.</main></body></html>"
    )
    captcha_html = (
        "<html><body><main>"
        "<p>Bitte bestätigen Sie, dass Sie ein Mensch sind.</p>"
        '<form action="/captcha"><input name="antwort"></form>'
        "</main></body></html>"
    )

    assert (
        erkenne_blockade(status_code=200, html=cloudflare_html)
        == "cloudflare_marker"
    )
    assert (
        erkenne_blockade(status_code=200, html=captcha_html)
        == "captcha_marker"
    )
    assert erkenne_blockade(status_code=200, html=NORMALE_SEITE) is None


def test_t50_leerer_inhalt_und_fehlendes_element():
    leer = "<html><body><main>   </main></body></html>"
    ohne_hauptbereich = "<html><body><div>nur Text</div></body></html>"

    assert erkenne_blockade(status_code=200, html=leer) == "leerer_inhalt"
    assert (
        erkenne_blockade(status_code=200, html=ohne_hauptbereich)
        == "leerer_inhalt"
    )
    assert erkenne_blockade(status_code=200, html="") == "leerer_inhalt"
    assert (
        erkenne_blockade(
            status_code=200,
            html=NORMALE_SEITE,
            erwartete_elemente=("#fehlt",),
        )
        == "element_fehlt"
    )
    assert (
        erkenne_blockade(
            status_code=200,
            html=NORMALE_SEITE,
            erwartete_elemente=("main",),
        )
        is None
    )


def test_t51_blockade_beleg_screenshot_ohne_umgehungsschleife(tmp_path):
    url = "https://boerse.test/blockiert"
    html = (
        "<html><head><title>Just a moment...</title></head>"
        "<body>Cloudflare prüft</body></html>"
    )
    transport = _FakeTransport(seiten={url: (url, html, 403)})
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )

    ergebnis = worker.navigiere_wie_mensch(url)
    worker.schliesse()

    assert ergebnis.status == "blockiert"
    assert ergebnis.fehler_code == "http_403"
    assert len(transport.oeffne_aufrufe) == 1
    assert transport.screenshot_aufrufe == 1
    assert transport.beendet == 1
    assert ergebnis.beleg.html_pfad.exists()
    assert ergebnis.beleg.markdown_pfad.exists()
    assert ergebnis.beleg.screenshot_pfad is not None
    assert ergebnis.beleg.screenshot_pfad.read_bytes() == PNG
    assert ergebnis.beleg.manifest_pfad.exists()


def test_t52_belege_vollstaendig_und_atomar(tmp_path):
    url = "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/?a=1"
    html = (
        "<html><head><title>Titel der Seite</title></head>"
        "<body><main><p>Hallo Welt</p></main></body></html>"
    )
    screenshot = b"\x89PNG\r\n\x1a\nBELEG-BYTES"
    abgerufen_am = datetime(2026, 12, 16, 18, 30, 15, tzinfo=BERLIN)

    beleg = schreibe_belege(
        tmp_path,
        url=url,
        html=html,
        status_code=200,
        status="erfolg",
        screenshot=screenshot,
        abgerufen_am=abgerufen_am,
        bezugsdatum=BEZUGSDATUM,
    )

    roh = tmp_path / "daten" / "roh" / "2026-12-16"
    assert beleg.html_pfad.parent == roh
    assert beleg.html_pfad.name.startswith("browser_")
    assert beleg.html_pfad.suffix == ".html"
    assert beleg.html_pfad.name not in ("uebersicht.html", "artikel.html")
    assert beleg.html_pfad.read_bytes() == html.encode("utf-8")
    assert beleg.markdown_pfad.parent == roh
    markdown = beleg.markdown_pfad.read_text(encoding="utf-8")
    assert "Titel der Seite" in markdown
    assert "Hallo Welt" in markdown
    assert beleg.screenshot_pfad is not None
    assert beleg.screenshot_pfad.parent == roh
    assert beleg.screenshot_pfad.read_bytes() == screenshot

    manifest = json.loads(beleg.manifest_pfad.read_text(encoding="utf-8"))
    assert manifest["url"] == url
    assert manifest["abgerufen_am"] == abgerufen_am.isoformat()
    assert "+01:00" in manifest["abgerufen_am"]
    assert manifest["status"] == "erfolg"
    assert manifest["status_code"] == 200
    assert (
        manifest["belege"]["html"]
        == beleg.html_pfad.relative_to(tmp_path).as_posix()
    )
    assert (
        manifest["belege"]["markdown"]
        == beleg.markdown_pfad.relative_to(tmp_path).as_posix()
    )
    assert (
        manifest["belege"]["screenshot"]
        == beleg.screenshot_pfad.relative_to(tmp_path).as_posix()
    )
    assert (roh / "beleg.json").exists()

    temp_reste = []
    for wurzel, _verzeichnisse, dateien in os.walk(tmp_path):
        for dateiname in dateien:
            if dateiname.endswith(".tmp"):
                temp_reste.append(wurzel + "/" + dateiname)
    assert temp_reste == []


def test_t53_screenshot_fehler_bei_blockade(tmp_path):
    url = "https://boerse.test/blockiert"
    html = "<html><body><main>Zugriff verweigert</main></body></html>"
    transport = _FakeTransport(
        seiten={url: (url, html, 403)},
        screenshot_fehler=BrowserFehler("Screenshot kaputt"),
    )
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )

    ergebnis = worker.navigiere_wie_mensch(url)
    worker.schliesse()

    assert ergebnis.status == "blockiert"
    assert ergebnis.fehler_code == "http_403"
    assert ergebnis.screenshot_fehler is True
    assert "screenshot" in (ergebnis.hinweis or "").lower()
    assert ergebnis.beleg.html_pfad.exists()
    assert ergebnis.beleg.markdown_pfad.exists()
    assert ergebnis.beleg.screenshot_pfad is None
    manifest = json.loads(ergebnis.beleg.manifest_pfad.read_text(encoding="utf-8"))
    assert manifest["belege"]["screenshot"] is None
    roh = tmp_path / "daten" / "roh" / "2026-12-16"
    assert list(roh.glob("browser_*.png")) == []


def test_t54_worker_navigiert_wie_mensch_sequenz(tmp_path):
    url = "https://boerse.test/uebersicht"
    rechteck = Rechteck(x=50, y=60, breite=100, hoehe=30, sichtbar=True)
    ereignisse: list[tuple] = []
    html = (
        "<html><body><main>Inhalt</main>"
        '<a id="link" class="ziel">Link</a></body></html>'
    )
    transport = _FakeTransport(
        seiten={url: (url, html, 200)},
        rechtecke={"main": rechteck, "a": rechteck, "#link": rechteck},
        ereignisse=ereignisse,
    )
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit(ereignisse, seed=42),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        klick_selektor="#link",
        scroll_schritte=3,
        rueckwaerts_wahrscheinlichkeit=0.0,
    )

    ergebnis = worker.navigiere_wie_mensch(
        url, erwartete_elemente=("main",)
    )
    worker.schliesse()

    assert ergebnis.status == "erfolg"
    assert ergebnis.fehler_code is None
    assert len(transport.oeffne_aufrufe) == 1
    assert len(transport.rad_aufrufe) >= 3
    assert len(transport.maus_aufrufe) >= 2
    assert len(transport.klick_aufrufe) == 1
    assert ergebnis.beleg.html_pfad.exists()
    assert ergebnis.beleg.screenshot_pfad is not None
    assert ergebnis.beleg.screenshot_pfad.exists()

    typen = [e[0] for e in ereignisse]
    idx_oeffne = typen.index("oeffne")
    idx_finde = typen.index("finde")
    idx_rad = [i for i, typ in enumerate(typen) if typ == "rad"]
    idx_maus = [i for i, typ in enumerate(typen) if typ == "maus"]
    idx_klick = typen.index("klick")
    idx_screenshot = typen.index("screenshot")
    assert idx_oeffne < idx_finde < idx_rad[0]
    assert idx_rad[-1] < idx_maus[0] < idx_klick < idx_screenshot
    assert any(
        typen[i] == "sleep" for i in range(idx_rad[0], idx_rad[-1])
    )
    assert any(
        typen[i] == "sleep" for i in range(idx_maus[-1], idx_klick)
    )
    schlaf_dauern = [e[1] for e in ereignisse if e[0] == "sleep"]
    assert schlaf_dauern and all(dauer > 0 for dauer in schlaf_dauern)


def test_t55_eine_session_pro_lauf_und_idempotenter_abschluss(tmp_path):
    url1 = "https://boerse.test/eins"
    url2 = "https://boerse.test/zwei"
    html = "<html><body><main>Inhalt</main></body></html>"
    transport = _FakeTransport(
        seiten={url: (url, html, 200) for url in (url1, url2)}
    )
    profil = tmp_path / ".browser-profile"
    profil.mkdir()
    markierung = profil / "profil.datei"
    markierung.write_text("bleibt", encoding="utf-8")
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        profilpfad=profil,
        rueckwaerts_wahrscheinlichkeit=0.0,
    )

    erstes = worker.navigiere_wie_mensch(url1)
    zweites = worker.navigiere_wie_mensch(url2)

    assert erstes.status == "erfolg"
    assert zweites.status == "erfolg"
    assert transport.gestartet == 1
    assert transport.beendet == 0

    worker.schliesse()
    worker.schliesse()

    assert transport.beendet == 1
    assert profil.exists()
    assert markierung.read_text(encoding="utf-8") == "bleibt"
    assert worker.profilpfad == profil

    with pytest.raises(BrowserFehler) as fehler:
        worker.navigiere_wie_mensch(url1)
    assert "geschlossen" in str(fehler.value).lower()
    assert transport.gestartet == 1
    assert len(transport.oeffne_aufrufe) == 2


def test_t56_moli_start_und_navigationsfehler_ohne_http_fallback(
    tmp_path, monkeypatch
):
    aufrufe = {"urlopen": 0, "subprocess": 0}

    def verboten(*_args, **_kwargs):
        raise AssertionError("Direkter HTTP-/Prozessaufruf ist verboten")

    def zaehle_urlopen(*args, **kwargs):
        aufrufe["urlopen"] += 1
        return verboten(*args, **kwargs)

    def zaehle_subprocess(*args, **kwargs):
        aufrufe["subprocess"] += 1
        return verboten(*args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", zaehle_urlopen)
    for name in ("Popen", "run", "call", "check_call", "check_output"):
        if hasattr(subprocess, name):
            monkeypatch.setattr(subprocess, name, zaehle_subprocess)
    try:
        import requests  # type: ignore

        monkeypatch.setattr(requests, "get", zaehle_subprocess)
        monkeypatch.setattr(requests, "request", zaehle_subprocess)
    except ImportError:
        pass

    url = "https://boerse.test/seite"
    transport = _FakeTransport(start_fehler=RuntimeError("binär fehlt"))
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )
    with pytest.raises(BrowserFehler) as fehler:
        worker.navigiere_wie_mensch(url)
    assert "moli serve" in str(fehler.value)
    assert transport.beendet == 1
    worker.schliesse()
    assert transport.beendet == 1

    transport2 = _FakeTransport(oeffne_fehler=RuntimeError("cdp weg"))
    worker2 = BrowserWorker(
        transport2,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )
    with pytest.raises(BrowserFehler) as fehler2:
        worker2.navigiere_wie_mensch(url)
    assert url in str(fehler2.value)
    assert transport2.beendet == 1
    worker2.schliesse()
    assert transport2.beendet == 1

    assert aufrufe == {"urlopen": 0, "subprocess": 0}


def test_t57_worker_blockade_ergebnis_und_session(tmp_path):
    url = "https://boerse.test/blockiert"
    html = (
        "<html><head><title>Just a moment...</title></head>"
        "<body>Cloudflare prüft</body></html>"
    )
    transport = _FakeTransport(seiten={url: (url, html, 403)})
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )

    ergebnis = worker.navigiere_wie_mensch(url)
    worker.schliesse()

    assert ergebnis.status == "blockiert"
    assert ergebnis.fehler_code == "http_403"
    assert len(transport.oeffne_aufrufe) == 1
    assert transport.screenshot_aufrufe == 1
    assert transport.beendet == 1
    assert ergebnis.beleg.html_pfad.exists()
    assert ergebnis.beleg.markdown_pfad.exists()
    assert ergebnis.beleg.screenshot_pfad is not None
    assert ergebnis.beleg.screenshot_pfad.exists()


def test_t58_worker_serielle_abrufe_derselben_quelle(tmp_path):
    url1 = "https://boerse.test/artikel-1"
    url2 = "https://boerse.test/artikel-2"
    html = "<html><body><main>Inhalt</main></body></html>"
    transport = _FakeTransport(
        seiten={url: (url, html, 200) for url in (url1, url2)}
    )
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=2),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        rueckwaerts_wahrscheinlichkeit=0.0,
    )

    erstes = worker.navigiere_wie_mensch(url1)
    zweites = worker.navigiere_wie_mensch(url2)
    worker.schliesse()

    assert transport.gestartet == 1
    assert transport.beendet == 1
    assert transport.oeffne_aufrufe == [url1, url2]
    assert transport.max_parallel == 1
    assert erstes.status == "erfolg"
    assert zweites.status == "erfolg"
    assert erstes.beleg.html_pfad != zweites.beleg.html_pfad
    assert erstes.beleg.manifest_pfad != zweites.beleg.manifest_pfad
    assert erstes.beleg.html_pfad.exists()
    assert zweites.beleg.html_pfad.exists()
    assert erstes.beleg.screenshot_pfad is not None
    assert zweites.beleg.screenshot_pfad is not None
    assert erstes.beleg.screenshot_pfad.exists()
    assert zweites.beleg.screenshot_pfad.exists()


def test_t59_browser_cli_status_exitcodes_und_belege(
    tmp_path, capsys, monkeypatch
):
    aufrufe = {"urlopen": 0}

    def zaehle_urlopen(*args, **kwargs):
        aufrufe["urlopen"] += 1
        raise AssertionError("Direkter HTTP-Aufruf ist verboten")

    monkeypatch.setattr(urllib.request, "urlopen", zaehle_urlopen)

    url = "https://boerse.test/uebersicht"
    html = (
        "<html><body><main>Inhalt</main>"
        '<a id="link" class="ziel">Link</a></body></html>'
    )
    rechteck = Rechteck(x=10, y=10, breite=40, hoehe=20, sichtbar=True)

    def fabrik_erfolg():
        return _FakeTransport(
            seiten={url: (url, html, 200)},
            rechtecke={"main": rechteck, "a": rechteck, "#link": rechteck},
        )

    root_erfolg = tmp_path / "erfolg"
    code = haupt(
        [
            "--url",
            url,
            "--bezugsdatum",
            "2026-12-16",
            "--erwartetes-element",
            "main",
        ],
        transport_fabrik=fabrik_erfolg,
        projekt_root=root_erfolg,
        uhr=FIXE_UHR,
        zeit=_fake_zeit([], seed=1),
    )
    ausgabe = capsys.readouterr().out
    assert code == 0
    assert "erfolg" in ausgabe
    assert "browser_" in ausgabe
    roh_erfolg = root_erfolg / "daten" / "roh" / "2026-12-16"
    assert any(p.suffix == ".html" for p in roh_erfolg.iterdir())
    assert any(p.suffix == ".md" for p in roh_erfolg.iterdir())
    assert any(p.suffix == ".png" for p in roh_erfolg.iterdir())
    assert any(p.name.endswith(".json") for p in roh_erfolg.iterdir())

    block_html = (
        "<html><head><title>Just a moment...</title></head>"
        "<body>Cloudflare prüft</body></html>"
    )

    def fabrik_blockade():
        return _FakeTransport(seiten={url: (url, block_html, 403)})

    root_blockade = tmp_path / "blockade"
    code_blockade = haupt(
        ["--url", url, "--bezugsdatum", "2026-12-16"],
        transport_fabrik=fabrik_blockade,
        projekt_root=root_blockade,
        uhr=FIXE_UHR,
        zeit=_fake_zeit([], seed=1),
    )
    ausgabe_blockade = capsys.readouterr().out
    assert code_blockade == 3
    assert "blockiert" in ausgabe_blockade
    roh_blockade = root_blockade / "daten" / "roh" / "2026-12-16"
    assert any(p.suffix == ".png" for p in roh_blockade.iterdir())
    assert any(p.suffix == ".html" for p in roh_blockade.iterdir())

    def fabrik_fehler():
        return _FakeTransport(start_fehler=RuntimeError("moli nicht erreichbar"))

    root_fehler = tmp_path / "fehler"
    code_fehler = haupt(
        ["--url", url, "--bezugsdatum", "2026-12-16"],
        transport_fabrik=fabrik_fehler,
        projekt_root=root_fehler,
        uhr=FIXE_UHR,
        zeit=_fake_zeit([], seed=1),
    )
    ausgabe_fehler = capsys.readouterr().out
    assert code_fehler == 1
    assert "moli serve" in ausgabe_fehler.lower()
    assert aufrufe["urlopen"] == 0


def test_regr_bezugsdatum_pfadausbruch_wird_abgewiesen(tmp_path):
    url = "https://boerse.test/seite"
    root = tmp_path / "projekt"
    root.mkdir()

    for ungueltig in ("../../escaped", "2026-13-99", "2026-12-16/../x", ""):
        with pytest.raises(ValueError):
            schreibe_belege(
                root,
                url=url,
                html=NORMALE_SEITE,
                status_code=200,
                status="erfolg",
                screenshot=PNG,
                abgerufen_am=FESTE_ZEIT,
                bezugsdatum=ungueltig,
            )
        assert not (tmp_path / "escaped").exists()
        assert list(root.rglob("*")) == []

        transport = _FakeTransport(seiten={url: (url, NORMALE_SEITE, 200)})
        with pytest.raises((ValueError, BrowserFehler)):
            worker = BrowserWorker(
                transport,
                zeit=_fake_zeit([], seed=1),
                projekt_root=root,
                uhr=FIXE_UHR,
                bezugsdatum=ungueltig,
            )
            worker.navigiere_wie_mensch(url)
        assert transport.oeffne_aufrufe == []
        assert not (tmp_path / "escaped").exists()
        assert list(root.rglob("*")) == []

    gueltig = schreibe_belege(
        root,
        url=url,
        html=NORMALE_SEITE,
        status_code=200,
        status="erfolg",
        screenshot=PNG,
        abgerufen_am=FESTE_ZEIT,
        bezugsdatum="2026-12-16",
    )
    assert gueltig.html_pfad.parent == root / "daten" / "roh" / "2026-12-16"


def test_regr_selektoren_kombinatoren_fail_closed(tmp_path):
    assert (
        erkenne_blockade(
            status_code=200,
            html=NORMALE_SEITE,
            erwartete_elemente=("main #nope",),
        )
        == "element_fehlt"
    )
    for komplex in (
        "main > p",
        "main + p",
        "main ~ p",
        "main:has(p)",
        "main::before",
        "main, div > p",
    ):
        assert (
            erkenne_blockade(
                status_code=200,
                html=NORMALE_SEITE,
                erwartete_elemente=(komplex,),
            )
            == "element_fehlt"
        ), komplex

    html = (
        '<html><body><main id="main" class="inhalt gross">'
        '<p data-rolle="text">Inhalt</p></main></body></html>'
    )
    for selektor in (
        "main",
        "#main",
        ".inhalt",
        "main#main",
        "main.inhalt.gross",
        "[data-rolle]",
        "[data-rolle=text]",
        'p[data-rolle="text"]',
        "main, #fehlt",
        "#fehlt, main",
    ):
        assert (
            erkenne_blockade(
                status_code=200,
                html=html,
                erwartete_elemente=(selektor,),
            )
            is None
        ), selektor
    assert (
        erkenne_blockade(
            status_code=200,
            html=html,
            erwartete_elemente=("#fehlt, .weg",),
        )
        == "element_fehlt"
    )

    transport = _FakeTransport(
        seiten={"https://boerse.test/seite": ("https://boerse.test/seite", NORMALE_SEITE, 200)}
    )
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )
    ergebnis = worker.navigiere_wie_mensch(
        "https://boerse.test/seite",
        erwartete_elemente=("main #nope",),
    )
    worker.schliesse()
    assert ergebnis.status == "blockiert"
    assert ergebnis.fehler_code == "element_fehlt"


def test_regr_kein_stiller_neustart_nach_navigationsfehler(tmp_path):
    url = "https://boerse.test/seite"
    transport = _FakeTransport(oeffne_fehler=RuntimeError("cdp weg"))
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
    )
    with pytest.raises(BrowserFehler):
        worker.navigiere_wie_mensch(url)
    with pytest.raises(BrowserFehler):
        worker.navigiere_wie_mensch(url)
    worker.schliesse()
    with pytest.raises(BrowserFehler):
        worker.navigiere_wie_mensch(url)
    assert transport.gestartet == 1
    assert transport.beendet == 1
    assert len(transport.oeffne_aufrufe) == 1

    transport2 = _FakeTransport(
        seiten={url: (url, NORMALE_SEITE, 200)},
        rad_fehler=RuntimeError("scroll weg"),
    )
    worker2 = BrowserWorker(
        transport2,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        rueckwaerts_wahrscheinlichkeit=0.0,
    )
    with pytest.raises(BrowserFehler):
        worker2.navigiere_wie_mensch(url)
    with pytest.raises(BrowserFehler):
        worker2.navigiere_wie_mensch(url)
    worker2.schliesse()
    with pytest.raises(BrowserFehler):
        worker2.navigiere_wie_mensch(url)
    assert transport2.gestartet == 1
    assert transport2.beendet == 1


def test_regr_rueckwaerts_navigiert_tatsaechlich(tmp_path):
    url_a = "https://boerse.test/a"
    url_b = "https://boerse.test/b"
    html_a = "<html><body><main>Seite A</main></body></html>"
    html_b = "<html><body><main>Seite B</main></body></html>"
    html_zurueck = "<html><body><main>Zurück auf A</main></body></html>"
    transport = _FakeTransport(
        seiten={url_a: (url_a, html_a, 200), url_b: (url_b, html_b, 200)},
        zurueck_antwort=(url_a, html_zurueck, 200),
    )
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        rueckwaerts_wahrscheinlichkeit=1.0,
        scroll_schritte=1,
    )

    erstes = worker.navigiere_wie_mensch(url_a)
    zweites = worker.navigiere_wie_mensch(url_b)
    worker.schliesse()

    assert erstes.status == "erfolg"
    assert zweites.status == "erfolg"
    assert transport.zurueck_aufrufe == 1
    assert zweites.url == url_a
    assert "Zurück auf A" in zweites.beleg.html_pfad.read_text(encoding="utf-8")
    manifest = json.loads(zweites.beleg.manifest_pfad.read_text(encoding="utf-8"))
    assert manifest["url"] == url_a
    assert zweites.beleg.html_pfad != erstes.beleg.html_pfad or (
        "Zurück auf A"
        in zweites.beleg.html_pfad.read_text(encoding="utf-8")
    )

    transport_primitive = _FakeTransport(
        zurueck_antwort=(url_a, html_zurueck, 200)
    )
    navigation = MenschlicheNavigation(
        transport_primitive,
        _fake_zeit([], seed=2),
        rueckwaerts_wahrscheinlichkeit=1.0,
    )
    navigation.beginne_navigation()
    seite = navigation.zurueck_navigieren([url_a, url_b])
    assert transport_primitive.zurueck_aufrufe == 1
    assert seite == (url_a, html_zurueck, 200)


def test_regr_hover_vor_klick_auf_zielpunkt():
    ereignisse: list[tuple] = []
    rechteck = Rechteck(x=10, y=20, breite=100, hoehe=40, sichtbar=True)
    transport = _FakeTransport(
        rechtecke={"#ziel": rechteck}, ereignisse=ereignisse
    )
    navigation = MenschlicheNavigation(
        transport, _fake_zeit(ereignisse, seed=1)
    )

    assert navigation.klicke_sichtbares_element("#ziel") is True

    assert len(transport.hover_aufrufe) >= 1
    hover_x, hover_y = transport.hover_aufrufe[-1]
    assert rechteck.enthaelt(hover_x, hover_y)
    maus_indizes = [i for i, e in enumerate(ereignisse) if e[0] == "maus"]
    hover_indizes = [i for i, e in enumerate(ereignisse) if e[0] == "hover"]
    klick_index = next(i for i, e in enumerate(ereignisse) if e[0] == "klick")
    assert maus_indizes[-1] < hover_indizes[-1] < klick_index
    assert len(transport.klick_aufrufe) == 1


def test_regr_klick_auf_navigierendes_element_unterbleibt_und_screenshot_passt(
    tmp_path,
):
    url = "https://boerse.test/seite"
    rechteck = Rechteck(
        x=1, y=1, breite=20, hoehe=10, sichtbar=True, navigiert=True
    )
    transport = _FakeTransport(
        seiten={url: (url, NORMALE_SEITE, 200)},
        rechtecke={"a": rechteck},
    )
    worker = BrowserWorker(
        transport,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        klick_selektor="a",
        rueckwaerts_wahrscheinlichkeit=0.0,
    )

    ergebnis = worker.navigiere_wie_mensch(url)
    worker.schliesse()

    assert ergebnis.status == "erfolg"
    assert transport.klick_aufrufe == []
    assert transport.hover_aufrufe == []
    assert ergebnis.beleg.html_pfad.read_text(encoding="utf-8") == NORMALE_SEITE
    assert ergebnis.beleg.screenshot_pfad.read_bytes() == PNG


def test_regr_zeitbudget_wird_pro_navigation_zurueckgesetzt(tmp_path):
    url1 = "https://boerse.test/eins"
    url2 = "https://boerse.test/zwei"
    html = "<html><body><main>Inhalt</main></body></html>"
    geschlafen: list[float] = []
    zeit = Zeitsteuerung(
        obergrenze_s=1.0, rng=random.Random(1), sleep=geschlafen.append
    )
    transport = _FakeTransport(
        seiten={url: (url, html, 200) for url in (url1, url2)}
    )
    worker = BrowserWorker(
        transport,
        zeit=zeit,
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        rueckwaerts_wahrscheinlichkeit=0.0,
        scroll_schritte=1,
    )

    worker.navigiere_wie_mensch(url1)
    erste = list(geschlafen)
    geschlafen.clear()
    worker.navigiere_wie_mensch(url2)
    zweite = list(geschlafen)
    worker.schliesse()

    assert erste and sum(erste) <= 1.0 + 1e-9
    assert zweite and sum(zweite) <= 1.0 + 1e-9


def test_t60_agentendatei_erlaubt_browser_cli_fail_closed():
    pfad = (
        Path(__file__).resolve().parents[2]
        / ".opencode"
        / "agents"
        / "news-browser.md"
    )
    assert pfad.exists()
    text = pfad.read_text(encoding="utf-8")
    teile = text.split("---", 2)
    assert len(teile) == 3
    frontmatter = teile[1]
    eintraege = re.findall(
        r"- action:\s*(\S+)\s*\n\s+resource:\s*\"([^\"]*)\"\s*\n"
        r"\s+effect:\s*(\S+)",
        frontmatter,
    )
    assert ("shell", "python3 -m aggregator.browser *", "allow") in eintraege
    assert ("edit", "**", "deny") in eintraege
    assert ("edit", "daten/roh/**", "allow") in eintraege
    assert ("edit", "daten/laeufe/**", "allow") in eintraege
    assert ("shell", "*", "deny") in eintraege
    assert ("shell", "git *", "deny") in eintraege
    assert ("shell", "rm *", "deny") in eintraege
    assert ("subagent", "*", "deny") in eintraege
    assert ("webfetch", "*", "deny") in eintraege
    assert ("websearch", "*", "deny") in eintraege

    edit_erlaubt = {
        resource
        for action, resource, effect in eintraege
        if action == "edit" and effect == "allow"
    }
    assert edit_erlaubt == {"daten/roh/**", "daten/laeufe/**"}
    shell_erlaubt = {
        resource
        for action, resource, effect in eintraege
        if action == "shell" and effect == "allow"
    }
    assert {
        "/root/.local/bin/moli *",
        "python3 -m aggregator.live_lauf *",
        "python3 -m aggregator.browser *",
        "python3 -m aggregator.recherche_lauf *",
    } <= shell_erlaubt
    assert shell_erlaubt <= {
        "/root/.local/bin/moli *",
        "python3 -m aggregator.live_lauf *",
        "python3 -m aggregator.browser *",
        "python3 -m aggregator.recherche_lauf *",
    }
    assert "python3 -m aggregator.browser --url" in text
    assert "--bezugsdatum" in text
    assert "--erwartetes-element" in text
    for code in ("0", "3", "1"):
        assert f"`{code}`" in text


def test_t61_integration_moli_browser_protocols_unveraendert():
    from aggregator.beschaffung import Browser, MoliBrowser, Seitenabruf
    from aggregator.moli_browser import MoliServeTransport

    for name in ("starte", "navigiere", "screenshot", "beende"):
        assert callable(getattr(MoliServeTransport, name))
    assert list(inspect.signature(MoliServeTransport.navigiere).parameters) == [
        "self",
        "url",
    ]
    assert typing.get_type_hints(MoliServeTransport.navigiere)["return"] == (
        tuple[str, str, int]
    )
    assert list(inspect.signature(MoliBrowser.lade).parameters) == ["self", "url"]
    assert list(inspect.signature(MoliBrowser.screenshot).parameters) == ["self"]
    assert list(inspect.signature(MoliBrowser.schliesse).parameters) == ["self"]

    class _MoliFake:
        def __init__(self) -> None:
            self.gestartet = 0
            self.beendet = 0
            self.navigiert: list[str] = []
            self.screenshot_aufrufe = 0

        def starte(self) -> None:
            self.gestartet += 1

        def navigiere(self, url: str) -> tuple[str, str, int]:
            self.navigiert.append(url)
            return (url + "/final", "<html>ok</html>", 200)

        def screenshot(self) -> bytes:
            self.screenshot_aufrufe += 1
            return PNG

        def beende(self) -> None:
            self.beendet += 1

    fake = _MoliFake()
    for name in ("starte", "navigiere", "screenshot", "beende"):
        assert callable(getattr(fake, name))
    browser = MoliBrowser(transport=fake, uhr=FIXE_UHR)
    assert isinstance(browser, Browser)
    abruf = browser.lade("https://boerse.test/seite")
    assert isinstance(abruf, Seitenabruf)
    assert abruf.url == "https://boerse.test/seite/final"
    assert abruf.status_code == 200
    assert browser.screenshot() == PNG
    browser.schliesse()
    assert fake.beendet == 1
    assert fake.gestartet == 1


_CDP_EXCEPTION = object()


class _FakeCdp:
    def __init__(self, element_antworten: dict[str, object] | None = None):
        self.element_antworten = dict(element_antworten or {})
        self.befehle: list[tuple[str, dict, float | None]] = []

    def befehl(self, methode: str, params: dict | None = None, timeout=None):
        parameter = dict(params or {})
        self.befehle.append((methode, parameter, timeout))
        if methode == "Runtime.evaluate":
            ausdruck = str(parameter.get("expression", ""))
            for selektor, antwort in sorted(
                self.element_antworten.items(), key=lambda p: -len(p[0])
            ):
                if json.dumps(selektor) in ausdruck:
                    if isinstance(antwort, Exception):
                        raise antwort
                    if antwort is _CDP_EXCEPTION:
                        return {"exceptionDetails": {"text": "SyntaxError"}}
                    return {"result": {"value": antwort}}
            return {"result": {"value": None}}
        return {}


class _FakeMoliTransport:
    def __init__(
        self,
        *,
        seiten: dict[str, tuple[str, str, int]] | None = None,
        cdp: _FakeCdp | None = None,
        screenshot_bytes: bytes = PNG,
    ) -> None:
        self.seiten = dict(seiten or {})
        self._cdp = cdp
        self.timeout = 5.0
        self.screenshot_bytes = screenshot_bytes
        self.gestartet = 0
        self.beendet = 0
        self.navigiert: list[str] = []
        self.screenshot_aufrufe = 0
        self.navigiere_fehler: Exception | None = None

    def starte(self) -> None:
        self.gestartet += 1

    def navigiere(self, url: str) -> tuple[str, str, int]:
        self.navigiert.append(url)
        if self.navigiere_fehler is not None:
            raise self.navigiere_fehler
        if url not in self.seiten:
            raise RuntimeError(f"Keine Testseite für {url}")
        return self.seiten[url]

    def screenshot(self) -> bytes:
        self.screenshot_aufrufe += 1
        return self.screenshot_bytes

    def beende(self) -> None:
        self.beendet += 1


def test_t61_moli_navigations_transport_cdp_primitive(tmp_path):
    cdp = _FakeCdp(
        {
            "#sichtbar": {
                "x": 10,
                "y": 20,
                "breite": 100,
                "hoehe": 40,
                "navigiert": True,
            },
            "#fehlt": None,
            "#ungueltig": _CDP_EXCEPTION,
        }
    )
    fake = _FakeMoliTransport(cdp=cdp)
    adapter = MoliNavigationsTransport(
        profile_dir=tmp_path / "profil", transport=fake, timeout=5.0
    )
    adapter.starte()
    assert fake.gestartet == 1

    rechteck = adapter.finde_element("#sichtbar")
    assert isinstance(rechteck, Rechteck)
    assert (rechteck.x, rechteck.y, rechteck.breite, rechteck.hoehe) == (
        10.0,
        20.0,
        100.0,
        40.0,
    )
    assert rechteck.navigiert is True
    assert adapter.finde_element("#fehlt") is None
    assert adapter.finde_element("#ungueltig") is None
    ausdruecke = [
        params.get("expression", "")
        for methode, params, _timeout in cdp.befehle
        if methode == "Runtime.evaluate"
    ]
    assert any(
        "querySelector" in ausdruck
        and "try" in ausdruck
        and "catch" in ausdruck
        for ausdruck in ausdruecke
    )

    adapter.rad("unten", 90)
    adapter.rad("oben", 30)
    with pytest.raises(BrowserFehler):
        adapter.rad("links", 10)
    wheel_deltas = [
        params.get("deltaY")
        for methode, params, _timeout in cdp.befehle
        if methode == "Input.dispatchMouseEvent"
        and params.get("type") == "mouseWheel"
    ]
    assert wheel_deltas == [90, -30]

    adapter.maus_bewegen(12.5, 13.5)
    adapter.hover(12.5, 13.5)
    adapter.klick(12.5, 13.5)
    maus_befehle = [
        params
        for methode, params, _timeout in cdp.befehle
        if methode == "Input.dispatchMouseEvent"
        and params.get("type") != "mouseWheel"
    ]
    assert [b["type"] for b in maus_befehle] == [
        "mouseMoved",
        "mouseMoved",
        "mousePressed",
        "mouseReleased",
    ]
    for befehl in maus_befehle[:2]:
        assert befehl["x"] == 12.5 and befehl["y"] == 13.5
        assert befehl.get("buttons") == 0
    gedrueckt, losgelassen = maus_befehle[2], maus_befehle[3]
    assert gedrueckt["button"] == "left"
    assert gedrueckt["clickCount"] == 1
    assert losgelassen["button"] == "left"
    assert losgelassen["clickCount"] == 1
    assert gedrueckt["x"] == 12.5 and gedrueckt["y"] == 13.5
    assert losgelassen["x"] == 12.5 and losgelassen["y"] == 13.5

    assert adapter.screenshot() == PNG
    adapter.beende()
    assert fake.beendet == 1


def test_t61_moli_navigations_transport_worker_sequenz(tmp_path):
    url = "https://boerse.test/uebersicht"
    html = (
        '<html><body><main id="main">Inhalt</main>'
        '<a id="intern" href="#abschnitt">Anker</a></body></html>'
    )
    rechteck = {
        "x": 20,
        "y": 30,
        "breite": 80,
        "hoehe": 24,
        "navigiert": False,
    }
    cdp = _FakeCdp({"main": rechteck, "#intern": rechteck})
    fake = _FakeMoliTransport(
        seiten={url: (url, html, 200)}, cdp=cdp
    )
    adapter = MoliNavigationsTransport(
        profile_dir=tmp_path / "profil", transport=fake, timeout=5.0
    )
    worker = BrowserWorker(
        adapter,
        zeit=_fake_zeit([], seed=1),
        projekt_root=tmp_path,
        uhr=FIXE_UHR,
        bezugsdatum=BEZUGSDATUM,
        klick_selektor="#intern",
        scroll_schritte=2,
        rueckwaerts_wahrscheinlichkeit=0.0,
    )

    ergebnis = worker.navigiere_wie_mensch(
        url, erwartete_elemente=("main",)
    )
    worker.schliesse()

    assert ergebnis.status == "erfolg"
    assert fake.gestartet == 1
    assert fake.beendet == 1
    assert fake.navigiert == [url]
    methoden = [methode for methode, _p, _t in cdp.befehle]
    assert "Runtime.evaluate" in methoden
    assert "Input.dispatchMouseEvent" in methoden
    maus_typen = [
        params.get("type")
        for methode, params, _t in cdp.befehle
        if methode == "Input.dispatchMouseEvent"
    ]
    assert "mouseWheel" in maus_typen
    assert "mousePressed" in maus_typen
    assert "mouseReleased" in maus_typen


def test_t61_moli_navigations_transport_zurueck_history(tmp_path):
    url1 = "https://boerse.test/eins"
    url2 = "https://boerse.test/zwei"
    seite1 = (url1, "<html><body><main>Eins</main></body></html>", 200)
    seite2 = (url2, "<html><body><main>Zwei</main></body></html>", 200)
    cdp = _FakeCdp()
    fake = _FakeMoliTransport(seiten={url1: seite1, url2: seite2}, cdp=cdp)
    adapter = MoliNavigationsTransport(
        profile_dir=tmp_path / "profil", transport=fake, timeout=5.0
    )
    adapter.starte()

    assert adapter.oeffne(url1) == seite1
    assert adapter.oeffne(url2) == seite2
    assert adapter.zurueck() == seite1
    assert fake.navigiert == [url1, url2, url1]

    with pytest.raises(BrowserFehler):
        adapter.zurueck()
    assert fake.navigiert == [url1, url2, url1]

    assert adapter.oeffne(url2) == seite2
    fake.navigiere_fehler = RuntimeError("cdp weg")
    with pytest.raises(BrowserFehler):
        adapter.zurueck()
    fake.navigiere_fehler = None
    assert adapter.zurueck() == seite1
    adapter.beende()
    assert fake.beendet == 1
