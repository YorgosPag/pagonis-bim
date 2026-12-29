"""Εντολή `koufomata-pleura`, με φανταστικό μοντέλο: ένα δωμάτιο και μπροστά του ένας ημιυπαίθριος."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main

TRIG = [[1, 3, 2], [1, 4, 3], [5, 6, 7], [5, 7, 8], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 4, 8], [3, 8, 7]]
TRIG += [[4, 1, 5], [4, 5, 8]]


class _M:
    def __init__(self) -> None:
        self.f = ifcopenshell.api.project.create_file(version="IFC4X3")
        self.ergo = ifcopenshell.api.root.create_entity(self.f, ifc_class="IfcProject", name="Φανταστικό")
        ifcopenshell.api.unit.assign_unit(self.f, length={"is_metric": True, "raw": "METRE"})
        m = ifcopenshell.api.context.add_context(self.f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            self.f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=m
        )

    def kouti(self, klasi: str, onoma: str, k: tuple[float, ...] | None, mitera: Any = None) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4))
        if k:
            x0, x1, y0, y1, z0, z1 = map(float, k)
            v = [[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            fs = f.create_entity(
                "IfcTriangulatedFaceSet", f.create_entity("IfcCartesianPointList3D", v), None, True, TRIG
            )
            r = f.create_entity("IfcShapeRepresentation", self.soma, "Body", "Tessellation", [fs])
            ifcopenshell.api.geometry.assign_representation(f, product=e, representation=r)
        if mitera is not None:
            ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=mitera)
        return e

    def xoros(self, onoma: str, k: tuple[float, ...], exo: bool) -> None:
        e = self.kouti("IfcSpace", onoma, k)
        ps = ifcopenshell.api.pset.add_pset(self.f, product=e, name="Pset_SpaceCommon")
        ifcopenshell.api.pset.edit_pset(self.f, pset=ps, properties={"IsExternal": exo})

    def koufoma(self, onoma: str, x: float, mesa: int, y: float = 0.0, pichaki: bool = True, odigos: int = 0) -> None:
        """Κάσα πάχους 0,07 στο y· ``mesa`` = +1 ή −1, προς τα πού κοιτά το πηχάκι· ``odigos`` = πλευρά του ρολού."""
        w = self.kouti("IfcWindow", onoma, None)
        self.kouti("IfcMember", "ΤΕΛΑΡΟ", (x, x + 1.2, y - 0.035, y + 0.035, 1, 2), w)
        self.kouti("IfcPlate", "ΤΖΑΜΙ_1", (x + 0.1, x + 1.1, y - 0.012, y + 0.012, 1.1, 1.9), w)
        if pichaki:
            a, b = sorted((y + mesa * 0.012, y + mesa * 0.03))
            self.kouti("IfcMember", "ΠΗΧΑΚΙ", (x + 0.1, x + 1.1, a, b, 1.1, 1.12), w)
        if odigos:
            a, b = sorted((y + odigos * 0.04, y + odigos * 0.07))
            self.kouti("IfcMember", "ΟΔΗΓΟΣ_1", (x, x + 0.05, a, b, 1, 2), w)


@pytest.fixture
def montelo() -> _M:
    m = _M()  # δωμάτια στο y > 0, ημιυπαίθριος στο y < 0· το ακίνητο τους περιέχει όλους
    m.xoros("ΑΚΙΝΗΤΟ", (0, 20, -2, 8, 0, 3), False)
    m.xoros("ΔΩΜΑΤΙΟ 1", (0, 20, 0.1, 4, 0, 3), False)
    m.xoros("ΔΩΜΑΤΙΟ 2", (0, 20, 4.1, 8, 0, 3), False)
    m.xoros("ΧΩΡΟΣ 9", (0, 20, -2, -0.1, 0, 3), True)
    return m


def _trexe(m: _M, d: Path) -> tuple[int, dict[str, str]]:
    m.f.write(str(d / "m.ifc"))
    r = main(["koufomata-pleura", str(d / "a.json"), str(d / "m.ifc")])
    ap = json.loads((d / "a.json").read_text(encoding="utf-8"))[0]
    return r, {k["onoma"]: k["apotelesma"] for k in ap["koufomata"]}


def test_sosto_kai_esoteriko(montelo: _M, tmp_path: Path) -> None:
    montelo.koufoma("Κ1", 1, 1)
    montelo.koufoma("Κ2", 4, 1, odigos=-1)
    montelo.koufoma("Κ3 συρόμενο", 7, 1, pichaki=False, odigos=-1)
    montelo.koufoma("Κ4 εσωτερικό", 1, -1, y=4.05)
    montelo.koufoma("Κ5 χωρίς στοιχεία", 10, 1, pichaki=False)
    r, ap = _trexe(montelo, tmp_path)
    assert r == 0
    assert list(ap.values()) == ["σωστό"] * 3 + ["εσωτερικό", "χωρίς πηχάκι και χωρίς ρολό"]


def test_anapodo_einai_sfalma_me_onoma(montelo: _M, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    montelo.koufoma("Κ1", 1, -1)
    montelo.koufoma("Κ2 συρόμενο", 4, 1, pichaki=False, odigos=1)
    montelo.koufoma("Κ3 διαφωνία", 7, 1, odigos=1)
    montelo.koufoma("Κ4 έξω από κάθε χώρο", 1, 1, y=20)
    r, ap = _trexe(montelo, tmp_path)
    assert r == 1
    assert list(ap.values()) == ["ανάποδα", "ανάποδα", "ασαφής πλευρά", "χωρίς κλειστό χώρο δίπλα"]
    out = capsys.readouterr().out
    assert all(x in out for x in ("✗ Κ1", "✗ Κ2", "! Κ3", "! Κ4", "ΧΩΡΟΣ 9"))


def test_lathos_eisodou(tmp_path: Path) -> None:
    assert main(["koufomata-pleura", str(tmp_path / "a.txt"), str(tmp_path / "m.ifc")]) == 2
    assert main(["koufomata-pleura", str(tmp_path / "a.json"), str(tmp_path / "den_yparxei.ifc")]) == 2
