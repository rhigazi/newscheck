"""Beschaffungs-Schnittstelle des Aggregators (A1, P1)."""

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from aggregator.beschaffung import (
    AbrufFehler,
    Browser,
    FixtureBrowser,
    MoliBrowser,
    Seitenabruf,
    uhr_jetzt,
)

FIXTURES = Path(__file__).parent / "fixtures" / "boerse_stuttgart"
UEBERSICHT_URL = "https://www.boerse-stuttgart.de/de-de/nachrichten/uebersicht/"
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=ZoneInfo("Europe/Berlin"))


def test_t1_fixture_browser_erfuellt_protocol_und_liefert_seite():
    abruf = Seitenabruf(
        url=UEBERSICHT_URL,
        html="<html>ok</html>",
        status_code=200,
        abgerufen_am=FESTE_ZEIT,
    )
    png = (FIXTURES / "screenshot_blockade.png").read_bytes()
    browser = FixtureBrowser({UEBERSICHT_URL: abruf}, screenshot_bytes=png)

    assert isinstance(browser, Browser)
    assert browser.lade(UEBERSICHT_URL) == abruf
    assert browser.geladene_urls == [UEBERSICHT_URL]
    assert browser.screenshot() == png
    assert browser.geschlossen is False
    browser.schliesse()
    assert browser.geschlossen is True

    # Default-Screenshot ist ein kleines gültiges PNG-Signaturbyte-Sample.
    assert FixtureBrowser({}).screenshot().startswith(b"\x89PNG\r\n\x1a\n")


def test_t2_fixture_browser_wirft_abruffehler_bei_unbekannter_url():
    browser = FixtureBrowser({})
    url = "https://example.test/unbekannt"

    with pytest.raises(AbrufFehler) as fehler:
        browser.lade(url)
    assert url in str(fehler.value)


def test_t3_moli_browser_stub_verhindert_stillen_netzwerkzugriff():
    browser = MoliBrowser()

    with pytest.raises(NotImplementedError, match="A5/A6"):
        browser.lade(UEBERSICHT_URL)
    with pytest.raises(NotImplementedError, match="A5/A6"):
        browser.screenshot()


def test_t4_default_uhr_liefert_zeitzonenbehaftete_berliner_zeit():
    jetzt = uhr_jetzt()

    assert jetzt.tzinfo is not None
    assert getattr(jetzt.tzinfo, "key", None) == "Europe/Berlin"
    assert jetzt.utcoffset() in (timedelta(hours=1), timedelta(hours=2))
