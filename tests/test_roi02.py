"""ΡΟΗ-02 (β): ρυθμίσεις συνεδρίας της λωρίδας Α και ΕΝΑ κείμενο της ροής (πηγή: pagonis-elegxoi/AGENTS.md)."""

from __future__ import annotations

import json
from pathlib import Path

RIZA = Path(__file__).resolve().parents[1]


def test_rythmiseis_synedrias_lorida_a() -> None:
    s = json.loads((RIZA / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["autoCompactWindow"] == 200000
    (omada,) = s["hooks"]["SessionStart"]
    assert sorted(omada["matcher"].split("|")) == ["clear", "compact", "resume", "startup"]
    (hook,) = omada["hooks"]
    assert hook["type"] == "command"
    assert hook["command"] == 'node "C:/pagonis-elegxoi/scripts/synexeia_loridas.mjs" A'


def test_ena_keimeno_me_parapompi_stin_pigi() -> None:
    agents = (RIZA / "AGENTS.md").read_text(encoding="utf-8")
    assert "## Ροή pull και συνεδρία (ΡΟΗ-02, μητρώο Κ-103)" in agents
    assert "C:\\pagonis-elegxoi\\AGENTS.md" in agents
    # Ένα κείμενο, όχι δύο εκδοχές: οι κανόνες της ροής δεν αντιγράφονται εδώ
    assert "apofasi=dekto|allages" not in agents
    k = json.loads((RIZA / "mitroo" / "K-103.json").read_text(encoding="utf-8"))
    assert k["kwdikos"] == "Κ-103"
    assert k["katastasi"] == "ΕΓΚΕΚΡΙΜΕΝΟΣ"
    assert "pagonis-elegxoi/AGENTS.md" in k["keimeno"]
