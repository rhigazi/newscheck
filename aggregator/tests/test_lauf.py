"""Tests für die Tageslauf-Orchestrierung (A6, P2)."""

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from aggregator.lauf import (
    AgentErgebnis,
    AgentErgebnisFehler,
    TageslaufBericht,
    plane_lauf,
    schreibe_tageslaufbericht,
    validiere_agent_ergebnis,
    fuehre_tageslauf_aus,
)

BERLIN = ZoneInfo("Europe/Berlin")
START = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
DATUM = "2026-12-16"
QUELLE = "boerse-stuttgart"
LAUF_DIR = Path("daten") / "laeufe" / DATUM
ROH_DIR = Path("daten") / "roh" / DATUM


@dataclass
class FakeRunnerErgebnis:
    """Ergebnis-Vertrag von `aggregator.opencode_runner.RunnerErgebnis`."""

    exit_code: int | None = 0
    session_id: str | None = "ses_x"
    letzte_antwort: str | None = None
    antwort_json: dict | None = None
    ereignisse: list[dict] = field(default_factory=list)
    ungueltige_zeilen: int = 0
    timed_out: bool = False
    dauer_sekunden: float = 0.0
    stderr: str = ""
    fehler: str | None = None
    fehler_code: str | None = None


class FakeRunner:
    """Ruft die Lauf-Orchestrierung mit Keyword-Argumenten auf.

    Erwartete Aufrufweise: `datum`, `auftrag_pfad`, `prompt`,
    `timeout_sekunden`, `cwd`.
    """

    def __init__(self, ergebnis: FakeRunnerErgebnis | None = None, fehler=None):
        self.ergebnis = ergebnis
        self.fehler = fehler
        self.aufrufe: list[dict] = []

    def __call__(self, **kwargs):
        self.aufrufe.append(kwargs)
        if self.fehler is not None:
            raise self.fehler
        return self.ergebnis


class FakeWriter:
    def __init__(self, schreibziele: list[str] | None = None, fehler=None):
        self.schreibziele = list(schreibziele or [])
        self.fehler = fehler
        self.aufrufe: list[dict] = []

    def schreibe(
        self,
        termine,
        *,
        datum,
        quelle,
        lauf_id,
        projekt_root,
        force=False,
    ):
        self.aufrufe.append(
            {
                "termine": termine,
                "datum": datum,
                "quelle": quelle,
                "lauf_id": lauf_id,
                "projekt_root": projekt_root,
                "force": force,
            }
        )
        if self.fehler is not None:
            raise self.fehler
        return list(self.schreibziele)


class FakeUhr:
    def __init__(self, start: datetime, ende: datetime):
        self._zeiten = iter((start, ende))
        self._ende = ende
        self.aufrufe = 0

    def __call__(self) -> datetime:
        self.aufrufe += 1
        try:
            return next(self._zeiten)
        except StopIteration:
            return self._ende


def _uhr(sekunden: float = 5.0) -> FakeUhr:
    return FakeUhr(START, START + timedelta(seconds=sekunden))


def _termin(nummer: int = 1, **abweichungen) -> dict:
    daten = {
        "termin_id": f"t{nummer}",
        "quelle": QUELLE,
        "bezugsdatum": DATUM,
        "termin_datum": "2026-12-17",
        "kategorie": "unternehmen",
        "uhrzeit": "10:00",
        "land": "DEU",
        "subjekt": "Beispiel AG",
        "beschreibung": "Hauptversammlung",
        "quelle_url": "https://example.test/artikel",
        "rohdaten_pfad": f"daten/roh/{DATUM}/artikel.html",
    }
    daten.update(abweichungen)
    return daten


def _agent_json(
    status: str = "erfolg",
    *,
    termine: list[dict] | None = None,
    artikel_url: str | None = "https://example.test/artikel",
    recherchiert: int = 1,
    nicht_gefunden: int = 0,
    belege: list[str] | None = None,
    fehler: str | None = None,
) -> dict:
    return {
        "status": status,
        "artikel_url": artikel_url,
        "termine": [_termin(1)] if termine is None else termine,
        "recherchiert": recherchiert,
        "nicht_gefunden": nicht_gefunden,
        "belege": (
            [f"daten/roh/{DATUM}/artikel.html"] if belege is None else belege
        ),
        "fehler": fehler,
    }


def _erfolgs_runner(
    agent: dict | None = None,
    *,
    session_id: str = "ses_x",
    ereignisse: list[dict] | None = None,
) -> FakeRunner:
    daten = _agent_json() if agent is None else agent
    roh = json.dumps(daten, ensure_ascii=False)
    events = ereignisse if ereignisse is not None else [
        {"type": "text", "sessionID": session_id, "text": roh},
        {"type": "step_finish", "sessionID": session_id},
    ]
    return FakeRunner(
        FakeRunnerErgebnis(
            exit_code=0,
            session_id=session_id,
            letzte_antwort=roh,
            antwort_json=daten,
            ereignisse=events,
        )
    )


def _schreibe_vorhandenen_bericht(tmp_path: Path, daten: dict) -> Path:
    pfad = tmp_path / LAUF_DIR / "lauf.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return pfad


def _bericht(**abweichungen) -> TageslaufBericht:
    daten = {
        "lauf_id": "lauf-1",
        "datum": DATUM,
        "quelle": QUELLE,
        "status": "erfolg",
        "session_id": "ses_1",
        "startzeit": START.isoformat(),
        "endzeit": (START + timedelta(seconds=5)).isoformat(),
        "dauer_sekunden": 5.0,
        "artikel_url": "https://example.test/artikel",
        "terminanzahl": 2,
        "recherchiert": 2,
        "nicht_gefunden": 0,
        "schreibziele": ["montag.txt", "dienstag.txt"],
        "belege": [f"daten/roh/{DATUM}/artikel.html"],
        "ereignis_log": f"{LAUF_DIR.as_posix()}/opencode_events.jsonl",
        "agent_antwort_pfad": f"{LAUF_DIR.as_posix()}/agent_antwort.txt",
        "fehler": None,
        "fehler_code": None,
        "dry_run": False,
    }
    daten.update(abweichungen)
    return TageslaufBericht(**daten)


def test_t45_gueltiges_agenten_json_wird_validiert():
    termine = [_termin(1), _termin(2, termin_id="t2", subjekt="Zweite AG")]
    roh = {
        "status": "erfolg",
        "artikel_url": "https://example.test/artikel",
        "termine": termine,
        "recherchiert": 2,
        "nicht_gefunden": 0,
        "belege": [f"daten/roh/{DATUM}/artikel.html"],
        "fehler": None,
    }

    ergebnis = validiere_agent_ergebnis(roh)

    assert isinstance(ergebnis, AgentErgebnis)
    assert ergebnis.status == "erfolg"
    assert ergebnis.artikel_url == "https://example.test/artikel"
    assert ergebnis.termine == termine
    assert len(ergebnis.termine) == 2
    assert ergebnis.recherchiert == 2
    assert ergebnis.nicht_gefunden == 0
    assert ergebnis.belege == [f"daten/roh/{DATUM}/artikel.html"]
    assert ergebnis.fehler is None
    assert ergebnis.fehler_code is None


@pytest.mark.parametrize(
    ("roh", "erwartetes_detail"),
    [
        (None, "Agentenantwort"),
        ([], "Agentenantwort"),
        ({"termine": []}, "status"),
        ({"status": "unbekannt", "termine": []}, "status"),
        ({"status": "erfolg", "termine": {}}, "termine"),
        ({"status": "erfolg"}, "termine"),
    ],
)
def test_t46_ungueltiges_agenten_json_wird_abgelehnt(roh, erwartetes_detail):
    with pytest.raises(AgentErgebnisFehler) as fehler:
        validiere_agent_ergebnis(roh)

    assert fehler.value.code == "agent_json_ungueltig"
    assert erwartetes_detail in fehler.value.meldung
    assert erwartetes_detail in str(fehler.value)


@pytest.mark.parametrize(
    "pflichtfeld",
    [
        "termin_id",
        "quelle",
        "bezugsdatum",
        "termin_datum",
        "kategorie",
        "subjekt",
        "beschreibung",
    ],
)
def test_t46b_termin_ohne_pflichtfeld_wird_abgelehnt(pflichtfeld):
    termin = _termin(1)
    del termin[pflichtfeld]
    roh = {"status": "erfolg", "termine": [termin]}

    with pytest.raises(AgentErgebnisFehler) as fehler:
        validiere_agent_ergebnis(roh)

    assert fehler.value.code == "agent_json_ungueltig"
    assert pflichtfeld in fehler.value.meldung


def test_t46c_nicht_string_beleg_wird_abgelehnt():
    roh = _agent_json(belege=[123])

    with pytest.raises(AgentErgebnisFehler) as fehler:
        validiere_agent_ergebnis(roh)

    assert fehler.value.code == "agent_json_ungueltig"
    assert "belege" in fehler.value.meldung


@pytest.mark.parametrize(
    "status", ["erfolg", "teilweise", "blockiert", "nicht_gefunden", "fehler"]
)
def test_t47_alle_agentenstatus_und_zahlwerte_werden_abgebildet(status):
    roh = {
        "status": status,
        "termine": [],
        "recherchiert": 3,
        "nicht_gefunden": 2,
        "fehler": "Grund" if status == "fehler" else None,
    }

    ergebnis = validiere_agent_ergebnis(roh)

    assert ergebnis.status == status
    assert ergebnis.artikel_url is None
    assert ergebnis.belege == []
    assert ergebnis.recherchiert == 3
    assert ergebnis.nicht_gefunden == 2
    assert isinstance(ergebnis.recherchiert, int)
    assert isinstance(ergebnis.nicht_gefunden, int)
    assert ergebnis.fehler == ("Grund" if status == "fehler" else None)


def test_t48_tageslaufbericht_wird_atomar_utf8_geschrieben(tmp_path):
    ziel = tmp_path / "lauf.json"
    bericht = _bericht(
        status="fehler",
        schreibziele=["montag.txt", "dienstag.txt"],
        fehler="Übung: Börse nicht erreichbar",
        fehler_code="test_fehler",
    )

    schreibe_tageslaufbericht(ziel, bericht)

    assert ziel.exists()
    roh = ziel.read_text(encoding="utf-8")
    assert "Börse" in roh
    assert "\\u00f6" not in roh.lower()
    daten = json.loads(roh)
    assert daten == bericht.als_dict()
    for feld in [
        "lauf_id",
        "datum",
        "quelle",
        "status",
        "session_id",
        "startzeit",
        "endzeit",
        "dauer_sekunden",
        "artikel_url",
        "terminanzahl",
        "recherchiert",
        "nicht_gefunden",
        "schreibziele",
        "belege",
        "ereignis_log",
        "agent_antwort_pfad",
        "fehler",
        "fehler_code",
        "dry_run",
    ]:
        assert feld in daten
    assert [eintrag.name for eintrag in tmp_path.iterdir()] == ["lauf.json"]

    neu = _bericht(lauf_id="lauf-2", status="erfolg", fehler=None, fehler_code=None)
    schreibe_tageslaufbericht(ziel, neu)
    assert json.loads(ziel.read_text(encoding="utf-8"))["lauf_id"] == "lauf-2"
    assert [eintrag.name for eintrag in tmp_path.iterdir()] == ["lauf.json"]


def test_t49_vollstaendiger_erfolgslauf(tmp_path):
    termine = [_termin(1), _termin(2, termin_id="t2", subjekt="Zweite AG")]
    agent = _agent_json(termine=termine, recherchiert=2, nicht_gefunden=0)
    runner = _erfolgs_runner(agent, session_id="ses_x")
    writer = FakeWriter(["montag.txt", "dienstag.txt"])
    uhr = _uhr(5.0)

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-test",
        runner=runner,
        writer=writer,
        uhr=uhr,
    )

    assert ergebnis.status == "erfolg"
    assert ergebnis.exit_code == 0
    assert ergebnis.uebersprungen is False
    assert ergebnis.bericht is not None

    auftrag_pfad = tmp_path / LAUF_DIR / "auftrag.json"
    auftrag = json.loads(auftrag_pfad.read_text(encoding="utf-8"))
    assert auftrag["lauf_id"] == "lauf-test"
    assert auftrag["datum"] == DATUM
    assert auftrag["bezugsdatum"] == DATUM
    assert auftrag["quelle"] == QUELLE
    assert isinstance(auftrag["zielstruktur"], dict)
    for feld in [
        "status",
        "artikel_url",
        "termine",
        "recherchiert",
        "nicht_gefunden",
        "belege",
        "fehler",
    ]:
        assert feld in auftrag["zielstruktur"]
    assert auftrag["ausgabepfad"] == f"{LAUF_DIR.as_posix()}/agent_antwort.json"
    assert auftrag["belegverzeichnis"] == f"{ROH_DIR.as_posix()}/"

    events_pfad = tmp_path / LAUF_DIR / "opencode_events.jsonl"
    events = [
        json.loads(zeile)
        for zeile in events_pfad.read_text(encoding="utf-8").splitlines()
    ]
    assert events == runner.ergebnis.ereignisse
    antwort_pfad = tmp_path / LAUF_DIR / "agent_antwort.txt"
    assert antwort_pfad.read_text(encoding="utf-8") == runner.ergebnis.letzte_antwort

    assert len(runner.aufrufe) == 1
    aufruf = runner.aufrufe[0]
    assert set(aufruf) == {
        "datum",
        "auftrag_pfad",
        "prompt",
        "timeout_sekunden",
        "cwd",
    }
    assert aufruf["datum"] == DATUM
    assert Path(aufruf["auftrag_pfad"]) == auftrag_pfad
    assert f"Newscheck-Tageslauf für {DATUM}" in aufruf["prompt"]
    assert QUELLE in aufruf["prompt"]
    assert aufruf["timeout_sekunden"] == 1200.0
    assert Path(aufruf["cwd"]) == tmp_path

    assert len(writer.aufrufe) == 1
    writer_aufruf = writer.aufrufe[0]
    assert writer_aufruf["termine"] == termine
    assert writer_aufruf["datum"] == DATUM
    assert writer_aufruf["quelle"] == QUELLE
    assert writer_aufruf["lauf_id"] == "lauf-test"
    assert writer_aufruf["force"] is False
    assert Path(writer_aufruf["projekt_root"]) == tmp_path

    laufbericht_pfad = tmp_path / LAUF_DIR / "lauf.json"
    assert ergebnis.laufbericht_pfad == laufbericht_pfad
    assert laufbericht_pfad.exists()
    daten = json.loads(laufbericht_pfad.read_text(encoding="utf-8"))
    assert daten["status"] == "erfolg"
    assert daten["session_id"] == "ses_x"
    assert daten["dauer_sekunden"] == 5.0
    assert daten["startzeit"] == START.isoformat()
    assert daten["endzeit"] == (START + timedelta(seconds=5)).isoformat()
    assert daten["terminanzahl"] == 2
    assert daten["recherchiert"] == 2
    assert daten["nicht_gefunden"] == 0
    assert daten["schreibziele"] == ["montag.txt", "dienstag.txt"]
    assert daten["belege"] == agent["belege"]
    assert daten["fehler"] is None
    assert daten["dry_run"] is False
    assert daten["ereignis_log"] == f"{LAUF_DIR.as_posix()}/opencode_events.jsonl"
    assert daten["agent_antwort_pfad"] == f"{LAUF_DIR.as_posix()}/agent_antwort.txt"
    assert (tmp_path / ROH_DIR).is_dir()
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()


@pytest.mark.parametrize(
    ("roh", "detail"),
    [
        ("kein json", "Agentenantwort"),
        ('{"status": "erfolg", "artikel_url": null}', "termine"),
    ],
)
def test_t50_ungueltige_agentenantwort_ohne_writer(tmp_path, roh, detail):
    runner = FakeRunner(
        FakeRunnerErgebnis(
            exit_code=0,
            session_id="ses_y",
            letzte_antwort=roh,
            antwort_json=None,
            ereignisse=[{"type": "text", "sessionID": "ses_y", "text": roh}],
        )
    )
    writer = FakeWriter(["montag.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-fehler",
        runner=runner,
        writer=writer,
        uhr=_uhr(),
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.exit_code == 1
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.fehler_code == "agent_json_ungueltig"
    assert detail in ergebnis.bericht.fehler
    assert ergebnis.bericht.schreibziele == []
    assert ergebnis.bericht.terminanzahl == 0
    assert writer.aufrufe == []
    laufbericht_pfad = tmp_path / LAUF_DIR / "lauf.json"
    assert laufbericht_pfad.exists()
    daten = json.loads(laufbericht_pfad.read_text(encoding="utf-8"))
    assert daten["status"] == "fehler"
    assert daten["fehler_code"] == "agent_json_ungueltig"
    assert daten["schreibziele"] == []
    antwort_pfad = tmp_path / LAUF_DIR / "agent_antwort.txt"
    assert antwort_pfad.read_text(encoding="utf-8") == roh
    assert list(tmp_path.glob("*.txt")) == []
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()


@pytest.mark.parametrize(
    ("fehler_code", "timed_out"),
    [("timeout", True), ("opencode_exitcode", False)],
)
def test_t51_runner_fehler_und_timeout_ohne_writer(
    tmp_path, fehler_code, timed_out
):
    agent = _agent_json()
    roh = json.dumps(agent, ensure_ascii=False)
    runner = FakeRunner(
        FakeRunnerErgebnis(
            exit_code=1,
            session_id="ses_t",
            letzte_antwort=roh,
            antwort_json=agent,
            ereignisse=[{"type": "text", "sessionID": "ses_t", "text": roh}],
            timed_out=timed_out,
            fehler="Runner-Fehler",
            fehler_code=fehler_code,
        )
    )
    writer = FakeWriter(["montag.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-runner-fehler",
        runner=runner,
        writer=writer,
        uhr=_uhr(7.5),
    )

    assert ergebnis.status == "fehler"
    assert ergebnis.exit_code == 1
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.fehler_code == fehler_code
    assert ergebnis.bericht.session_id == "ses_t"
    assert ergebnis.bericht.dauer_sekunden == 7.5
    assert ergebnis.bericht.schreibziele == []
    assert writer.aufrufe == []
    daten = json.loads(
        (tmp_path / LAUF_DIR / "lauf.json").read_text(encoding="utf-8")
    )
    assert daten["status"] == "fehler"
    assert daten["session_id"] == "ses_t"
    assert daten["fehler_code"] == fehler_code
    assert (tmp_path / LAUF_DIR / "opencode_events.jsonl").exists()
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()


def test_t52_blockierte_agentenantwort_exit_3_ohne_schreiben(tmp_path):
    agent = {
        "status": "blockiert",
        "fehler": "Cloudflare",
        "termine": [],
        "recherchiert": 0,
        "nicht_gefunden": 0,
        "belege": [],
    }
    runner = _erfolgs_runner(agent, session_id="ses_b")
    writer = FakeWriter(["montag.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-blockiert",
        runner=runner,
        writer=writer,
        uhr=_uhr(),
    )

    assert ergebnis.status == "blockiert"
    assert ergebnis.exit_code == 3
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.fehler == "Cloudflare"
    assert ergebnis.bericht.schreibziele == []
    assert writer.aufrufe == []
    daten = json.loads(
        (tmp_path / LAUF_DIR / "lauf.json").read_text(encoding="utf-8")
    )
    assert daten["status"] == "blockiert"
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()


def test_t53_nicht_gefunden_exit_1_mit_bericht(tmp_path):
    agent = {
        "status": "nicht_gefunden",
        "artikel_url": None,
        "termine": [],
        "recherchiert": 0,
        "nicht_gefunden": 0,
        "belege": [],
    }
    runner = _erfolgs_runner(agent, session_id="ses_n")
    writer = FakeWriter(["montag.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-nicht-gefunden",
        runner=runner,
        writer=writer,
        uhr=_uhr(),
    )

    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.exit_code == 1
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.artikel_url is None
    assert ergebnis.bericht.terminanzahl == 0
    assert writer.aufrufe == []
    daten = json.loads(
        (tmp_path / LAUF_DIR / "lauf.json").read_text(encoding="utf-8")
    )
    assert daten["status"] == "nicht_gefunden"
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()


def test_t54_teilweise_schreibt_teiltermine_exit_1(tmp_path):
    agent = _agent_json(
        "teilweise",
        termine=[_termin(1)],
        recherchiert=1,
        nicht_gefunden=1,
        belege=[],
    )
    runner = _erfolgs_runner(agent, session_id="ses_p")
    writer = FakeWriter(["mittwoch.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-teilweise",
        runner=runner,
        writer=writer,
        uhr=_uhr(),
    )

    assert ergebnis.status == "teilweise"
    assert ergebnis.exit_code == 1
    assert len(writer.aufrufe) == 1
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.schreibziele == ["mittwoch.txt"]
    assert ergebnis.bericht.terminanzahl == 1
    daten = json.loads(
        (tmp_path / LAUF_DIR / "lauf.json").read_text(encoding="utf-8")
    )
    assert daten["status"] == "teilweise"
    assert daten["recherchiert"] == 1
    assert daten["nicht_gefunden"] == 1
    assert daten["schreibziele"] == ["mittwoch.txt"]


def test_t55_fehlender_writer_und_writer_fehler(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "aggregator.writer", None)

    fall_a = tmp_path / "a"
    fall_a.mkdir()
    runner_a = _erfolgs_runner(session_id="ses_a")
    ergebnis_a = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=fall_a,
        lauf_id="lauf-ohne-writer",
        runner=runner_a,
        writer=None,
        uhr=_uhr(),
    )

    assert ergebnis_a.status == "teilweise"
    assert ergebnis_a.exit_code == 1
    assert ergebnis_a.bericht is not None
    assert ergebnis_a.bericht.fehler_code == "writer_nicht_verfuegbar"
    assert ergebnis_a.bericht.schreibziele == []
    assert (fall_a / LAUF_DIR / "lauf.json").exists()

    fall_b = tmp_path / "b"
    fall_b.mkdir()
    runner_b = _erfolgs_runner(session_id="ses_b")
    writer_b = FakeWriter(fehler=RuntimeError("platte voll"))
    ergebnis_b = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=fall_b,
        lauf_id="lauf-writer-fehler",
        runner=runner_b,
        writer=writer_b,
        uhr=_uhr(),
    )

    assert ergebnis_b.status == "fehler"
    assert ergebnis_b.exit_code == 1
    assert ergebnis_b.bericht is not None
    assert ergebnis_b.bericht.fehler_code == "writer_fehler"
    assert "platte voll" in ergebnis_b.bericht.fehler
    assert ergebnis_b.bericht.schreibziele == []
    daten_b = json.loads(
        (fall_b / LAUF_DIR / "lauf.json").read_text(encoding="utf-8")
    )
    assert daten_b["status"] == "fehler"
    assert daten_b["fehler_code"] == "writer_fehler"


def test_t55b_standard_writer_adapter_schreibt_echte_wochendatei(tmp_path):
    termin = _termin(1, termin_datum="2026-12-21")
    agent = _agent_json(termine=[termin], recherchiert=1, nicht_gefunden=0)
    runner = _erfolgs_runner(agent, session_id="ses_writer")

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-standard-writer",
        runner=runner,
        writer=None,
        uhr=_uhr(),
    )

    assert ergebnis.status == "erfolg"
    assert ergebnis.exit_code == 0
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.fehler is None
    assert ergebnis.bericht.fehler_code is None
    assert ergebnis.bericht.schreibziele == ["montag.txt"]
    wochendatei = tmp_path / "montag.txt"
    assert wochendatei.exists()
    inhalt = wochendatei.read_text(encoding="utf-8")
    assert "NEWSCHECK-AGGREGAT" in inhalt
    assert "Beispiel AG" in inhalt
    daten = json.loads(
        (tmp_path / LAUF_DIR / "lauf.json").read_text(encoding="utf-8")
    )
    assert daten["status"] == "erfolg"
    assert daten["schreibziele"] == ["montag.txt"]


@pytest.mark.parametrize(
    "ungueltiges_datum",
    [
        "",
        "ungueltig",
        "2026-13-40",
        "2026-02-30",
        "2026-1-01",
        "20261216",
        "2026-12-16T00:00:00",
        "2026-12-16/../x",
        "../2026-12-16",
    ],
)
def test_datum_wird_strikt_validiert_vor_dateisystemzugriffen(
    tmp_path, ungueltiges_datum
):
    with pytest.raises(ValueError, match="Datum"):
        plane_lauf(
            datum=ungueltiges_datum,
            quelle=QUELLE,
            projekt_root=tmp_path,
            lauf_id="lauf-dry",
        )
    assert not (tmp_path / "daten").exists()

    runner = FakeRunner(FakeRunnerErgebnis())
    writer = FakeWriter(["montag.txt"])
    with pytest.raises(ValueError, match="Datum"):
        fuehre_tageslauf_aus(
            datum=ungueltiges_datum,
            projekt_root=tmp_path,
            lauf_id="lauf-dry",
            dry_run=True,
            runner=runner,
            writer=writer,
        )
    with pytest.raises(ValueError, match="Datum"):
        fuehre_tageslauf_aus(
            datum=ungueltiges_datum,
            projekt_root=tmp_path,
            lauf_id="lauf-ungueltig",
            runner=runner,
            writer=writer,
            uhr=_uhr(),
        )
    assert runner.aufrufe == []
    assert writer.aufrufe == []
    assert not (tmp_path / "daten").exists()


def test_t56_dry_run_plan_ohne_seiteneffekte(tmp_path):
    runner = FakeRunner(FakeRunnerErgebnis())
    writer = FakeWriter(["montag.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        dry_run=True,
        lauf_id="lauf-dry",
        runner=runner,
        writer=writer,
    )

    assert ergebnis.status == "geplant"
    assert ergebnis.exit_code == 0
    assert ergebnis.bericht is None
    assert ergebnis.plan is not None
    plan = ergebnis.plan
    assert plan["datum"] == DATUM
    assert plan["quelle"] == QUELLE
    assert plan["lauf_id"] == "lauf-dry"
    assert plan["dry_run"] is True
    befehl = plan["opencode_befehl"]
    assert isinstance(befehl, list)
    assert befehl[0] == "opencode"
    assert befehl[1] == "run"
    assert " ".join(befehl).startswith(
        "opencode run --standalone --agent news-browser --format json --auto"
    )
    assert "--title" in befehl
    assert "Newscheck 2026-12-16" in befehl
    assert plan["laufbericht"] == f"{LAUF_DIR.as_posix()}/lauf.json"
    assert plan["ereignisse"] == f"{LAUF_DIR.as_posix()}/opencode_events.jsonl"
    assert plan["belege"] == f"{ROH_DIR.as_posix()}/"
    assert plan["auftrag"] == f"{LAUF_DIR.as_posix()}/auftrag.json"
    assert runner.aufrufe == []
    assert writer.aufrufe == []
    assert not (tmp_path / "daten").exists()
    assert list(tmp_path.iterdir()) == []

    direkt = plane_lauf(
        datum=DATUM,
        quelle=QUELLE,
        projekt_root=tmp_path,
        lauf_id="lauf-dry",
    )
    assert direkt == plan
    assert not (tmp_path / "daten").exists()


def test_t57_idempotenz_ueberspringt_erfolgslauf(tmp_path):
    vorher_pfad = _schreibe_vorhandenen_bericht(
        tmp_path, {"lauf_id": "alt", "status": "erfolg"}
    )
    vorher = vorher_pfad.read_bytes()
    runner = _erfolgs_runner(session_id="ses_ohne")
    writer = FakeWriter(["montag.txt"])

    ergebnis = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-neu",
        runner=runner,
        writer=writer,
        uhr=_uhr(),
    )

    assert ergebnis.uebersprungen is True
    assert ergebnis.status == "erfolg"
    assert ergebnis.exit_code == 0
    assert ergebnis.bericht is not None
    assert ergebnis.bericht.lauf_id == "alt"
    assert vorher_pfad.read_bytes() == vorher
    assert runner.aufrufe == []
    assert writer.aufrufe == []
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()

    runner_force = _erfolgs_runner(session_id="ses_force")
    writer_force = FakeWriter(["montag.txt"])
    ergebnis_force = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=tmp_path,
        lauf_id="lauf-neu",
        force=True,
        runner=runner_force,
        writer=writer_force,
        uhr=_uhr(),
    )

    assert ergebnis_force.uebersprungen is False
    assert ergebnis_force.status == "erfolg"
    assert ergebnis_force.exit_code == 0
    assert len(runner_force.aufrufe) == 1
    assert len(writer_force.aufrufe) == 1
    daten = json.loads(vorher_pfad.read_text(encoding="utf-8"))
    assert daten["lauf_id"] == "lauf-neu"
    assert daten["status"] == "erfolg"
    assert not (tmp_path / LAUF_DIR / ".lauf.lock").exists()


def test_t58_sperre_und_runner_ausnahme(tmp_path):
    fall_a = tmp_path / "a"
    lock_pfad = fall_a / LAUF_DIR / ".lauf.lock"
    lock_pfad.parent.mkdir(parents=True, exist_ok=True)
    lock_pfad.write_text("fremd", encoding="utf-8")
    bericht_pfad = _schreibe_vorhandenen_bericht(
        fall_a, {"lauf_id": "alt", "status": "erfolg"}
    )
    bericht_vorher = bericht_pfad.read_bytes()
    runner_a = _erfolgs_runner(session_id="ses_a")
    writer_a = FakeWriter(["montag.txt"])

    ergebnis_a = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=fall_a,
        lauf_id="lauf-neu",
        force=True,
        runner=runner_a,
        writer=writer_a,
        uhr=_uhr(),
    )

    assert ergebnis_a.status == "fehler"
    assert ergebnis_a.exit_code == 1
    assert ergebnis_a.bericht is not None
    assert ergebnis_a.bericht.fehler_code == "lauf_gesperrt"
    assert runner_a.aufrufe == []
    assert writer_a.aufrufe == []
    assert bericht_pfad.read_bytes() == bericht_vorher
    assert lock_pfad.exists()
    assert lock_pfad.read_text(encoding="utf-8") == "fremd"

    fall_b = tmp_path / "b"
    fall_b.mkdir()
    runner_b = FakeRunner(fehler=RuntimeError("unerwartet"))
    writer_b = FakeWriter(["montag.txt"])

    ergebnis_b = fuehre_tageslauf_aus(
        datum=DATUM,
        projekt_root=fall_b,
        lauf_id="lauf-runner-fehler",
        runner=runner_b,
        writer=writer_b,
        uhr=_uhr(),
    )

    assert ergebnis_b.status == "fehler"
    assert ergebnis_b.exit_code == 1
    assert ergebnis_b.bericht is not None
    assert ergebnis_b.bericht.fehler_code == "runner_fehler"
    assert "unerwartet" in ergebnis_b.bericht.fehler
    assert (fall_b / LAUF_DIR / "lauf.json").exists()
    assert writer_b.aufrufe == []
    assert not (fall_b / LAUF_DIR / ".lauf.lock").exists()
