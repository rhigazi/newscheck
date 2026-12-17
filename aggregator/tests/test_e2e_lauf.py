"""Tests für die End-to-End-Pipeline A2 → A3 → A4 (A9, P13, T83–T87)."""

from __future__ import annotations

import io
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from aggregator.e2e_lauf import (
    STANDARD_MODELL,
    KeinErgebnisRunner,
    _baue_prozess_start_mit_modell,
    fuehre_e2e_aus,
    haupt,
)
from aggregator.laufbericht import Laufbericht, schreibe_laufbericht
from aggregator.opencode_runner import baue_opencode_befehl
from aggregator.recherche import RechercheAuftrag
from aggregator.writer import WOCHENDATEIEN, SchreibFehler

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_TEXT = FIXTURES / "tagesvorschau_beispiel.txt"
BERLIN = ZoneInfo("Europe/Berlin")
FESTE_ZEIT = datetime(2026, 12, 16, 18, 0, tzinfo=BERLIN)
FIXE_UHR = lambda: FESTE_ZEIT  # noqa: E731
DATUM = "2026-12-16"
QUELLE = "boerse-stuttgart"
ARTIKEL_URL = (
    "https://www.boerse-stuttgart.de/de-de/nachrichten/detail/"
    "tagesvorschau-termine-am-18-dezember-2026"
)
OHNE_TERMINE_TEXT = (
    "Nachricht - Börse Stuttgart\n\n"
    "# TAGESVORSCHAU: Termine am 18. Dezember 2026\n\n"
    "Keine Termine enthalten.\n"
)


def _schreibe_beschaffung(
    root: Path,
    *,
    datum: str = DATUM,
    artikel_text: str | None = None,
    lauf_status: str = "erfolg",
    artikel_url: str | None = ARTIKEL_URL,
    lauf_id: str = "beschaffung-1",
    fehler: str | None = None,
    fehler_code: str | None = None,
    schreibe_lauf: bool = True,
    schreibe_artikel: bool = True,
) -> None:
    roh_dir = root / "daten" / "roh" / datum
    lauf_dir = root / "daten" / "laeufe" / datum
    if schreibe_lauf:
        bericht = Laufbericht(
            lauf_id=lauf_id,
            datum=datum,
            quelle=QUELLE,
            status=lauf_status,
            artikel_url=artikel_url,
            abgerufen_am=FESTE_ZEIT.isoformat(),
            bezugsdatum=datum,
            belege=[f"daten/roh/{datum}/artikel.txt"],
            fehler=fehler,
            fehler_code=fehler_code,
        )
        schreibe_laufbericht(lauf_dir / "lauf.json", bericht)
    if schreibe_artikel:
        roh_dir.mkdir(parents=True, exist_ok=True)
        text = (
            artikel_text
            if artikel_text is not None
            else FIXTURE_TEXT.read_text(encoding="utf-8")
        )
        (roh_dir / "artikel.txt").write_text(text, encoding="utf-8")


def _haupt(root: Path, argv: list[str], **kwargs):
    ausgabe = io.StringIO()
    fehler_ausgabe = io.StringIO()
    exit_code = haupt(
        argv,
        projekt_root=root,
        uhr=FIXE_UHR,
        ausgabe=ausgabe,
        fehler_ausgabe=fehler_ausgabe,
        **kwargs,
    )
    return exit_code, ausgabe.getvalue(), fehler_ausgabe.getvalue()


def _e2e_daten(root: Path, datum: str = DATUM) -> dict:
    pfad = root / "daten" / "laeufe" / datum / "e2e.json"
    return json.loads(pfad.read_text(encoding="utf-8"))


def _keine_wochendatei(root: Path) -> None:
    for dateiname in WOCHENDATEIEN:
        assert not (root / dateiname).exists(), dateiname


def _artikel_mit_titel(titel: str) -> str:
    return (
        f"{titel}\n\n"
        "TERMINE UNTERNEHMEN\n"
        "07:00 DEU: Beispiel AG, Jahreszahlen\n"
    )


class FakeRechercheRunner:
    """Liefert für den ersten Termin ein veroeffentlicht-Ergebnis, sonst nichts."""

    def __init__(self) -> None:
        self.auftraege: list[RechercheAuftrag] = []

    def __call__(self, auftrag: RechercheAuftrag) -> dict:
        self.auftraege.append(auftrag)
        if len(self.auftraege) == 1:
            return {
                "status": "veroeffentlicht",
                "ergebnis": "Jahreszahlen veröffentlicht",
                "quellen": [
                    {
                        "url": "https://www.destatis.de/presse/2026",
                        "titel": "Destatis",
                    }
                ],
            }
        return {"status": "nicht_gefunden", "hinweis": "nicht gefunden"}


@dataclass
class FakeAgentRunnerErgebnis:
    exit_code: int | None = 0
    session_id: str | None = "ses_agent"
    letzte_antwort: str | None = "Agent fertig\n"
    antwort_json: dict | None = None
    ereignisse: list[dict] = field(default_factory=list)
    ungueltige_zeilen: int = 0
    timed_out: bool = False
    dauer_sekunden: float = 0.0
    stderr: str = ""
    fehler: str | None = None
    fehler_code: str | None = None


class FakeAgentRunner:
    """Zeichnet den OpenCode-Aufruf auf und liefert ein vorgegebenes Ergebnis."""

    def __init__(
        self,
        ergebnis: FakeAgentRunnerErgebnis | None = None,
        fehler: Exception | None = None,
    ) -> None:
        self.ergebnis = ergebnis
        self.fehler = fehler
        self.aufrufe: list[dict] = []

    def __call__(self, **kwargs):
        self.aufrufe.append(kwargs)
        if self.fehler is not None:
            raise self.fehler
        return self.ergebnis


class FakeRechercheAgentRunner:
    """Schreibt ein vorbereitetes Ergebnis-Array ohne Netz und Subprocess."""

    def __init__(self, *, fehler: Exception | None = None) -> None:
        self.fehler = fehler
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
        auftrag_pfad = Path(befehl[befehl.index("--file") + 1])
        auftrag = json.loads(auftrag_pfad.read_text(encoding="utf-8"))
        antwort = []
        for index, termin in enumerate(auftrag["termine"]):
            if index == 0:
                antwort.append(
                    {
                        "termin_id": termin["termin_id"],
                        "status": "gefunden",
                        "ergebnis": "Jahreszahlen übertroffen",
                        "quellen": ["https://www.destatis.de/presse/2026"],
                        "hinweis": "dpa-AFX",
                    }
                )
            else:
                antwort.append(
                    {
                        "termin_id": termin["termin_id"],
                        "status": "nicht_gefunden",
                        "ergebnis": "",
                        "quellen": [],
                        "hinweis": "Kein Treffer im Internet",
                    }
                )
        ziel = auftrag_pfad.parent / "recherche_ergebnisse.json"
        ziel.write_text(json.dumps(antwort, ensure_ascii=False), encoding="utf-8")
        return None


def _haupt_mit_recherche(root: Path, agent, *, schalter: bool = True):
    argv = ["--datum", DATUM, "--termin-datum", "2026-12-18"]
    if schalter:
        argv.append("--mit-recherche")
    return _haupt(root, argv, recherche_agent_runner=agent)


def test_a11_ohne_schalter_bleibt_default_und_ruft_keinen_agenten(tmp_path):
    _schreibe_beschaffung(tmp_path)
    agent = FakeRechercheAgentRunner()

    exit_code, ausgabe, fehler_ausgabe = _haupt_mit_recherche(
        tmp_path, agent, schalter=False
    )

    assert exit_code == 0, fehler_ausgabe
    assert fehler_ausgabe == ""
    assert agent.aufrufe == []
    assert not (
        tmp_path / "daten" / "laeufe" / DATUM / "recherche_auftrag.json"
    ).exists()
    e2e = _e2e_daten(tmp_path)
    assert e2e["recherchiert"] == 0
    assert e2e["nicht_gefunden"] == 12
    assert "recherchiert=0" in ausgabe
    assert "nicht_gefunden=12" in ausgabe
    inhalt = (tmp_path / "freitag.txt").read_text(encoding="utf-8")
    assert inhalt.count("Status: nicht_gefunden") == 12
    assert "https://" not in inhalt


def test_a11_mit_schalter_schreibt_normalisierte_ergebnisse(tmp_path):
    _schreibe_beschaffung(tmp_path)
    agent = FakeRechercheAgentRunner()

    exit_code, ausgabe, fehler_ausgabe = _haupt_mit_recherche(tmp_path, agent)

    assert exit_code == 0, fehler_ausgabe
    assert fehler_ausgabe == ""
    assert len(agent.aufrufe) == 1
    befehl = agent.aufrufe[0]["befehl"]
    assert befehl[befehl.index("--agent") + 1] == "rechercheur"
    assert befehl[befehl.index("--model") + 1] == "opencode-go/hy4-flash"
    auftrag_pfad = tmp_path / "daten" / "laeufe" / DATUM / "recherche_auftrag.json"
    assert Path(befehl[befehl.index("--file") + 1]) == auftrag_pfad
    assert auftrag_pfad.is_file()
    assert (auftrag_pfad.parent / "recherche_ergebnisse.json").is_file()

    inhalt = (tmp_path / "freitag.txt").read_text(encoding="utf-8")
    assert inhalt.count("Status: veroeffentlicht") == 1
    assert inhalt.count("Status: nicht_gefunden") == 11
    assert "Ergebnis: Jahreszahlen übertroffen" in inhalt
    assert "Quellen: https://www.destatis.de/presse/2026" in inhalt


def test_a11_mit_schalter_e2e_bericht_und_zusammenfassung_stimmen(tmp_path):
    _schreibe_beschaffung(tmp_path)

    exit_code, ausgabe, fehler_ausgabe = _haupt_mit_recherche(
        tmp_path, FakeRechercheAgentRunner()
    )

    assert exit_code == 0, fehler_ausgabe
    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "erfolg"
    assert e2e["recherchiert"] == 1
    assert e2e["nicht_gefunden"] == 11
    assert e2e["terminanzahl"] == 12
    assert e2e["schreibziele"] == ["freitag.txt"]
    assert "recherchiert=1" in ausgabe
    assert "nicht_gefunden=11" in ausgabe


def test_a11_mit_schalter_agentenfehler_fail_closed(tmp_path):
    _schreibe_beschaffung(tmp_path)
    agent = FakeRechercheAgentRunner(fehler=RuntimeError("Agent kaputt"))

    exit_code, ausgabe, fehler_ausgabe = _haupt_mit_recherche(tmp_path, agent)

    assert exit_code == 0, fehler_ausgabe
    assert fehler_ausgabe == ""
    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "erfolg"
    assert e2e["recherchiert"] == 0
    assert e2e["nicht_gefunden"] == 12
    inhalt = (tmp_path / "freitag.txt").read_text(encoding="utf-8")
    assert inhalt.count("Status: nicht_gefunden") == 12
    assert "https://" not in inhalt


def test_t83_e2e_erfolg_von_live_beleg_bis_tagesgenaue_wochendatei(tmp_path):
    _schreibe_beschaffung(tmp_path)
    lauf_pfad = tmp_path / "daten" / "laeufe" / DATUM / "lauf.json"
    lauf_vorher = lauf_pfad.read_bytes()
    runner = FakeRechercheRunner()

    # Der Fixture-Artikel trägt den 18.12.; der explizite Override erlaubt
    # den tagesgenauen Schreiblauf trotz abweichendem Bezugsdatum (16.12.).
    exit_code, ausgabe, fehler_ausgabe = _haupt(
        tmp_path,
        ["--datum", DATUM, "--termin-datum", "2026-12-18"],
        runner=runner,
    )

    assert exit_code == 0
    assert fehler_ausgabe == ""
    assert len(runner.auftraege) == 12
    assert all(
        isinstance(auftrag, RechercheAuftrag) for auftrag in runner.auftraege
    )
    assert all(
        auftrag.termin_datum == "2026-12-18" for auftrag in runner.auftraege
    )

    freitag = tmp_path / "freitag.txt"
    assert freitag.is_file()
    inhalt = freitag.read_text(encoding="utf-8")
    assert inhalt.startswith(
        "===== NEWSCHECK-AGGREGAT | 2026-12-18 | boerse-stuttgart | lauf="
    )
    assert inhalt.count("Termin:") == 12
    assert "Ergebnis: Jahreszahlen veröffentlicht" in inhalt
    assert "Status: veroeffentlicht" in inhalt
    assert (
        "Quellen: https://www.destatis.de/presse/2026 "
        "(abgerufen 2026-12-16T18:00:00+01:00)"
    ) in inhalt
    assert inhalt.count("Status: nicht_gefunden") == 11

    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "erfolg"
    assert e2e["bezugsdatum"] == DATUM
    assert e2e["datum"] == DATUM
    assert e2e["termin_datum"] == "2026-12-18"
    assert e2e["quelle"] == QUELLE
    assert e2e["artikel_url"] == ARTIKEL_URL
    assert e2e["lauf_id"]
    assert e2e["terminanzahl"] == 12
    assert e2e["recherchiert"] == 1
    assert e2e["nicht_gefunden"] == 11
    assert e2e["schreibziele"] == ["freitag.txt"]

    assert lauf_pfad.read_bytes() == lauf_vorher
    for dateiname in WOCHENDATEIEN:
        if dateiname != "freitag.txt":
            assert not (tmp_path / dateiname).exists()

    for teil in (
        "status=erfolg",
        "datum=2026-12-16",
        "termin_datum=2026-12-18",
        "terminanzahl=12",
        "recherchiert=1",
        "nicht_gefunden=11",
        "schreibziele=freitag.txt",
        "laufbericht=daten/laeufe/2026-12-16/lauf.json",
        "e2e_bericht=daten/laeufe/2026-12-16/e2e.json",
    ):
        assert teil in ausgabe


def _fall_wochendatei(
    root: Path,
    *,
    titel: str,
    argv: list[str],
    erwartete_datei: str,
    erwartetes_datum: str,
    mit_altbestand: bool = False,
) -> None:
    _schreibe_beschaffung(root, artikel_text=_artikel_mit_titel(titel))
    if mit_altbestand:
        (root / erwartete_datei).write_text("Altbestand\n", encoding="utf-8")
        (root / "montag.txt").write_text("Andere Woche\n", encoding="utf-8")

    exit_code, ausgabe, fehler_ausgabe = _haupt(root, argv)

    assert exit_code == 0
    assert fehler_ausgabe == ""
    e2e = _e2e_daten(root)
    lauf_id = e2e["lauf_id"]
    assert e2e["termin_datum"] == erwartetes_datum
    assert e2e["schreibziele"] == [erwartete_datei]

    ziel = root / erwartete_datei
    assert ziel.is_file()
    inhalt = ziel.read_text(encoding="utf-8")
    assert inhalt.startswith(
        f"===== NEWSCHECK-AGGREGAT | {erwartetes_datum} "
        f"| boerse-stuttgart | lauf={lauf_id} ====="
    )
    if mit_altbestand:
        archiv = (
            root
            / "daten"
            / "archiv"
            / "wochendateien"
            / lauf_id
            / erwartete_datei
        )
        assert archiv.read_text(encoding="utf-8") == "Altbestand\n"
        assert (root / "montag.txt").read_text(encoding="utf-8") == "Andere Woche\n"
    for dateiname in WOCHENDATEIEN:
        if dateiname == erwartete_datei:
            continue
        if mit_altbestand and dateiname == "montag.txt":
            continue
        assert not (root / dateiname).exists()


def test_t84_tagesgenaue_zuordnung_nur_exakt_mit_bezugsdatum(tmp_path):
    # Ohne Override muss das Titel-Datum exakt dem Bezugsdatum entsprechen;
    # das Schreibziel ist der Folgetag des Bezugsdatums.
    _fall_wochendatei(
        tmp_path / "a",
        titel="TAGESVORSCHAU: Termine am 16. Dezember 2026",
        argv=["--datum", "2026-12-16"],
        erwartete_datei="donnerstag.txt",
        erwartetes_datum="2026-12-17",
        mit_altbestand=True,
    )
    # Der explizite Override bleibt möglich und bestimmt das Schreibziel.
    _fall_wochendatei(
        tmp_path / "c",
        titel="TAGESVORSCHAU: Termine am 18. Dezember 2026",
        argv=["--datum", "2026-12-16", "--termin-datum", "2026-12-21"],
        erwartete_datei="montag.txt",
        erwartetes_datum="2026-12-21",
    )


@pytest.mark.parametrize(
    ("ordner", "titel", "hinweis"),
    [
        (
            "a_falsch",
            "TAGESVORSCHAU: Termine am 17. Dezember 2026",
            "2026-12-17",
        ),
        (
            "b_wochenende",
            "TAGESVORSCHAU: Termine am 19. Dezember 2026",
            "2026-12-19",
        ),
        ("c_ohne_datum", "TAGESVORSCHAU: Termine ohne Datum", "nicht verifizierbar"),
    ],
)
def test_t84b_abweichendes_titel_datum_bricht_ohne_writer_ab(
    tmp_path, ordner, titel, hinweis
):
    root = tmp_path / ordner
    _schreibe_beschaffung(root, artikel_text=_artikel_mit_titel(titel))
    (root / "montag.txt").write_text("Altbestand\n", encoding="utf-8")

    exit_code, ausgabe, _ = _haupt(root, ["--datum", DATUM])

    assert exit_code == 1
    assert "status=fehler" in ausgabe
    e2e = _e2e_daten(root)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"] == "termin_datum_abweichung"
    assert hinweis in e2e["fehler"]
    assert e2e["schreibziele"] == []
    assert e2e["archiviert"] == []
    # Keine neue Wochendatei, kein Archiv - der Altbestand bleibt unberührt.
    assert (root / "montag.txt").read_text(encoding="utf-8") == "Altbestand\n"
    for dateiname in WOCHENDATEIEN:
        if dateiname != "montag.txt":
            assert not (root / dateiname).exists(), dateiname
    assert not (root / "daten" / "archiv").exists()


def test_regression_bezug_16_12_schreibt_donnerstag_nicht_mittwoch(tmp_path):
    """Korrektur A9: 16.12.-Artikel bleibt Treffer, Ziel ist der 17.12."""
    _schreibe_beschaffung(
        tmp_path,
        artikel_text=_artikel_mit_titel(
            "TAGESVORSCHAU: Termine am 16. Dezember 2026"
        ),
    )
    (tmp_path / "donnerstag.txt").write_text("Altbestand\n", encoding="utf-8")
    exit_code, ausgabe, fehler_ausgabe = _haupt(tmp_path, ["--datum", DATUM])
    assert exit_code == 0
    assert fehler_ausgabe == ""
    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "erfolg"
    assert e2e["bezugsdatum"] == DATUM
    assert e2e["termin_datum"] == "2026-12-17"
    assert e2e["schreibziele"] == ["donnerstag.txt"]
    lauf_id = e2e["lauf_id"]
    ziel = tmp_path / "donnerstag.txt"
    assert ziel.is_file()
    assert ziel.read_text(encoding="utf-8").startswith(
        "===== NEWSCHECK-AGGREGAT | 2026-12-17 "
        f"| boerse-stuttgart | lauf={lauf_id} ====="
    )
    assert not (tmp_path / "mittwoch.txt").exists()
    archiv = (
        tmp_path / "daten" / "archiv" / "wochendateien" / lauf_id
        / "donnerstag.txt"
    )
    assert archiv.read_text(encoding="utf-8") == "Altbestand\n"
    assert "termin_datum=2026-12-17" in ausgabe
    assert "schreibziele=donnerstag.txt" in ausgabe
    for dateiname in WOCHENDATEIEN:
        if dateiname != "donnerstag.txt":
            assert not (tmp_path / dateiname).exists(), dateiname


def test_regression_artikel_17_12_bei_bezug_16_12_bricht_ab(tmp_path):
    """Kein +1-Fallback bei der Artikelauswahl: 17.12. ist eine Abweichung."""
    _schreibe_beschaffung(
        tmp_path,
        artikel_text=_artikel_mit_titel(
            "TAGESVORSCHAU: Termine am 17. Dezember 2026"
        ),
    )
    (tmp_path / "donnerstag.txt").write_text("Altbestand\n", encoding="utf-8")
    exit_code, ausgabe, _ = _haupt(tmp_path, ["--datum", DATUM])
    assert exit_code == 1
    assert "status=fehler" in ausgabe
    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"] == "termin_datum_abweichung"
    assert "2026-12-17" in e2e["fehler"]
    assert e2e["schreibziele"] == []
    assert e2e["archiviert"] == []
    assert (
        (tmp_path / "donnerstag.txt").read_text(encoding="utf-8")
        == "Altbestand\n"
    )
    assert not (tmp_path / "daten" / "archiv").exists()
    for dateiname in WOCHENDATEIEN:
        if dateiname != "donnerstag.txt":
            assert not (tmp_path / dateiname).exists(), dateiname


def test_t85_standard_runner_erfindet_nichts_und_e2e_bericht_vollstaendig(
    tmp_path,
):
    _schreibe_beschaffung(tmp_path)

    exit_code, ausgabe, fehler_ausgabe = _haupt(
        tmp_path, ["--datum", DATUM, "--termin-datum", "2026-12-18"]
    )

    assert exit_code == 0
    assert fehler_ausgabe == ""
    freitag = tmp_path / "freitag.txt"
    inhalt = freitag.read_text(encoding="utf-8")
    assert inhalt.count("Status: nicht_gefunden") == 12
    assert inhalt.count("\nErgebnis:\n") == 12
    assert inhalt.count("Quellen: -") == 12
    assert "http://" not in inhalt
    assert "https://" not in inhalt

    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "erfolg"
    assert e2e["recherchiert"] == 0
    assert e2e["nicht_gefunden"] == 12
    assert e2e["terminanzahl"] == 12
    assert e2e["belege"]
    assert "daten/roh/2026-12-16/artikel.txt" in e2e["belege"]
    assert e2e["artikel_url"] == ARTIKEL_URL
    assert e2e["bezugsdatum"] == DATUM
    assert e2e["termin_datum"] == "2026-12-18"
    assert e2e["lauf_id"]
    assert e2e["schreibziele"] == ["freitag.txt"]

    assert isinstance(KeinErgebnisRunner()(RechercheAuftrag(
        termin_id="t1",
        termin_datum="2026-12-18",
        kategorie="unternehmen",
        uhrzeit="07:00",
        land="DEU",
        subjekt="Beispiel AG",
        beschreibung="Beispiel AG, Jahreszahlen",
    )), dict)


def test_t86_fehlerpfade_schreiben_keine_wochendatei(tmp_path, monkeypatch):
    # (a) fehlende Beschaffungsbelege
    missing_lauf = tmp_path / "a_lauf"
    _schreibe_beschaffung(missing_lauf, schreibe_lauf=False)
    exit_code, _, _ = _haupt(missing_lauf, ["--datum", DATUM])
    assert exit_code == 1
    e2e = _e2e_daten(missing_lauf)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"]
    _keine_wochendatei(missing_lauf)

    missing_artikel = tmp_path / "a_artikel"
    _schreibe_beschaffung(missing_artikel, schreibe_artikel=False)
    exit_code, _, _ = _haupt(missing_artikel, ["--datum", DATUM])
    assert exit_code == 1
    e2e = _e2e_daten(missing_artikel)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"]
    _keine_wochendatei(missing_artikel)

    # (b) Beschaffung blockiert bzw. nicht gefunden
    blockiert = tmp_path / "b_blockiert"
    _schreibe_beschaffung(
        blockiert,
        lauf_status="blockiert",
        fehler="Übersicht blockiert (http_403)",
        fehler_code="http_403",
    )
    exit_code, _, _ = _haupt(blockiert, ["--datum", DATUM])
    assert exit_code == 3
    e2e = _e2e_daten(blockiert)
    assert e2e["status"] == "blockiert"
    assert e2e["fehler_code"] == "http_403"
    _keine_wochendatei(blockiert)

    nicht_gefunden = tmp_path / "b_nicht_gefunden"
    _schreibe_beschaffung(
        nicht_gefunden,
        lauf_status="nicht_gefunden",
        fehler="Kein Artikel gefunden",
    )
    exit_code, _, _ = _haupt(nicht_gefunden, ["--datum", DATUM])
    assert exit_code == 1
    e2e = _e2e_daten(nicht_gefunden)
    assert e2e["status"] == "nicht_gefunden"
    assert e2e["fehler_code"]
    _keine_wochendatei(nicht_gefunden)

    # (c) Artikeltext ohne Termine
    leer = tmp_path / "c_leer"
    _schreibe_beschaffung(leer, artikel_text=OHNE_TERMINE_TEXT)
    exit_code, _, _ = _haupt(
        leer, ["--datum", DATUM, "--termin-datum", "2026-12-18"]
    )
    assert exit_code == 1
    e2e = _e2e_daten(leer)
    assert e2e["status"] == "keine_termine"
    assert e2e["fehler_code"] == "keine_termine"
    _keine_wochendatei(leer)

    # (d) Writer wirft SchreibFehler, Zieldatei bleibt unverändert
    writer_fehler = tmp_path / "d_writer"
    _schreibe_beschaffung(writer_fehler)
    ziel = writer_fehler / "freitag.txt"
    ziel.write_text("Ziel unveraendert\n", encoding="utf-8")

    def kaputter_writer(*args, **kwargs):
        raise SchreibFehler("Schreiben fehlgeschlagen")

    monkeypatch.setattr(
        "aggregator.e2e_lauf.schreibe_wochendateien", kaputter_writer
    )
    exit_code, _, _ = _haupt(
        writer_fehler, ["--datum", DATUM, "--termin-datum", "2026-12-18"]
    )
    assert exit_code == 1
    e2e = _e2e_daten(writer_fehler)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"] == "writer_fehler"
    assert ziel.read_text(encoding="utf-8") == "Ziel unveraendert\n"
    for dateiname in WOCHENDATEIEN:
        if dateiname != "freitag.txt":
            assert not (writer_fehler / dateiname).exists()

    # (e) ungueltiges Datum: Exit 2, keine Dateien
    ungueltig = tmp_path / "e_ungueltig"
    exit_code, _, fehler_ausgabe = _haupt(
        ungueltig, ["--datum", "2026-02-30"]
    )
    assert exit_code == 2
    assert fehler_ausgabe
    assert not (ungueltig / "daten").exists()
    _keine_wochendatei(ungueltig)

    exit_code, _, fehler_ausgabe = _haupt(
        ungueltig, ["--datum", DATUM, "--termin-datum", "2026-13-01"]
    )
    assert exit_code == 2
    assert fehler_ausgabe
    assert not (ungueltig / "daten").exists()
    _keine_wochendatei(ungueltig)


def test_t87_mit_agent_nutzt_opencode_vertrag_und_protokolliert(tmp_path):
    _schreibe_beschaffung(tmp_path)
    ergebnis = FakeAgentRunnerErgebnis(
        ereignisse=[{"type": "text", "text": "Agent fertig"}],
        letzte_antwort="Agent fertig\n",
    )
    fake = FakeAgentRunner(ergebnis=ergebnis)

    exit_code, ausgabe, fehler_ausgabe = _haupt(
        tmp_path,
        ["--datum", DATUM, "--termin-datum", "2026-12-18", "--mit-agent"],
        agent_runner=fake,
    )

    assert exit_code == 0
    assert fehler_ausgabe == ""
    assert len(fake.aufrufe) == 1
    aufruf = fake.aufrufe[0]
    assert aufruf["datum"] == DATUM
    assert aufruf["agent"] == "news-browser"
    assert Path(aufruf["cwd"]) == tmp_path
    assert aufruf["opencode_bin"] == "opencode"
    auftrag_pfad = tmp_path / "daten" / "laeufe" / DATUM / "auftrag.json"
    assert Path(aufruf["auftrag_pfad"]) == auftrag_pfad
    assert aufruf["prompt"]
    prompt = aufruf["prompt"]
    assert f"python3 -m aggregator.recherche_lauf --datum {DATUM}" in prompt
    assert "ohne --layout" in prompt
    assert "Standardmodus ist der echte Moli-Browser, kein Fixture" in prompt
    assert "Bei status != erfolg keine Umgehungs-/Layout-Versuche" in prompt

    befehl = baue_opencode_befehl(
        aufruf["datum"],
        aufruf["auftrag_pfad"],
        aufruf["prompt"],
        opencode_bin=aufruf["opencode_bin"],
        agent=aufruf["agent"],
    )
    assert " ".join(befehl).startswith(
        "opencode run --standalone --agent news-browser --format json --auto"
    )

    auftrag = json.loads(auftrag_pfad.read_text(encoding="utf-8"))
    assert auftrag["datum"] == DATUM
    assert auftrag["belegpfad"] == "daten/roh/2026-12-16/artikel.txt"

    events_pfad = tmp_path / "daten" / "laeufe" / DATUM / "opencode_events.jsonl"
    antwort_pfad = tmp_path / "daten" / "laeufe" / DATUM / "agent_antwort.txt"
    assert events_pfad.is_file()
    assert antwort_pfad.read_text(encoding="utf-8") == "Agent fertig\n"
    events = [
        json.loads(zeile)
        for zeile in events_pfad.read_text(encoding="utf-8").splitlines()
        if zeile.strip()
    ]
    assert events == [{"type": "text", "text": "Agent fertig"}]

    assert (tmp_path / "freitag.txt").is_file()
    e2e = _e2e_daten(tmp_path)
    assert e2e["status"] == "erfolg"
    for rel in (
        "daten/laeufe/2026-12-16/auftrag.json",
        "daten/laeufe/2026-12-16/opencode_events.jsonl",
        "daten/laeufe/2026-12-16/agent_antwort.txt",
    ):
        assert rel in e2e["belege"]

    # Fake-Fehler: Agent läuft nicht erfolgreich, Pipeline startet nicht
    fehler_root = tmp_path / "fehler"
    _schreibe_beschaffung(fehler_root)
    fehler_fake = FakeAgentRunner(
        ergebnis=FakeAgentRunnerErgebnis(
            exit_code=1,
            letzte_antwort="kaputt",
            fehler="OpenCode abgebrochen",
            fehler_code="opencode_exitcode",
        )
    )
    exit_code, ausgabe, _ = _haupt(
        fehler_root,
        ["--datum", DATUM, "--mit-agent"],
        agent_runner=fehler_fake,
    )
    assert exit_code == 1
    assert "status=fehler" in ausgabe
    assert (fehler_root / "daten/laeufe/2026-12-16/auftrag.json").is_file()
    assert not (fehler_root / "freitag.txt").exists()
    _keine_wochendatei(fehler_root)
    e2e = _e2e_daten(fehler_root)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"] == "opencode_exitcode"
    assert e2e["terminanzahl"] == 0
    assert e2e["schreibziele"] == []

    # Fake-Exception: ebenfalls sauberer Abbruch ohne Wochendatei
    ausnahme_root = tmp_path / "ausnahme"
    _schreibe_beschaffung(ausnahme_root)
    ausnahme_fake = FakeAgentRunner(fehler=RuntimeError("Start kaputt"))
    exit_code, _, _ = _haupt(
        ausnahme_root,
        ["--datum", DATUM, "--mit-agent"],
        agent_runner=ausnahme_fake,
    )
    assert exit_code == 1
    _keine_wochendatei(ausnahme_root)
    e2e = _e2e_daten(ausnahme_root)
    assert e2e["status"] == "fehler"
    assert e2e["fehler_code"]


class _FakeProzess:
    """Minimaler Prozess-Ersatz für run_opencode (kein echter OpenCode)."""

    returncode = 0

    def communicate(self, timeout=None):
        return "", ""

    def terminate(self):
        pass

    def kill(self):
        pass


def test_k2_prozess_start_wrapper_setzt_modell_genau_einmal(tmp_path):
    befehl = baue_opencode_befehl(DATUM, tmp_path / "auftrag.json", "Prompt")
    aufrufe: list = []
    def fake_popen(argv, **kwargs):
        aufrufe.append((list(argv), kwargs))
        return _FakeProzess()
    wrapper = _baue_prozess_start_mit_modell(
        STANDARD_MODELL, popen=fake_popen
    )
    kwargs = {"text": True, "encoding": "utf-8", "cwd": tmp_path}
    wrapper(befehl, **kwargs)
    assert len(aufrufe) == 1
    argv, empfangene_kwargs = aufrufe[0]
    assert empfangene_kwargs == kwargs
    assert argv.count("--model") == 1
    assert argv.count(STANDARD_MODELL) == 1
    modell_index = argv.index("--model")
    assert argv[modell_index + 1] == STANDARD_MODELL
    assert modell_index < argv.index("--agent")
    assert argv == [*befehl[:3], "--model", STANDARD_MODELL, *befehl[3:]]
    # Idempotent: ein bereits vorhandenes --model wird nicht verdoppelt.
    wrapper(argv, **kwargs)
    assert aufrufe[1][0] == argv
    assert aufrufe[1][0].count("--model") == 1


def test_k2_default_agent_runner_liefert_modell_im_echten_argv(
    tmp_path, monkeypatch
):
    _schreibe_beschaffung(tmp_path)
    aufrufe: list[list[str]] = []
    def fake_popen(argv, **kwargs):
        aufrufe.append(list(argv))
        return _FakeProzess()
    original = _baue_prozess_start_mit_modell
    def baue_mit_fake(modell, popen=None):
        return original(modell, popen=fake_popen)
    monkeypatch.setattr(
        "aggregator.e2e_lauf._baue_prozess_start_mit_modell", baue_mit_fake
    )
    exit_code, ausgabe, fehler_ausgabe = _haupt(
        tmp_path,
        ["--datum", DATUM, "--termin-datum", "2026-12-18", "--mit-agent"],
    )
    assert exit_code == 0, fehler_ausgabe
    assert fehler_ausgabe == ""
    assert len(aufrufe) == 1
    argv = aufrufe[0]
    assert argv.count("--model") == 1
    assert argv.count(STANDARD_MODELL) == 1
    assert argv[:5] == [
        "opencode",
        "run",
        "--standalone",
        "--model",
        STANDARD_MODELL,
    ]
    assert argv[argv.index("--agent") + 1] == "news-browser"
    assert argv[argv.index("--format") + 1] == "json"
    assert "--auto" in argv
    assert (tmp_path / "daten" / "laeufe" / DATUM / "auftrag.json").is_file()
    # CLI-Override --model wird bis in den echten argv durchgereicht.
    custom_root = tmp_path / "custom"
    _schreibe_beschaffung(custom_root)
    exit_code, _, _ = _haupt(
        custom_root,
        [
            "--datum", DATUM,
            "--termin-datum", "2026-12-18",
            "--mit-agent",
            "--model", "opencode-go/test",
        ],
    )
    assert exit_code == 0
    assert len(aufrufe) == 2
    assert aufrufe[1][aufrufe[1].index("--model") + 1] == "opencode-go/test"
