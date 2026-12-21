"""ΘΡΑΥ-01 (#189): θραύσματα και μικρά κομμάτια σε συνθετικό IFC."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.thrausmata import ARXEIO, anichnefse, grapse

OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _kouti(
    f: ifcopenshell.file, onoma: str, dx: float, dy: float, dz: float, x: float, klasi: str = "IfcBuildingElementProxy"
) -> ifcopenshell.entity_instance:
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    if el.is_a("IfcSpatialElement"):  # ο χώρος δεν «περιέχεται»· είναι μέρος του ορόφου
        ifcopenshell.api.aggregate.assign_object(f, products=[el], relating_object=orofos)
    else:
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
    m = np.eye(4)
    m[0, 3] = x
    ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=True)
    k = [(a, b, c) for c in (0.0, dz) for a, b in ((0.0, 0.0), (dx, 0.0), (dx, dy), (0.0, dy))]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[OPSEIS])
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=g)
    return el


def _ifc(tmp_path: Path) -> Path:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    _kouti(f, "Κανονικό", 1.0, 1.0, 1.0, 10.0)  # 1 m³
    _kouti(f, "Θραύσμα όγκου", 0.4, 0.4, 0.02, 12.0)  # 0,0032 m³ αλλά διάσταση 0,4 m
    _kouti(f, "Θραύσμα διάστασης", 0.1, 0.1, 0.1, 14.0)  # 0,001 m³, μέγιστη διάσταση 0,1 m
    _kouti(f, "Τοιχάκι", 0.2, 0.2, 3.0, 16.0)  # όγκος 0,12 m³ (όχι θραύσμα), διατομή 0,04 m² → μικρό κομμάτι
    _kouti(f, "Λεπτό φύλλο", 0.001, 1.0, 1.0, 18.0)  # μικρό σε όλα: θραύσμα (όχι και μικρό κομμάτι)
    _kouti(f, "Διέλευση σωλήνα", 0.1, 0.1, 0.1, 20.0, "IfcOpeningElement")  # IfcFeatureElement: δεν ελέγχεται
    _kouti(f, "Εικονικό", 0.1, 0.1, 0.1, 22.0, "IfcVirtualElement")  # δεν ελέγχεται
    _kouti(f, "Μικρός χώρος", 0.1, 0.1, 0.1, 24.0, "IfcSpace")  # όχι IfcElement: δεν ελέγχεται
    parathyro = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWindow", name="ΠΑΡΑΘΥΡΟ Π1")
    xerouli = _kouti(f, "ΧΕΡΟΥΛΙ", 0.02, 0.12, 0.02, 26.0)
    ifcopenshell.api.aggregate.assign_object(f, products=[xerouli], relating_object=parathyro)
    f.write(str(tmp_path / "t.ifc"))
    return tmp_path / "t.ifc"


def test_anichnefsi(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    bytes_prin = ifc.read_bytes()
    d = anichnefse(ifc).anafora
    onomata = {e["onoma"]: e["eidos"] for e in d["stoixeia"]}
    assert onomata == {
        "Θραύσμα όγκου": "thrausma",
        "Θραύσμα διάστασης": "thrausma",
        "Τοιχάκι": "mikro_kommati",
        "Λεπτό φύλλο": "thrausma",
        "ΧΕΡΟΥΛΙ": "thrausma",
    }  # «Κανονικό» δεν είναι τίποτα· άνοιγμα, εικονικό και χώρος δεν ελέγχονται καν
    assert d["synopsi"]["thrausmata"] == 4 and d["synopsi"]["mikra_kommatia"] == 1
    assert d["synopsi"]["stoixeia_ifc"] == 7  # ο τοίχος του mikro_ifc + 6 κουτιά (όχι άνοιγμα, εικονικό, χώρος)
    toixaki = next(e for e in d["stoixeia"] if e["onoma"] == "Τοιχάκι")
    assert toixaki["diatomi_m2"] == pytest.approx(0.04) and toixaki["ogkos_m3"] == pytest.approx(0.12)
    assert toixaki["goneas"] is None
    xerouli = next(e for e in d["stoixeia"] if e["onoma"] == "ΧΕΡΟΥΛΙ")
    assert xerouli["goneas"]["onoma"] == "ΠΑΡΑΘΥΡΟ Π1" and xerouli["goneas"]["klasi"] == "IfcWindow"
    assert d["pigi"]["sha256"] == hashlib.sha256(bytes_prin).hexdigest()
    assert ifc.read_bytes() == bytes_prin  # μόνο ανάγνωση


def test_grapse_kai_public(tmp_path: Path) -> None:
    ap = anichnefse(_ifc(tmp_path))
    p = grapse(ap, tmp_path / "exodos")
    assert json.loads(p.read_text(encoding="utf-8"))["synopsi"]["thrausmata"] == 4
    assert (tmp_path / "exodos" / f"{ARXEIO}.sha256").is_file()
    with pytest.raises(FileExistsError, match="--force"):
        grapse(ap, tmp_path / "exodos")
    assert grapse(ap, tmp_path / "exodos", antikatastasi=True) == p
    with pytest.raises(ValueError, match="public"):
        grapse(ap, tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        anichnefse(tmp_path / "den.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path)
    assert main(["thrausmata", str(ifc), str(tmp_path / "o1")]) == 1  # 1 = υπάρχουν ευρήματα
    assert "θραύσματα 4 · μικρά κομμάτια 1" in capsys.readouterr().out
    assert main(["thrausmata", str(ifc), str(tmp_path / "o2")]) == 1
    assert (tmp_path / "o1" / ARXEIO).read_bytes() == (tmp_path / "o2" / ARXEIO).read_bytes()
    prin = (tmp_path / "o1" / ARXEIO).read_bytes()
    assert main(["thrausmata", str(ifc), str(tmp_path / "o1")]) == 2  # υπάρχει ήδη: άρνηση
    assert "--force" in capsys.readouterr().err
    assert (tmp_path / "o1" / ARXEIO).read_bytes() == prin
    assert main(["thrausmata", str(ifc), str(tmp_path / "o1"), "--force"]) == 1
    kathari = ftiaxe(tmp_path / "kathari.ifc")  # μόνο ο τοίχος του mikro_ifc: κανένα εύρημα
    assert main(["thrausmata", str(kathari), str(tmp_path / "o4")]) == 0
    oxi_ifc = tmp_path / "oxi.ifc"
    oxi_ifc.write_text("δεν είναι IFC", encoding="utf-8")
    assert main(["thrausmata", str(oxi_ifc), str(tmp_path / "o5")]) == 2  # όχι traceback
    assert "✗ thrausmata" in capsys.readouterr().err


def test_exodos_pote_pano_stin_eisodo(tmp_path: Path) -> None:
    fakelos = tmp_path / "f"
    fakelos.mkdir()
    ifc = fakelos / ARXEIO  # η είσοδος έχει το όνομα της αναφοράς, στον ίδιο φάκελο
    ifc.write_bytes(_ifc(tmp_path).read_bytes())
    prin = ifc.read_bytes()
    ap = anichnefse(ifc)
    for force in (False, True):
        with pytest.raises(ValueError, match="ίδιο αρχείο"):
            grapse(ap, fakelos, antikatastasi=force)
    assert ifc.read_bytes() == prin
    assert main(["thrausmata", str(tmp_path / "den.ifc"), str(tmp_path / "o3")]) == 2
