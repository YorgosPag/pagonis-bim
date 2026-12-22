"""ΚΟΥΦ-ΑΠΟΓΡ-01 `koufomata-apografi`: απογραφή κουφωμάτων ↔ σύμβολα DXF (μόνο συνθετικά IFC / DXF στο tmp_path)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf

from pagonis_bim.cli import main
from pagonis_bim.koufomata import apografi as ap

Kouti = tuple[float, float, float, float, float, float]
_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


class Mont:
    """Συνθετικό IFC 4.3 σε μέτρα, ένας όροφος «01», στοιχεία = τριγωνικά κουτιά."""

    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KOUF")
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        kt = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        ifcopenshell.api.aggregate.assign_object(f, products=[kt], relating_object=ergo)
        self.orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.aggregate.assign_object(f, products=[self.orofos], relating_object=kt)
        ifcopenshell.api.geometry.edit_object_placement(f, product=self.orofos, matrix=np.eye(4), is_si=True)
        self.f = f

    def stoixeio(self, klasi: str, onoma: str, koutia: list[Kouti], gonios: Any = None, tag: str = "") -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        if tag:
            e.Tag = tag
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma.encode()).hexdigest())
        if gonios is None and klasi == "IfcSpace":
            ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=self.orofos)
        elif gonios is None:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=self.orofos)
        else:
            ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=gonios)
        if not koutia:
            return e
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        v: list[tuple[float, float, float]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(_korifes(k))
            tri.extend((b + x + 1, b + y + 1, b + z + 1) for x, y, z in _TRIGONA)
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=tri,
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    def grapse(self, p: Path) -> Path:
        self.f.header.file_name.time_stamp = "2026-12-22T00:00:00"
        self.f.write(str(p))
        return p


def _ergo(tmp_path: Path) -> tuple[Path, Path]:
    m = Mont()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_Β", [(0, 0, 0, 10, 0.2, 3)])
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_ΕΜΠΟΔΙΟ", [(1.3, 0.5, 0, 1.5, 2.0, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0, 0.2, 0, 10, 5, 0.01)])
    m.stoixeio("IfcSpace", "ΕΞΩ", [(0, -5, 0, 10, 0, 0.01)])
    # Απλή πόρτα: κάσα 4 εκ. δεξιά-αριστερά, φύλλο στο μέσο του βάθους, χωρίς πληροφορία φοράς
    m.stoixeio(
        "IfcDoor",
        "ΠΟΡΤΑ_ΑΠΛΗ",
        [(1.0, 0, 0, 1.04, 0.2, 2.1), (1.96, 0, 0, 2.0, 0.2, 2.1), (1.04, 0.08, 0, 1.96, 0.12, 2.1)],
        tag="Π1.01",
    )
    # Δίφυλλη με μέρη: μεντεσέδες στις εξωτερικές παραστάδες, χερούλια προς +y
    d2 = m.stoixeio("IfcDoor", "ΜΠΑΛΚΟΝΟΠΟΡΤΑ_ΔΙΦΥΛΛΗ", [], tag="Π1.02")
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", [(4.0, 0.05, 0, 4.75, 0.15, 2.2)], gonios=d2)
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_ΔΕΞΙ", [(4.75, 0.05, 0, 5.5, 0.15, 2.2)], gonios=d2)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_ΕΠΑΝΩ", [(4.0, 0.15, 1.8, 4.03, 0.18, 1.9)], gonios=d2)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_ΚΑΤΩ", [(5.47, 0.15, 0.3, 5.5, 0.18, 0.4)], gonios=d2)
    m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ", [(4.65, 0.15, 1.0, 4.7, 0.2, 1.1)], gonios=d2)
    m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ.1", [(4.8, 0.15, 1.0, 4.85, 0.2, 1.1)], gonios=d2)
    m.stoixeio("IfcShadingDevice", "ΡΟΛΟ", [(3.8, 0, 2.2, 5.7, 0.2, 2.6)], gonios=d2)
    # Ανακλινόμενο παράθυρο: μεντεσέδες κάτω, ρολό που δεν μετρά στο πλάτος, τζάμι μέσα στο φύλλο
    w = m.stoixeio("IfcWindow", "ΠΑΡΑΘΥΡΟ_ΑΝΑΚΛΙΝΟΜΕΝΟ", [], tag="Π1.03")
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", [(7.0, 0.05, 1.0, 8.0, 0.15, 2.2)], gonios=w)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_Α", [(7.1, 0.15, 1.0, 7.15, 0.18, 1.05)], gonios=w)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_Β", [(7.85, 0.15, 1.0, 7.9, 0.18, 1.05)], gonios=w)
    m.stoixeio("IfcPlate", "ΣΥΣΤΗΜΑ_ΤΖΑΜΙΩΝ", [(7.1, 0.09, 1.1, 7.9, 0.11, 2.1)], gonios=w)
    m.stoixeio("IfcShadingDevice", "ΡΟΛΟ_Π", [(6.8, 0, 2.2, 8.2, 0.2, 2.5)], gonios=w)
    # Ομάδα πορτών χωρίς γεωμετρία: καταγράφεται μόνο το μέλος της
    g = m.stoixeio("IfcDoor", "ΠΟΡΤΕΣ_1", [], tag="Π1.ΟΜΑΔΑ")
    m.stoixeio("IfcDoor", "ΠΟΡΤΕΣ_1.01", [(8.5, 0, 0, 9.3, 0.2, 2.0)], gonios=g, tag="Π1.04")
    ifc = m.grapse(tmp_path / "m.ifc")

    dx = tmp_path / "dxf"
    dx.mkdir()
    d = neo_dxf()
    msp = d.modelspace()
    # απλή πόρτα: μεντεσές στην ανατολική παραστάδα, φορά προς +y (DIN links)
    msp.add_arc((1.96, 0.2), 0.92, 90, 180, dxfattribs={"layer": "A-DOOR"})
    # δίφυλλη: ίδια με το μοντέλο
    msp.add_arc((4.0, 0.2), 0.75, 0, 90, dxfattribs={"layer": "A-DOOR"})
    msp.add_arc((5.5, 0.2), 0.75, 90, 180, dxfattribs={"layer": "A-DOOR"})
    # παράθυρο: μόνο γραμμή ποδιάς
    msp.add_line((7.0, 0.1), (8.0, 0.1), dxfattribs={"layer": "A-GLAZ-SILL"})
    # μέλος ομάδας: τόξο με φορά προς −y και πλάτος 0,70 (το μοντέλο λέει 0,80)
    msp.add_arc((8.5, 0.0), 0.7, 270, 360, dxfattribs={"layer": "A-DOOR"})
    # τόξα χωρίς κούφωμα στο μοντέλο: ένα μέσα στην έκταση των τοίχων, ένα έξω (π.χ. άλλο κτίριο)
    msp.add_arc((6.2, 0.9), 0.8, 0, 90, dxfattribs={"layer": "A-DOOR"})
    msp.add_arc((20.0, 5.0), 0.9, 0, 90, dxfattribs={"layer": "A-DOOR"})
    d.saveas(dx / "A-FP01_test.dxf")
    return ifc, dx


def _ana_onoma(a: ap.Apotelesma) -> dict[str, dict[str, Any]]:
    return {str(g["όνομα"]) or f"#{g['α/α']}": g for g in a.grammes}


def test_din_kai_ifc() -> None:
    n = (0.0, 1.0)
    # μεντεσές προς +x, ανοίγει προς +y: όποιος στέκεται στο +y κοιτάζει προς −y, το +x είναι αριστερά του
    assert ap.din((1.0, 0.0), 1, n) == "links"
    assert ap.din((-1.0, 0.0), 1, n) == "rechts"
    assert ap.din((1.0, 0.0), -1, n) == "rechts"
    assert ap.leitourgia_portas([(0.0, "links", 1)]) == "SINGLE_SWING_RIGHT"
    assert ap.leitourgia_portas([(0.0, "rechts", 1)]) == "SINGLE_SWING_LEFT"
    assert ap.leitourgia_portas([(0.0, "rechts", 1), (1.0, "links", 1)]) == "DOUBLE_DOOR_SINGLE_SWING"
    assert ap.leitourgia_portas([(0.0, "rechts", 1), (1.0, "links", -1)]) == "DOUBLE_DOOR_SINGLE_SWING_OPPOSITE"
    assert ap.leitourgia_portas([(0.0, None, 1)]) == "NOTDEFINED"


def test_platos_grammon() -> None:
    assert ap.platos_grammon([], 1.0) is None
    # δύο κομμάτια που αγγίζονται = ένα σύμβολο· ένα μακρινό δεν μετρά
    assert ap.platos_grammon([(-0.5, 0.0), (0.01, 0.5), (0.9, 1.4)], 1.0) == pytest.approx(1.0)


def test_diplo(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcWall", "Τ", [(0, 0, 0, 10, 0.2, 3)])
    for n in ("Α", "Β"):
        m.stoixeio("IfcDoor", f"ΠΟΡΤΑ_{n}", [(1.0, 0, 0, 1.8, 0.2, 2.0)], tag=f"Π{n}")
    a = ap.apografi(m.grapse(tmp_path / "d.ifc"))
    assert [g["διαφορές"] for g in a.grammes] == [ap.D_DIPLO, ap.D_DIPLO]
    assert "ΠΒ" in a.grammes[0]["παρατηρήσεις"]


def test_apografi_kai_sygkrisi(tmp_path: Path) -> None:
    ifc, dx = _ergo(tmp_path)
    sha = hashlib.sha256(ifc.read_bytes()).hexdigest()
    a = ap.apografi(ifc, dx)
    assert a.ifc_sha256 == sha == hashlib.sha256(ifc.read_bytes()).hexdigest()
    g = _ana_onoma(a)
    assert "ΠΟΡΤΕΣ_1" not in g  # η ομάδα δεν καταγράφεται

    p1 = g["ΠΟΡΤΑ_ΑΠΛΗ"]
    assert p1["τοίχος"] == "ΤΟΙΧΟΣ_Β"
    assert (p1["πλάτος_ολικό"], p1["πλάτος_καθαρό"], p1["πλάτος_DWG"]) == ("1.00", "0.92", "0.92")
    assert p1["σύγκριση_πλάτους"] == "ίδιο"
    assert p1["μεντεσέδες_DIN_DWG"] == "links"
    assert p1["φορά_DWG"] == "προς ΣΑΛΟΝΙ"
    assert p1["λειτουργία_IFC_από_DWG"] == "SINGLE_SWING_RIGHT"
    assert p1["λειτουργία_IFC_στο_μοντέλο"] == "(κενό)"
    assert ap.D_AGNOSTO in p1["διαφορές"]
    assert "τοίχος/κολόνα" in p1["σύγκρουση_φοράς"] and ap.D_SYGKROUSI in p1["διαφορές"]

    p2 = g["ΜΠΑΛΚΟΝΟΠΟΡΤΑ_ΔΙΦΥΛΛΗ"]
    assert (p2["φύλλα_μοντέλο"], p2["πλάτη_φύλλων_μοντέλο"], p2["πλάτος_ολικό"]) == ("2", "0.75 + 0.75", "1.50")
    assert p2["μεντεσέδες_DIN_μοντέλο"] == "rechts / links"
    assert p2["φορά_μοντέλο"] == "προς ΣΑΛΟΝΙ / προς ΣΑΛΟΝΙ"
    assert p2["λειτουργία_IFC_από_γεωμετρία"] == "DOUBLE_DOOR_SINGLE_SWING"
    assert p2["διαφορές"] == ""

    w = g["ΠΑΡΑΘΥΡΟ_ΑΝΑΚΛΙΝΟΜΕΝΟ"]
    assert (w["πλάτος_ολικό"], w["λειτουργία_φύλλων_μοντέλο"]) == ("1.00", "BOTTOMHUNG")
    assert w["λειτουργία_IFC_από_γεωμετρία"] == "SINGLE_PANEL"
    assert (w["σύμβολο_DWG"], w["πλάτος_DWG"], w["διαφορές"]) == ("γραμμές", "1.00", "")

    p4 = g["ΠΟΡΤΕΣ_1.01"]
    assert p4["όροφος"] == "01" and p4["Tag"] == "Π1.04"
    assert p4["φορά_DWG"] == "προς ΕΞΩ"
    assert ap.D_PLATOS in p4["διαφορές"]

    mono = [x["διαφορές"] for x in a.grammes if x["κλάση"] == "(μόνο DWG)"]
    assert mono == [ap.D_MONO_DWG, ap.D_EKTOS]

    s = ap.synopsi(a)
    assert s["grammes"] == 6 and s["diafores"][ap.D_MONO_DWG] == 1


def test_xoris_dxf_kai_exodoi(tmp_path: Path) -> None:
    ifc, _ = _ergo(tmp_path)
    a = ap.apografi(ifc)
    assert all(g["σύμβολο_DWG"] == "χωρίς DXF ορόφου" for g in a.grammes)
    arxeia = {p.name for p in ap.grapse(a, tmp_path / "out")}
    assert {ap.ARXEIO_CSV, ap.ARXEIO_MD, ap.ARXEIO_SYNOPSI_MD, "epikalypsi_koufomaton_01.png"} <= arxeia


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc, dx = _ergo(tmp_path)
    out = tmp_path / "out"
    args = ["koufomata-apografi", str(ifc), str(out), "--dxf", str(dx)]
    assert main(args) == 0
    keimeno = (out / ap.ARXEIO_CSV).read_bytes()
    assert keimeno.startswith(b"\xef\xbb\xbf")
    grammes = list(csv.DictReader(io.StringIO(keimeno.decode("utf-8-sig"))))
    assert len(grammes) == 6 and tuple(grammes[0]) == ap.STILES
    assert json.loads((out / ap.ARXEIO_SYNOPSI_JSON).read_text(encoding="utf-8"))["grammes"] == 6
    assert (out / "epikalypsi_koufomaton_01.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert main(args) == 2  # υπάρχει ήδη
    assert main([*args, "--force"]) == 0
    assert main(["koufomata-apografi", str(ifc), str(tmp_path / "public" / "x")]) == 2
    assert main(["koufomata-apografi", str(ifc), str(tmp_path)]) == 2  # ίδιος φάκελος με το IFC
    assert main(["koufomata-apografi", str(tmp_path / "den.ifc"), str(tmp_path / "y")]) == 2
    capsys.readouterr()
