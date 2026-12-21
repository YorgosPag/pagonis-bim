"""ΦΑΝ-01: IfcWall ΜΕΣΟΤΟΙΧΟΣ → IfcRailing στο νέο IFC (συνθετικό μοντέλο)."""

from __future__ import annotations

import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.fanari import PGH_ID_PROEPILOGI, arxeio_anaforas, fanari

OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _montelo(tmp_path: Path, pgh: str = PGH_ID_PROEPILOGI, klasi: str = "IfcWall") -> tuple[Path, str]:
    p = ftiaxe(tmp_path / "eisodos.ifc")
    f = ifcopenshell.open(str(p))
    orofos = f.by_type("IfcBuildingStorey")[0]
    soma = f.by_type("IfcGeometricRepresentationSubContext")[0]
    el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name="ΜΕΣΟΤΟΙΧΟΣ")
    ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
    pts = [
        (0, 0, 0),
        (1000, 0, 0),
        (1000, 100, 0),
        (0, 100, 0),
        (0, 0, 1000),
        (1000, 0, 1000),
        (1000, 100, 1000),
        (0, 100, 1000),
    ]
    rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=[pts], faces=[OPSEIS])
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=rep)
    ps = ifcopenshell.api.pset.add_pset(f, product=el, name="PGH_Ταυτότητα")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"PGH_ID": pgh})
    q = tmp_path / "montelo.ifc"
    f.write(str(q))
    return q, str(el.GlobalId)


def test_toixos_ginetai_kagkelo(tmp_path: Path) -> None:
    ifc, guid = _montelo(tmp_path)
    prin = ifc.read_bytes()
    exodos = tmp_path / "ex" / "neo.ifc"
    ap = fanari(ifc, exodos)
    assert ifc.read_bytes() == prin
    nea = ifcopenshell.open(str(exodos)).by_guid(guid)
    assert nea.is_a("IfcRailing") and nea.PredefinedType == "BALUSTRADE" and nea.Name == "ΜΕΣΟΤΟΙΧΟΣ"
    g = ap.anafora["stoixeia"][0]
    assert (g["energeia"], g["prin"]["klasi"], g["meta"]["klasi"]) == ("allagi", "IfcWall", "IfcRailing")
    assert g["prin"]["orofos"] == g["meta"]["orofos"] and g["prin"]["diastaseis"] == g["meta"]["diastaseis"]
    assert g["prin"]["diastaseis"]["ypsos_m"] == pytest.approx(1.0, abs=1e-3)
    assert ap.anafora["exodos"]["sha256"] != ap.anafora["eisodos"]["sha256"]


def test_mono_anafora_den_grafei_ifc(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path)
    exodos = tmp_path / "neo.ifc"
    ap = fanari(ifc, exodos, mono_anafora=True)
    assert not exodos.exists() and ap.anafora["exodos"] is None
    assert ap.anafora["stoixeia"][0]["energeia"] == "anafora"


def test_idi_kagkelo_kai_oxi_toixos_paraleipsi(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path, klasi="IfcRailing")
    assert fanari(ifc, tmp_path / "a.ifc").anafora["stoixeia"][0]["aitia"] == "idi_kagkelo"
    (tmp_path / "b").mkdir()
    ifc2, _ = _montelo(tmp_path / "b", klasi="IfcColumn")
    assert fanari(ifc2, tmp_path / "b.ifc").anafora["stoixeia"][0]["aitia"] == "oxi_toixos"


def test_den_vrethike_kai_asfaleia_exodou(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path)
    with pytest.raises(ValueError, match="δεν βρέθηκε"):
        fanari(ifc, tmp_path / "x.ifc", ["AAAAAAAAAAAA"])
    with pytest.raises(ValueError, match="νέο αρχείο"):
        fanari(ifc, ifc)
    with pytest.raises(ValueError, match="public"):
        fanari(ifc, tmp_path / "public" / "x.ifc")
    fanari(ifc, tmp_path / "y.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        fanari(ifc, tmp_path / "y.ifc")
    fanari(ifc, tmp_path / "y.ifc", antikatastasi=True)


def test_ypopsifia_allou_mesotoixou(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path, pgh="ALLO")
    f = ifcopenshell.open(str(ifc))
    f.by_type("IfcWall")[-1].Name = "ΜΕΣΟΤΟΙΧΟΣ"
    f.write(str(ifc))
    with pytest.raises(ValueError):
        fanari(ifc, tmp_path / "z.ifc")
    ap = fanari(ifc, tmp_path / "z.ifc", ["ALLO"])
    assert ap.anafora["synopsi"]["allagi"] == 1


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, guid = _montelo(tmp_path)
    exodos = tmp_path / "neo.ifc"
    assert main(["fanari", str(ifc), str(exodos)]) == 0
    assert "IfcWall → IfcRailing" in capsys.readouterr().out
    d = json.loads(arxeio_anaforas(exodos).read_text(encoding="utf-8"))
    assert d["stoixeia"][0]["global_id"] == guid
    assert main(["fanari", str(ifc), str(exodos)]) == 2
    assert main(["fanari", str(ifc), str(tmp_path / "m.ifc"), "--mono-anafora"]) == 0
    assert not (tmp_path / "m.ifc").exists()
