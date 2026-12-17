"""Tests für die Risikobewertung aus Tages- und Wochenvorschau (A12)."""

import fcntl
import json
import threading
import time
from datetime import date
from pathlib import Path

import pytest

from aggregator.parser import Termin
from aggregator.risikobewertung_lauf import (
    WochenvorschauTermin,
    bewerte_eintrag,
    bewerte_termine,
    beschaffe_wochenvorschau,
    ergaenze_zieldatei,
    extrahiere_wochenvorschau,
    finde_wochenvorschau_eintrag,
    fuehre_risikobewertung,
    formatiere_block,
    lade_erwartung,
    lies_tagesvorschau_aus_zieldatei,
    quervergleich_fassungen,
)

FIXTURES = Path(__file__).parent / "fixtures" / "risikobewertung"
BEZUGSDATUM = date(2026, 12, 16)
NACHRICHTEN_ID = "6253425828455213106"
PROJEKT_ROOT = Path(__file__).resolve().parents[2]


def _eintraege() -> list[dict]:
    return json.loads(
        (FIXTURES / "nachrichten_eintraege.json").read_text(encoding="utf-8")
    )


def _wochenvorschau_text() -> str:
    eintrag = finde_wochenvorschau_eintrag(_eintraege())
    assert eintrag is not None
    return beschaffe_wochenvorschau([eintrag]).text


def _termine() -> list[WochenvorschauTermin]:
    eintrag = finde_wochenvorschau_eintrag(_eintraege())
    assert eintrag is not None
    return extrahiere_wochenvorschau(
        beschaffe_wochenvorschau([eintrag]).text,
        bezugsdatum=BEZUGSDATUM,
        quelle_url=eintrag["url"],
        nachrichten_id=str(eintrag["id"]),
        rohdaten_pfad="daten/roh/2026-12-16/nachrichten_eintraege.json",
    )


def _termin_mit_quelle(**ueberschreibungen) -> WochenvorschauTermin:
    werte = {
        "termin_id": "abc123",
        "datum": "2026-12-17",
        "uhrzeit": "14:30",
        "kategorie": "konjunktur",
        "land": "USA",
        "titel": "Verbraucherpreise 11/26",
        "beschreibung": "USA: Verbraucherpreise 11/26",
        "quelle": "boerse-stuttgart",
        "quelle_url": "https://www.boerse-stuttgart.de/nachrichten/detail/x",
        "rohdaten_pfad": "daten/roh/2026-12-16/nachrichten_eintraege.json",
        "nachrichten_id": NACHRICHTEN_ID,
    }
    werte.update(ueberschreibungen)
    return WochenvorschauTermin(**werte)


# --- A12.1: Datenvertrag / Fixtures ------------------------------------------------


def test_a12_01_fixture_enthaelt_echte_wochenvorschau_nachricht():
    eintraege = _eintraege()
    treffer = [e for e in eintraege if str(e.get("id")) == NACHRICHTEN_ID]
    assert len(treffer) == 1
    assert treffer[0]["titel"].startswith("WOCHENVORSCHAU: Termine bis")


# --- A12.2: Wochenvorschau-Extraktor -----------------------------------------------


def test_a12_02_extraktor_liefert_datum_uhrzeit_titel():
    termine = _termine()
    assert len(termine) >= 7
    preise = [t for t in termine if t.titel == "Verbraucherpreise 11/26"]
    assert len(preise) == 1
    assert preise[0].datum == "2026-12-17"
    assert preise[0].uhrzeit == "14:30"
    assert preise[0].kategorie == "konjunktur"
    assert preise[0].land == "USA"


def test_a12_02_extraktor_weist_tagessaections_korrekte_daten_zu():
    termine = _termine()
    daten = {t.datum for t in termine}
    assert daten == {"2026-12-17", "2026-12-18", "2026-12-21"}
    erzeuger = [t for t in termine if t.titel == "Erzeugerpreise 11/26"]
    assert len(erzeuger) == 1
    assert erzeuger[0].datum == "2026-12-21"


def test_a12_02_extraktor_ignoriert_einleitung_und_trennlinien():
    termine = _termine()
    assert all("dpa-AFX" not in t.beschreibung for t in termine)
    assert all("---" not in t.beschreibung for t in termine)
    hinweis = [t for t in termine if t.kategorie == "sonstiges"]
    assert any("Feiertag" in t.beschreibung for t in hinweis)


def test_a12_02_extraktor_leertext_gibt_leere_liste():
    assert extrahiere_wochenvorschau("", bezugsdatum=BEZUGSDATUM) == []


def test_a12_02_extraktor_erkennt_jahreswechsel():
    text = (
        "MONTAG, DEN 4. JANUAR\n\nTERMINE KONJUNKTUR\n"
        "08:00 DEU: Verbraucherpreise 12/26\n"
    )
    termine = extrahiere_wochenvorschau(text, bezugsdatum=date(2026, 12, 30))
    assert termine[0].datum == "2027-01-04"


# --- A12.3: Beschaffung / Quervergleich -------------------------------------------


def test_a12_03_finde_wochenvorschau_nachricht():
    eintrag = finde_wochenvorschau_eintrag(_eintraege())
    assert eintrag is not None
    assert str(eintrag["id"]) == NACHRICHTEN_ID


def test_a12_03_beschaffung_erfassen_quelle_und_text():
    quelle = beschaffe_wochenvorschau(_eintraege(), bezugsdatum=BEZUGSDATUM)
    assert quelle.gefunden is True
    assert str(quelle.nachrichten_id) == NACHRICHTEN_ID
    assert "DONNERSTAG, DEN 17. DEZEMBER" in quelle.text


def test_a12_03_beschaffung_ohne_nachricht_ist_nicht_gefunden():
    quelle = beschaffe_wochenvorschau(
        [{"id": "1", "titel": "Marktbericht", "text": "nur Markt"}],
        bezugsdatum=BEZUGSDATUM,
    )
    assert quelle.gefunden is False
    assert extrahiere_wochenvorschau(quelle.text, bezugsdatum=BEZUGSDATUM) == []


def test_a12_03_quervergleich_findet_bestehende_fassungen(tmp_path):
    (tmp_path / "quervergleich.md").write_text(
        (FIXTURES / "quervergleich.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    fassungen = quervergleich_fassungen(tmp_path)
    assert fassungen
    assert any(
        "25. Dezember 2026" in f["titel"] for f in fassungen
    )


# --- A12.4: Regelbasierte Bewertung -----------------------------------------------


def test_a12_04_bewertung_ordnung_relevanz_risiko_begruendung_quelle():
    bewertung = bewerte_eintrag(_termin_mit_quelle())
    assert bewertung.marktrelevanz == "hoch"
    assert bewertung.risiko == "hoch"
    assert bewertung.status == "veroeffentlicht"
    assert bewertung.regel is not None
    assert bewertung.begruendung
    assert bewertung.quelle


def test_a12_04_bewertung_nennt_vorhandene_okf_regeldatei():
    bewertung = bewerte_eintrag(_termin_mit_quelle())
    assert (PROJEKT_ROOT / f"{bewertung.regel}.md").exists()


def test_a12_04_gerichtstermin_wird_bewertet():
    bewertung = bewerte_eintrag(
        _termin_mit_quelle(
            titel="Bundesgerichtshof",
            beschreibung="DEU: Bundesgerichtshof entscheidet zu Streit",
            kategorie="sonstiges",
            uhrzeit="12:00",
        )
    )
    assert bewertung.status == "veroeffentlicht"
    assert bewertung.regel is not None
    assert bewertung.marktrelevanz in {"hoch", "mittel"}


def test_a12_04_ohne_quelle_nicht_gefunden_und_nicht_bewertbar():
    bewertung = bewerte_eintrag(
        _termin_mit_quelle(
            quelle_url=None, rohdaten_pfad=None, nachrichten_id=None
        )
    )
    assert bewertung.status == "nicht_gefunden"
    assert bewertung.marktrelevanz == "nicht_gefunden"
    assert bewertung.risiko == "nicht_bewertbar"
    assert bewertung.regel is None
    assert "nicht bewertbar" in bewertung.begruendung
    assert bewertung.quelle == "nicht_gefunden"


def test_a12_04_marktstimmung_geht_als_faktor_ein():
    bewertung = bewerte_eintrag(
        _termin_mit_quelle(), marktstimmung="zinsangst"
    )
    assert bewertung.marktstimmung == "zinsangst"


def test_a12_04_bewertet_termine_aus_beiden_quellen():
    termine = _termine()
    bewertungen = bewerte_termine(termine)
    assert len(bewertungen) == len(termine)
    assert all(b.status == "veroeffentlicht" for b in bewertungen)


def test_a12_04_parser_termin_ist_bewertbar():
    from aggregator.parser import Termin, parse_tagesvorschau

    tage = parse_tagesvorschau(
        "TERMINE KONJUNKTUR\n14:30 USA: Verbraucherpreise 11/26\n",
        bezugsdatum=BEZUGSDATUM,
        rohdaten_pfad="daten/roh/2026-12-16/tagesvorschau.txt",
    )
    assert len(tage) == 1
    assert isinstance(tage[0], Termin)
    bewertung = bewerte_eintrag(tage[0])
    assert bewertung.status == "veroeffentlicht"


# --- A12.5: Additiver Writer -------------------------------------------------------


def test_a12_05_writer_ergaenzt_abschnitte_ohne_altbestand_zu_berschreiben(tmp_path):
    ziel = tmp_path / "donnerstag.txt"
    alt = [
        "===== NEWSCHECK-AGGREGAT | 2026-12-17 | boerse-stuttgart "
        "| lauf=fb015b8f7f58 =====",
        "[TERMINE KONJUNKTUR]",
        "Termin: 14:30 | USA | Verbraucherpreise",
        "===== ENDE NEWSCHECK-AGGREGAT | lauf=fb015b8f7f58 =====",
        "",
    ]
    ziel.write_text("\n".join(alt), encoding="utf-8")

    ergebnis = ergaenze_zieldatei(
        ziel,
        termine=_termine(),
        bewertungen=bewerte_termine(_termine()),
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="a12test01",
    )
    text = ziel.read_text(encoding="utf-8")
    assert ergebnis.geschrieben is True
    assert text.startswith("\n".join(alt))
    assert "# WOCHENVORSCHAU" in text
    assert "# RISIKOBEWERTUNG" in text
    assert "===== ENDE NEWSCHECK-RISIKOBEWERTUNG | lauf=a12test01 =====" in text


def test_a12_05_writer_ist_idempotent(tmp_path):
    ziel = tmp_path / "donnerstag.txt"
    ziel.write_text("Altbestand\n", encoding="utf-8")
    args = {
        "termine": _termine(),
        "bewertungen": bewerte_termine(_termine()),
        "datum": BEZUGSDATUM,
        "quelle": "boerse-stuttgart",
        "lauf_id": "a12test02",
    }
    ergaenze_zieldatei(ziel, **args)
    erneut = ergaenze_zieldatei(ziel, **args)
    assert erneut.geschrieben is False
    assert ziel.read_text(encoding="utf-8").count("# WOCHENVORSCHAU") == 1


# --- A12.6: Eigener Runner (trocken, ohne Live-Schreiben) --------------------------


def test_a12_06_runner_liest_fixture_und_schreibt_nicht_standardmaessig(tmp_path):
    ziel = tmp_path / "donnerstag.txt"
    ziel.write_text("Altbestand\n", encoding="utf-8")
    ergebnis = fuehre_risikobewertung(
        tmp_path,
        datum=BEZUGSDATUM,
        eintraege_pfad=FIXTURES / "nachrichten_eintraege.json",
        lauf_id="a12test03",
    )
    assert ergebnis.status == "erfolg"
    assert ergebnis.termine
    assert ergebnis.bewertungen
    assert "# WOCHENVORSCHAU" in ergebnis.bericht
    assert "# RISIKOBEWERTUNG" in ergebnis.bericht
    assert ziel.read_text(encoding="utf-8") == "Altbestand\n"


def test_a12_06_runner_schreibt_nur_auf_anforderung(tmp_path):
    ziel = tmp_path / "donnerstag.txt"
    ziel.write_text("Altbestand\n", encoding="utf-8")
    ergebnis = fuehre_risikobewertung(
        tmp_path,
        datum=BEZUGSDATUM,
        eintraege_pfad=FIXTURES / "nachrichten_eintraege.json",
        lauf_id="a12test04",
        schreiben=True,
    )
    assert ergebnis.schreib_ergebnis is not None
    assert ergebnis.schreib_ergebnis.geschrieben is True
    assert "# RISIKOBEWERTUNG" in ziel.read_text(encoding="utf-8")


def test_a12_06_runner_ohne_beleg_meldet_nicht_gefunden(tmp_path):
    ergebnis = fuehre_risikobewertung(
        tmp_path,
        datum=BEZUGSDATUM,
        eintraege_pfad=tmp_path / "fehlt.json",
    )
    assert ergebnis.status == "nicht_gefunden"
    assert ergebnis.termine == ()
    assert ergebnis.schreib_ergebnis is None


# --- A12.7: Verifikation -----------------------------------------------------------


def test_a12_07_bericht_enthaelt_keine_erfundenen_zahlen_ohne_beleg():
    bewertungen = bewerte_termine(
        [_termin_mit_quelle(quelle_url=None, rohdaten_pfad=None, nachrichten_id=None)]
    )
    bericht = "\n".join(
        [bewertung.begruendung for bewertung in bewertungen]
        + [bewertung.quelle for bewertung in bewertungen]
    )
    assert "nicht bewertbar" in bericht
    assert "nicht_gefunden" in bericht


# --- Rücklauf: Fix 1 (TOCTOU) ------------------------------------------------------


def test_a12_05_sperre_schuetzt_read_marker_write_vor_ueberschreiben(tmp_path):
    """Ein Parallellauf darf den Block eines anderen Laufs nicht verlieren."""

    ziel = tmp_path / "donnerstag.txt"
    ziel.write_text("Altbestand\n", encoding="utf-8")
    termine = _termine()
    bewertungen = bewerte_termine(termine)
    gemeinsam = {
        "termine": termine,
        "bewertungen": bewertungen,
        "datum": BEZUGSDATUM,
        "quelle": "boerse-stuttgart",
    }

    lock_pfad = (
        tmp_path / "daten" / "locks" / "risikobewertung" / "donnerstag.txt.lock"
    )
    lock_pfad.parent.mkdir(parents=True, exist_ok=True)
    lock = lock_pfad.open("a+", encoding="utf-8")
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX)

    fertig: list = []
    fehler: list = []

    def schreiber() -> None:
        try:
            fertig.append(
                ergaenze_zieldatei(ziel, lauf_id="a12sperreB", **gemeinsam)
            )
        except Exception as exc:  # pragma: no cover - Diagnose im Test
            fehler.append(exc)

    thread = threading.Thread(target=schreiber)
    thread.start()
    time.sleep(0.1)  # Der zweite Lauf hat gelesen bzw. wartet auf die Sperre.

    block_a = formatiere_block(
        termine,
        bewertungen,
        datum=BEZUGSDATUM,
        quelle="boerse-stuttgart",
        lauf_id="a12sperreA",
    )
    with ziel.open("a", encoding="utf-8") as datei:
        datei.write("\n" + block_a)

    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    lock.close()
    thread.join(timeout=10)

    assert not thread.is_alive()
    assert not fehler
    assert len(fertig) == 1 and fertig[0].geschrieben is True
    text = ziel.read_text(encoding="utf-8")
    assert "===== ENDE NEWSCHECK-RISIKOBEWERTUNG | lauf=a12sperreA =====" in text
    assert "===== ENDE NEWSCHECK-RISIKOBEWERTUNG | lauf=a12sperreB =====" in text


# --- Rücklauf: Fix 2 (A11-Tagesvorschau) -------------------------------------------


def test_a12_02_a11_block_wird_nur_lesend_als_tagesvorschau_genommen():
    bestand = FIXTURES / "donnerstag_bestand.txt"
    vorher = bestand.read_bytes()

    termine = lies_tagesvorschau_aus_zieldatei(
        bestand, bezugsdatum=BEZUGSDATUM
    )

    assert len(termine) == 4  # alle Blöcke, nach Termin-ID dedupliziert
    assert all(isinstance(t, Termin) for t in termine)
    assert {t.subjekt for t in termine} == {
        "Alter Termin aus Vorlauf",
        "Thyssenkrupp Nucera",
        "Verbraucherpreise 11/26",
        "Handelsbilanz 11/26",
    }
    assert len([t for t in termine if t.quelle_url]) == 2
    assert bestand.read_bytes() == vorher  # keine einzige Byte-Änderung


def test_a12_02_a11_termine_sind_bewertbar_ohne_beleg_bleiben_nicht_gefunden():
    termine = lies_tagesvorschau_aus_zieldatei(
        FIXTURES / "donnerstag_bestand.txt", bezugsdatum=BEZUGSDATUM
    )
    bewertungen = bewerte_termine(termine)
    assert len(bewertungen) == 4
    assert [b.status for b in bewertungen].count("nicht_gefunden") == 2
    preise = [b for b in bewertungen if b.titel == "Verbraucherpreise 11/26"]
    assert preise[0].status == "veroeffentlicht"
    assert preise[0].regel == "okf-regeln/regel-zinsangst-good-news-bad-news"
    assert "donnerstag" in preise[0].quelle


def test_a12_02_recherchierte_variante_gewinnt_gegen_unrecherchiertes_duplikat(
    tmp_path,
):
    """Ein jüngerer leerer Block darf keine echten A11-Belege verdrängen."""

    aelter = (
        "===== NEWSCHECK-AGGREGAT | 2026-12-17 | boerse-stuttgart | lauf=aelter =====\n"
        "[TERMINE KONJUNKTUR]\n"
        "Termin: 14:30 | USA | Verbraucherpreise 11/26\n"
        "Beschreibung: Verbraucherpreise 11/26\n"
        "Ergebnis: Echte Meldung.\n"
        "Status: veroeffentlicht\n"
        "Quellen: https://www.reuters.com/world/uk/uk-inflation-2026-12-16 "
        "(abgerufen 2026-12-17T08:00:00+01:00)\n"
        "===== ENDE NEWSCHECK-AGGREGAT | lauf=aelter ====="
    )
    neuer = (
        "===== NEWSCHECK-AGGREGAT | 2026-12-17 | boerse-stuttgart | lauf=neuer =====\n"
        "[TERMINE KONJUNKTUR]\n"
        "Termin: 14:30 | USA | Verbraucherpreise 11/26\n"
        "Beschreibung: Verbraucherpreise 11/26\n"
        "Ergebnis:\n"
        "Status: nicht_gefunden\n"
        "Quellen: -\n"
        "===== ENDE NEWSCHECK-AGGREGAT | lauf=neuer ====="
    )
    ziel = tmp_path / "donnerstag.txt"
    for bloecke in ((aelter, neuer), (neuer, aelter)):
        ziel.write_text("\n\n".join(bloecke) + "\n", encoding="utf-8")
        termine = lies_tagesvorschau_aus_zieldatei(
            ziel, bezugsdatum=BEZUGSDATUM
        )
        assert len(termine) == 1  # kein Duplikat
        assert (termine[0].quelle_url or "").startswith(
            "https://www.reuters.com/"
        )
        assert "#lauf=aelter" in (termine[0].rohdaten_pfad or "")
        assert bewerte_eintrag(termine[0]).status == "veroeffentlicht"


def test_a12_06_runner_nimmt_a11_tagesvorschau_zusaetzlich_auf(tmp_path):
    bestand = FIXTURES / "donnerstag_bestand.txt"
    vorher = bestand.read_bytes()
    ergebnis = fuehre_risikobewertung(
        tmp_path,
        datum=BEZUGSDATUM,
        eintraege_pfad=FIXTURES / "nachrichten_eintraege.json",
        zieldatei_pfad=bestand,
        lauf_id="a12runnerA11",
    )
    assert ergebnis.status == "erfolg"
    assert len(ergebnis.tages_termine) == 4
    assert len(ergebnis.bewertungen) == len(ergebnis.termine) + 4
    assert "# TAGESVORSCHAU" in ergebnis.bericht
    assert ergebnis.schreib_ergebnis is None
    assert bestand.read_bytes() == vorher


# --- Rücklauf: Fix 3 (erwartung.md als Beleg) --------------------------------------


def test_a12_03_erwartung_als_beleg_wird_genannt(tmp_path):
    (tmp_path / "okf-regeln").mkdir()
    (tmp_path / "okf-regeln" / "regel-vorhanden.md").write_text(
        "# Regel", encoding="utf-8"
    )
    (tmp_path / "erwartung.md").write_text(
        "---\n"
        "bezugsregel: regel-vorhanden\n"
        "datum: 2026-12-17\n"
        "richtung: neutral\n"
        "spanne_untere: 519.00\n"
        "spanne_obere: 527.00\n"
        "volumen: niedrig\n"
        "konfidenz: 0.85\n"
        "---\n",
        encoding="utf-8",
    )

    beleg = lade_erwartung(tmp_path)
    assert beleg is not None and beleg.gueltig
    assert beleg.bezugsregel == "okf-regeln/regel-vorhanden"

    bewertung = bewerte_eintrag(_termin_mit_quelle(), erwartung=beleg)
    assert "erwartung.md" in bewertung.quelle
    assert "okf-regeln/regel-vorhanden" in bewertung.begruendung
    assert "519.00" not in bewertung.begruendung  # Preisspanne ist kein Risikomaß


def test_a12_03_erwartung_ohne_existierende_regel_wird_nicht_zitiert(tmp_path):
    (tmp_path / "erwartung.md").write_text(
        "---\nbezugsregel: regel-gibt-es-nicht\n---\n", encoding="utf-8"
    )
    beleg = lade_erwartung(tmp_path)
    assert beleg is not None and beleg.gueltig is False
    bewertung = bewerte_eintrag(_termin_mit_quelle(), erwartung=beleg)
    assert "erwartung.md" not in bewertung.quelle


def test_a12_03_fehlende_erwartung_ist_kein_beleg(tmp_path):
    assert lade_erwartung(tmp_path) is None
    bewertung = bewerte_eintrag(
        _termin_mit_quelle(
            quelle_url=None, rohdaten_pfad=None, nachrichten_id=None
        ),
        erwartung=lade_erwartung(PROJEKT_ROOT),
    )
    assert bewertung.status == "nicht_gefunden"
    assert bewertung.risiko == "nicht_bewertbar"


def test_a12_03_echte_erwartung_ist_verifizierbar():
    beleg = lade_erwartung(PROJEKT_ROOT)
    assert beleg is not None and beleg.gueltig
    assert (PROJEKT_ROOT / f"{beleg.bezugsregel}.md").is_file()


# --- Rücklauf: TDD-Fall 5 (Stichprobe gegen echte Rohdaten, nur lesend) -------------


ECHTE_ROHDATEN = (
    PROJEKT_ROOT / "daten" / "roh" / "2026-12-16" / "nachrichten_eintraege.json"
)


@pytest.mark.skipif(
    not ECHTE_ROHDATEN.is_file(),
    reason="echte Rohdaten liegen nicht vor (daten/roh ist gitignored)",
)
def test_a12_07_stichprobe_gegen_echte_rohdaten_nur_lesend():
    daten = json.loads(ECHTE_ROHDATEN.read_text(encoding="utf-8"))
    assert len(daten) >= 250

    eintrag = finde_wochenvorschau_eintrag(daten)
    assert eintrag is not None
    assert "6253425828455213106" in eintrag["url"]

    quelle = beschaffe_wochenvorschau(
        daten,
        bezugsdatum=BEZUGSDATUM,
        rohdaten_pfad=ECHTE_ROHDATEN.as_posix(),
    )
    assert str(quelle.nachrichten_id) == NACHRICHTEN_ID
    # Die Moli-Einträge enthalten nur Titel/URL, keinen Article-Body:
    # ohne Text darf nichts erfunden werden.
    assert quelle.gefunden is False
    assert extrahiere_wochenvorschau(
        quelle.text, bezugsdatum=BEZUGSDATUM
    ) == []

    ziel = PROJEKT_ROOT / "donnerstag.txt"
    vorher = ziel.read_bytes()
    ergebnis = fuehre_risikobewertung(
        PROJEKT_ROOT,
        datum=BEZUGSDATUM,
        lauf_id="a12liveprobe",
        schreiben=False,
    )
    assert ziel.read_bytes() == vorher
    assert ergebnis.schreib_ergebnis is None
    assert ergebnis.status == "erfolg"  # A11-Tagesvorschau ist echt vorhanden
    assert len(ergebnis.tages_termine) > 0
    assert "# RISIKOBEWERTUNG" in ergebnis.bericht
    assert ergebnis.erwartung is not None and ergebnis.erwartung.gueltig

    # Stichprobe aus der echten A11-Tagesvorschau gegen die Quelle prüfen.
    stichprobe = [
        b
        for b in ergebnis.bewertungen
        if b.titel == "Verbraucherpreise 11/26"
    ]
    assert stichprobe
    assert all(b.status == "veroeffentlicht" for b in stichprobe)
    assert all(
        b.regel == "okf-regeln/regel-zinsangst-good-news-bad-news"
        for b in stichprobe
    )
    assert all("http" in b.quelle for b in stichprobe)
    assert all("donnerstag.txt" in b.quelle for b in stichprobe)
    assert all("erwartung.md" in b.quelle for b in stichprobe)
