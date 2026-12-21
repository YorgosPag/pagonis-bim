"""ΘΚΕ-02 (#188): μόνωση γύρω από δοκάρια και κολόνες σε συνθετικό IFC."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.thke import ARXEIO, anichnefse, grapse

OPSEIS = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _kouti(f: Any, klasi: str, onoma: str, dim: tuple[float, float, float], thesi: tuple[float, float, float]) -> Any:
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
    ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
    m = np.eye(4)
    m[:3, 3] = thesi
    ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=True)
    dx, dy, dz = dim
    k = [(a, b, c) for c in (0.0, dz) for a, b in ((0.0, 0.0), (dx, 0.0), (dx, dy), (0.0, dy))]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[OPSEIS])
    ifcopenshell.api.geometry.assign_representation(f, product=el, representation=g)
    return el


def _ifc(tmp_path: Path) -> Path:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    # δοκάρι Β1 μήκους 6 m κατά X, μόνωση ΜΟΝΟ στα πρώτα 4 m, δύο φορές (διπλή στρώση)
    _kouti(f, "IfcBeam", "Β1", (6.0, 0.3, 0.5), (0.0, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_1", (4.0, 0.05, 0.5), (0.0, 0.3, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_2", (4.0, 0.05, 0.5), (0.0, 0.3, 3.0))
    # κολόνες: μία μονωμένη, μία γυμνή
    _kouti(f, "IfcColumn", "Κ1", (0.4, 0.4, 3.0), (20.0, 0.0, 0.0))
    # η μόνωση της Κ1 ντύνει την παρειά y = 0,4 από την κορυφή (3,0) ως 0,6 m προς τα κάτω (ΤΟΤΕΕ 20701-2)
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_Κ1", (0.4, 0.05, 0.6), (20.0, 0.4, 2.4))
    _kouti(f, "IfcColumn", "Κ2", (0.4, 0.4, 3.0), (30.0, 0.0, 0.0))
    f.write(str(tmp_path / "t.ifc"))
    return tmp_path / "t.ifc"


def test_thke(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    prin = ifc.read_bytes()
    d = anichnefse(ifc).anafora
    b = d["doukaria"][0]
    assert len(b["kommatia"]) == 2 and b["kommatia"][0]["paxos_m"] == 0.05
    assert b["epikalupseis"] and b["epikalupseis"][0]["tautisi"] is True
    assert "idio_kommati_dyo_fores" in b["pithanes_aities"]
    assert b["asyneches"] == [{"apo_m": 4.0, "mikos_m": 2.0}]
    assert [g["onoma"] for g in d["gymna_fereonta"]] == ["Κ2"]
    assert ifc.read_bytes() == prin  # μόνο ανάγνωση


def test_grapse_kai_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ifc(tmp_path)
    p = grapse(anichnefse(ifc), tmp_path / "exodos")
    assert json.loads(p.read_text(encoding="utf-8"))["synopsi"]["gymna_fereonta"] == 1
    with pytest.raises(ValueError, match="public"):
        grapse(anichnefse(ifc), tmp_path / "public" / "x")
    with pytest.raises(FileNotFoundError):
        anichnefse(tmp_path / "den.ifc")
    assert main(["thke", str(ifc), str(tmp_path / "o1")]) == 0
    assert "gymna_fereonta" in capsys.readouterr().out
    assert (tmp_path / "o1" / ARXEIO).is_file()
    assert main(["thke", str(ifc), str(tmp_path / "o2"), "--lexi", "ΔΕΝΥΠΑΡΧΕΙ"]) == 0
    assert main(["thke", str(tmp_path / "den.ifc"), str(tmp_path / "o3")]) == 2


def test_gymni_kolona_kato_apo_monomeno_doukari(tmp_path: Path) -> None:
    """Η μόνωση κάτω από το δοκάρι αγγίζει την κορυφή της κολόνας αλλά δεν ντύνει παρειά: η κολόνα μένει γυμνή."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    _kouti(f, "IfcColumn", "Κ_ΠΥΛΩΤΗΣ", (0.4, 0.4, 3.0), (0.0, 0.0, 0.0))
    _kouti(f, "IfcBeam", "Δ_ΠΑΝΩ", (6.0, 0.4, 0.5), (-1.0, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΚΑΤΩ_ΔΟΚΟΥ", (6.0, 0.4, 0.05), (-1.0, 0.0, 2.95))
    # κολόνα με μόνωση ΜΟΝΟ στη βάση της (όχι κάτω από την πλάκα): επίσης γυμνή
    _kouti(f, "IfcColumn", "Κ_ΒΑΣΗ", (0.4, 0.4, 3.0), (10.0, 0.0, 0.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΒΑΣΗ", (0.4, 0.05, 0.6), (10.0, 0.4, 0.0))
    f.write(str(tmp_path / "t.ifc"))
    d = anichnefse(tmp_path / "t.ifc").anafora
    assert sorted(g["onoma"] for g in d["gymna_fereonta"]) == ["Κ_ΒΑΣΗ", "Κ_ΠΥΛΩΤΗΣ"]
    b = d["doukaria"][0]
    assert [k["thesi"] for k in b["kommatia"]] == ["kato"]
    assert b["asyneches"] == [], "η κάτω παρειά μετρά στην κάλυψη του μήκους"


def test_kalypsi_mikous_mono_plagia_kai_kato(tmp_path: Path) -> None:
    """Κομμάτι στην πάνω πλευρά ή στο άκρο δεν καλύπτει το μήκος του δοκαριού."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    _kouti(f, "IfcBeam", "Β", (6.0, 0.3, 0.5), (0.0, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΠΑΝΩ", (6.0, 0.3, 0.05), (0.0, 0.0, 3.5))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΑΚΡΟ", (0.05, 0.3, 0.5), (6.0, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΠΛΑΙ", (2.0, 0.05, 0.5), (0.0, -0.05, 3.0))
    f.write(str(tmp_path / "t.ifc"))
    b = anichnefse(tmp_path / "t.ifc").anafora["doukaria"][0]
    assert sorted(k["thesi"] for k in b["kommatia"]) == ["akro", "pano", "plagia"]
    assert b["asyneches"] == [{"apo_m": 2.0, "mikos_m": 4.0}]


def test_axis_kai_body_den_einai_pollaples(tmp_path: Path) -> None:
    """Axis + Body στο δοκάρι ή στο κομμάτι: κανένα εύρημα· δύο «Body» στο ΚΟΜΜΑΤΙ: εύρημα."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    d = _kouti(f, "IfcBeam", "Β", (6.0, 0.3, 0.5), (0.0, 0.0, 3.0))
    c = _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ", (6.0, 0.05, 0.5), (0.0, 0.3, 3.0))
    for el in (d, c):
        grammi = f.createIfcPolyline([f.createIfcCartesianPoint((0.0, 0.0)), f.createIfcCartesianPoint((6.0, 0.0))])
        axis = f.createIfcShapeRepresentation(kontext, "Axis", "Curve2D", [grammi])
        el.Representation.Representations = [*el.Representation.Representations, axis]
    f.write(str(tmp_path / "t.ifc"))
    assert "pollaples_anaparastaseis" not in anichnefse(tmp_path / "t.ifc").anafora["doukaria"][0]["pithanes_aities"]

    k = [(a, b, z) for z in (0.0, 0.5) for a, b in ((0.0, 0.0), (6.0, 0.0), (6.0, 0.05), (0.0, 0.05))]
    deftero = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[OPSEIS])
    c.Representation.Representations = [*c.Representation.Representations, deftero]
    f.write(str(tmp_path / "t2.ifc"))
    assert "pollaples_anaparastaseis" in anichnefse(tmp_path / "t2.ifc").anafora["doukaria"][0]["pithanes_aities"]


def test_lista_kommation_me_orfana(tmp_path: Path) -> None:
    ifc = _ifc(tmp_path)
    f = ifcopenshell.open(str(ifc))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΜΟΝΟ", (1.0, 0.05, 0.5), (50.0, 0.0, 0.0))
    f.write(str(ifc))
    d = anichnefse(ifc).anafora
    ana = {k["onoma"]: k for k in d["kommatia"]}
    assert len(ana) == 4 and d["synopsi"]["orfana_kommatia"] == 1
    assert ana["ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΜΟΝΟ"]["orfano"] is True
    b1 = d["doukaria"][0]["global_id"]
    assert ana["ΠΕΤΡΟΒΑΜΒΑΚΑΣ_1"]["doukaria"] == [b1] and ana["ΠΕΤΡΟΒΑΜΒΑΚΑΣ_1"]["paxos_m"] == 0.05
    assert ana["ΠΕΤΡΟΒΑΜΒΑΚΑΣ_Κ1"]["fereonta"] and not ana["ΠΕΤΡΟΒΑΜΒΑΚΑΣ_Κ1"]["orfano"]


def test_k_diaperna_dokari(tmp_path: Path) -> None:
    """Κολόνα 0–3,5 που διαπερνά δοκάρι 3,0–3,5, μόνωση 2,4–3,0 κάτω από το δοκάρι: ΔΕΝ είναι γυμνή."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    _kouti(f, "IfcColumn", "K_DIAPERNA", (0.4, 0.4, 3.5), (0.0, 0.0, 0.0))
    _kouti(f, "IfcBeam", "Δ", (6.0, 0.4, 0.5), (-1.0, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_K", (0.4, 0.05, 0.6), (0.0, 0.4, 2.4))
    # ίδια κολόνα, ίδια μόνωση, χωρίς δοκάρι: η ζώνη κρέμεται από την κορυφή (3,5) → γυμνή
    _kouti(f, "IfcColumn", "K_XORIS_DOKARI", (0.4, 0.4, 3.5), (20.0, 0.0, 0.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_K2", (0.4, 0.05, 0.6), (20.0, 0.4, 2.4))
    # κάτω από πλάκα, με δύο στοιβαγμένα κομμάτια 2,5–2,75 και 2,75–3,0 στην ίδια παρειά: μονωμένη
    _kouti(f, "IfcColumn", "K_PLAKA", (0.4, 0.4, 3.0), (40.0, 0.0, 0.0))
    _kouti(f, "IfcSlab", "Π", (2.0, 2.0, 0.2), (39.0, -1.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_Π1", (0.4, 0.05, 0.25), (40.0, 0.4, 2.5))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_Π2", (0.4, 0.05, 0.25), (40.0, 0.4, 2.75))
    f.write(str(tmp_path / "t.ifc"))
    gymna = [g["onoma"] for g in anichnefse(tmp_path / "t.ifc").anafora["gymna_fereonta"]]
    assert gymna == ["K_XORIS_DOKARI"]


def test_dokari_sti_pareia_tis_kolonas(tmp_path: Path) -> None:
    """Δοκάρια που ακουμπούν την παρειά της κολόνας (δεν την τέμνουν σε κάτοψη) ορίζουν κι αυτά πού κρέμεται η ζώνη."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    # δοκάρι 3,0–3,5 που ακουμπά την παρειά x = 0,4· μόνωση 2,4–3,0 στην παρειά y = 0,4 → μονωμένη
    _kouti(f, "IfcColumn", "K_ABUT", (0.4, 0.4, 3.5), (0.0, 0.0, 0.0))
    _kouti(f, "IfcBeam", "Δ_ABUT", (3.0, 0.4, 0.5), (0.4, 0.0, 3.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_A", (0.4, 0.05, 0.6), (0.0, 0.4, 2.4))
    # όπως το Revit: κολόνα ως την πάνω πλευρά της πλάκας, δοκάρια 3,0–3,3 κομμένα στις δύο παρειές, πλάκα 3,3–3,5
    _kouti(f, "IfcColumn", "K_REVIT", (0.4, 0.4, 3.5), (20.0, 0.0, 0.0))
    _kouti(f, "IfcBeam", "Δ_R1", (3.0, 0.4, 0.3), (20.4, 0.0, 3.0))
    _kouti(f, "IfcBeam", "Δ_R2", (3.0, 0.4, 0.3), (17.0, 0.0, 3.0))
    _kouti(f, "IfcSlab", "Π_R", (8.0, 8.0, 0.2), (16.0, -4.0, 3.3))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_R", (0.4, 0.05, 0.6), (20.0, 0.4, 2.4))
    # δοκάρι στην παρειά, αλλά χαμηλά (κάτω παρειά 2,0: πάνω από 1 m κάτω από την κορυφή): η ζώνη μένει στην κορυφή
    _kouti(f, "IfcColumn", "K_XAMILO", (0.4, 0.4, 3.5), (40.0, 0.0, 0.0))
    _kouti(f, "IfcBeam", "Δ_X", (3.0, 0.4, 0.5), (40.4, 0.0, 2.0))
    _kouti(f, "IfcCovering", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_X", (0.4, 0.05, 0.6), (40.0, 0.4, 2.4))
    f.write(str(tmp_path / "t.ifc"))
    gymna = [g["onoma"] for g in anichnefse(tmp_path / "t.ifc").anafora["gymna_fereonta"]]
    assert gymna == ["K_XAMILO"]
