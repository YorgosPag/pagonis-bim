"""ΕΚΔ-01: σύγκριση δύο IFC κατά GlobalId (συνθετικά μοντέλα)."""

from __future__ import annotations

import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.element
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.sygkrisi import ARXEIO, epikyrosi, exagogi, grapse


@pytest.fixture(scope="module")
def basi(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe(tmp_path_factory.mktemp("sygk") / "palio.ifc")


def _toixos(f: ifcopenshell.file) -> ifcopenshell.entity_instance:
    return f.by_type("IfcWall")[0]


def _apo(basi: Path, tmp_path: Path, onoma: str) -> tuple[ifcopenshell.file, Path]:
    return ifcopenshell.open(str(basi)), tmp_path / onoma


def test_idio_ifc_miden_allages(basi: Path) -> None:
    a = exagogi(basi, basi)
    assert a.dedomena["synopsi"] == {"neo": 0, "diagrafike": 0, "allaxe": 0, "adiallaktes": 1}
    assert a.dedomena["stoixeia"] == []
    assert epikyrosi(a.dedomena) == []


def test_ntermin_ismos(basi: Path) -> None:
    assert exagogi(basi, basi).periexomeno == exagogi(basi, basi).periexomeno
    assert exagogi(basi, basi).sha256 == exagogi(basi, basi).sha256


def test_neo_kai_diagrafike(basi: Path, tmp_path: Path) -> None:
    f, neo = _apo(basi, tmp_path, "neo.ifc")
    orofos = f.by_type("IfcBuildingStorey")[0]
    stylos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn", name="Stylos 01")
    ifcopenshell.api.spatial.assign_container(f, products=[stylos], relating_structure=orofos)
    f.write(str(neo))
    d = exagogi(basi, neo).dedomena
    assert d["synopsi"] == {"neo": 1, "diagrafike": 0, "allaxe": 0, "adiallaktes": 1}
    [s] = d["stoixeia"]
    assert (s["katastasi"], s["klasi"], s["onoma"], s["orofos"]) == ("neo", "IfcColumn", "Stylos 01", "Isogeio")
    assert s["prin"] is None and s["meta"] is not None
    # αντίστροφα: το νέο στοιχείο στην παλιά έκδοση είναι «διαγράφηκε»
    d2 = exagogi(neo, basi).dedomena
    assert d2["synopsi"]["diagrafike"] == 1
    assert d2["stoixeia"][0]["meta"] is None
    assert d2["ana_orofo_klasi"] == [
        {"orofos": "Isogeio", "klasi": "IfcColumn", "neo": 0, "diagrafike": 1, "allaxe": 0}
    ]


def test_metakinisi_einai_topothetisi(basi: Path, tmp_path: Path) -> None:
    f, neo = _apo(basi, tmp_path, "metakinisi.ifc")
    m = np.eye(4)
    m[:, 3] = (1000.0, 0.0, 0.0, 1.0)  # mm στη μονάδα του αρχείου
    ifcopenshell.api.geometry.edit_object_placement(f, product=_toixos(f), matrix=m)
    f.write(str(neo))
    [s] = exagogi(basi, neo).dedomena["stoixeia"]
    assert (s["katastasi"], s["eidi_allagis"]) == ("allaxe", ["topothetisi"])


def test_idiotita_kai_yliko(basi: Path, tmp_path: Path) -> None:
    f, p1 = _apo(basi, tmp_path, "idiotita.ifc")
    pset = ifcopenshell.api.pset.add_pset(f, product=_toixos(f), name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"FireRating": "EI60"})
    f.write(str(p1))
    [s] = exagogi(basi, p1).dedomena["stoixeia"]
    assert s["eidi_allagis"] == ["idiotites"]
    f2 = ifcopenshell.open(str(basi))
    yl = ifcopenshell.api.material.add_material(f2, name="Skyrodema")
    ifcopenshell.api.material.assign_material(f2, products=[_toixos(f2)], material=yl)
    p2 = tmp_path / "yliko.ifc"
    f2.write(str(p2))
    [s2] = exagogi(basi, p2).dedomena["stoixeia"]
    assert s2["eidi_allagis"] == ["ylika"]


def test_allagi_geometrias(basi: Path, tmp_path: Path) -> None:
    f, neo = _apo(basi, tmp_path, "geometria.ifc")
    w = _toixos(f)
    anap = ifcopenshell.api.geometry.add_wall_representation(
        f, context=f.by_type("IfcGeometricRepresentationSubContext")[0], length=6.0, height=3.0, thickness=0.2
    )
    ifcopenshell.api.geometry.assign_representation(f, product=w, representation=anap)
    f.write(str(neo))
    [s] = exagogi(basi, neo).dedomena["stoixeia"]
    assert "geometria" in s["eidi_allagis"]


def test_cli_kai_grapsimo(basi: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ex = tmp_path / "ex"
    assert main(["sygkrisi", str(basi), str(basi), str(ex)]) == 0
    assert "αναλλοίωτα 1" in capsys.readouterr().out
    assert json.loads((ex / ARXEIO).read_text(encoding="utf-8"))["synopsi"]["adiallaktes"] == 1
    assert (ex / f"{ARXEIO}.sha256").read_text(encoding="ascii").startswith(exagogi(basi, basi).sha256)


def test_aporriptei_public_kai_lipon_arxeio(basi: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="public"):
        grapse(exagogi(basi, basi), tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        exagogi(basi, tmp_path / "den_yparxei.ifc")
    assert main(["sygkrisi", str(basi), str(tmp_path / "den_yparxei.ifc"), str(tmp_path / "e")]) == 2


def test_anoigmata_exairountai_xoroi_symperilamvanontai(basi: Path, tmp_path: Path) -> None:
    f, neo = _apo(basi, tmp_path, "anoigma_xoros.ifc")
    orofos = f.by_type("IfcBuildingStorey")[0]
    anoigma = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="Anoigma 01")
    xoros = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name="Xoros 01")
    ifcopenshell.api.spatial.assign_container(f, products=[anoigma], relating_structure=orofos)
    ifcopenshell.api.aggregate.assign_object(f, products=[xoros], relating_object=orofos)
    f.write(str(neo))
    d = exagogi(basi, neo).dedomena
    assert [(s["klasi"], s["katastasi"]) for s in d["stoixeia"]] == [("IfcSpace", "neo")]
    assert d["stoixeia"][0]["orofos"] == "Isogeio"
