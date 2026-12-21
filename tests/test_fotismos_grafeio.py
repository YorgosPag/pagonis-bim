"""ΦΩΤ-02 (#109): τεστ αποδοχής της εντολής ``fotismos`` πριν τρέξει στο γραφείο.

Συνθετικό IFC όπως το περιμένουμε από το έργο: πλάκα εξώστη σε όροφο με υψόμετρο 3 m, δύο φωτιστικά με κοινό
``IfcLightFixtureType``, η πηγή στον τύπο με ``IfcDocumentReference`` σε διαδρομή Windows (``\\``), το ένα φωτιστικό
στραμμένο 90° γύρω από τον Z, και συνθετικό EULUMDAT με ασύμμετρη κατανομή (C0/C180 = 1000 cd, C90/C270 = 250 cd).
Η εντολή τρέχει από το CLI με ``--fotometria`` και οι τιμές συγκρίνονται με υπολογισμό που γίνεται εδώ ανεξάρτητα.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.util.unit as uun
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.fotismos import ARXEIO, epikyrosi

YPSOS_OROFOU = 3.0  # m
YPSOS_FOTISTIKOU = 2.5  # m πάνω από την πλάκα
FOTISTIKA = {"Φ-Α": ((1.0, 0.75), 0.0), "Φ-Β": ((3.0, 0.75), 90.0)}  # θέση (x, y) σε m και στροφή γύρω από Z
EPIPEDA_C = {0.0: 1000.0, 90.0: 250.0, 180.0: 1000.0, 270.0: 250.0}  # cd, ίδια για κάθε γ
LOCATION = "C:\\PAGONIS_BIM\\ΦΩΤΟΜΕΤΡΙΑ\\dl.ldt"
MF = 0.8


def _ldt() -> bytes:
    """EULUMDAT Isym 0 (πλήρες), 4 επίπεδα C, γ = 0/90/180, ροή 2000 lm (τιμές σε cd/klm)."""
    gammes = (0.0, 90.0, 180.0)
    times = [EPIPEDA_C[c] / 2.0 for c in EPIPEDA_C for _ in gammes]  # cd/klm × 2 klm = cd
    grammes = ["Dokimi grafeiou", "1", "0", "4", "90", str(len(gammes)), "90", "", "Fotistiko DL", "DL-1", "dl.ldt"]
    grammes += ["20/12/2026", *["100"] * 4, *["0"] * 5, "100", "80", "1", "0", "1"]
    grammes += ["1", "LED", "2000", "3000K", "80", "20"]
    grammes += ["0.5"] * 10
    grammes += [f"{c:g}" for c in EPIPEDA_C]
    grammes += [f"{g:g}" for g in gammes]
    grammes += [f"{t:g}" for t in times]
    return "\r\n".join(grammes).encode("latin-1")


def _orofos(f: Any) -> Any:
    """Δεύτερος όροφος «Orofos 1» με υψόμετρο 3 m (σε μονάδες μοντέλου στο Elevation, σε m στη θέση)."""
    ktirio = f.by_type("IfcBuilding")[0]
    o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Orofos 1")
    ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
    o.Elevation = YPSOS_OROFOU / float(uun.calculate_unit_scale(f, "LENGTHUNIT"))
    m = np.eye(4)
    m[2, 3] = YPSOS_OROFOU
    ifcopenshell.api.geometry.edit_object_placement(f, product=o, matrix=m, is_si=True)
    return o


def _typos(f: Any, kontext: Any) -> tuple[Any, Any]:
    """Τύπος φωτιστικού με την πηγή στο RepresentationMap του και φωτομετρία σε αρχείο (διαδρομή Windows)."""
    pigi = f.create_entity(
        "IfcLightSourceGoniometric",
        LightColour=f.create_entity("IfcColourRgb", Red=1.0, Green=1.0, Blue=1.0),
        Position=f.create_entity(
            "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        ),
        ColourTemperature=3000.0,
        LuminousFlux=2000.0,  # ίδια με το αρχείο ⇒ καμία FOT-ROI-DIAFORA
        LightEmissionSource="LIGHTEMITTINGDIODE",
        LightDistributionDataSource=f.create_entity("IfcDocumentReference", Location=LOCATION),
    )
    rm = f.create_entity(
        "IfcRepresentationMap",
        MappingOrigin=f.create_entity(
            "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        ),
        MappedRepresentation=f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=kontext,
            RepresentationIdentifier="Lighting",
            RepresentationType="LightSource",
            Items=[pigi],
        ),
    )
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixtureType", name="DL-1")
    typos.RepresentationMaps = [rm]
    return typos, rm


def _ifc(tmp_path: Path) -> Path:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    orofos = _orofos(f)
    plaka = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name="Εξώστης Β1")
    ifcopenshell.api.spatial.assign_container(f, products=[plaka], relating_structure=orofos)
    m = np.eye(4)
    m[2, 3] = YPSOS_OROFOU
    ifcopenshell.api.geometry.edit_object_placement(f, product=plaka, matrix=m, is_si=True)
    k = [(a, b, c) for c in (-0.2, 0.0) for a, b in ((0.0, 0.0), (4.0, 0.0), (4.0, 1.5), (0.0, 1.5))]
    opseis = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[opseis])
    ifcopenshell.api.geometry.assign_representation(f, product=plaka, representation=g)
    ps = ifcopenshell.api.pset.add_pset(f, product=plaka, name="Pset_SlabCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": True})
    typos, rm = _typos(f, kontext)
    for onoma, ((x, y), strofi) in FOTISTIKA.items():
        fx = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixture", name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[fx], relating_structure=orofos)
        ifcopenshell.api.type.assign_type(f, related_objects=[fx], relating_type=typos)
        a = math.radians(strofi)
        m = np.eye(4)
        m[:2, :2] = ((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a)))
        m[:3, 3] = (x, y, YPSOS_OROFOU + YPSOS_FOTISTIKOU)
        ifcopenshell.api.geometry.edit_object_placement(f, product=fx, matrix=m, is_si=True)
        fx.Representation = f.create_entity(
            "IfcProductDefinitionShape",
            Representations=[
                f.create_entity(
                    "IfcShapeRepresentation",
                    ContextOfItems=kontext,
                    RepresentationIdentifier="Body",
                    RepresentationType="MappedRepresentation",
                    Items=[
                        f.create_entity(
                            "IfcMappedItem",
                            MappingSource=rm,
                            MappingTarget=f.create_entity(
                                "IfcCartesianTransformationOperator3D",
                                LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
                            ),
                        )
                    ],
                )
            ],
        )
    f.write(str(tmp_path / "grafeio.ifc"))
    return tmp_path / "grafeio.ifc"


def _anafora() -> tuple[float, float, float, float]:
    """Ēm, Emin, Emax, Uo υπολογισμένα εδώ, ανεξάρτητα από τον κώδικα: κάναβος EN 12464-2 και I·cosθ/d²."""
    vima = 0.2 * 5 ** math.log10(4.0)
    nx, ny = math.ceil(4.0 / vima), math.ceil(1.5 / vima)
    assert (nx, ny) == (8, 3)

    def entasi(c: float) -> float:  # γραμμική παρεμβολή ανάμεσα στα επίπεδα C (ανά 90°)
        c %= 360.0
        i = int(c // 90.0)
        t = (c - 90.0 * i) / 90.0
        return EPIPEDA_C[90.0 * i] * (1 - t) + EPIPEDA_C[90.0 * ((i + 1) % 4)] * t

    times = []
    for i in range(nx):
        for j in range(ny):
            p = ((i + 0.5) * 4.0 / nx, (j + 0.5) * 1.5 / ny)
            e = 0.0
            for (x, y), strofi in FOTISTIKA.values():
                dx, dy, h = p[0] - x, p[1] - y, YPSOS_FOTISTIKOU
                d2 = dx * dx + dy * dy + h * h
                c = math.degrees(math.atan2(dy, dx)) - strofi  # γωνία στο σύστημα του φωτιστικού
                e += entasi(c) * (h / math.sqrt(d2)) / d2
            times.append(MF * e)
    em = sum(times) / len(times)
    return em, min(times), max(times), min(times) / em


def _trexe(tmp_path: Path, *orismata: str) -> dict[str, Any]:
    ifc = _ifc(tmp_path)
    fot = tmp_path / "fotometria"
    fot.mkdir(exist_ok=True)
    (fot / "dl.ldt").write_bytes(_ldt())
    exodos = tmp_path / "exodos"
    assert main(["fotismos", str(ifc), str(exodos), "--fotometria", str(fot), "--anatheorisi", "P05", *orismata]) == 0
    dedomena: dict[str, Any] = json.loads((exodos / ARXEIO).read_text(encoding="utf-8"))
    return dedomena


def test_grafeio_times_me_anafora(tmp_path: Path) -> None:
    d = _trexe(tmp_path, "--mf", str(MF))
    assert epikyrosi(d) == []
    assert d["fotistika"] == 2
    assert not any(a.startswith(("FOT-ROI-DIAFORA", "FOT-XORIS")) for a in d["anafores"]), d["anafores"]
    [arxeio] = d["arxeia_fotometrias"]
    assert arxeio["arxeio"] == "dl.ldt"  # από διαδρομή Windows με «\»
    assert arxeio["sha256"] == hashlib.sha256(_ldt()).hexdigest()
    [e] = d["epifaneies"]
    assert e["onoma"] == "Εξώστης Β1" and e["simeia"] == 8 * 3
    em, emin, emax, uo = _anafora()
    assert e["em_lx"] == pytest.approx(em, rel=0.01)
    assert e["emin_lx"] == pytest.approx(emin, rel=0.01)
    assert e["emax_lx"] == pytest.approx(emax, rel=0.01)
    assert e["uo"] == pytest.approx(uo, abs=0.01)


def test_grafeio_strofi_allazei_to_apotelesma(tmp_path: Path) -> None:
    """Η στροφή 90° του Φ-Β αλλάζει το Ēm πάνω από 5 %: αν ο κώδικας την αγνοούσε, το τεστ θα το έπιανε."""
    d = _trexe(tmp_path)
    em = d["epifaneies"][0]["em_lx"]
    xoris_strofi = dict(FOTISTIKA)
    try:
        FOTISTIKA["Φ-Β"] = (FOTISTIKA["Φ-Β"][0], 0.0)
        em_xoris = _anafora()[0]
    finally:
        FOTISTIKA.clear()
        FOTISTIKA.update(xoris_strofi)
    assert em == pytest.approx(_anafora()[0], rel=0.01)
    assert abs(em - em_xoris) > 0.05 * em  # η στροφή μετρά


def test_grafeio_etymigoria_em_kai_uo(tmp_path: Path) -> None:
    """Ετυμηγορία στο fotismos.md και στο JSON, για κατηγορία που περνά και για μία που κόβεται."""
    em, _, _, uo = _anafora()
    d = _trexe(tmp_path, "--katigoria", "5.1.1")
    assert em >= 5.0 and uo >= 0.25
    assert d["epifaneies"][0]["pernaei"] is True
    md = (tmp_path / "exodos" / "fotismos.md").read_text(encoding="utf-8")
    assert "Εξώστης Β1" in md and "Orofos 1" in md and "✓" in md
    # 50 lx (5.1.4): με MF 0,8 περνά· με MF 0,3 (λερωμένα φωτιστικά) το Ēm πέφτει κάτω από 50 ⇒ κόβεται
    assert em >= 50.0 and uo >= 0.40
    assert _trexe(tmp_path, "--katigoria", "5.1.4")["epifaneies"][0]["pernaei"] is True
    assert em * 0.3 / MF < 50.0
    d2 = _trexe(tmp_path, "--katigoria", "5.1.4", "--mf", "0.3")
    assert d2["epifaneies"][0]["em_lx"] == pytest.approx(em * 0.3 / MF, rel=0.01)
    assert d2["epifaneies"][0]["pernaei"] is False
    assert "✗" in (tmp_path / "exodos" / "fotismos.md").read_text(encoding="utf-8")
