"""ΦΑΝ-01: IfcWall ΜΕΣΟΤΟΙΧΟΣ → IfcRailing στο νέο IFC (συνθετικό μοντέλο)."""

from __future__ import annotations

import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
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
    # σε ΜΕΤΡΑ: το add_mesh_representation τα μετατρέπει στη μονάδα του μοντέλου (mm)· κουτί 1,0 × 0,1 × 1,0 m
    pts = [
        (0.0, 0.0, 0.0),
        (1.0, 0.0, 0.0),
        (1.0, 0.1, 0.0),
        (0.0, 0.1, 0.0),
        (0.0, 0.0, 1.0),
        (1.0, 0.0, 1.0),
        (1.0, 0.1, 1.0),
        (0.0, 0.1, 1.0),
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
    assert g["prin"]["diastaseis"] == {"x_m": 1.0, "y_m": 0.1, "ypsos_m": 1.0}, "μέτρα, χωρίς δεύτερη κλίμακα"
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


def test_koinos_typos_allazei_mono_to_fanari(tmp_path: Path) -> None:
    """Δύο τοίχοι με ΚΟΙΝΟ IfcWallType: μόνο το φανάρι γίνεται IfcRailing· ο άλλος τοίχος και ο τύπος μένουν ίδιοι."""
    ifc, guid = _montelo(tmp_path)
    f = ifcopenshell.open(str(ifc))
    fanari_el = f.by_guid(guid)
    allos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="ΤΟΙΧΟΣ")
    ifcopenshell.api.spatial.assign_container(f, products=[allos], relating_structure=f.by_type("IfcBuildingStorey")[0])
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWallType", name="Τ 10")
    ifcopenshell.api.type.assign_type(f, related_objects=[fanari_el, allos], relating_type=typos)
    ps = ifcopenshell.api.pset.add_pset(f, product=fanari_el, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": False})
    f.write(str(ifc))
    allos_gid, typos_gid = str(allos.GlobalId), str(typos.GlobalId)

    ap = fanari(ifc, tmp_path / "neo.ifc")
    nea = ifcopenshell.open(str(tmp_path / "neo.ifc"))
    assert nea.by_guid(guid).is_a("IfcRailing")
    assert nea.by_guid(allos_gid).is_a() == "IfcWall", "ο άλλος τοίχος του ίδιου τύπου δεν αλλάζει"
    assert nea.by_guid(typos_gid).is_a() == "IfcWallType", "ο κοινός τύπος δεν αλλάζει"
    assert [o.GlobalId for o in nea.by_guid(typos_gid).Types[0].RelatedObjects] == [allos_gid]
    g = ap.anafora["stoixeia"][0]
    assert g["typos_prin"] == {"global_id": typos_gid, "klasi": "IfcWallType", "onoma": "Τ 10"}
    assert ap.anafora["synopsi"]["allagi"] == 1
    assert [e["psets"] for e in ap.anafora["evrimata"]] == [["Pset_WallCommon"]], "εύρημα: ιδιότητες τοίχου στο κάγκελο"


def test_allagi_klasis_allou_antikeimenou_einai_sfalma(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Αν το reassign άλλαζε και άλλο GlobalId (π.χ. τον κοινό τύπο), η εντολή σταματά και δεν αφήνει νέο IFC."""
    ifc, guid = _montelo(tmp_path)
    monkeypatch.setattr(ifcopenshell.api.type, "unassign_type", lambda *a, **k: None)
    f = ifcopenshell.open(str(ifc))
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWallType", name="Τ 10")
    allos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="ΤΟΙΧΟΣ")
    ifcopenshell.api.type.assign_type(f, related_objects=[f.by_guid(guid), allos], relating_type=typos)
    f.write(str(ifc))
    with pytest.raises(ValueError, match="άλλαξε κλάση"):
        fanari(ifc, tmp_path / "neo.ifc")
    assert not (tmp_path / "neo.ifc").exists()
