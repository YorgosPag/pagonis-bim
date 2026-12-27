"""Γραμμή εντολών (BLD-07): `kanones`, γενική συμπεριφορά του parser, `python -m pagonis_bim`, και η main() του
tools/elegxos_montelon.py σε πραγματικό (προσωρινό) repository git. Η `roi` ελέγχεται στο test_roi.py."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pagonis_bim.cli import main

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import elegxos_montelon

RIZA = Path(__file__).resolve().parents[1]
SNAPSHOT = RIZA / "vendor" / "c4d_snapshot"


def test_kanones_md_kai_json(tmp_path, capsys):
    md, js = tmp_path / "a.md", tmp_path / "a.json"
    assert main(["kanones", "--pigi", str(SNAPSHOT), "--md", str(md), "--json", str(js)]) == 0
    d = json.loads(js.read_text(encoding="utf-8"))
    assert d["plithos"]["mitroo"] == 20 and d["plithos"]["nk_plan"] == 130
    assert {k: len(v) for k, v in d["sxhma"].items()} == {"kanones_mitroo.json": 3, "kanones_parametroi.json": 0}
    assert md.read_text(encoding="utf-8").startswith("# ")
    exodos = capsys.readouterr().out
    assert "κανόνες:" in exodos and "σχήμα:" in exodos


def test_kanones_xoris_arxeia_exodou(capsys):
    """Χωρίς --md / --json: μόνο η σύνοψη, κανένα αρχείο."""
    assert main(["kanones", "--pigi", str(SNAPSHOT)]) == 0
    assert "ευρήματα:" in capsys.readouterr().out


def test_kanones_fakelos_xoris_ta_arxeia(tmp_path, capsys):
    assert main(["kanones", "--pigi", str(tmp_path)]) == 2
    assert "λείπουν από το" in capsys.readouterr().err


def test_kanones_xalasmeno_json(tmp_path, capsys):
    for onoma in ("kanones_mitroo.json", "kanones_parametroi.json", "neo_ktirio.py"):
        shutil.copy(SNAPSHOT / onoma, tmp_path / onoma)
    (tmp_path / "kanones_parametroi.json").write_text("{ όχι json", encoding="utf-8")
    assert main(["kanones", "--pigi", str(tmp_path)]) == 2
    assert "kanones_parametroi.json" in capsys.readouterr().err


@pytest.mark.parametrize("orismata", [[], ["agnosti"], ["kanones", "--agnosto"]])
def test_parser_lathos_orismata(orismata):
    with pytest.raises(SystemExit) as e:
        main(orismata)
    assert e.value.code == 2


def test_help(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    assert "roi" in capsys.readouterr().out


def test_python_m_pagonis_bim():
    """Το πακέτο είναι εγκατεστημένο κανονικά (pip install -e .): `python -m` χωρίς PYTHONPATH."""
    r = subprocess.run([sys.executable, "-m", "pagonis_bim", "kanones"], capture_output=True, check=False, cwd=RIZA)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")


# --- tools/elegxos_montelon.py: main() ---


def _git(cwd: Path, *orismata: str) -> None:
    subprocess.run(["git", *orismata], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("χωρίς git")
    _git(tmp_path, "init", "-q")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_elegxos_montelon_katharo(repo, capsys):
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "ελληνικό όνομα.md").write_text("ok\n", encoding="utf-8")
    _git(repo, "add", ".")
    assert elegxos_montelon.main() == 0
    assert "2 αρχεία, κανένα αρχείο μοντέλου" in capsys.readouterr().out


def test_elegxos_montelon_vriskei_montela(repo, capsys):
    (repo / "fakelos").mkdir()
    for onoma in ("ok.py", "fakelos/Dokimastiko.IFC", "sxedio.dwg"):
        (repo / onoma).write_bytes(b"x")
    (repo / "agnoeitai.blend").write_bytes(b"x")  # δεν μπαίνει στο git ⇒ δεν μετρά
    _git(repo, "add", "ok.py", "fakelos/Dokimastiko.IFC", "sxedio.dwg")
    assert elegxos_montelon.main() == 1
    exodos = capsys.readouterr().out
    assert "::error file=fakelos/Dokimastiko.IFC::" in exodos and "::error file=sxedio.dwg::" in exodos
    assert "agnoeitai.blend" not in exodos
    assert "2 αρχεία μοντέλου στο git" in exodos


def test_elegxos_montelon_os_script(repo):
    """Όπως το τρέχει το CI: `python tools/elegxos_montelon.py`, κωδικός εξόδου 1 με αρχείο μοντέλου."""
    (repo / "m.glb").write_bytes(b"x")
    _git(repo, "add", "m.glb")
    r = subprocess.run([sys.executable, str(RIZA / "tools" / "elegxos_montelon.py")], capture_output=True, check=False)
    assert r.returncode == 1
    assert b"Traceback" not in r.stderr, r.stderr.decode("utf-8", "replace")
