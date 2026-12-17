"""Tests für den OpenCode-Runner (A6, P1)."""

import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aggregator.opencode_runner import (
    OPENCODE_BIN,
    STANDARD_AGENT,
    STANDARD_TIMEOUT_SEKUNDEN,
    baue_opencode_befehl,
    parse_letzte_json_antwort,
    parse_opencode_stream,
    run_opencode,
)

BERLIN = ZoneInfo("Europe/Berlin")
AUFTRAG_PFAD = "daten/laeufe/2026-12-16/auftrag.json"
PROMPT = "Führe den Newscheck-Tageslauf aus."


class FakeUhr:
    """Deterministische Uhr mit vorgegebenen Zeitpunkten."""

    def __init__(self, zeiten: list[datetime]) -> None:
        self._zeiten = list(zeiten)
        self._letzte = zeiten[-1]
        self.aufrufe = 0

    def __call__(self) -> datetime:
        self.aufrufe += 1
        if self._zeiten:
            self._letzte = self._zeiten.pop(0)
        return self._letzte


class FakeProzess:
    """Fake-Prozess mit aufzeichnbaren communicate/terminate/kill-Aufrufen."""

    def __init__(
        self,
        *,
        stdout: str = "",
        stderr: str = "",
        returncode: int | None = 0,
        timeout_fehler: Exception | None = None,
        terminate_fehler: Exception | None = None,
        kill_fehler: Exception | None = None,
    ) -> None:
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.timeout_fehler = timeout_fehler
        self.terminate_fehler = terminate_fehler
        self.kill_fehler = kill_fehler
        self.aufrufe: list[tuple[str, object]] = []
        self.communicate_timeouts: list[float | None] = []
        self.terminate_aufrufe = 0
        self.kill_aufrufe = 0

    def communicate(self, timeout: float | None = None) -> tuple[str, str]:
        self.aufrufe.append(("communicate", timeout))
        self.communicate_timeouts.append(timeout)
        if timeout is not None and self.timeout_fehler is not None:
            raise self.timeout_fehler
        return self.stdout, self.stderr

    def terminate(self) -> None:
        self.aufrufe.append(("terminate", None))
        self.terminate_aufrufe += 1
        if self.terminate_fehler is not None:
            raise self.terminate_fehler

    def kill(self) -> None:
        self.aufrufe.append(("kill", None))
        self.kill_aufrufe += 1
        if self.kill_fehler is not None:
            raise self.kill_fehler


class ProzessStartSpy:
    """Zeichnet den Prozessstart auf und liefert einen Fake-Prozess."""

    def __init__(
        self,
        prozess: FakeProzess | None = None,
        fehler: Exception | None = None,
    ) -> None:
        self.prozess = prozess
        self.fehler = fehler
        self.aufrufe: list[tuple[list[str], dict]] = []

    def __call__(self, befehl: list[str], **kwargs):
        self.aufrufe.append((befehl, kwargs))
        if self.fehler is not None:
            raise self.fehler
        return self.prozess


def _zeitpunkte(start: datetime, sekunden: float) -> FakeUhr:
    return FakeUhr([start, start + timedelta(seconds=sekunden)])


def test_t37_baue_opencode_befehl_exakt_und_mit_session(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "Popen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("kein Start")),
    )

    befehl = baue_opencode_befehl(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        agent="news-browser",
        opencode_bin="opencode",
    )

    assert befehl == [
        "opencode",
        "run",
        "--standalone",
        "--agent",
        "news-browser",
        "--format",
        "json",
        "--auto",
        "--title",
        "Newscheck 2026-12-16",
        "--file",
        "daten/laeufe/2026-12-16/auftrag.json",
        "Führe den Newscheck-Tageslauf aus.",
    ]
    assert OPENCODE_BIN == "opencode"
    assert STANDARD_AGENT == "news-browser"

    resume = baue_opencode_befehl(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        session_id="ses_123",
    )
    assert resume[2:7] == [
        "--standalone",
        "--session",
        "ses_123",
        "--agent",
        "news-browser",
    ]


def test_t38_parse_opencode_stream_extrahiert_events_session_und_antwort():
    zeilen = [
        json.dumps(
            {"type": "text", "sessionID": "ses_abc", "text": "erster Teil"}
        ),
        json.dumps(
            {
                "type": "text",
                "sessionID": "ses_abc",
                "part": {"text": '{"status":"erfolg"}'},
            }
        ),
        json.dumps({"type": "step_finish", "sessionID": "ses_abc"}),
        "",
        "keine JSON-Zeile",
    ]
    stream = parse_opencode_stream("\n".join(zeilen))

    assert stream.session_id == "ses_abc"
    assert len(stream.ereignisse) == 3
    assert stream.ungueltige_zeilen == 1
    assert stream.letzte_antwort is not None
    assert "erster Teil" in stream.letzte_antwort
    assert '{"status":"erfolg"}' in stream.letzte_antwort
    assert stream.letzte_antwort.index("erster Teil") < stream.letzte_antwort.index(
        '{"status":"erfolg"}'
    )


def test_t38_parse_opencode_stream_leer_und_kaputt():
    leer = parse_opencode_stream("")
    assert leer.session_id is None
    assert leer.letzte_antwort is None
    assert leer.ereignisse == []
    assert leer.ungueltige_zeilen == 0

    kaputt = parse_opencode_stream("kein json\n{}\n[1, 2]\n")
    assert kaputt.session_id is None
    assert kaputt.letzte_antwort is None
    assert kaputt.ereignisse == [{}]
    assert kaputt.ungueltige_zeilen == 2


def test_t39_parse_letzte_json_antwort_gueltig_und_ungueltig():
    direkt = parse_letzte_json_antwort(
        '{"status":"erfolg","termine":[]}'
    )
    assert direkt == {"status": "erfolg", "termine": []}

    gefenstert = parse_letzte_json_antwort(
        '```json\n{"status":"erfolg","termine":[]}\n```'
    )
    assert gefenstert == {"status": "erfolg", "termine": []}

    for ungueltig in ("", None, "kein json", '{"status":'):
        assert parse_letzte_json_antwort(ungueltig) is None


def test_t40_run_opencode_erfolgsfall(tmp_path):
    stdout = "\n".join(
        [
            json.dumps(
                {
                    "type": "text",
                    "sessionID": "ses_ok",
                    "text": '{"status":"erfolg","termine":[]}',
                }
            ),
            json.dumps({"type": "step_finish", "sessionID": "ses_ok"}),
        ]
    )
    prozess = FakeProzess(stdout=stdout, stderr="", returncode=0)
    spy = ProzessStartSpy(prozess)
    start = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
    uhr = _zeitpunkte(start, 5.0)

    ergebnis = run_opencode(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        cwd=tmp_path,
        prozess_start=spy,
        uhr=uhr,
    )

    erwarteter_befehl = baue_opencode_befehl(
        "2026-12-16", AUFTRAG_PFAD, PROMPT
    )
    assert len(spy.aufrufe) == 1
    befehl, kwargs = spy.aufrufe[0]
    assert befehl == erwarteter_befehl
    assert kwargs.get("cwd") == tmp_path
    assert kwargs.get("stdout") == subprocess.PIPE
    assert kwargs.get("stderr") == subprocess.PIPE
    assert kwargs.get("text") is True
    assert kwargs.get("encoding") == "utf-8"

    assert prozess.communicate_timeouts == [STANDARD_TIMEOUT_SEKUNDEN]
    assert ergebnis.exit_code == 0
    assert ergebnis.timed_out is False
    assert ergebnis.session_id == "ses_ok"
    assert ergebnis.letzte_antwort == '{"status":"erfolg","termine":[]}'
    assert ergebnis.antwort_json == {"status": "erfolg", "termine": []}
    assert ergebnis.dauer_sekunden == 5.0
    assert ergebnis.fehler is None
    assert ergebnis.fehler_code is None
    assert len(ergebnis.ereignisse) == 2
    assert ergebnis.ungueltige_zeilen == 0


def test_t41_standard_timeout_und_abbruch(tmp_path):
    prozess = FakeProzess(
        returncode=None,
        timeout_fehler=subprocess.TimeoutExpired(
            ["opencode", "run"], STANDARD_TIMEOUT_SEKUNDEN
        ),
    )
    spy = ProzessStartSpy(prozess)
    start = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
    uhr = _zeitpunkte(start, 1200.0)

    ergebnis = run_opencode(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        cwd=tmp_path,
        prozess_start=spy,
        uhr=uhr,
    )

    assert prozess.communicate_timeouts[0] == 1200.0
    assert prozess.terminate_aufrufe == 1
    assert ("communicate", None) in prozess.aufrufe
    terminate_index = prozess.aufrufe.index(("terminate", None))
    assert any(
        aufruf[0] == "communicate"
        for aufruf in prozess.aufrufe[terminate_index + 1 :]
    )
    assert ergebnis.timed_out is True
    assert ergebnis.fehler_code == "timeout"
    assert ergebnis.fehler is not None
    assert "timeout" in ergebnis.fehler.lower()
    assert ergebnis.dauer_sekunden == 1200.0


def test_t42_konfigurierbarer_timeout_mit_kill_fallback(tmp_path):
    prozess = FakeProzess(
        returncode=None,
        timeout_fehler=subprocess.TimeoutExpired(["opencode", "run"], 5.0),
        terminate_fehler=OSError("terminate fehlgeschlagen"),
    )
    spy = ProzessStartSpy(prozess)
    start = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
    uhr = _zeitpunkte(start, 5.0)

    ergebnis = run_opencode(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        timeout_sekunden=5.0,
        cwd=tmp_path,
        prozess_start=spy,
        uhr=uhr,
    )

    assert prozess.communicate_timeouts[0] == 5.0
    assert prozess.terminate_aufrufe == 1
    assert prozess.kill_aufrufe == 1
    assert ergebnis.timed_out is True
    assert ergebnis.fehler_code == "timeout"


def test_t43_fehlender_binary_und_startfehler(tmp_path):
    start = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)

    spy_nicht_gefunden = ProzessStartSpy(fehler=FileNotFoundError("opencode"))
    ergebnis_nicht_gefunden = run_opencode(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        cwd=tmp_path,
        prozess_start=spy_nicht_gefunden,
        uhr=_zeitpunkte(start, 0.0),
    )
    assert ergebnis_nicht_gefunden.fehler_code == "opencode_nicht_gefunden"
    assert ergebnis_nicht_gefunden.fehler is not None
    assert "opencode" in ergebnis_nicht_gefunden.fehler
    assert ergebnis_nicht_gefunden.exit_code is None
    assert ergebnis_nicht_gefunden.timed_out is False
    assert ergebnis_nicht_gefunden.dauer_sekunden >= 0

    spy_start_fehler = ProzessStartSpy(fehler=OSError("start"))
    ergebnis_start_fehler = run_opencode(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        cwd=tmp_path,
        prozess_start=spy_start_fehler,
        uhr=_zeitpunkte(start, 0.0),
    )
    assert ergebnis_start_fehler.fehler_code == "start_fehler"
    assert ergebnis_start_fehler.fehler is not None
    assert "start" in ergebnis_start_fehler.fehler
    assert ergebnis_start_fehler.exit_code is None
    assert ergebnis_start_fehler.timed_out is False
    assert ergebnis_start_fehler.dauer_sekunden >= 0


def test_t44_nicht_null_exitcode_als_fehler(tmp_path):
    stdout = json.dumps(
        {
            "type": "text",
            "sessionID": "ses_e",
            "text": '{"status":"erfolg"}',
        }
    )
    prozess = FakeProzess(stdout=stdout, stderr="boom", returncode=2)
    spy = ProzessStartSpy(prozess)
    start = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
    uhr = _zeitpunkte(start, 1.0)

    ergebnis = run_opencode(
        "2026-12-16",
        AUFTRAG_PFAD,
        PROMPT,
        cwd=tmp_path,
        prozess_start=spy,
        uhr=uhr,
    )

    assert ergebnis.exit_code == 2
    assert ergebnis.fehler_code == "opencode_exitcode"
    assert ergebnis.stderr == "boom"
    assert ergebnis.session_id == "ses_e"
    assert ergebnis.letzte_antwort == '{"status":"erfolg"}'
    assert len(ergebnis.ereignisse) == 1
    assert ergebnis.fehler is not None
