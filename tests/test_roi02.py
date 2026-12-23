"""ΡΟΗ-02 (β): ρυθμίσεις συνεδρίας της λωρίδας Α και ΕΝΑ κείμενο της ροής (πηγή: pagonis-elegxoi/AGENTS.md)."""

from __future__ import annotations

import json
import re
from pathlib import Path

RIZA = Path(__file__).resolve().parents[1]


def test_rythmiseis_synedrias_lorida_a() -> None:
    s = json.loads((RIZA / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["autoCompactWindow"] == 200000  # ΡΟΗ-03: οικονομία (#137: 200000)
    assert s["model"] == "sonnet"
    # Η συνέχεια της λωρίδας: ακριβώς μία ομάδα με όλα τα γεγονότα έναρξης
    # (η ομάδα «compact» του φρουρού είναι χωριστή, ΡΟΗ-05)
    (omada,) = [o for o in s["hooks"]["SessionStart"] if "startup" in o["matcher"]]
    assert sorted(omada["matcher"].split("|")) == ["clear", "compact", "resume", "startup"]
    (hook,) = omada["hooks"]
    assert hook["type"] == "command"
    assert hook["command"] == 'node "$CLAUDE_PROJECT_DIR/../pagonis-elegxoi/scripts/synexeia_loridas.mjs" A'


def test_roi05_frouros_kai_effort_lorida_a() -> None:
    """ΡΟΗ-05 (pagonis-elegxoi#71): ο φρουρός βρόχων δεμένος όπως στη λωρίδα Β, και effortLevel medium."""
    s = json.loads((RIZA / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["effortLevel"] == "medium"
    f = 'node "$CLAUDE_PROJECT_DIR/../pagonis-elegxoi/scripts/frouros_loridon.mjs" '

    def entoles(gegonos: str) -> list[str]:
        return [x["command"] for omada in s["hooks"][gegonos] for x in omada["hooks"]]

    assert f + "prin A" in entoles("PreToolUse")
    assert f + "meta A" in entoles("PostToolUse")
    assert f + "sfalma A" in entoles("StopFailure")
    assert f + "xekina A" in entoles("UserPromptSubmit")
    (symptyxi,) = [o for o in s["hooks"]["SessionStart"] if o["matcher"] == "compact"]
    assert [x["command"] for x in symptyxi["hooks"]] == [f + "symptyxi A"]
    # Τα hooks της ροής μένουν πρώτα σε κάθε γεγονός (ο φρουρός μπαίνει δίπλα, δεν τα αντικαθιστά)
    assert entoles("PostToolUse")[0] == 'node "$CLAUDE_PROJECT_DIR/../pagonis-elegxoi/scripts/lorides.mjs" zoi A'
    assert (
        entoles("UserPromptSubmit")[0] == 'node "$CLAUDE_PROJECT_DIR/../pagonis-elegxoi/scripts/lorides.mjs" xekina A'
    )
    assert entoles("StopFailure")[0] == 'node "$CLAUDE_PROJECT_DIR/../pagonis-elegxoi/scripts/lorides.mjs" sfalma A'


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


def test_claude_md_kanei_import_to_agents_md() -> None:
    """ΡΟΗ-02 (γ): το Claude Code φορτώνει παντού το CLAUDE.md, που κάνει import το AGENTS.md."""
    grammes = (RIZA / "CLAUDE.md").read_text(encoding="utf-8").splitlines()
    assert grammes == ["@AGENTS.md"]
    assert (RIZA / "AGENTS.md").is_file()


def test_readme_kanonas_neos_se_worktree_me_mitroo() -> None:
    readme = (RIZA / "README.md").read_text(encoding="utf-8")
    assert "Σε worktree, το `kanonas neos` καλείται πάντα με `--mitroo <worktree>\\mitroo`" in readme


def test_kamia_apolyti_diadromi_stis_entoles_hooks() -> None:
    """ΡΟΗ-05 (pagonis-elegxoi#71): οι εντολές των hooks είναι φορητές, σχετικές με το $CLAUDE_PROJECT_DIR.

    Κανένας δίσκος (C:/…, D:\\…) ούτε απόλυτη διαδρομή Unix: αλλιώς τα hooks σπάνε σε άλλο μηχάνημα ή φάκελο.
    """
    s = json.loads((RIZA / ".claude" / "settings.json").read_text(encoding="utf-8"))
    entoles = [x["command"] for omades in s["hooks"].values() for o in omades for x in o["hooks"]]
    assert entoles
    apolytes = [e for e in entoles if re.search(r'(?<![\w$])[A-Za-z]:[\\/]|(?:^|[\s"\'])/(?!dev/null)', e)]
    assert apolytes == []
    assert all("$CLAUDE_PROJECT_DIR/" in e for e in entoles if ".mjs" in e)
