"""BLD-03: runner του `blender -b` — με ψεύτικο Blender (Python script) και, όπου υπάρχει, με το πραγματικό."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pagonis_bim.blender import runner

PSEYTIKO = """
import sys, time
args = sys.argv[1:]
assert args[0] == "-b", args
script = args[args.index("--python") + 1]
meta = args[args.index("--") + 1:]
print("PSEYTIKO", script, meta, flush=True)
if meta and meta[0] == "koimisou":
    time.sleep(30)
sys.exit(int(meta[0]) if meta and meta[0].isdigit() else 0)
"""


@pytest.fixture
def pseytiko(tmp_path) -> list[str]:
    p = tmp_path / "pseytiko_blender.py"
    p.write_text(PSEYTIKO, encoding="utf-8")
    return [sys.executable, str(p)]


def test_entoli():
    cmd = runner.entoli(Path("s.py"), ["a", 1], blender="B.exe")
    assert cmd == ["B.exe", "-b", "--factory-startup", "--python-exit-code", "1", "--python", "s.py", "--", "a", "1"]
    assert "--factory-startup" not in runner.entoli(Path("s.py"), blender="B.exe", factory_startup=False)


def test_vres_blender(monkeypatch):
    monkeypatch.delenv("PAGONIS_BLENDER", raising=False)
    assert runner.vres_blender() == runner.BLENDER_PROEPILOGI
    monkeypatch.setenv("PAGONIS_BLENDER", "X:/b.exe")
    assert runner.vres_blender() == Path("X:/b.exe")


def test_epityxia_kai_log(tmp_path, pseytiko):
    ap = runner.trexe_script(Path("dokimi.py"), ["0"], log=tmp_path / "logs" / "a.log", blender=pseytiko)
    assert ap.ok and ap.kodikos == 0 and ap.diarkeia_s >= 0
    log = ap.log.read_text(encoding="utf-8")
    assert "PSEYTIKO dokimi.py ['0']" in log and "[runner] κωδικός=0" in log


def test_kodikos_exodou(tmp_path, pseytiko):
    ap = runner.trexe_script(Path("dokimi.py"), ["3"], log=tmp_path / "b.log", blender=pseytiko)
    assert not ap.ok and ap.kodikos == 3


def test_orio_xronou(tmp_path, pseytiko):
    ap = runner.trexe_script(Path("dokimi.py"), ["koimisou"], log=tmp_path / "c.log", blender=pseytiko, orio_s=2)
    assert ap.kodikos is None and not ap.ok
    assert "ΕΛΗΞΕ το όριο χρόνου" in ap.log.read_text(encoding="utf-8")


@pytest.mark.blender
def test_pragmatiko_blender(tmp_path):
    script = tmp_path / "ekdosi.py"
    script.write_text(
        "import bpy, sys\nprint('EKDOSI', bpy.app.version_string, sys.version.split()[0])\n", encoding="utf-8"
    )
    ap = runner.trexe_script(script, log=tmp_path / "d.log", orio_s=120)
    assert ap.ok, ap.log.read_text(encoding="utf-8")
    assert "EKDOSI 5.2.6 LTS 3.13" in ap.log.read_text(encoding="utf-8")
