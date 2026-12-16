"""BLD-03: απαγόρευση αρχείων μοντέλου."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from elegxos_montelon import apagoreymena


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
