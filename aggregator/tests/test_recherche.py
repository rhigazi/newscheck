"""Tests für die Ergebnis-Recherche (A3, T37–T60 und Regressionstests T61–T63)."""

from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from aggregator.laufbericht import Laufbericht, schreibe_laufbericht
from aggregator.recherche import (
    STATUS_WERTE,
    Quelle,
    RechercheAuftrag,
    RechercheErgebnis,
    RechercheLaufErgebnis,
    auftrag_aus_termin,
    bestimme_konfidenz,
    klassifiziere_quelle,
    normalisiere_rechercheergebnis,
    quellen_prioritaet,
    recherchiere_termin,
    recherchiere_termine,
)

BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 17, 10, 30, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
FIXE_ZEIT_ISO = "2026-12-17T10:30:00+01:00"


def test_t37_rechercheergebnis_datenmodell_und_json_serialisierung():
    quelle = Quelle(
        url="https://www.destatis.de/presse/2026",
        titel="Destatis",
        abgerufen_am=FIXE_ZEIT_ISO,
    )
    ergebnis = RechercheErgebnis(
        termin_id="t-1",
        status="veroeffentlicht",
        ergebnis="Jahreszahlen veröffentlicht",
        quellen=(quelle,),
        konfidenz="hoch",
    )

    daten = ergebnis.als_dict()

    assert ergebnis.termin_id == "t-1"
    assert ergebnis.status == "veroeffentlicht"
    assert ergebnis.ergebnis == "Jahreszahlen veröffentlicht"
    assert ergebnis.quellen == (quelle,)
    assert ergebnis.konfidenz == "hoch"
    assert ergebnis.hinweis is None
    assert daten == {
        "termin_id": "t-1",
        "status": "veroeffentlicht",
        "ergebnis": "Jahreszahlen veröffentlicht",
        "quellen": [
            {
                "url": "https://www.destatis.de/presse/2026",
                "titel": "Destatis",
                "abgerufen_am": FIXE_ZEIT_ISO,
            }
        ],
        "konfidenz": "hoch",
    }
    assert "hinweis" not in daten
    assert json.loads(json.dumps(daten, ensure_ascii=False)) == daten
    assert quelle.als_dict() == {
        "url": "https://www.destatis.de/presse/2026",
        "titel": "Destatis",
        "abgerufen_am": FIXE_ZEIT_ISO,
    }

    zweites = RechercheErgebnis(
        termin_id="t-1",
        status="veroeffentlicht",
        ergebnis="Jahreszahlen veröffentlicht",
        quellen=(quelle,),
        konfidenz="hoch",
        hinweis="Termin lag in der Zukunft",
    )
    assert zweites.als_dict()["hinweis"] == "Termin lag in der Zukunft"
    assert set(STATUS_WERTE) == {
        "veroeffentlicht",
        "entschieden",
        "verschoben",
        "abgesagt",
        "kein_ergebnis",
        "nicht_gefunden",
    }


def test_t38_veroeffentlicht_mit_offizieller_quelle_wird_normalisiert():
    ergebnis = normalisiere_rechercheergebnis(
        "t-1",
        {
            "status": "veroeffentlicht",
            "ergebnis": "  Quartalszahlen veröffentlicht  ",
            "quellen": [
                {
                    "url": "https://www.destatis.de/presse/2026",
                    "titel": "  Destatis Pressemitteilung  ",
                }
            ],
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.termin_id == "t-1"
    assert ergebnis.status == "veroeffentlicht"
    assert ergebnis.ergebnis == "Quartalszahlen veröffentlicht"
    assert len(ergebnis.quellen) == 1
    quelle = ergebnis.quellen[0]
    assert quelle.url == "https://www.destatis.de/presse/2026"
    assert quelle.titel == "Destatis Pressemitteilung"
    assert quelle.abgerufen_am == FIXE_ZEIT_ISO
    assert ergebnis.konfidenz == "hoch"
    assert ergebnis.hinweis is None


def test_t39_entschieden_mit_agenturquelle():
    ergebnis = normalisiere_rechercheergebnis(
        "t-2",
        {
            "status": "entschieden",
            "ergebnis": "Leitzins unverändert",
            "quellen": [
                {
                    "url": "https://de.reuters.com/markets/zinsen",
                    "titel": "Reuters",
                    "abgerufen_am": "2026-12-17T09:00:00+01:00",
                }
            ],
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.status == "entschieden"
    assert ergebnis.ergebnis == "Leitzins unverändert"
    assert len(ergebnis.quellen) == 1
    assert ergebnis.quellen[0].url == "https://de.reuters.com/markets/zinsen"
    assert ergebnis.quellen[0].titel == "Reuters"
    assert ergebnis.quellen[0].abgerufen_am == "2026-12-17T09:00:00+01:00"
    assert ergebnis.konfidenz == "mittel"


def test_t40_verschoben_bleibt_eigener_status():
    ergebnis = normalisiere_rechercheergebnis(
        "t-3",
        {
            "status": "verschoben",
            "ergebnis": "Termin auf 15.01.2027 verschoben",
            "quellen": [
                {
                    "url": "https://www.bundesbank.de/termin",
                    "titel": "Bundesbank",
                    "abgerufen_am": "2026-12-17T09:00:00+01:00",
                }
            ],
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.status == "verschoben"
    assert ergebnis.ergebnis == "Termin auf 15.01.2027 verschoben"
    assert ergebnis.quellen[0].url == "https://www.bundesbank.de/termin"
    assert ergebnis.konfidenz == "hoch"


def test_t41_abgesagt_bleibt_eigener_status():
    ergebnis = normalisiere_rechercheergebnis(
        "t-4",
        {
            "status": "abgesagt",
            "ergebnis": "Termin abgesagt",
            "quellen": [
                {
                    "url": "https://www.dpa.com/de/termin",
                    "titel": "dpa",
                    "abgerufen_am": "2026-12-17T09:00:00+01:00",
                }
            ],
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.status == "abgesagt"
    assert ergebnis.ergebnis == "Termin abgesagt"
    assert ergebnis.quellen[0].url == "https://www.dpa.com/de/termin"
    assert ergebnis.konfidenz == "mittel"


def test_t42_kein_ergebnis_bleibt_eigener_status():
    ergebnis = normalisiere_rechercheergebnis(
        "t-5",
        {
            "status": "kein_ergebnis",
            "ergebnis": "Sitzung endete ohne Beschluss",
            "quellen": [
                {
                    "url": "https://www.bundesregierung.de/termin",
                    "titel": "Bundesregierung",
                    "abgerufen_am": "2026-12-17T09:00:00+01:00",
                }
            ],
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.status == "kein_ergebnis"
    assert ergebnis.ergebnis == "Sitzung endete ohne Beschluss"
    assert ergebnis.quellen[0].url == "https://www.bundesregierung.de/termin"
    assert ergebnis.konfidenz == "hoch"


def test_t43_nicht_gefunden_ist_quellen_und_ergebnislos():
    ergebnis = normalisiere_rechercheergebnis(
        "t-6",
        {
            "status": "nicht_gefunden",
            "ergebnis": "erfundener Text",
            "quellen": [
                {
                    "url": "https://www.destatis.de/x",
                    "titel": "Destatis",
                    "abgerufen_am": "2026-12-17T09:00:00+01:00",
                }
            ],
            "hinweis": "Termin lag in der Zukunft",
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.ergebnis == ""
    assert ergebnis.quellen == ()
    assert ergebnis.konfidenz == "niedrig"
    assert ergebnis.hinweis == "Termin lag in der Zukunft"


def test_t44_quellenpflicht_ohne_gueltige_quelle_wird_nicht_gefunden():
    raws = [
        {
            "status": "veroeffentlicht",
            "ergebnis": "Erfundenes Ergebnis",
            "quellen": [],
        },
        {
            "status": "veroeffentlicht",
            "ergebnis": "Erfundenes Ergebnis",
            "quellen": [
                {"url": "javascript:alert(1)", "titel": "X"},
                {"url": "relativ/pfad", "titel": "Y"},
            ],
        },
        {
            "status": "veroeffentlicht",
            "ergebnis": "Erfundenes Ergebnis",
            "quellen": "https://www.destatis.de/x",
        },
    ]

    for rohdaten in raws:
        ergebnis = normalisiere_rechercheergebnis("t-7", rohdaten, uhr=FIXE_UHR)
        assert ergebnis.status == "nicht_gefunden"
        assert ergebnis.ergebnis == ""
        assert ergebnis.quellen == ()
        assert ergebnis.konfidenz == "niedrig"
        assert ergebnis.hinweis
        assert "Quelle" in ergebnis.hinweis


def test_t45_leerer_ergebnistext_ist_keine_zulaessige_aussage():
    ergebnis = normalisiere_rechercheergebnis(
        "t-7",
        {
            "status": "veroeffentlicht",
            "ergebnis": "   ",
            "quellen": [
                {"url": "https://www.destatis.de/x", "titel": "Destatis"}
            ],
        },
        uhr=FIXE_UHR,
    )

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.ergebnis == ""
    assert ergebnis.quellen == ()
    assert ergebnis.konfidenz == "niedrig"
    assert ergebnis.hinweis
    assert "Ergebnis" in ergebnis.hinweis


def test_t46_fehlender_oder_unbekannter_status_wird_nicht_erfunden():
    quelle = {"url": "https://www.destatis.de/x", "titel": "Destatis"}
    raws = [
        {"ergebnis": "Text", "quellen": [quelle]},
        {"status": "spekuliert", "ergebnis": "Text", "quellen": [quelle]},
    ]

    for rohdaten in raws:
        ergebnis = normalisiere_rechercheergebnis("t-8", rohdaten, uhr=FIXE_UHR)
        assert ergebnis.status == "nicht_gefunden"
        assert ergebnis.ergebnis == ""
        assert ergebnis.quellen == ()
        assert ergebnis.konfidenz == "niedrig"
        assert ergebnis.hinweis


def test_t47_agenten_json_wird_robust_geparst():
    gueltiges_raw = {
        "status": "veroeffentlicht",
        "ergebnis": "Jahreszahlen veröffentlicht",
        "quellen": [
            {"url": "https://www.destatis.de/presse", "titel": "Destatis"}
        ],
    }

    ergebnis = normalisiere_rechercheergebnis(
        "t-9", json.dumps(gueltiges_raw), uhr=FIXE_UHR
    )
    assert ergebnis.status == "veroeffentlicht"
    assert ergebnis.ergebnis == "Jahreszahlen veröffentlicht"
    assert ergebnis.quellen[0].url == "https://www.destatis.de/presse"

    for rohdaten in ("kein json", "", "[]", None, []):
        ungueltig = normalisiere_rechercheergebnis(
            "t-9", rohdaten, uhr=FIXE_UHR
        )
        assert ungueltig.status == "nicht_gefunden"
        assert ungueltig.ergebnis == ""
        assert ungueltig.quellen == ()
        assert ungueltig.konfidenz == "niedrig"
        assert ungueltig.hinweis


def test_t48_quellen_normalisierung_url_titel_zeitpunkt_dedup():
    ergebnis = normalisiere_rechercheergebnis(
        "t-10",
        {
            "status": "veroeffentlicht",
            "ergebnis": "Quartalszahlen veröffentlicht",
            "quellen": [
                {
                    "url": "https://www.reuters.com/markets/a",
                    "titel": "   ",
                    "abgerufen_am": "2026-12-16T18:00:00+01:00",
                },
                {
                    "url": "https://www.reuters.com/markets/a",
                    "titel": "Reuters Duplikat",
                },
                {"url": "javascript:alert(1)", "titel": "Kaputt"},
                {"url": "/relativ", "titel": "Kaputt"},
                {
                    "url": "https://www.destatis.de/presse",
                    "titel": "Destatis",
                    "abgerufen_am": "gestern",
                },
            ],
        },
        uhr=FIXE_UHR,
    )

    assert len(ergebnis.quellen) == 2
    nach_url = {quelle.url: quelle for quelle in ergebnis.quellen}
    assert set(nach_url) == {
        "https://www.reuters.com/markets/a",
        "https://www.destatis.de/presse",
    }
    reuters = nach_url["https://www.reuters.com/markets/a"]
    assert reuters.titel == "reuters.com"
    assert reuters.abgerufen_am == "2026-12-16T18:00:00+01:00"
    destatis = nach_url["https://www.destatis.de/presse"]
    assert destatis.abgerufen_am == FIXE_ZEIT_ISO
    assert ergebnis.konfidenz == "hoch"


def test_t49_status_normalisierung_schreibvarianten_und_alias():
    quelle = [{"url": "https://www.destatis.de/x", "titel": "Destatis"}]

    for roh_status in (" Veröffentlicht ", "VERÖFFENTLICHT"):
        ergebnis = normalisiere_rechercheergebnis(
            "t-11",
            {"status": roh_status, "ergebnis": "Text", "quellen": quelle},
            uhr=FIXE_UHR,
        )
        assert ergebnis.status == "veroeffentlicht"

    entschieden = normalisiere_rechercheergebnis(
        "t-11",
        {"status": "Entschieden", "ergebnis": "Text", "quellen": quelle},
        uhr=FIXE_UHR,
    )
    assert entschieden.status == "entschieden"

    unbekannt = normalisiere_rechercheergebnis(
        "t-11",
        {"status": "irgendwas", "ergebnis": "Text", "quellen": quelle},
        uhr=FIXE_UHR,
    )
    assert unbekannt.status == "nicht_gefunden"
    assert unbekannt.hinweis


def test_t50_quellenklassifikation_offiziell_agentur_sonstige():
    assert (
        klassifiziere_quelle("https://www.destatis.de/DE/presse")
        == "offiziell"
    )
    assert klassifiziere_quelle("https://www.ecb.europa.eu/press") == "offiziell"
    assert klassifiziere_quelle("https://www.sec.gov/news") == "offiziell"
    assert klassifiziere_quelle("https://WWW.ECB.EUROPA.EU/x") == "offiziell"
    assert (
        klassifiziere_quelle(
            "https://amt.example.test/x",
            offizielle_domains={"amt.example.test"},
        )
        == "offiziell"
    )
    assert (
        klassifiziere_quelle("https://de.reuters.com/markets") == "agentur"
    )
    assert klassifiziere_quelle("https://www.dpa.com/de") == "agentur"
    assert klassifiziere_quelle("https://WWW.REUTERS.COM/x") == "agentur"
    assert (
        klassifiziere_quelle("https://blog.example.test/x") == "sonstige"
    )

    offiziell = quellen_prioritaet("https://www.destatis.de/DE/presse")
    agentur = quellen_prioritaet("https://de.reuters.com/markets")
    sonstige = quellen_prioritaet("https://blog.example.test/x")
    assert (offiziell, agentur, sonstige) == (0, 1, 2)
    assert offiziell < agentur < sonstige


def test_t51_quellen_werden_nach_prioritaet_sortiert_und_stabil_gehalten():
    rohdaten = {
        "status": "veroeffentlicht",
        "ergebnis": "Ergebnis",
        "quellen": [
            {
                "url": "https://blog.example.test/a",
                "titel": "Blog",
                "abgerufen_am": "2026-12-17T09:00:00+01:00",
            },
            {
                "url": "https://www.reuters.com/b",
                "titel": "Reuters",
                "abgerufen_am": "2026-12-17T09:00:00+01:00",
            },
            {
                "url": "https://www.destatis.de/c",
                "titel": "Destatis",
                "abgerufen_am": "2026-12-17T09:00:00+01:00",
            },
        ],
    }

    erster = normalisiere_rechercheergebnis("t-12", rohdaten, uhr=FIXE_UHR)
    zweiter = normalisiere_rechercheergebnis("t-12", rohdaten, uhr=FIXE_UHR)

    urls = [quelle.url for quelle in erster.quellen]
    assert urls == [
        "https://www.destatis.de/c",
        "https://www.reuters.com/b",
        "https://blog.example.test/a",
    ]
    assert [quelle.url for quelle in zweiter.quellen] == urls


def test_t52_konfidenzregeln():
    offiziell = Quelle(
        url="https://www.destatis.de/a",
        titel="Destatis",
        abgerufen_am=FIXE_ZEIT_ISO,
    )
    reuters = Quelle(
        url="https://www.reuters.com/b",
        titel="Reuters",
        abgerufen_am=FIXE_ZEIT_ISO,
    )
    blog_a = Quelle(
        url="https://blog.example.test/a",
        titel="Blog A",
        abgerufen_am=FIXE_ZEIT_ISO,
    )
    blog_b = Quelle(
        url="https://blog.example.test/b",
        titel="Blog B",
        abgerufen_am=FIXE_ZEIT_ISO,
    )

    assert bestimme_konfidenz((offiziell,)) == "hoch"
    assert bestimme_konfidenz((reuters,)) == "mittel"
    assert bestimme_konfidenz((blog_a, blog_b)) == "mittel"
    assert bestimme_konfidenz((blog_a,)) == "niedrig"
    assert bestimme_konfidenz((offiziell, blog_a)) == "hoch"
    assert bestimme_konfidenz(()) == "niedrig"


def test_t53_agenten_konfidenz_wird_nicht_uebernommen():
    offiziell = normalisiere_rechercheergebnis(
        "t-13",
        {
            "status": "veroeffentlicht",
            "ergebnis": "Ergebnis",
            "quellen": [
                {"url": "https://www.destatis.de/x", "titel": "Destatis"}
            ],
            "konfidenz": "niedrig",
        },
        uhr=FIXE_UHR,
    )
    assert offiziell.konfidenz == "hoch"

    nicht_gefunden = normalisiere_rechercheergebnis(
        "t-14",
        {
            "status": "nicht_gefunden",
            "ergebnis": "",
            "quellen": [],
            "konfidenz": "hoch",
        },
        uhr=FIXE_UHR,
    )
    assert nicht_gefunden.konfidenz == "niedrig"

    ungueltig = normalisiere_rechercheergebnis(
        "t-13",
        {
            "status": "veroeffentlicht",
            "ergebnis": "Ergebnis",
            "quellen": [
                {"url": "https://www.destatis.de/x", "titel": "Destatis"}
            ],
            "konfidenz": "sehr_hoch",
        },
        uhr=FIXE_UHR,
    )
    assert ungueltig.konfidenz == "hoch"


def _termin(termin_id: str) -> SimpleNamespace:
    return SimpleNamespace(
        termin_id=termin_id,
        termin_datum="2026-12-17",
        kategorie="unternehmen",
        uhrzeit="08:00",
        land="DEU",
        subjekt="Beispiel AG",
        beschreibung="Jahreszahlen",
        quelle_url="https://example.test/artikel",
        bezugsdatum="2026-12-16",
    )


def test_t54_auftrag_aus_termin_unterstuetzt_a2_termin_per_duck_typing():
    termin = SimpleNamespace(
        termin_id="t-1",
        termin_datum="2026-12-17",
        kategorie="unternehmen",
        uhrzeit="08:00",
        land="DEU",
        subjekt="Beispiel AG",
        beschreibung="Jahreszahlen",
        quelle_url="https://example.test/artikel",
        bezugsdatum="2026-12-16",
    )

    auftrag = auftrag_aus_termin(termin)

    assert auftrag == RechercheAuftrag(
        termin_id="t-1",
        termin_datum="2026-12-17",
        kategorie="unternehmen",
        uhrzeit="08:00",
        land="DEU",
        subjekt="Beispiel AG",
        beschreibung="Jahreszahlen",
        quelle_url="https://example.test/artikel",
        bezugsdatum="2026-12-16",
    )

    auftrag_mapping = auftrag_aus_termin(
        {"termin_id": "t-2", "subjekt": "Nur Pflichtfelder"}
    )
    assert auftrag_mapping.termin_id == "t-2"
    assert auftrag_mapping.subjekt == "Nur Pflichtfelder"
    assert auftrag_mapping.termin_datum == ""
    assert auftrag_mapping.kategorie == ""
    assert auftrag_mapping.uhrzeit is None
    assert auftrag_mapping.land is None
    assert auftrag_mapping.beschreibung == ""
    assert auftrag_mapping.quelle_url is None
    assert auftrag_mapping.bezugsdatum is None

    with pytest.raises(ValueError) as fehler:
        auftrag_aus_termin(SimpleNamespace(subjekt="Ohne Kennung"))
    assert "termin_id" in str(fehler.value)


def test_t55_recherchiere_termin_ruft_mock_runner_und_normalisiert():
    aufrufe: list[RechercheAuftrag] = []

    def runner(auftrag: RechercheAuftrag) -> object:
        aufrufe.append(auftrag)
        return {
            "termin_id": "falsch",
            "status": "veroeffentlicht",
            "ergebnis": "Ergebnis",
            "quellen": [
                {"url": "https://www.destatis.de/x", "titel": "Destatis"}
            ],
        }

    ergebnis = recherchiere_termin(_termin("t-55"), runner, uhr=FIXE_UHR)

    assert len(aufrufe) == 1
    assert aufrufe[0].termin_id == "t-55"
    assert aufrufe[0].subjekt == "Beispiel AG"
    assert aufrufe[0].beschreibung == "Jahreszahlen"
    assert ergebnis.termin_id == "t-55"
    assert ergebnis.status == "veroeffentlicht"
    assert ergebnis.ergebnis == "Ergebnis"
    assert ergebnis.konfidenz == "hoch"
    assert ergebnis.quellen[0].abgerufen_am == FIXE_ZEIT_ISO


def test_t56_runner_ausnahme_fuehrt_zu_nicht_gefunden_statt_absturz():
    aufrufe: list[RechercheAuftrag] = []

    def runner(auftrag: RechercheAuftrag) -> object:
        aufrufe.append(auftrag)
        raise TimeoutError("Zeitüberschreitung")

    ergebnis = recherchiere_termin(_termin("t-56"), runner, uhr=FIXE_UHR)

    assert len(aufrufe) == 1
    assert ergebnis.termin_id == "t-56"
    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.ergebnis == ""
    assert ergebnis.quellen == ()
    assert ergebnis.konfidenz == "niedrig"
    assert ergebnis.hinweis
    assert "fehlgeschlagen" in ergebnis.hinweis
    assert "Zeitüberschreitung" in ergebnis.hinweis


def test_t57_recherchiere_termine_verarbeitet_alle_und_zaehlt_korrekt():
    termine = [_termin("t1"), _termin("t2"), _termin("t3"), _termin("t4")]
    aufrufe: list[str] = []

    def runner(auftrag: RechercheAuftrag) -> object:
        aufrufe.append(auftrag.termin_id)
        if auftrag.termin_id == "t1":
            return {
                "status": "veroeffentlicht",
                "ergebnis": "Ergebnis t1",
                "quellen": [
                    {"url": "https://www.destatis.de/t1", "titel": "Destatis"}
                ],
            }
        if auftrag.termin_id == "t2":
            return {
                "status": "verschoben",
                "ergebnis": "Termin t2 verschoben",
                "quellen": [
                    {
                        "url": "https://www.bundesbank.de/t2",
                        "titel": "Bundesbank",
                    }
                ],
            }
        if auftrag.termin_id == "t3":
            raise RuntimeError("kaputt")
        return {"status": "nicht_gefunden", "ergebnis": "", "quellen": []}

    lauf = recherchiere_termine(termine, runner, uhr=FIXE_UHR)

    assert isinstance(lauf, RechercheLaufErgebnis)
    assert [ergebnis.termin_id for ergebnis in lauf.ergebnisse] == [
        "t1",
        "t2",
        "t3",
        "t4",
    ]
    assert [ergebnis.status for ergebnis in lauf.ergebnisse] == [
        "veroeffentlicht",
        "verschoben",
        "nicht_gefunden",
        "nicht_gefunden",
    ]
    assert lauf.recherchiert == 2
    assert lauf.nicht_gefunden == 2
    assert aufrufe == ["t1", "t2", "t3", "t4"]


def _ergebnis(termin_id: str, status: str) -> RechercheErgebnis:
    """Testdaten für die Zähllogik ohne Quellenpflicht-Invariante.

    Quellen und Konfidenz sind hier bewusst vereinfacht; die Tests T59/T60
    prüfen ausschließlich Setzen und Persistieren der Zähler.
    """

    return RechercheErgebnis(
        termin_id=termin_id,
        status=status,
        ergebnis="Ergebnis" if status != "nicht_gefunden" else "",
        quellen=(),
        konfidenz="niedrig",
    )


def test_t59_aktualisiere_laufbericht_setzt_zaehler_und_persistiert(tmp_path):
    lauf = RechercheLaufErgebnis(
        ergebnisse=(
            _ergebnis("t1", "veroeffentlicht"),
            _ergebnis("t2", "verschoben"),
            _ergebnis("t3", "nicht_gefunden"),
        )
    )
    bericht = Laufbericht(
        lauf_id="l-1",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="erfolg",
    )
    ziel = tmp_path / "lauf.json"

    zurueck = lauf.aktualisiere_laufbericht(bericht)
    schreibe_laufbericht(ziel, bericht)

    assert zurueck is bericht
    assert bericht.recherchiert == 2
    assert bericht.nicht_gefunden == 1
    assert bericht.status == "erfolg"
    assert bericht.datum == "2026-12-16"
    assert bericht.lauf_id == "l-1"
    daten = json.loads(ziel.read_bytes().decode("utf-8"))
    assert daten["recherchiert"] == 2
    assert daten["nicht_gefunden"] == 1


def test_t60_aktualisierung_ist_idempotent_und_leere_laeufe_setzen_0_0():
    lauf = RechercheLaufErgebnis(
        ergebnisse=(
            _ergebnis("t1", "veroeffentlicht"),
            _ergebnis("t2", "verschoben"),
            _ergebnis("t3", "nicht_gefunden"),
        )
    )
    bericht = Laufbericht(
        lauf_id="l-1",
        datum="2026-12-16",
        quelle="boerse-stuttgart",
        status="erfolg",
    )

    lauf.aktualisiere_laufbericht(bericht)
    lauf.aktualisiere_laufbericht(bericht)
    assert bericht.recherchiert == 2
    assert bericht.nicht_gefunden == 1

    leer = RechercheLaufErgebnis(ergebnisse=())
    leer.aktualisiere_laufbericht(bericht)
    assert bericht.recherchiert == 0
    assert bericht.nicht_gefunden == 0

    aufrufe: list[RechercheAuftrag] = []

    def spy_runner(auftrag: RechercheAuftrag) -> object:
        aufrufe.append(auftrag)
        return {"status": "nicht_gefunden", "ergebnis": "", "quellen": []}

    leerer_lauf = recherchiere_termine([], spy_runner, uhr=FIXE_UHR)
    assert leerer_lauf.ergebnisse == ()
    assert leerer_lauf.recherchiert == 0
    assert leerer_lauf.nicht_gefunden == 0
    assert aufrufe == []


def test_t61_malformed_url_struktur_wird_verworfen_ohne_ausnahme():
    assert klassifiziere_quelle("http://[::1") == "sonstige"
    assert quellen_prioritaet("http://[::1") == 2

    ergebnis = normalisiere_rechercheergebnis(
        "t-61",
        {
            "status": "veroeffentlicht",
            "ergebnis": "Ergebnis",
            "quellen": [
                {"url": "http://[::1", "titel": "Kaputt"},
                {"url": "https://www.destatis.de/x", "titel": "Destatis"},
            ],
        },
        uhr=FIXE_UHR,
    )
    assert ergebnis.status == "veroeffentlicht"
    assert len(ergebnis.quellen) == 1
    assert ergebnis.quellen[0].url == "https://www.destatis.de/x"

    nur_kaputt = normalisiere_rechercheergebnis(
        "t-61",
        {
            "status": "veroeffentlicht",
            "ergebnis": "Ergebnis",
            "quellen": [{"url": "http://[::1", "titel": "Kaputt"}],
        },
        uhr=FIXE_UHR,
    )
    assert nur_kaputt.status == "nicht_gefunden"
    assert nur_kaputt.ergebnis == ""
    assert nur_kaputt.quellen == ()
    assert nur_kaputt.konfidenz == "niedrig"
    assert nur_kaputt.hinweis


def test_t62_recherchiere_termine_bricht_bei_fehlender_termin_id_nicht_ab():
    termine = [
        _termin("t1"),
        {"subjekt": "Ohne Kennung"},
        _termin("t3"),
    ]
    aufrufe: list[str] = []

    def runner(auftrag: RechercheAuftrag) -> object:
        aufrufe.append(auftrag.termin_id)
        if auftrag.termin_id == "t1":
            return {
                "status": "veroeffentlicht",
                "ergebnis": "Ergebnis t1",
                "quellen": [
                    {"url": "https://www.destatis.de/t1", "titel": "Destatis"}
                ],
            }
        return {"status": "nicht_gefunden", "ergebnis": "", "quellen": []}

    lauf = recherchiere_termine(termine, runner, uhr=FIXE_UHR)

    assert [ergebnis.status for ergebnis in lauf.ergebnisse] == [
        "veroeffentlicht",
        "nicht_gefunden",
        "nicht_gefunden",
    ]
    fehlerhaft = lauf.ergebnisse[1]
    assert fehlerhaft.termin_id == "unbekannt"
    assert fehlerhaft.ergebnis == ""
    assert fehlerhaft.quellen == ()
    assert fehlerhaft.konfidenz == "niedrig"
    assert fehlerhaft.hinweis
    assert "termin_id" in fehlerhaft.hinweis
    assert lauf.recherchiert == 1
    assert lauf.nicht_gefunden == 2
    assert aufrufe == ["t1", "t3"]


def test_t63_zeitvalidierung_akzeptiert_iso_ohne_zeitzone():
    ergebnis = normalisiere_rechercheergebnis(
        "t-63",
        {
            "status": "veroeffentlicht",
            "ergebnis": "Ergebnis",
            "quellen": [
                {
                    "url": "https://www.destatis.de/a",
                    "titel": "Destatis",
                    "abgerufen_am": "2026-12-17T10:30:00",
                },
                {
                    "url": "https://www.destatis.de/b",
                    "titel": "Destatis",
                    "abgerufen_am": "2026-12-17",
                },
            ],
        },
        uhr=FIXE_UHR,
    )

    nach_url = {quelle.url: quelle for quelle in ergebnis.quellen}
    assert (
        nach_url["https://www.destatis.de/a"].abgerufen_am
        == "2026-12-17T10:30:00"
    )
    assert nach_url["https://www.destatis.de/b"].abgerufen_am == "2026-12-17"
