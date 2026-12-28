"""Χώρος αναμονής ΑμεΑ (Κ-110): συνθετικό μοντέλο, μέτρα, ένας όροφος «01» στο 0,00."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell.api.aggregate as aggregate
import ifcopenshell.api.context as context
import ifcopenshell.api.geometry as geometry
import ifcopenshell.api.project as project
import ifcopenshell.api.root as root
import ifcopenshell.api.spatial as spatial
import ifcopenshell.api.unit as unit
import numpy as np
import pytest
from shapely.geometry import box

from pagonis_bim.amea.anamoni import SFALMA, XORIS_ELEGXO, Dilosi, Parametroi, chora, elegxos
from pagonis_bim.cli import kataskevi_parser

ONOMA = "ΧΩΡΟΣ ΑΝΑΜΟΝΗΣ ΑμεΑ"


class Montelo:
    def __init__(self) -> None:
        self.f = project.create_file()
        pr = root.create_entity(self.f, "IfcProject", name="Δ")
        unit.assign_unit(self.f, length={"is_metric": True, "raw": "METERS"})
        m = context.add_context(self.f, "Model")
        self.body = context.add_context(self.f, "Model", "Body", "MODEL_VIEW", m)
        self.st = root.create_entity(self.f, "IfcBuildingStorey", name="01")
        aggregate.assign_object(self.f, products=[self.st], relating_object=pr)

    def kouti(self, klasi: str, onoma: str, k: tuple[float, float, float, float], z0: float, z1: float) -> Any:
        """Κουτί x0, y0, x1, y1 από z0 ως z1."""
        e = root.create_entity(self.f, klasi, name=onoma)
        pts = [(x, y, z) for z in (z0, z1) for x, y in ((k[0], k[1]), (k[2], k[1]), (k[2], k[3]), (k[0], k[3]))]
        faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        r = geometry.add_mesh_representation(self.f, self.body, vertices=[pts], edges=[[]], faces=[faces])
        geometry.assign_representation(self.f, e, r)
        if klasi == "IfcSpace":
            e.LongName = onoma
            aggregate.assign_object(self.f, products=[e], relating_object=self.st)
        else:
            spatial.assign_container(self.f, products=[e], relating_structure=self.st)
        return e

    def porta(self, x: float, y: float, platos: float, typos: str | None) -> Any:
        e = root.create_entity(self.f, "IfcDoor", name="Θ")
        e.OverallWidth, e.OperationType = platos, typos
        m = np.eye(4)
        m[:2, 3] = x, y
        geometry.edit_object_placement(self.f, e, matrix=m)
        spatial.assign_container(self.f, products=[e], relating_structure=self.st)
        return e


def esochi(platos: float = 0.95, vathos: float = 1.75, onoma: str = ONOMA) -> Montelo:
    """Εσοχή με τοίχους σε τρεις πλευρές, ανοιχτή προς νότο· ο χώρος αρχίζει στο (0, 0)."""
    m = Montelo()
    m.kouti("IfcWall", "Δ", (-0.25, 0, 0, vathos), 0, 3)
    m.kouti("IfcWall", "Α", (platos, 0, platos + 0.25, vathos), 0, 3)
    m.kouti("IfcWall", "Β", (-0.25, vathos, platos + 0.25, vathos + 0.25), 0, 3)
    m.kouti("IfcSpace", onoma, (0, 0, platos, vathos), 0, 2.85)
    return m


def eidi(d: dict[str, Any]) -> list[tuple[str, str]]:
    return [(e["varytita"], e["eidos"]) for e in d["evrimata"]]


def test_katharos_choros_perna() -> None:
    d = elegxos(esochi().f, {}, orofoi=["01"])
    assert d["evrimata"] == []
    assert d["choroi"][0]["katharo"] == [0.91, 1.73]  # ο σοβάς δεν μπαίνει στην ανοιχτή πλευρά


@pytest.mark.parametrize(
    ("platos", "vathos", "sovas", "ok"),
    [(0.84, 1.32, 0.02, True), (0.83, 1.32, 0.02, False), (0.80, 1.30, 0.0, True), (0.80, 1.31, 0.02, False)],
)
def test_thesi_meta_ton_sova(platos: float, vathos: float, sovas: float, ok: bool) -> None:
    d = elegxos(esochi(platos, vathos).f, {}, Parametroi(sovas=sovas))
    assert (d["evrimata"] == []) is ok
    if not ok:
        assert eidi(d) == [(SFALMA, "θέση")]


def test_chora_strammeno_kai_dyo_theseis() -> None:
    from shapely.affinity import rotate

    assert chora(rotate(box(0, 0, 1.31, 0.81), 30), 0.80, 1.30)
    assert not chora(rotate(box(0, 0, 1.29, 0.81), 30), 0.80, 1.30)
    assert chora(box(0, 0, 1.6, 1.3), 0.80, 1.30, 2) and not chora(box(0, 0, 1.5, 1.3), 0.80, 1.30, 2)


def test_diktyo_mesa_alla_ochi_ston_toixo_i_sto_dapedo() -> None:
    m, d = esochi(), Montelo()
    d.kouti("IfcPipeSegment", "στον τοίχο", (-0.10, 0.5, -0.05, 0.55), 0, 3)
    d.kouti("IfcPipeSegment", "στη στρώση", (0.4, 0, 0.45, 1.7), 0.02, 0.06)
    assert elegxos(m.f, {"Y.ifc": d.f})["evrimata"] == []
    mesa = d.kouti("IfcElectricDistributionBoard", "πίνακας", (0.2, 1.6, 0.6, 1.75), 1.2, 1.8)
    e = elegxos(m.f, {"Y.ifc": d.f})["evrimata"]
    assert [(x["eidos"], x["global_id"], x["arxeio"]) for x in e] == [("εμπόδιο", mesa.GlobalId, "Y.ifc")]


@pytest.mark.parametrize(
    ("klasi", "typos", "z", "ok"),
    [
        ("IfcLightFixture", "SECURITYLIGHTING", 2.78, True),
        ("IfcSensor", "SMOKESENSOR", 2.78, True),
        ("IfcSensor", "MOVEMENTSENSOR", 2.78, False),
        ("IfcLightFixture", "POINTSOURCE", 1.60, False),
    ],
)
def test_epitrepetai_mono_stin_orofi(klasi: str, typos: str, z: float, ok: bool) -> None:
    m = esochi()
    m.kouti(klasi, "Χ", (0.4, 0.8, 0.5, 0.9), z, z + 0.05).PredefinedType = typos
    assert (elegxos(m.f, {})["evrimata"] == []) is ok


def test_fyllo_portas() -> None:
    m = esochi()
    m.porta(0.0, -0.95, 0.90, "SINGLE_SWING_LEFT")  # ακουμπά ως το −0,05
    assert elegxos(m.f, {})["evrimata"] == []
    m.porta(0.0, -0.5, 0.90, "SINGLE_SWING_RIGHT")
    assert eidi(elegxos(m.f, {})) == [(SFALMA, "πόρτα")]
    n = esochi()
    n.porta(0.0, -0.5, 0.90, None)
    assert eidi(elegxos(n.f, {})) == [(XORIS_ELEGXO, "πόρτα")]


def test_orofos_xoris_xoro_kai_dilosi() -> None:
    m = esochi(onoma="ΔΙΑΔΡΟΜΟΣ")
    assert eidi(elegxos(m.f, {}, orofoi=["01"])) == [(SFALMA, "λείπει"), (XORIS_ELEGXO, "λείπει")]
    assert elegxos(m.f, {}, diloseis=[Dilosi("01", (0, 0, 0.95, 1.75))], orofoi=["01"])["evrimata"] == []
    with pytest.raises(ValueError, match="άγνωστος όροφος"):
        elegxos(m.f, {}, diloseis=[Dilosi("09", (0, 0, 1, 1))])


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, ex = tmp_path / "a.ifc", tmp_path / "e" / "a.json"
    esochi().f.write(str(ifc))
    a = kataskevi_parser().parse_args(["amea-anamoni", str(ifc), str(ex), "--orofoi", "01"])
    assert a.synartisi(a) == 0
    d = json.loads(ex.read_text(encoding="utf-8"))
    assert list(d["piges"]) == ["a.ifc"] and all(x["pigi"] for x in d["parametroi"].values())
    a = kataskevi_parser().parse_args(["amea-anamoni", str(ifc), str(ex), "--choros", "09:0,0,1,1"])
    assert a.synartisi(a) == 2 and "άγνωστος όροφος" in capsys.readouterr().err
    a = kataskevi_parser().parse_args(["amea-anamoni", str(ifc), str(ex), "--orofoi", "02"])
    assert a.synartisi(a) == 1
    with pytest.raises(SystemExit):
        kataskevi_parser().parse_args(["amea-anamoni", str(ifc), str(ex), "--choros", "01:1,1,0,0"])
