"""ΦΩΤ-02 φάση 2: φωτομετρία (EULUMDAT, IES, IFC) και υπολογισμός σημείο προς σημείο σε συνθετικό IFC."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.unit as uun
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.dokimes_ergaleion.mikro_ifc import ftiaxe
from pagonis_bim.fotismos import (
    ARXEIO,
    Fotometria,
    diavase_arxeio,
    diavase_ies,
    diavase_ldt,
    epikyrosi,
    exagogi,
    fotismos_simeion,
    grapse,
    vima_kanavou,
)
from pagonis_bim.fotismos.exagogi import Fotistiko, html_bytes, simeia_epifaneias
from pagonis_bim.fotistika.pinakas import phges_me_metasximatismo

ISOTROPO = Fotometria((0.0,), (0.0, 90.0, 180.0), ((1000.0, 1000.0, 1000.0),))


def _ldt(isym: int, nc: int, times: list[float], gammes: tuple[float, ...] = (0.0, 90.0, 180.0)) -> bytes:
    """EULUMDAT με ένα σετ λαμπτήρων 2000 lm (cd/klm × 2)."""
    dc = 360.0 / nc if nc else 0.0
    grammes = ["Dokimi", "1", str(isym), str(nc), f"{dc:g}", str(len(gammes)), "90", "", "Fotistiko", "A1", "a.ldt"]
    grammes += ["20/12/2026", *["100"] * 4, *["0"] * 5, "100", "80", "1", "0", "1"]
    grammes += ["1", "LED", "2000", "3000K", "80", "20"]
    grammes += ["0.5"] * 10
    grammes += [f"{i * dc:g}" for i in range(nc)]
    grammes += [f"{g:g}" for g in gammes]
    grammes += [f"{t:g}" for t in times]
    assert len(grammes) == 42 + nc + len(gammes) + len(times)
    return "\r\n".join(grammes).encode("latin-1")


def test_isotropo_simeio_kato_kai_plagia() -> None:
    f = Fotistiko("F", np.array([0.0, 0.0, 2.0]), np.eye(3), ISOTROPO)
    e, _ = fotismos_simeion(np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 0.0, 3.0], [0.0, 0.0, 2.0]]), [f])
    assert e[0] == pytest.approx(250.0)  # I / h²
    assert e[1] == pytest.approx(1000 * (1 / math.sqrt(2)) / 8)  # I cosθ / d²
    assert e[2] == 0.0 and e[3] == 0.0  # πάνω από το φωτιστικό / πάνω του


def test_ldt_peristrofiki_kai_symmetries() -> None:
    fm = diavase_ldt(_ldt(1, 0, [500.0, 250.0, 0.0]))
    assert fm.symmetria == "peristrofiki" and fm.roi_lm == 2000.0
    assert fm.entasi(123.0, 0.0) == pytest.approx(1000.0)
    assert fm.entasi(0.0, 45.0) == pytest.approx(750.0)
    # Isym 4: C0 και C90 αποθηκευμένα (επίπεδα 0, 90, 180, 270)
    fm4 = diavase_ldt(_ldt(4, 4, [100.0, 100.0, 100.0, 300.0, 300.0, 300.0]))
    assert fm4.symmetria == "tetarto"
    assert fm4.entasi(270.0, 0.0) == pytest.approx(600.0)
    assert fm4.entasi(180.0, 0.0) == pytest.approx(200.0)
    assert fm4.entasi(45.0, 0.0) == pytest.approx(400.0)
    # Isym 2: C0…C180
    fm2 = diavase_ldt(_ldt(2, 4, [100.0] * 3 + [200.0] * 3 + [300.0] * 3))
    assert fm2.symmetria == "c0_180" and fm2.entasi(270.0, 0.0) == pytest.approx(400.0)
    # Isym 3: C90…C270
    fm3 = diavase_ldt(_ldt(3, 4, [100.0] * 3 + [200.0] * 3 + [300.0] * 3))
    assert fm3.symmetria == "c90_270" and fm3.entasi(0.0, 0.0) == pytest.approx(400.0)
    assert fm3.entasi(90.0, 0.0) == pytest.approx(200.0)
    # Isym 0: πλήρης, με αναδίπλωση 270 → 360
    fm0 = diavase_ldt(_ldt(0, 4, [100.0] * 3 + [200.0] * 3 + [300.0] * 3 + [400.0] * 3))
    assert fm0.symmetria == "pliris" and fm0.entasi(315.0, 0.0) == pytest.approx(500.0)
    assert fm0.entasi(0.0, 200.0) == 0.0


def test_ldt_lathi() -> None:
    with pytest.raises(ValueError, match="EULUMDAT"):
        diavase_ldt(b"1\n2\n")
    with pytest.raises(ValueError, match="λιγότερες"):
        diavase_ldt(_ldt(1, 0, [500.0, 250.0])[:-4])
    with pytest.raises(ValueError, match="Isym"):
        diavase_ldt(_ldt(7, 0, [1.0, 1.0, 1.0]))


IES = b"""IESNA:LM-63-2002
[MANUFAC] Dokimi
TILT=NONE
1 1000 2 3 1 1 2 0 0 0
1 1 10
0 45 90
0
100 80 0
"""


def test_ies() -> None:
    fm = diavase_ies(IES)
    assert fm.roi_lm == 1000.0
    assert fm.entasi(77.0, 45.0) == pytest.approx(160.0)
    assert fm.entasi(0.0, 22.5) == pytest.approx(180.0)
    assert diavase_arxeio("a.IES", IES) == fm
    with pytest.raises(ValueError, match="TILT=INCLUDE"):
        diavase_ies(IES.replace(b"TILT=NONE", b"TILT=INCLUDE"))
    with pytest.raises(ValueError, match="τύπου 2"):
        diavase_ies(IES.replace(b"0 45 90\n0\n", b"0 45 90\n0\n").replace(b"3 1 1 2", b"3 1 2 2"))
    with pytest.raises(ValueError, match="TILT"):
        diavase_ies(b"IESNA\n")
    with pytest.raises(ValueError, match="άγνωστη μορφή"):
        diavase_arxeio("a.txt", b"")


def test_fotometria_elegxoi() -> None:
    with pytest.raises(ValueError, match="χωρίς γωνίες"):
        Fotometria((), (0.0,), ())
    with pytest.raises(ValueError, match="δεν ταιριάζει"):
        Fotometria((0.0,), (0.0, 90.0), ((1.0,),))
    with pytest.raises(ValueError, match="αύξουσες"):
        Fotometria((0.0,), (90.0, 0.0), ((1.0, 1.0),))


def test_vima_kanavou_kai_simeia() -> None:
    assert vima_kanavou(1.0) == pytest.approx(0.2)
    assert vima_kanavou(10.0) == pytest.approx(1.0)
    assert vima_kanavou(1e6) == 10.0
    with pytest.raises(ValueError):
        vima_kanavou(0.0)
    tetragono = [
        ((0, 0, 0), (4, 0, 0), (4, 4, 0)),
        ((0, 0, 0), (4, 4, 0), (0, 4, 0)),
        ((0, 0, 0), (0, 4, 0), (0, 0, -1)),
    ]
    s, vima = simeia_epifaneias(tetragono)
    assert vima == pytest.approx(0.2 * 5 ** math.log10(4))
    assert len(s) == 8 * 8 and np.allclose(s[:, 2], 0.0)
    assert simeia_epifaneias([((0, 0, 0), (0, 1, 0), (0, 0, 1))])[0].shape == (0, 3)


def _ifc(basi: Path, onoma: Path, *, eksoteriko_arxeio: str | None = None) -> Path:
    """Εξώστης 4 × 4 m (z = 0) με φωτιστικό στο κέντρο, 2,5 m πάνω, 1000 cd ισότροπα (IFC) ή αρχείο."""
    f = ifcopenshell.open(str(basi))
    orofos = f.by_type("IfcBuildingStorey")[0]
    kontext = f.by_type("IfcGeometricRepresentationSubContext")[0]
    plaka = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", name="Εξώστης Α1")
    ifcopenshell.api.spatial.assign_container(f, products=[plaka], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=plaka)
    k = [(a, b, c) for c in (-0.2, 0.0) for a, b in ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0))]
    opseis = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    g = ifcopenshell.api.geometry.add_mesh_representation(f, context=kontext, vertices=[k], faces=[opseis])
    ifcopenshell.api.geometry.assign_representation(f, product=plaka, representation=g)
    ps = ifcopenshell.api.pset.add_pset(f, product=plaka, name="Pset_SlabCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": True})
    fx = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixture", name="Φ1")
    ifcopenshell.api.spatial.assign_container(f, products=[fx], relating_structure=orofos)
    m = np.eye(4)
    m[:3, 3] = (2.0, 2.0, 2.5)
    ifcopenshell.api.geometry.edit_object_placement(f, product=fx, matrix=m, is_si=True)
    rad = float(uun.calculate_unit_scale(f, "PLANEANGLEUNIT"))
    if eksoteriko_arxeio is None:
        pigi_dedomenon: Any = f.create_entity(
            "IfcLightIntensityDistribution",
            LightDistributionCurve="TYPE_C",
            DistributionData=[
                f.create_entity(
                    "IfcLightDistributionData",
                    MainPlaneAngle=0.0,
                    SecondaryPlaneAngle=[g * math.pi / 180 / rad for g in (0.0, 90.0, 180.0)],
                    LuminousIntensity=[1.0, 1.0, 1.0],
                )
            ],
        )
    else:
        pigi_dedomenon = f.create_entity("IfcDocumentReference", Location=f"C:/fot/{eksoteriko_arxeio}")
    pigi = f.create_entity(
        "IfcLightSourceGoniometric",
        LightColour=f.create_entity("IfcColourRgb", Red=1.0, Green=1.0, Blue=1.0),
        Position=f.create_entity(
            "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
        ),
        ColourTemperature=3000.0,
        LuminousFlux=1000.0,
        LightEmissionSource="LIGHTEMITTINGDIODE",
        LightDistributionDataSource=pigi_dedomenon,
    )
    fx.Representation = f.create_entity(
        "IfcProductDefinitionShape",
        Representations=[
            f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=kontext,
                RepresentationIdentifier="Lighting",
                RepresentationType="LightSource",
                Items=[pigi],
            )
        ],
    )
    gymno = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixture", name="Φ-ΓΥΜΝΟ")
    ifcopenshell.api.spatial.assign_container(f, products=[gymno], relating_structure=orofos)
    f.write(str(onoma))
    return onoma


def test_ifc_me_katanomi_mesa_sto_ifc(tmp_path: Path) -> None:
    basi = ftiaxe(tmp_path / "b.ifc")
    d = exagogi(_ifc(basi, tmp_path / "f.ifc")).dedomena
    assert epikyrosi(d) == []
    assert d["fotistika"] == 1
    [e] = d["epifaneies"]
    assert e["onoma"] == "Εξώστης Α1" and e["simeia"] == 64
    assert e["emax_lx"] < 1000 / 2.5**2 * 0.8 + 1e-6  # το κεντρικό σημείο είναι λίγο έξω από τον ναδίρ
    assert e["emax_lx"] == pytest.approx(128.0, rel=0.05)
    assert 0 < e["uo"] < 1 and e["pernaei"] is True
    assert any(a.startswith("FOT-XORIS-PIGI") for a in d["anafores"])
    # 50 lx, Uo 0,40 με χαμηλό MF ⇒ αποτυγχάνει
    d2 = exagogi(tmp_path / "f.ifc", katigoria="5.1.4", mf=0.3).dedomena
    assert d2["epifaneies"][0]["pernaei"] is False


def test_ifc_me_arxeio_fotometrias(tmp_path: Path) -> None:
    basi = ftiaxe(tmp_path / "b.ifc")
    ifc = _ifc(basi, tmp_path / "f.ifc", eksoteriko_arxeio="a.ldt")
    d = exagogi(ifc).dedomena
    assert d["fotistika"] == 0 and d["epifaneies"] == []
    assert any(a.startswith("FOT-XORIS-FOTOMETRIA") for a in d["anafores"])
    assert any(a.startswith("FOT-XORIS-FOS") for a in d["anafores"])
    fakelos = tmp_path / "fot"
    fakelos.mkdir()
    (fakelos / "a.ldt").write_bytes(_ldt(1, 0, [500.0, 500.0, 500.0]))  # 1000 cd, ροή αρχείου 2000 lm
    d2 = exagogi(ifc, fotometria=fakelos, mf=1.0).dedomena
    assert d2["arxeia_fotometrias"][0]["arxeio"] == "a.ldt"
    assert d2["epifaneies"][0]["emax_lx"] == pytest.approx(160.0, rel=0.05)
    assert any(a.startswith("FOT-ROI-DIAFORA") for a in d2["anafores"])
    selida = html_bytes(exagogi(ifc, fotometria=fakelos, mf=1.0, anatheorisi="P04")).decode("utf-8")
    sha_ldt = d2["arxeia_fotometrias"][0]["sha256"]
    assert "Αρχεία φωτομετρίας" in selida and "<td>a.ldt</td>" in selida and sha_ldt in selida
    assert "αναθεώρηση P04" in selida and "ΠΗΓ-01" in selida and "Πίνακας 5.1" in selida


def test_lathi_parametron_kai_public(tmp_path: Path) -> None:
    basi = ftiaxe(tmp_path / "b.ifc")
    ifc = _ifc(basi, tmp_path / "f.ifc")
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den.ifc")
    with pytest.raises(ValueError, match="συντήρησης"):
        exagogi(ifc, mf=0.0)
    with pytest.raises(ValueError, match="κατηγορία"):
        exagogi(ifc, katigoria="9.9")
    with pytest.raises(ValueError, match="public"):
        grapse(exagogi(ifc), tmp_path / "public" / "x")


def test_cli_kai_idia_bytes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    basi = ftiaxe(tmp_path / "b.ifc")
    ifc = _ifc(basi, tmp_path / "f.ifc")
    assert main(["fotismos", str(ifc), str(tmp_path / "o1"), "--anatheorisi", "P04"]) == 0
    assert "επιφάνειες 1" in capsys.readouterr().out
    assert main(["fotismos", str(ifc), str(tmp_path / "o2"), "--anatheorisi", "P04"]) == 0
    a, b = (tmp_path / "o1" / ARXEIO).read_bytes(), (tmp_path / "o2" / ARXEIO).read_bytes()
    assert a == b and json.loads(a)["pigi_ifc"]["anatheorisi"] == "P04"
    md = (tmp_path / "o1" / "fotismos.md").read_text(encoding="utf-8")
    assert "Εξώστης Α1" in md and "✓" in md
    assert "Πηγή της απαίτησης: " in md and "δευτερογενή πηγή" in md
    assert (tmp_path / "o1" / f"{ARXEIO}.sha256").is_file()
    selida = (tmp_path / "o1" / "fotismos.html").read_text(encoding="utf-8")
    assert "@page" in selida and "Εξώστης Α1" in selida and json.loads(a)["pigi_ifc"]["sha256"] in selida
    assert "αναθεώρηση P04" in selida and json.loads(a)["parametroi"]["pigi_apaitisis"] in selida
    assert "από IfcLightIntensityDistribution" in selida  # φωτομετρία μέσα στο IFC, κανένα αρχείο
    assert (tmp_path / "o1" / "fotismos.html").read_bytes() == (tmp_path / "o2" / "fotismos.html").read_bytes()
    assert main(["fotismos", str(tmp_path / "den.ifc"), str(tmp_path / "o3")]) == 2


def _pigi_sto_typo(f: Any, fx: Any, origin_z: float) -> None:
    """Μεταφέρει την πηγή του φωτιστικού σε RepresentationMap τύπου με ``MappingOrigin`` στο z = origin_z."""
    pigi = fx.Representation.Representations[0].Items[0]
    kontext = fx.Representation.Representations[0].ContextOfItems
    rm = f.create_entity(
        "IfcRepresentationMap",
        MappingOrigin=f.create_entity(
            "IfcAxis2Placement3D", Location=f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, origin_z))
        ),
        MappedRepresentation=f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=kontext,
            RepresentationIdentifier="Lighting",
            RepresentationType="LightSource",
            Items=[pigi],
        ),
    )
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcLightFixtureType", name="Τύπος")
    typos.RepresentationMaps = [rm]
    ifcopenshell.api.type.assign_type(f, related_objects=[fx], relating_type=typos)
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


def test_mapping_origin_tou_typou_efarmozetai(tmp_path: Path) -> None:
    """MappingOrigin στο z = 1 ⇒ η πηγή κατεβαίνει 1 m (2,5 → 1,5 m πάνω από την πλάκα): πολύ πιο φωτεινά."""
    basi = ftiaxe(tmp_path / "b.ifc")
    f = ifcopenshell.open(str(_ifc(basi, tmp_path / "f.ifc")))
    fx = next(x for x in f.by_type("IfcLightFixture") if x.Name == "Φ1")
    anti = exagogi(tmp_path / "f.ifc").dedomena["epifaneies"][0]["emax_lx"]
    _pigi_sto_typo(f, fx, 1.0 / float(uun.calculate_unit_scale(f, "LENGTHUNIT")))  # 1 m σε μονάδες του μοντέλου
    f.write(str(tmp_path / "t.ifc"))
    d = exagogi(tmp_path / "t.ifc").dedomena
    assert d["fotistika"] == 1
    assert d["epifaneies"][0]["emax_lx"] > 2.0 * anti
    assert d["epifaneies"][0]["emax_lx"] == pytest.approx(anti * (2.5 / 1.5) ** 2, rel=0.1)


def _dyo_mapped_items(tmp_path: Path, deftero_2d: bool = False) -> tuple[Any, Any]:
    """Φωτιστικό με την πηγή στον τύπο και δύο ``IfcMappedItem`` στο ίδιο map (το δεύτερο στο x = 2)."""
    basi = ftiaxe(tmp_path / "b.ifc")
    f = ifcopenshell.open(str(_ifc(basi, tmp_path / "f.ifc")))
    fx = next(x for x in f.by_type("IfcLightFixture") if x.Name == "Φ1")
    _pigi_sto_typo(f, fx, 0.0)
    mi1 = fx.Representation.Representations[0].Items[0]
    if deftero_2d:
        target = f.create_entity(
            "IfcCartesianTransformationOperator2D",
            LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=(2.0, 0.0)),
        )
    else:
        target = f.create_entity(
            "IfcCartesianTransformationOperator3D",
            LocalOrigin=f.create_entity("IfcCartesianPoint", Coordinates=(2.0, 0.0, 0.0)),
        )
    mi2 = f.create_entity("IfcMappedItem", MappingSource=mi1.MappingSource, MappingTarget=target)
    fx.Representation.Representations[0].Items = [mi1, mi2]
    return f, fx


def test_dyo_mapped_items_dyo_piges(tmp_path: Path) -> None:
    """Δύο IfcMappedItem στο ίδιο map ⇒ δύο πηγές, η καθεμία στη θέση του στόχου της."""
    _, fx = _dyo_mapped_items(tmp_path)
    anafores: list[str] = []
    ap = phges_me_metasximatismo(fx, anafores)
    assert len(ap) == 2 and anafores == []
    xs = sorted(float(m[0][3]) for _, m in ap)
    assert xs[1] - xs[0] == pytest.approx(2.0)  # σε μονάδες του μοντέλου, όσο το LocalOrigin του δεύτερου στόχου


def test_mapping_target_2d_anafora(tmp_path: Path) -> None:
    """Στόχος 2D δεν εφαρμόζεται σιωπηλά: αναφορά FOT-MAPPING-2D με το GlobalId."""
    _, fx = _dyo_mapped_items(tmp_path, deftero_2d=True)
    anafores: list[str] = []
    ap = phges_me_metasximatismo(fx, anafores)
    assert len(ap) == 2
    assert len(anafores) == 1 and anafores[0].startswith(f"FOT-MAPPING-2D {fx.GlobalId}")


def test_skotini_plaka_anafora_ana_globalid(tmp_path: Path) -> None:
    """Πλάκα πάνω από το φωτιστικό δεν παίρνει φως: μία αναφορά με το GlobalId της."""
    basi = ftiaxe(tmp_path / "b.ifc")
    f = ifcopenshell.open(str(_ifc(basi, tmp_path / "f.ifc")))
    pl = f.by_type("IfcSlab")[0]
    m = np.eye(4)
    m[:3, 3] = (0.0, 0.0, 10.0)
    ifcopenshell.api.geometry.edit_object_placement(f, product=pl, matrix=m, is_si=True)
    f.write(str(tmp_path / "s.ifc"))
    d = exagogi(tmp_path / "s.ifc").dedomena
    assert d["epifaneies"] == []
    assert f"FOT-XORIS-FOS {pl.GlobalId}: εξωτερική πλάκα χωρίς φως από κανένα φωτιστικό" in d["anafores"]
