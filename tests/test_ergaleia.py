"""BLD-02 / BLD-03: μικρό IFC 4.3 (venv και Blender), απαγόρευση αρχείων μοντέλου."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pagonis_bim.blender import runner
from pagonis_bim.dokimes_ergaleion import mikro_ifc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from elegxos_montelon import apagoreymena


def test_mikro_ifc_egkyro_kai_idio_kathe_fora(tmp_path):
    a = mikro_ifc.elegxos(mikro_ifc.ftiaxe(tmp_path / "a.ifc"))
    b = mikro_ifc.elegxos(mikro_ifc.ftiaxe(tmp_path / "b.ifc"))
    assert a["sfalmata"] == [], a["sfalmata"]
    assert a["schema"] == "IFC4X3_ADD2" and a["toixoi"] == 1
    assert a["sha256"] == b["sha256"], "ντετερμινιστικό: ίδιο περιεχόμενο σε κάθε εκτέλεση"


@pytest.mark.blender
def test_mikro_ifc_idio_se_blender_kai_venv(tmp_path):
    venv = mikro_ifc.elegxos(mikro_ifc.ftiaxe(tmp_path / "venv.ifc"))
    ap = runner.trexe_script(Path(mikro_ifc.__file__), [tmp_path / "blender.ifc"], log=tmp_path / "b.log", orio_s=300)
    log = ap.log.read_text(encoding="utf-8")
    assert ap.ok, log
    blender = json.loads(next(g for g in log.splitlines() if g.startswith("MIKRO_IFC "))[len("MIKRO_IFC ") :])
    assert blender["sfalmata"] == [] and blender["sha256"] == venv["sha256"]


@pytest.mark.parametrize(
    ("arxeia", "anamenomena"),
    [
        (["src/a.py", "README.md"], []),
        (
            ["x/Montelo.IFC", "y/k.c4d", "z/a.blend1", "w/s.dxf", "ok.ifc.md"],
            ["w/s.dxf", "x/Montelo.IFC", "y/k.c4d", "z/a.blend1"],
        ),
        (
            ["a.glb", "a.gltf", "a.bin", "a.dwg", "a.ifczip", "a.blend"],
            ["a.bin", "a.blend", "a.dwg", "a.glb", "a.gltf", "a.ifczip"],
        ),
    ],
)
def test_apagoreymena_montela(arxeia, anamenomena):
    assert apagoreymena(arxeia) == anamenomena
