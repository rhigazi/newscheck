"""Tests für die CLI des OpenCode-Tageslaufs (A6, P3)."""

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from aggregator.cli import haupt

BERLIN = ZoneInfo("Europe/Berlin")
START = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
DATUM = "2026-12-16"
QUELLE = "boerse-stuttgart"
LAUF_DIR = Path("daten") / "laeufe" / DATUM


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
    def __init__(self, ergebnis: FakeRunnerErgebnis | None = None):
        self.ergebnis = ergebnis
        self.aufrufe: list[dict] = []

    def __call__(self, **kwargs):
        self.aufrufe.append(kwargs)
        return self.ergebnis


class FakeWriter:
    def __init__(self, schreibziele: list[str] | None = None):
        self.schreibziele = list(schreibziele or [])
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
        return list(self.schreibziele)


class FakeUhr:
    def __init__(self, start: datetime = START, ende: datetime | None = None):
        self._zeiten = iter((start, ende or start + timedelta(seconds=5)))
        self._letzte = ende or start + timedelta(seconds=5)
        self.aufrufe = 0

    def __call__(self) -> datetime:
        self.aufrufe += 1
        try:
            self._letzte = next(self._zeiten)
        except StopIteration:
            pass
        return self._letzte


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


def _runner_fuer(agent: dict, *, session_id: str = "ses_x") -> FakeRunner:
    roh = json.dumps(agent, ensure_ascii=False)
    return FakeRunner(
        FakeRunnerErgebnis(
            exit_code=0,
            session_id=session_id,
            letzte_antwort=roh,
            antwort_json=agent,
            ereignisse=[
                {"type": "text", "sessionID": session_id, "text": roh},
                {"type": "step_finish", "sessionID": session_id},
            ],
        )
    )


def _erfolgs_runner(
    *, session_id: str = "ses_x", termine: list[dict] | None = None
) -> FakeRunner:
    if termine is None:
        termine = [_termin(1)]
    return _runner_fuer(_agent_json(termine=termine), session_id=session_id)


def _lies_laufbericht(tmp_path: Path) -> dict:
    pfad = tmp_path / LAUF_DIR / "lauf.json"
    return json.loads(pfad.read_text(encoding="utf-8"))


def _lockdateien(tmp_path: Path) -> list[Path]:
    return list(tmp_path.rglob(".lauf.lock"))


def test_t59_cli_dry_run_zeigt_plan_ohne_seiteneffekte(tmp_path):
    runner = _erfolgs_runner()
    writer = FakeWriter(["montag.txt"])
    ausgabe = StringIO()
    fehler_ausgabe = StringIO()

    code = haupt(
        ["run", "--dry-run", "--datum", "2026-12-16"],
        projekt_root=tmp_path,
        runner=runner,
        writer=writer,
        uhr=FakeUhr(),
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )

    stdout = ausgabe.getvalue()
    assert code == 0
    assert fehler_ausgabe.getvalue() == ""
    assert "dry-run" in stdout
    assert "datum=2026-12-16" in stdout
    assert "quelle=boerse-stuttgart" in stdout
    assert (
        "opencode run --standalone --agent news-browser --format json --auto "
        "--title Newscheck 2026-12-16"
    ) in stdout
    assert "laufbericht=daten/laeufe/2026-12-16/lauf.json" in stdout
    assert "ereignisse=daten/laeufe/2026-12-16/opencode_events.jsonl" in stdout
    assert "belege=daten/roh/2026-12-16/" in stdout
    assert runner.aufrufe == []
    assert writer.aufrufe == []
    assert not (tmp_path / "daten").exists()
    assert _lockdateien(tmp_path) == []
    assert list(tmp_path.iterdir()) == []


def test_t60_default_datum_ist_vortag_in_berlin(tmp_path):
    fall_ohne = tmp_path / "ohne"
    fall_ohne.mkdir()
    ausgabe = StringIO()
    fehler_ausgabe = StringIO()

    code = haupt(
        ["run", "--dry-run"],
        projekt_root=fall_ohne,
        runner=_erfolgs_runner(),
        writer=FakeWriter(),
        uhr=lambda: datetime(
            2026, 1, 1, 8, 0, tzinfo=ZoneInfo("Europe/Berlin")
        ),
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )

    assert code == 0
    assert "datum=2025-12-31" in ausgabe.getvalue()
    assert list(fall_ohne.iterdir()) == []

    fall_mit = tmp_path / "mit"
    fall_mit.mkdir()
    ausgabe_mit = StringIO()

    code_mit = haupt(
        ["run", "--dry-run", "--datum", "2026-12-16"],
        projekt_root=fall_mit,
        runner=_erfolgs_runner(),
        writer=FakeWriter(),
        uhr=lambda: datetime(
            2026, 1, 1, 8, 0, tzinfo=ZoneInfo("Europe/Berlin")
        ),
        ausgabe=ausgabe_mit,
        fehler_ausgabe=fehler_ausgabe,
    )

    assert code_mit == 0
    assert "datum=2026-12-16" in ausgabe_mit.getvalue()
    assert list(fall_mit.iterdir()) == []


@pytest.mark.parametrize(
    "argv",
    [
        ["run", "--datum", "2026-13-40"],
        ["run", "--datum", "ungueltig"],
        ["run", "--timeout", "0"],
        ["run", "--timeout", "abc"],
        ["unbekannt"],
        [],
    ],
)
def test_t61_aufruffehler_exit_2_ohne_dateien(tmp_path, argv):
    fall = tmp_path / "fall"
    fall.mkdir()
    runner = _erfolgs_runner()
    writer = FakeWriter(["montag.txt"])
    ausgabe = StringIO()
    fehler_ausgabe = StringIO()

    code = haupt(
        argv,
        projekt_root=fall,
        runner=runner,
        writer=writer,
        uhr=FakeUhr(),
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )

    assert code == 2
    assert fehler_ausgabe.getvalue().strip() != ""
    assert runner.aufrufe == []
    assert writer.aufrufe == []
    assert not (fall / "daten").exists()
    assert _lockdateien(fall) == []


def test_t62_cli_erfolgslauf_gibt_zusammenfassung_aus(tmp_path):
    runner = _erfolgs_runner(
        session_id="ses_x",
        termine=[_termin(1), _termin(2, termin_id="t2", subjekt="Zweite AG")],
    )
    writer = FakeWriter(["montag.txt", "dienstag.txt"])
    ausgabe = StringIO()
    fehler_ausgabe = StringIO()

    code = haupt(
        ["run", "--datum", "2026-12-16"],
        projekt_root=tmp_path,
        runner=runner,
        writer=writer,
        uhr=FakeUhr(),
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )

    stdout = ausgabe.getvalue()
    assert code == 0
    assert "status=erfolg" in stdout
    assert "session_id=ses_x" in stdout
    assert "terminanzahl=2" in stdout
    assert "schreibziele=montag.txt,dienstag.txt" in stdout
    assert "laufbericht=daten/laeufe/2026-12-16/lauf.json" in stdout
    assert (tmp_path / LAUF_DIR / "lauf.json").exists()
    daten = _lies_laufbericht(tmp_path)
    assert daten["status"] == "erfolg"
    assert isinstance(daten["lauf_id"], str) and daten["lauf_id"] != ""
    assert len(runner.aufrufe) == 1
    assert len(writer.aufrufe) == 1
    assert fehler_ausgabe.getvalue() == ""
    assert _lockdateien(tmp_path) == []


def test_t63_cli_bildet_status_auf_exit_codes_ab(tmp_path):
    faelle = [
        (
            "blockiert",
            3,
            _agent_json(
                status="blockiert",
                termine=[],
                recherchiert=0,
                belege=[],
                fehler="Cloudflare",
            ),
        ),
        (
            "teilweise",
            1,
            _agent_json(
                status="teilweise",
                termine=[_termin(1)],
                recherchiert=1,
                nicht_gefunden=1,
                belege=[],
            ),
        ),
        (
            "fehler",
            1,
            _agent_json(
                status="fehler",
                termine=[],
                recherchiert=0,
                belege=[],
                fehler="Quelle kaputt",
            ),
        ),
        (
            "nicht_gefunden",
            1,
            _agent_json(
                status="nicht_gefunden",
                artikel_url=None,
                termine=[],
                recherchiert=0,
                belege=[],
            ),
        ),
    ]

    for status, erwarteter_code, agent in faelle:
        fall = tmp_path / status
        fall.mkdir()
        ausgabe = StringIO()
        fehler_ausgabe = StringIO()
        runner = _runner_fuer(agent)
        writer = FakeWriter(["mittwoch.txt"])

        code = haupt(
            ["run", "--datum", "2026-12-16"],
            projekt_root=fall,
            runner=runner,
            writer=writer,
            uhr=FakeUhr(),
            ausgabe=ausgabe,
            fehler_ausgabe=fehler_ausgabe,
        )

        stdout = ausgabe.getvalue()
        assert code == erwarteter_code
        assert f"status={status}" in stdout
        assert "laufbericht=daten/laeufe/2026-12-16/lauf.json" in stdout
        assert (fall / LAUF_DIR / "lauf.json").exists()
        if status in ("blockiert", "fehler", "nicht_gefunden"):
            assert writer.aufrufe == []


def test_t64_cli_force_und_uebersprungener_erfolgslauf(tmp_path):
    bericht_pfad = tmp_path / LAUF_DIR / "lauf.json"
    bericht_pfad.parent.mkdir(parents=True, exist_ok=True)
    bericht_pfad.write_text(
        json.dumps({"lauf_id": "alt", "status": "erfolg"}), encoding="utf-8"
    )
    vorher = bericht_pfad.read_bytes()

    runner = _erfolgs_runner(session_id="ses_ohne")
    writer = FakeWriter(["montag.txt"])
    ausgabe = StringIO()
    fehler_ausgabe = StringIO()

    code = haupt(
        ["run", "--datum", "2026-12-16"],
        projekt_root=tmp_path,
        runner=runner,
        writer=writer,
        uhr=FakeUhr(),
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
    )

    stdout = ausgabe.getvalue()
    assert code == 0
    assert "status=erfolg" in stdout
    assert "hinweis=alt_lauf_erfolgreich_uebersprungen" in stdout
    assert runner.aufrufe == []
    assert writer.aufrufe == []
    assert bericht_pfad.read_bytes() == vorher
    assert _lockdateien(tmp_path) == []

    runner_force = _erfolgs_runner(session_id="ses_force")
    writer_force = FakeWriter(["montag.txt"])
    ausgabe_force = StringIO()

    code_force = haupt(
        ["run", "--datum", "2026-12-16", "--force"],
        projekt_root=tmp_path,
        runner=runner_force,
        writer=writer_force,
        uhr=FakeUhr(),
        ausgabe=ausgabe_force,
        fehler_ausgabe=fehler_ausgabe,
    )

    assert code_force == 0
    assert len(runner_force.aufrufe) == 1
    assert len(writer_force.aufrufe) == 1
    assert writer_force.aufrufe[0]["force"] is True
    daten = _lies_laufbericht(tmp_path)
    assert daten["status"] == "erfolg"
    assert daten["lauf_id"] != "alt"
    assert (
        "hinweis=alt_lauf_erfolgreich_uebersprungen"
        not in ausgabe_force.getvalue()
    )


def test_t65_cli_reicht_timeout_durch(tmp_path):
    fall_default = tmp_path / "default"
    fall_default.mkdir()
    runner_default = _erfolgs_runner()
    ausgabe = StringIO()

    code_default = haupt(
        ["run", "--datum", "2026-12-16"],
        projekt_root=fall_default,
        runner=runner_default,
        writer=FakeWriter(["montag.txt"]),
        uhr=FakeUhr(),
        ausgabe=ausgabe,
        fehler_ausgabe=StringIO(),
    )

    assert code_default == 0
    assert runner_default.aufrufe[0]["timeout_sekunden"] == 1200.0

    fall_explizit = tmp_path / "explizit"
    fall_explizit.mkdir()
    runner_explizit = _erfolgs_runner()
    ausgabe_explizit = StringIO()

    code_explizit = haupt(
        ["run", "--datum", "2026-12-16", "--timeout", "42"],
        projekt_root=fall_explizit,
        runner=runner_explizit,
        writer=FakeWriter(["montag.txt"]),
        uhr=FakeUhr(),
        ausgabe=ausgabe_explizit,
        fehler_ausgabe=StringIO(),
    )

    assert code_explizit == 0
    assert runner_explizit.aufrufe[0]["timeout_sekunden"] == 42.0


def test_t66_modul_einstieg_und_help(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    bisheriges_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        str(repo_root)
        + (os.pathsep + bisheriges_pythonpath if bisheriges_pythonpath else "")
    )

    dry_run = subprocess.run(
        [
            sys.executable,
            "-m",
            "aggregator",
            "run",
            "--dry-run",
            "--datum",
            "2026-12-16",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert dry_run.returncode == 0, dry_run.stderr
    assert "dry-run" in dry_run.stdout
    assert (
        "opencode run --standalone --agent news-browser --format json --auto "
        "--title Newscheck 2026-12-16"
    ) in dry_run.stdout
    assert not (tmp_path / "daten").exists()
    assert _lockdateien(tmp_path) == []

    hilfe = subprocess.run(
        [sys.executable, "-m", "aggregator", "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert hilfe.returncode == 0, hilfe.stderr
    assert "usage" in hilfe.stdout.lower()
    assert "run" in hilfe.stdout
    assert not (tmp_path / "daten").exists()
    assert _lockdateien(tmp_path) == []
