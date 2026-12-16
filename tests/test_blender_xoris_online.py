"""BLD-07: το φορητό Blender χωρίς online πρόσβαση και χωρίς αυτόματη ενημέρωση extensions."""

from __future__ import annotations

import importlib
import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.blender import runner

ONOMA = "pagonis_bim.blender.xoris_online"


@pytest.fixture
def xo(monkeypatch):
    """Η μονάδα με ψεύτικο bpy (στο CI δεν υπάρχει Blender): ελέγχεται η λογική, όχι το Blender."""
    monkeypatch.setitem(sys.modules, "bpy", types.SimpleNamespace())
    monkeypatch.delitem(sys.modules, ONOMA, raising=False)
    return importlib.import_module(ONOMA)


def _k(online: bool = False, **apothetirio: Any) -> dict[str, Any]:
    a = {"onoma": "extensions.blender.org", "apomakrysmeno": True, "energo": False, "sygxronismos_ekkinisis": False}
    a.update(apothetirio)
    topiko = {"onoma": "User Default", "apomakrysmeno": False, "energo": True, "sygxronismos_ekkinisis": False}
    return {"use_online_access": online, "online_access": online, "apothetiria": [a, topiko]}


@pytest.mark.parametrize(
    ("k", "anamenomeno"),
    [
        (_k(), True),
        (_k(online=True), False),
        (_k(energo=True), False),
        (_k(sygxronismos_ekkinisis=True), False),
        (_k(apomakrysmeno=False, energo=True, sygxronismos_ekkinisis=True), True),  # τοπικό: επιτρέπεται
    ],
)
def test_kleisto(xo, k, anamenomeno):
    assert xo.kleisto(k) is anamenomeno


@pytest.mark.blender
def test_pragmatiko_blender_xoris_online(tmp_path):
    """Με τις ΠΡΑΓΜΑΤΙΚΕΣ ρυθμίσεις (χωρίς --factory-startup), μόνο ανάγνωση: όλα κλειστά, το Bonsai ενεργό."""
    script = Path(importlib.util.find_spec(ONOMA).origin)
    ap = runner.trexe_script(script, ["--elegxos"], log=tmp_path / "xo.log", orio_s=300, factory_startup=False)
    log = ap.log.read_text(encoding="utf-8")
    grammi = next(g for g in log.splitlines() if g.startswith("XORIS_ONLINE "))
    k = json.loads(grammi[len("XORIS_ONLINE ") :])
    assert ap.ok, log
    assert k["use_online_access"] is False and k["online_access"] is False
    apomakrysmena = [a for a in k["apothetiria"] if a["apomakrysmeno"]]
    assert apomakrysmena, "αναμενόταν το extensions.blender.org στη λίστα (απενεργοποιημένο)"
    assert all(not a["energo"] and not a["sygxronismos_ekkinisis"] for a in apomakrysmena), apomakrysmena
    assert k["bonsai_energo"] is True
