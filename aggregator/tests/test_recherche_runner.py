"""Tests für den gebündelten Internet-Recherche-Runner (A11)."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from aggregator.recherche import RechercheAuftrag
from aggregator.recherche_runner import (
    AgentenErgebnis,
    _standard_artikel_lader,
    recherchiere_gebuendelt,
)

BEZUG = "2026-12-16"
AGENT_DATEI = (
    Path(__file__).resolve().parents[2]
    / ".opencode"
    / "agents"
    / "rechercheur.md"
)


def _auftrag(termin_id: str, bezugsdatum: str = BEZUG) -> RechercheAuftrag:
    return RechercheAuftrag(
        termin_id=termin_id,
        termin_datum="2026-12-17",
        kategorie="konjunktur",
        uhrzeit="14:00",
        land="DE",
        subjekt="Verbraucherpreise",
        beschreibung="Veröffentlichung der Verbraucherpreise",
        bezugsdatum=bezugsdatum,
    )


class FakeAgentRunner:
    """Schreibt eine vorbereitete Ergebnisdatei, ohne Netz aufzurufen."""

    def __init__(
        self,
        antwort=None,
        *,
        fehler=None,
        rueckgabe=None,
        mtime_delta=2.0,
        fehler_nach_schreiben=None,
    ):
        self.antwort = antwort
        self.fehler = fehler
        self.rueckgabe = rueckgabe
        self.mtime_delta = mtime_delta
        self.fehler_nach_schreiben = fehler_nach_schreiben
        self.aufrufe: list[dict] = []

    def __call__(self, befehl, *, cwd, timeout_sekunden):
        self.aufrufe.append(
            {
                "befehl": list(befehl),
                "cwd": Path(cwd),
                "timeout_sekunden": timeout_sekunden,
            }
        )
        if self.fehler is not None:
            raise self.fehler
        if self.antwort is None:
            return self.rueckgabe
        ziel = (
            Path(befehl[befehl.index("--file") + 1]).parent
            / "recherche_ergebnisse.json"
        )
        if isinstance(self.antwort, str):
            ziel.write_text(self.antwort, encoding="utf-8")
        else:
            ziel.write_text(
                json.dumps(self.antwort, ensure_ascii=False), encoding="utf-8"
            )
        zeit = time.time() + self.mtime_delta
        os.utime(ziel, (zeit, zeit))
        if self.fehler_nach_schreiben is not None:
            raise self.fehler_nach_schreiben
        return self.rueckgabe


def test_r1_gebuendelt_gefunden_und_nicht_gefunden(tmp_path):
    antwort = [
        {
            "termin_id": "t1",
            "status": "gefunden",
            "ergebnis": "Die Inflationsrate lag bei 3,2 %.",
            "quellen": ["https://www.destatis.de/presse/2026/inflation"],
            "hinweis": "dpa-AFX",
        },
        {
            "termin_id": "t2",
            "status": "nicht_gefunden",
            "ergebnis": "",
            "quellen": [],
            "hinweis": "Kein Treffer für Suchbegriff 'Q3 Zahlen'",
        },
    ]
    runner = FakeAgentRunner(antwort)

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1"), _auftrag("t2")],
        projekt_root=tmp_path,
        agent_runner=runner,
    )

    assert lauf.recherchiert == 1
    assert lauf.nicht_gefunden == 1
    assert [e.termin_id for e in lauf.ergebnisse] == ["t1", "t2"]
    erstes = lauf.ergebnisse[0]
    assert erstes.status == "veroeffentlicht"
    assert erstes.ergebnis == "Die Inflationsrate lag bei 3,2 %."
    assert len(erstes.quellen) == 1
    assert erstes.quellen[0].url == "https://www.destatis.de/presse/2026/inflation"
    assert erstes.konfidenz == "hoch"
    zweites = lauf.ergebnisse[1]
    assert zweites.status == "nicht_gefunden"
    assert zweites.ergebnis == ""
    assert zweites.quellen == ()
    assert zweites.hinweis and "Q3 Zahlen" in zweites.hinweis

    auftrag_pfad = tmp_path / "daten" / "laeufe" / BEZUG / "recherche_auftrag.json"
    assert auftrag_pfad.is_file()
    daten = json.loads(auftrag_pfad.read_text(encoding="utf-8"))
    assert daten["bezug"] == BEZUG
    assert [eintrag["termin_id"] for eintrag in daten["termine"]] == ["t1", "t2"]


@pytest.mark.parametrize(
    "antwort",
    [None, "{ kein gültiges JSON", '{"kein": "array"}'],
)
def test_r2_fehlende_oder_ungueltige_ergebnisdatei_fail_closed(tmp_path, antwort):
    lauf = recherchiere_gebuendelt(
        [_auftrag("t1"), _auftrag("t2")],
        projekt_root=tmp_path,
        agent_runner=FakeAgentRunner(antwort),
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 2
    for ergebnis in lauf.ergebnisse:
        assert ergebnis.status == "nicht_gefunden"
        assert ergebnis.ergebnis == ""
        assert ergebnis.quellen == ()
        assert ergebnis.hinweis


def test_r3_gefunden_ohne_quellen_wird_nicht_gefunden(tmp_path):
    antwort = [
        {"termin_id": "t1", "status": "gefunden", "ergebnis": "Zahl ohne Beleg", "quellen": []},
        {"termin_id": "t2", "status": "gefunden", "ergebnis": "Zahl ohne Beleg"},
        {
            "termin_id": "t3",
            "status": "gefunden",
            "ergebnis": "Zahl mit ungültiger Quelle",
            "quellen": ["keine-url"],
        },
    ]

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1"), _auftrag("t2"), _auftrag("t3")],
        projekt_root=tmp_path,
        agent_runner=FakeAgentRunner(antwort),
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 3
    for ergebnis in lauf.ergebnisse:
        assert ergebnis.status == "nicht_gefunden"
        assert ergebnis.quellen == ()
        assert ergebnis.hinweis


def test_r4_argv_enthaelt_modell_agent_und_auftragsdatei(tmp_path):
    runner = FakeAgentRunner([])

    recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=runner,
    )

    assert len(runner.aufrufe) == 1
    befehl = runner.aufrufe[0]["befehl"]
    assert befehl[:2] == ["opencode", "run"]
    assert "--standalone" in befehl
    assert befehl[befehl.index("--agent") + 1] == "rechercheur"
    assert befehl[befehl.index("--format") + 1] == "json"
    assert "--auto" in befehl
    assert befehl[befehl.index("--model") + 1] == "opencode-go/hy4-flash"
    auftrag_pfad = befehl[befehl.index("--file") + 1]
    assert Path(auftrag_pfad) == (
        tmp_path / "daten" / "laeufe" / BEZUG / "recherche_auftrag.json"
    )
    assert befehl[-1]
    assert "recherche_ergebnisse.json" in befehl[-1]
    assert runner.aufrufe[0]["cwd"] == tmp_path


@pytest.mark.parametrize(
    "fehler",
    [
        RuntimeError("Agent kaputt"),
        subprocess.TimeoutExpired(cmd="opencode", timeout=1),
        AgentenErgebnis(erfolg=False, fehler="Agentenfehler exit 1"),
    ],
)
def test_r5_agentenfehler_fail_closed(tmp_path, fehler):
    def agent_runner(befehl, *, cwd, timeout_sekunden):
        if isinstance(fehler, AgentenErgebnis):
            return fehler
        raise fehler

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent_runner,
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].hinweis


def test_r6_zielverzeichnis_ist_injizierbar(tmp_path):
    ziel = tmp_path / "eigenes-ziel"
    runner = FakeAgentRunner(
        [
            {
                "termin_id": "t1",
                "status": "gefunden",
                "ergebnis": "Ergebnis mit Beleg: 2,1 Prozent",
                "quellen": ["https://www.boerse-stuttgart.de/nachrichten"],
            }
        ]
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        ziel_verzeichnis=ziel,
        agent_runner=runner,
    )

    assert lauf.recherchiert == 1
    assert (ziel / "recherche_auftrag.json").is_file()
    assert runner.aufrufe[0]["befehl"][runner.aufrufe[0]["befehl"].index("--file") + 1] == str(
        ziel / "recherche_auftrag.json"
    )


def test_r7_agentendatei_rechercheur_fail_closed():
    assert AGENT_DATEI.is_file()
    teile = AGENT_DATEI.read_text(encoding="utf-8").split("---", 2)
    assert len(teile) == 3
    daten = yaml.safe_load(teile[1])
    assert isinstance(daten, dict)
    assert daten["mode"] == "subagent"
    assert daten["model"] == "opencode-go/hy4-flash"
    assert daten["description"]

    eintraege = {
        (eintrag["action"], eintrag["resource"], eintrag["effect"])
        for eintrag in daten["permissions"]
    }
    assert ("websearch", "*", "allow") in eintraege
    assert ("webfetch", "*", "allow") in eintraege
    assert ("edit", "daten/laeufe/**", "allow") in eintraege
    assert ("edit", "daten/roh/**", "allow") in eintraege
    assert ("edit", "**", "deny") in eintraege
    assert ("shell", "*", "deny") in eintraege
    assert ("shell", "git *", "deny") in eintraege
    assert ("subagent", "*", "deny") in eintraege

    body = teile[2]
    assert "recherche_ergebnisse.json" in body
    assert "site:boerse-stuttgart.de" in body
    assert "dpa-AFX" in body
    assert "Börse Stuttgart" in body
    assert "Nie Zahlen erfinden" in body
    assert "früh und vollständig" in body
    assert "`nicht_gefunden` ohne Quelle" in body
    assert "keine weitere Suche" in body
    assert "gesamten Artikel" in body
    assert "Vormonat/Vorjahr" in body
    assert "Keine generischen Stimmungsurteile" in body


EINTRAG_URL = (
    "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/verbraucherpreise"
)


def _auftrag_fuer(termin_id: str, subjekt: str) -> RechercheAuftrag:
    return RechercheAuftrag(
        termin_id=termin_id,
        termin_datum="2026-12-17",
        kategorie="konjunktur",
        uhrzeit="14:00",
        land="DE",
        subjekt=subjekt,
        beschreibung=f"Veröffentlichung zu {subjekt}",
        bezugsdatum=BEZUG,
    )


def _schreibe_eintraege(root: Path, eintraege: list[dict]) -> Path:
    pfad = root / "daten" / "roh" / BEZUG / "nachrichten_eintraege.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(eintraege, ensure_ascii=False), encoding="utf-8")
    return pfad


def _artikel_lader(text: str):
    def laden(url: str) -> str:
        del url
        return (
            "<html><body><article><h1>Verbraucherpreise</h1>"
            f"<p>{text}</p></article></body></html>"
        )

    return laden


LOKALER_TEXT = (
    "Die Verbraucherpreise stiegen im Dezember um 3,2 Prozent. "
    "Analysten erwarten eine moderate Entwicklung im kommenden Jahr."
)


def test_r8_lokaler_treffer_ohne_agentenaufruf(tmp_path):
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )
    agent = FakeAgentRunner([])

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(LOKALER_TEXT),
    )

    assert agent.aufrufe == []
    assert lauf.recherchiert == 1
    assert lauf.ergebnisse[0].status == "veroeffentlicht"
    assert "3,2 Prozent" in lauf.ergebnisse[0].ergebnis
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [EINTRAG_URL]


def test_r9_nur_unmatched_termine_gehen_an_den_agenten(tmp_path):
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )
    agent = FakeAgentRunner(
        [
            {
                "termin_id": "t2",
                "status": "gefunden",
                "ergebnis": "Industrieproduktion legte um 1,1 Prozent zu",
                "quellen": ["https://www.destatis.de/presse/2026"],
            }
        ]
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1"), _auftrag_fuer("t2", "Industrieproduktion")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(LOKALER_TEXT),
    )

    assert len(agent.aufrufe) == 1
    auftrag_pfad = (
        tmp_path / "daten" / "laeufe" / BEZUG / "recherche_auftrag.json"
    )
    auftrag = json.loads(auftrag_pfad.read_text(encoding="utf-8"))
    assert [eintrag["termin_id"] for eintrag in auftrag["termine"]] == ["t2"]
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [EINTRAG_URL]
    assert lauf.ergebnisse[1].ergebnis == (
        "Industrieproduktion legte um 1,1 Prozent zu"
    )


def test_r10_fehlende_eintraege_datei_geht_an_agent(tmp_path):
    assert not (
        tmp_path / "daten" / "roh" / BEZUG / "nachrichten_eintraege.json"
    ).exists()
    agent = FakeAgentRunner(
        [
            {
                "termin_id": "t1",
                "status": "gefunden",
                "ergebnis": "Extern recherchiert: +0,7 Prozent",
                "quellen": ["https://www.destatis.de/presse/2026"],
            }
        ]
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(LOKALER_TEXT),
    )

    assert len(agent.aufrufe) == 1
    assert lauf.ergebnisse[0].ergebnis == "Extern recherchiert: +0,7 Prozent"


def test_r11_lokaler_treffer_ohne_quelle_wird_nicht_uebernommen(tmp_path):
    _schreibe_eintraege(
        tmp_path,
        [
            {"titel": "Verbraucherpreise steigen im Dezember", "url": ""},
            {"titel": "Verbraucherpreise: weitere Meldung", "url": "/relativ"},
        ],
    )
    agent = FakeAgentRunner(
        [
            {
                "termin_id": "t1",
                "status": "gefunden",
                "ergebnis": "Extern mit Beleg: 3,2 Prozent",
                "quellen": ["https://www.destatis.de/presse/2026"],
            }
        ]
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(LOKALER_TEXT),
    )

    assert len(agent.aufrufe) == 1
    assert lauf.ergebnisse[0].ergebnis == "Extern mit Beleg: 3,2 Prozent"
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [
        "https://www.destatis.de/presse/2026"
    ]


EXIT1_ANTWORT = [
    {
        "termin_id": "t1",
        "status": "gefunden",
        "ergebnis": "Unitedhealth meldet Umsatz von 111,6 Milliarden Dollar",
        "quellen": [
            "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/uhg"
        ],
    }
]


def test_r12_exit1_mit_frischer_datei_uebernimmt_ergebnisse(tmp_path):
    agent = FakeAgentRunner(
        EXIT1_ANTWORT,
        rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)"),
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
    )

    assert len(agent.aufrufe) == 1
    assert lauf.recherchiert == 1
    assert lauf.nicht_gefunden == 0
    assert lauf.ergebnisse[0].status == "veroeffentlicht"
    assert lauf.ergebnisse[0].ergebnis == (
        "Unitedhealth meldet Umsatz von 111,6 Milliarden Dollar"
    )
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [
        "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/uhg"
    ]
    assert lauf.warnungen
    assert "exit 1" in lauf.warnungen[0]


@pytest.mark.parametrize("antwort,mtime_delta", [(None, 2.0), (EXIT1_ANTWORT, -100.0)])
def test_r13_exit1_ohne_frische_datei_bleibt_fail_closed(
    tmp_path, antwort, mtime_delta
):
    agent = FakeAgentRunner(
        antwort,
        rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)"),
        mtime_delta=mtime_delta,
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].status == "nicht_gefunden"
    assert lauf.ergebnisse[0].quellen == ()
    assert lauf.ergebnisse[0].hinweis
    assert lauf.warnungen


def test_r14_standard_artikel_lader_nutzt_moli_nicht_urllib(
    tmp_path, monkeypatch
):
    def verbotener_aufruf(*args, **kwargs):
        raise AssertionError("urllib darf nicht für Artikel verwendet werden")

    monkeypatch.setattr(urllib.request, "urlopen", verbotener_aufruf)

    class FakeMoli:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def lade(self, url):
            return SimpleNamespace(
                url=url,
                html="<html><body><article><p>Moli-Artikeltext</p></article></body></html>",
                status_code=200,
                abgerufen_am=None,
            )

        def schliesse(self):
            pass

    html = _standard_artikel_lader(
        "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/x",
        projekt_root=tmp_path,
        browser_fabrik=FakeMoli,
    )

    assert html and "Moli-Artikeltext" in html


@pytest.mark.parametrize(
    "fehler",
    [
        subprocess.TimeoutExpired(cmd="opencode", timeout=1),
        RuntimeError("Agent runner kaputt"),
    ],
)
def test_r15_exception_nach_schreiben_mit_frischer_datei(tmp_path, fehler):
    agent = FakeAgentRunner(EXIT1_ANTWORT, fehler_nach_schreiben=fehler)

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
    )

    assert lauf.recherchiert == 1
    assert lauf.ergebnisse[0].ergebnis == EXIT1_ANTWORT[0]["ergebnis"]
    assert lauf.warnungen
    assert "Agentenfehler" in lauf.warnungen[0]


def test_r16_ungueltiges_json_mit_exit1_fail_closed(tmp_path):
    agent = FakeAgentRunner(
        "{kein json",
        rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)"),
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].status == "nicht_gefunden"
    assert lauf.ergebnisse[0].quellen == ()
    assert lauf.warnungen


@pytest.mark.parametrize(
    "status_code,html,erwartet",
    [
        (
            403,
            "<html><body><article><p>Zahlen</p></article></body></html>",
            None,
        ),
        (
            200,
            "<html><head><title>Just a moment...</title></head>"
            "<body><article><p>Zahlen</p></article></body></html>",
            None,
        ),
        (
            200,
            "<html><body><article><p>Guter Artikeltext</p></article></body></html>",
            "Guter Artikeltext",
        ),
    ],
)
def test_r17_lader_erkennt_blockade_und_nicht_2xx(
    tmp_path, status_code, html, erwartet
):
    class FakeMoli:
        def __init__(self, **kwargs):
            pass

        def lade(self, url):
            return SimpleNamespace(
                url=url,
                html=html,
                status_code=status_code,
                abgerufen_am=None,
            )

        def schliesse(self):
            pass

    geladen = _standard_artikel_lader(
        "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/x",
        projekt_root=tmp_path,
        browser_fabrik=FakeMoli,
    )

    if erwartet is None:
        assert geladen is None
    else:
        assert geladen and erwartet in geladen


@pytest.mark.parametrize(
    "datum,erwartet_lokal",
    [("2026-12-16", True), ("2026-12-17", False)],
)
def test_r18_datums_plausibilisierung_im_lokalen_match(
    tmp_path, datum, erwartet_lokal
):
    html = (
        f'<article><time datetime="{datum}T08:00:00">{datum}</time>'
        "<h1>Verbraucherpreise</h1>"
        "<p>Die Verbraucherpreise stiegen um 3,2 Prozent.</p></article>"
    )
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )
    agent = FakeAgentRunner(
        [
            {
                "termin_id": "t1",
                "status": "gefunden",
                "ergebnis": "Extern recherchiert: +0,7 Prozent",
                "quellen": ["https://www.destatis.de/presse/2026"],
            }
        ]
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(html),
    )

    if erwartet_lokal:
        assert agent.aufrufe == []
        assert "3,2 Prozent" in lauf.ergebnisse[0].ergebnis
    else:
        assert len(agent.aufrufe) == 1
        assert lauf.ergebnisse[0].ergebnis == "Extern recherchiert: +0,7 Prozent"


def test_r19_warnungen_nur_bei_bedarf_persistiert(tmp_path):
    agent = FakeAgentRunner(
        EXIT1_ANTWORT,
        rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)"),
    )
    recherchiere_gebuendelt(
        [_auftrag("t1")], projekt_root=tmp_path, agent_runner=agent
    )

    pfad = tmp_path / "daten" / "laeufe" / BEZUG / "recherche_warnungen.json"
    assert pfad.is_file()
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert daten["bezug"] == BEZUG
    assert daten["warnungen"]
    assert "exit 1" in daten["warnungen"][0]

    erfolg_root = tmp_path / "erfolg"
    recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=erfolg_root,
        agent_runner=FakeAgentRunner(EXIT1_ANTWORT),
    )
    assert not (
        erfolg_root
        / "daten"
        / "laeufe"
        / BEZUG
        / "recherche_warnungen.json"
    ).exists()


def test_r20_zahl_im_dritten_absatz_jenseits_600_zeichen(tmp_path):
    text = (
        "Die Gesellschaft hat am Mittwoch ihre Zahlen für das vergangene "
        "Geschäftsjahr vorgelegt und die Entwicklung ausführlich erläutert. " * 12
        + "Der Umsatz stieg im Geschäftsjahr um 12,4 Prozent auf 1,8 Milliarden Euro. "
        + "Die operative Marge erreichte 8,2 Prozent."
    )
    assert len(text) > 600
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )
    agent = FakeAgentRunner([])

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(text),
    )

    assert agent.aufrufe == []
    assert lauf.recherchiert == 1
    ergebnis = lauf.ergebnisse[0].ergebnis
    assert "12,4 Prozent" in ergebnis
    assert "1,8 Milliarden Euro" in ergebnis
    assert "8,2 Prozent" in ergebnis


@pytest.mark.parametrize(
    "text",
    [
        "Das Unternehmen meldet einen positiven Trend. Die Nachfrage hat "
        "deutlich angezogen und die Produktion läuft auf Hochtouren.",
        "Verbraucherpreise steigen kräftig",
    ],
)
def test_r21_artikel_ohne_zahlen_wird_nicht_gefunden(tmp_path, text):
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )
    agent = FakeAgentRunner([])

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(text),
    )

    assert agent.aufrufe == []
    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].ergebnis == ""
    assert lauf.ergebnisse[0].quellen == ()
    hinweis = lauf.ergebnisse[0].hinweis or ""
    assert "Verbraucherpreise" in hinweis
    assert "Zahlen" in hinweis


BOILERPLATE_ARTIKEL = (
    "Der Absatz stieg im ersten Quartal um 12,4 Prozent auf 1,8 Milliarden Euro. "
    "Die Marge lag bei 8,2 Prozent. "
    "Weitere relevante Nachrichten: Konkurrent B meldet 44,4 Prozent mehr. "
    "Wertpapiere im Kontext: Aktie C plus 99,9 Prozent. "
    "Aktuelle Videos: 30:15 Marktcheck, 55:46 Spezial."
)


def test_r22_boilerplate_wird_abgeschnitten_zahlen_bleiben(tmp_path):
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )
    agent = FakeAgentRunner([])

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(BOILERPLATE_ARTIKEL),
    )

    assert agent.aufrufe == []
    assert lauf.recherchiert == 1
    ergebnis = lauf.ergebnisse[0].ergebnis
    assert "12,4 Prozent" in ergebnis
    assert "1,8 Milliarden Euro" in ergebnis
    assert "8,2 Prozent" in ergebnis
    for boilerplate in (
        "Weitere relevante Nachrichten",
        "Wertpapiere im Kontext",
        "Aktuelle Videos",
        "44,4 Prozent",
        "99,9 Prozent",
    ):
        assert boilerplate not in ergebnis


def test_r23_keine_video_dauerzeilen_und_autorenkuerzel(tmp_path):
    text = (
        "Der Dienstleistungsindex legte um 1,1 Prozent zu /stw/mis/lew/jha/. "
        "Aktuelle Videos: 30:15 Marktcheck mit 55,5 Prozent, 55:46 Spezial."
    )
    _schreibe_eintraege(
        tmp_path,
        [{"titel": "Verbraucherpreise steigen im Dezember", "url": EINTRAG_URL}],
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=FakeAgentRunner([]),
        artikel_lader=_artikel_lader(text),
    )

    ergebnis = lauf.ergebnisse[0].ergebnis
    assert "1,1 Prozent" in ergebnis
    for unerwuenscht in ("30:15", "55:46", "55,5 Prozent", "Marktcheck", "/stw/", "/jha/"):
        assert unerwuenscht not in ergebnis


@pytest.mark.parametrize("im_titel", [True, False])
def test_r24_tagesvorschau_selbstreferenz_wird_nicht_uebernommen(
    tmp_path, im_titel
):
    self_ref = "17.12.2026 / 05:11:04 TAGESVORSCHAU/Donnerstag Verbraucherpreise"
    titel = self_ref if im_titel else "Verbraucherpreise steigen im Dezember"
    text = self_ref if not im_titel else "Die Verbraucherpreise stiegen um 3,2 Prozent."
    _schreibe_eintraege(
        tmp_path, [{"titel": titel, "url": EINTRAG_URL}]
    )
    agent = FakeAgentRunner([])

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=agent,
        artikel_lader=_artikel_lader(text),
    )

    assert agent.aufrufe == []
    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].status == "nicht_gefunden"
    assert lauf.ergebnisse[0].ergebnis == ""
    assert lauf.ergebnisse[0].quellen == ()
    assert "TAGESVORSCHAU" in (lauf.ergebnisse[0].hinweis or "")


CACHE_URL = "https://www.destatis.de/presse/2026/pmi"
CACHE_EINTRAG = {
    "termin_id": "t1",
    "status": "gefunden",
    "ergebnis": "Der PMI lag bei 53,0 Punkten und damit über der Wachstumsschwelle.",
    "quellen": [CACHE_URL],
    "hinweis": "aus früherem Lauf",
}


def _schreibe_cache(root: Path, eintraege: list[dict], bezug: str = BEZUG) -> Path:
    pfad = root / "daten" / "laeufe" / bezug / "recherche_ergebnisse.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(eintraege, ensure_ascii=False), encoding="utf-8")
    return pfad


def test_r25_alter_fund_bleibt_bei_neuem_fehlschlag(tmp_path):
    cache_pfad = _schreibe_cache(tmp_path, [CACHE_EINTRAG])
    agent = FakeAgentRunner(
        None, rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)")
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")], projekt_root=tmp_path, agent_runner=agent
    )

    assert lauf.recherchiert == 1
    assert lauf.nicht_gefunden == 0
    assert lauf.ergebnisse[0].status == "veroeffentlicht"
    assert "53,0 Punkten" in lauf.ergebnisse[0].ergebnis
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [CACHE_URL]
    gemischt = json.loads(cache_pfad.read_text(encoding="utf-8"))
    assert any(eintrag.get("termin_id") == "t1" for eintrag in gemischt)


def test_r26_neuer_fund_gewinnt_gegenueber_cache(tmp_path):
    _schreibe_cache(tmp_path, [CACHE_EINTRAG])
    neu = {
        "termin_id": "t1",
        "status": "gefunden",
        "ergebnis": "Der PMI stieg auf 55,5 Punkte im Vergleich zum Vormonat.",
        "quellen": ["https://www.destatis.de/presse/2026/neu"],
    }

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=FakeAgentRunner([neu]),
    )

    assert lauf.recherchiert == 1
    assert "55,5 Punkte" in lauf.ergebnisse[0].ergebnis
    assert "53,0 Punkten" not in lauf.ergebnisse[0].ergebnis
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [
        "https://www.destatis.de/presse/2026/neu"
    ]


def test_r27_cache_anderen_bezugs_wird_ignoriert(tmp_path):
    _schreibe_cache(tmp_path, [CACHE_EINTRAG], bezug="2026-12-15")
    agent = FakeAgentRunner(
        None, rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)")
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")], projekt_root=tmp_path, agent_runner=agent
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].status == "nicht_gefunden"
    assert lauf.ergebnisse[0].quellen == ()


@pytest.mark.parametrize(
    "cache_eintrag",
    [
        {
            **CACHE_EINTRAG,
            "quellen": [],
        },
        {
            **CACHE_EINTRAG,
            "ergebnis": "Die Lage hat sich deutlich verbessert.",
        },
    ],
)
def test_r28_cache_ohne_quelle_oder_zahl_wird_nicht_uebernommen(
    tmp_path, cache_eintrag
):
    _schreibe_cache(tmp_path, [cache_eintrag])
    agent = FakeAgentRunner(
        None, rueckgabe=AgentenErgebnis(False, "Agentenfehler (exit 1)")
    )

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")], projekt_root=tmp_path, agent_runner=agent
    )

    assert lauf.recherchiert == 0
    assert lauf.nicht_gefunden == 1
    assert lauf.ergebnisse[0].status == "nicht_gefunden"
    assert lauf.ergebnisse[0].ergebnis == ""


def test_r29_ohne_cache_verhaelt_sich_wie_bisher(tmp_path):
    assert not (
        tmp_path / "daten" / "laeufe" / BEZUG / "recherche_ergebnisse.json"
    ).exists()
    neu = {
        "termin_id": "t1",
        "status": "gefunden",
        "ergebnis": "Die Inflationsrate lag bei 3,2 Prozent im Vormonat.",
        "quellen": ["https://www.destatis.de/presse/2026/inflation"],
    }

    lauf = recherchiere_gebuendelt(
        [_auftrag("t1")],
        projekt_root=tmp_path,
        agent_runner=FakeAgentRunner([neu]),
    )

    assert lauf.recherchiert == 1
    assert "3,2 Prozent" in lauf.ergebnisse[0].ergebnis
    assert [q.url for q in lauf.ergebnisse[0].quellen] == [
        "https://www.destatis.de/presse/2026/inflation"
    ]
