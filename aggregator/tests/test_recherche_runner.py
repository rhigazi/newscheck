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
        self, antwort=None, *, fehler=None, rueckgabe=None, mtime_delta=2.0
    ):
        self.antwort = antwort
        self.fehler = fehler
        self.rueckgabe = rueckgabe
        self.mtime_delta = mtime_delta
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
                "ergebnis": "Ergebnis mit Beleg",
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
    assert "keine weitere Suche" in body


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
                "ergebnis": "Extern recherchiert",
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
    assert lauf.ergebnisse[0].ergebnis == "Extern recherchiert"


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
                "ergebnis": "Extern mit Beleg",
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
    assert lauf.ergebnisse[0].ergebnis == "Extern mit Beleg"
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
            )

        def schliesse(self):
            pass

    html = _standard_artikel_lader(
        "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/x",
        projekt_root=tmp_path,
        browser_fabrik=FakeMoli,
    )

    assert html and "Moli-Artikeltext" in html
