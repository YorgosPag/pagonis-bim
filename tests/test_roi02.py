"""ΡΟΗ-02 (β): ρυθμίσεις συνεδρίας της λωρίδας Α και ΕΝΑ κείμενο της ροής (πηγή: pagonis-elegxoi/AGENTS.md)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RIZA = Path(__file__).resolve().parents[1]
GEFYRA = 'node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs"'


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
    assert hook["command"] == 'node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs" synexeia_loridas A'


def test_roi05_frouros_kai_effort_lorida_a() -> None:
    """ΡΟΗ-05 (pagonis-elegxoi#71): ο φρουρός βρόχων δεμένος όπως στη λωρίδα Β, και effortLevel medium."""
    s = json.loads((RIZA / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert s["effortLevel"] == "medium"
    f = 'node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs" frouros_loridon '

    def entoles(gegonos: str) -> list[str]:
        return [x["command"] for omada in s["hooks"][gegonos] for x in omada["hooks"]]

    assert f + "prin A" in entoles("PreToolUse")
    assert f + "meta A" in entoles("PostToolUse")
    assert f + "sfalma A" in entoles("StopFailure")
    assert f + "xekina A" in entoles("UserPromptSubmit")
    (symptyxi,) = [o for o in s["hooks"]["SessionStart"] if o["matcher"] == "compact"]
    assert [x["command"] for x in symptyxi["hooks"]] == [f + "symptyxi A"]
    # Τα hooks της ροής μένουν πρώτα σε κάθε γεγονός (ο φρουρός μπαίνει δίπλα, δεν τα αντικαθιστά)
    assert entoles("PostToolUse")[0] == 'node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs" lorides zoi A'
    assert entoles("UserPromptSubmit")[0] == 'node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs" lorides xekina A'
    assert entoles("StopFailure")[0] == 'node "$CLAUDE_PROJECT_DIR/scripts/elegxoi_hook.mjs" lorides sfalma A'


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
    # Κάθε εντολή περνά από τη γέφυρα, που βρίσκει το pagonis-elegxoi και μέσα σε worktree
    assert all(e.startswith(GEFYRA + " ") for e in entoles if ".mjs" in e)


NODE = shutil.which("node")
GIT = shutil.which("git")
xoris_node_git = pytest.mark.skipif(not (NODE and GIT), reason="χρειάζονται node και git")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run([GIT, *args], cwd=cwd, check=True, capture_output=True)


def _kosmos(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Συνθετικό: κύριο checkout του bim, worktree του σε .claude/worktrees/w, και αδέλφιο pagonis-elegxoi."""
    kyrio = tmp_path / "pagonis-bim"
    (kyrio / "scripts").mkdir(parents=True)
    shutil.copy(RIZA / "scripts" / "elegxoi_hook.mjs", kyrio / "scripts" / "elegxoi_hook.mjs")
    _git(kyrio, "init", "-q")
    _git(kyrio, "add", ".")
    _git(kyrio, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a")
    wt = kyrio / ".claude" / "worktrees" / "w"
    _git(kyrio, "worktree", "add", "-q", str(wt))
    elegxoi = tmp_path / "pagonis-elegxoi" / "scripts"
    elegxoi.mkdir(parents=True)
    # Ηχώ: τυπώνει ορίσματα και stdin, βγαίνει με 7 για να φανεί ότι περνά ο κωδικός εξόδου
    (elegxoi / "ixo.mjs").write_text(
        "let d='';process.stdin.on('data',c=>d+=c).on('end',()=>{"
        "console.log(JSON.stringify({a:process.argv.slice(2),d}));process.exit(7)});",
        encoding="utf-8",
    )
    return kyrio, wt, elegxoi.parent


def _trexe(wt: Path, env_extra: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "PAGONIS_ELEGXOI"}
    env.update({"CLAUDE_PROJECT_DIR": str(wt), **env_extra})
    return subprocess.run(
        [NODE, str(wt / "scripts" / "elegxoi_hook.mjs"), *args],
        input='{"hook":1}',
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=wt,
    )


@xoris_node_git
def test_gefyra_mesa_se_worktree_vriskei_to_adelfi(tmp_path: Path) -> None:
    _kyrio, wt, _elegxoi = _kosmos(tmp_path)
    r = _trexe(wt, {}, "ixo", "prin", "A")
    assert r.returncode == 7, r.stderr
    assert json.loads(r.stdout) == {"a": ["prin", "A"], "d": '{"hook":1}'}


@xoris_node_git
def test_gefyra_protimata_PAGONIS_ELEGXOI(tmp_path: Path) -> None:
    _kyrio, wt, elegxoi = _kosmos(tmp_path)
    allo = tmp_path / "allou" / "scripts"
    allo.mkdir(parents=True)
    (allo / "ixo.mjs").write_text("console.log('allo')", encoding="utf-8")
    assert _trexe(wt, {"PAGONIS_ELEGXOI": str(allo.parent)}, "ixo").stdout.strip() == "allo"
    shutil.rmtree(elegxoi)
    # Μεταβλητή που δείχνει σε λάθος φάκελο: καθαρό σφάλμα, όχι σιωπηλή επιστροφή στο αδέλφιο
    r = _trexe(wt, {"PAGONIS_ELEGXOI": str(tmp_path / "den-yparxei")}, "ixo")
    assert r.returncode == 1


@xoris_node_git
def test_gefyra_den_apotygxanei_siopila(tmp_path: Path) -> None:
    _kyrio, wt, elegxoi = _kosmos(tmp_path)
    shutil.rmtree(elegxoi)
    r = _trexe(wt, {}, "ixo", "prin", "A")
    assert r.returncode == 1
    assert "δεν βρέθηκε το pagonis-elegxoi" in r.stderr
    assert "ixo" in r.stderr
    r = _trexe(wt, {}, "../kako")
    assert r.returncode == 1
    assert "άκυρο όνομα" in r.stderr
