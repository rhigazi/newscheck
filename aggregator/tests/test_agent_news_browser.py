"""Tests für die Agentendatei `news-browser` (A9, P12)."""

from pathlib import Path

import yaml

AGENT_DATEI = (
    Path(__file__).resolve().parents[2]
    / ".opencode"
    / "agents"
    / "news-browser.md"
)

EDIT_ERLAUBT = {"daten/roh/**", "daten/laeufe/**"}
SHELL_ERLAUBT = {
    "/root/.local/bin/moli *",
    "python3 -m aggregator.live_lauf *",
    "python3 -m aggregator.browser *",
    "python3 -m aggregator.recherche_lauf *",
}


def _lade_agentendatei() -> tuple[dict, str]:
    assert AGENT_DATEI.exists()
    text = AGENT_DATEI.read_text(encoding="utf-8")
    teile = text.split("---", 2)
    assert len(teile) == 3
    daten = yaml.safe_load(teile[1])
    assert isinstance(daten, dict)
    return daten, teile[2]


def test_t82_agentendatei_news_browser_fail_closed_mit_rueckwaertsblaettern():
    daten, body = _lade_agentendatei()

    assert daten["mode"] == "subagent"
    assert daten["description"]
    permissions = daten["permissions"]
    assert isinstance(permissions, list)
    for eintrag in permissions:
        assert set(eintrag) == {"action", "resource", "effect"}

    eintraege = {
        (eintrag["action"], eintrag["resource"], eintrag["effect"])
        for eintrag in permissions
    }

    assert ("edit", "**", "deny") in eintraege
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
    assert edit_erlaubt == EDIT_ERLAUBT
    shell_erlaubt = {
        resource
        for action, resource, effect in eintraege
        if action == "shell" and effect == "allow"
    }
    assert shell_erlaubt == SHELL_ERLAUBT

    # Autonome Beschaffung über recherche_lauf mit Rückwärtsblättern.
    assert "python3 -m aggregator.recherche_lauf --datum" in body
    assert "`python3 -m aggregator.recherche_lauf --datum <YYYY-MM-DD>`" in body
    assert "keine `--layout`-Option" in body
    assert "kein Layout" in body
    assert "kein Modell" in body
    assert "echte Moli-Browser (kein Fixture/Mock)" in body
    assert "hydratisiert die Finanznachrichten-Liste" in body
    assert "keine Umgehungs- oder Layout-Versuche" in body
    assert "YYYY-MM-DD" in body
    assert "Rückwärtsblättern" in body
    assert "TAGESVORSCHAU" in body
    assert "vollständig" in body
    assert "daten/roh/<datum>/" in body
    assert "daten/laeufe/<datum>/lauf.json" in body
    assert "keine Wochendatei-, Code-, Git- oder Wissensänderungen" in body
    assert "Umgehung" in body

    # Nicht-interaktiver Aufrufvertrag.
    assert (
        "opencode run --standalone --agent news-browser "
        "--format json --auto"
    ) in body

    # Bestehende A5-Inhalte bleiben erhalten.
    assert "python3 -m aggregator.browser --url" in body
    assert "--bezugsdatum" in body
    assert "--erwartetes-element" in body
