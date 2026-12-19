"""ΔΕΔ-02: υλικά, στρώσεις, ποσότητες (Qto) και ταξινόμηση από το IFC."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.classification
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.element
import numpy as np
import pytest

from pagonis_bim.dedomena3d import epikyrosi, exagogi, grapse
from pagonis_bim.dedomena3d import ylika as yl


def ftiaxe(diadromi: Path) -> Path:
    """Ένας όροφος: τοίχος 4 × 3 × 0,3 μ. με 3 στρώσεις (0,20 + 0,05 + 0,05), πλάκα 4 × 3 × 0,2 με 2 στρώσεις,
    υποστύλωμα με constituent set, τοίχος χωρίς υλικό, πόρτα, και τοίχος με δύο ταξινομήσεις."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="YL")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    oikopedo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="O")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def stoixeio(klasi: str, onoma: str, *, mikos: float, ypsos: float, pachos: float, x: float = 0.0) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        rep = ifcopenshell.api.geometry.add_wall_representation(
            f, context=ctx, length=mikos, height=ypsos, thickness=pachos
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        m = np.eye(4)
        m[0, 3] = x
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
        return e

    def synolo_strosewn(onoma: str, strosis: list[tuple[str, str, float]]) -> Any:
        s = ifcopenshell.api.material.add_material_set(f, name=onoma, set_type="IfcMaterialLayerSet")
        for yliko, kategoria, pachos in strosis:
            m = ifcopenshell.api.material.add_material(f, name=yliko, category=kategoria)
            la = ifcopenshell.api.material.add_layer(f, layer_set=s, material=m)
            la.LayerThickness = pachos * 1000.0  # mm
        return s

    toichos = stoixeio("IfcWall", "T1", mikos=4.0, ypsos=3.0, pachos=0.3)
    ifcopenshell.api.material.assign_material(
        f,
        products=[toichos],
        type="IfcMaterialLayerSetUsage",
        material=synolo_strosewn(
            "T-3", [("Σκυρόδεμα", "concrete", 0.20), ("Μόνωση", "plastic", 0.05), ("Σοβάς", "gypsum", 0.05)]
        ),
    )
    plaka = stoixeio("IfcSlab", "P1", mikos=4.0, ypsos=3.0, pachos=0.2, x=10.0)
    plaka.PredefinedType = "FLOOR"
    ifcopenshell.api.material.assign_material(
        f,
        products=[plaka],
        type="IfcMaterialLayerSetUsage",
        material=synolo_strosewn("P-2", [("Σκυρόδεμα", "concrete", 0.15), ("Δάπεδο", "stone", 0.05)]),
    )
    ifcopenshell.api.material.assign_material(
        f, products=[plaka], type="IfcMaterialLayerSetUsage", material=f.by_type("IfcMaterialLayerSet")[-1]
    )
    stylos = stoixeio("IfcColumn", "S1", mikos=0.4, ypsos=3.0, pachos=0.4, x=20.0)
    cs = ifcopenshell.api.material.add_material_set(f, name="CS", set_type="IfcMaterialConstituentSet")
    for onoma, kat in (("Χάλυβας", "steel"), ("Σκυρόδεμα", "concrete")):
        ifcopenshell.api.material.add_constituent(
            f, constituent_set=cs, material=ifcopenshell.api.material.add_material(f, name=onoma, category=kat)
        )
    ifcopenshell.api.material.assign_material(f, products=[stylos], type="IfcMaterialConstituentSet", material=cs)
    stoixeio("IfcWall", "T0", mikos=2.0, ypsos=3.0, pachos=0.2, x=30.0)  # χωρίς υλικό
    dokos = stoixeio("IfcBeam", "B1", mikos=2.0, ypsos=0.4, pachos=0.3, x=40.0)
    ifcopenshell.api.material.assign_material(
        f,
        products=[dokos],
        type="IfcMaterial",
        material=ifcopenshell.api.material.add_material(f, name="Ξύλο", category="wood"),
    )
    # Qto μέσα στο μοντέλο: το assign_unit με μήκος mm δίνει όγκο σε m³ ⇒ η τιμή 7,0 είναι 7 m³ (όχι mm³)
    q = ifcopenshell.api.pset.add_qto(f, product=stylos, name="Qto_ColumnBaseQuantities")
    ifcopenshell.api.pset.edit_qto(f, qto=q, properties={"GrossVolume": 7.0})
    # δύο συστήματα ταξινόμησης στον ίδιο τοίχο
    for onoma, ekdosi, kodikos, titlos in (
        ("Uniclass 2015", "2023", "EF_25_10", "Walls"),
        ("ΕΤΕΠ", None, "01-01", "Τοίχοι"),
    ):
        sy = ifcopenshell.api.classification.add_classification(f, classification=onoma)
        sy.Edition = ekdosi
        ifcopenshell.api.classification.add_reference(
            f, products=[toichos], classification=sy, identification=kodikos, name=titlos
        )
    f.write(str(diadromi))
    return Path(diadromi)


def _stoixeio(res: Any, onoma: str) -> dict[str, Any]:
    for nom, bytes_ in res.arxeia.items():
        if nom.startswith("dedomena_3d_") and nom != "dedomena_3d_index.json":
            for s in json.loads(bytes_)["stoixeia"].values():
                if s["onoma"] == onoma:
                    out: dict[str, Any] = s
                    return out
    raise AssertionError(onoma)


def test_toichos_triwn_strosewn_ogkoi_kai_synolo(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    t = _stoixeio(res, "T1")
    u = t["ylika"]
    assert u["eidos"] == "layer_set_usage" and u["onoma"] == "T-3"
    assert [s["yliko"]["onoma"] for s in u["strosis"]] == ["Σκυρόδεμα", "Μόνωση", "Σοβάς"]
    assert [s["yliko"]["kategoria"] for s in u["strosis"]] == ["concrete", "plastic", "gypsum"]
    assert [s["pachos_m"] for s in u["strosis"]] == [0.2, 0.05, 0.05]
    assert [s["ogkos_m3"] for s in u["strosis"]] == pytest.approx([2.4, 0.6, 0.6], abs=0.001)
    assert u["synolo_pachous_m"] == pytest.approx(0.3)
    assert u["usage"]["dieythynsi"] in ("AXIS2", "AXIS3", "AXIS1")
    assert t["posotites"]["Qto_WallBaseQuantities"]["NetVolume"]["pigi"] == "ypologismos"
    assert t["posotites"]["Qto_WallBaseQuantities"]["NetVolume"]["timi"] == pytest.approx(3.6, abs=0.001)
    ana = {e["yliko"]: e for e in json.loads(res.arxeia["ylika_synolo.json"])["ana_yliko"]}
    # σκυρόδεμα: τοίχος 2,4 + πλάκα (4·3·0,2·0,15/0,2 = 1,8) = 4,2
    assert ana["Σκυρόδεμα"]["ogkos_m3"] == pytest.approx(4.2, abs=0.001)
    assert len(ana["Σκυρόδεμα"]["stoixeia"]) == 2 and ana["Σκυρόδεμα"]["kategoria"] == "concrete"
    assert ana["Μόνωση"]["emvado_m2"] == pytest.approx(12.0, abs=0.001)


def test_plaka_dyo_strosewn(tmp_path: Path) -> None:
    p = _stoixeio(exagogi(ftiaxe(tmp_path / "a.ifc")), "P1")["ylika"]
    assert [s["ogkos_m3"] for s in p["strosis"]] == pytest.approx([1.8, 0.6], abs=0.001)


def test_constituent_set_kai_qto_apo_to_montelo(tmp_path: Path) -> None:
    s = _stoixeio(exagogi(ftiaxe(tmp_path / "a.ifc")), "S1")
    assert s["ylika"]["eidos"] == "constituent_set"
    assert [x["yliko"]["onoma"] for x in s["ylika"]["strosis"]] == ["Χάλυβας", "Σκυρόδεμα"]
    assert all(x["pachos_m"] is None and x["ogkos_m3"] is None for x in s["ylika"]["strosis"])
    gv = s["posotites"]["Qto_ColumnBaseQuantities"]["GrossVolume"]
    assert gv == {"timi": 7.0, "monada": "m3", "pigi": "ifc", "methodos": None}


def test_stoixeio_xoris_yliko_kenes_listes(tmp_path: Path) -> None:
    t = _stoixeio(exagogi(ftiaxe(tmp_path / "a.ifc")), "T0")
    assert t["ylika"]["eidos"] is None and t["ylika"]["strosis"] == []
    assert t["taxinomisi"] == []


def test_dyo_systimata_taxinomisis_sto_idio_stoixeio(tmp_path: Path) -> None:
    t = _stoixeio(exagogi(ftiaxe(tmp_path / "a.ifc")), "T1")["taxinomisi"]
    assert {(x["systima"], x["kodikos"]) for x in t} == {("Uniclass 2015", "EF_25_10"), ("ΕΤΕΠ", "01-01")}
    assert next(x for x in t if x["systima"] == "Uniclass 2015")["ekdosi"] == "2023"


def test_diafora_pachous_dinei_anafora(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "a.ifc")))
    f.by_type("IfcMaterialLayer")[0].LayerThickness = 250.0  # 0,25 αντί 0,20 ⇒ 0,35 ≠ 0,30
    f.write(str(tmp_path / "b.ifc"))
    res = exagogi(tmp_path / "b.ifc")
    assert any(a.startswith("YLIKA-PACHOS-DIAFORA") for a in res.index["anafores_ylikon"])
    assert _stoixeio(res, "T1")["ylika"]["diafora_pachous_m"] == pytest.approx(0.05, abs=0.001)


def test_idia_bytes_kai_semver_se_kathe_arxeio(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path / "a.ifc"))
    b = exagogi(tmp_path / "a.ifc")
    assert a.arxeia == b.arxeia
    for onoma, bytes_ in a.arxeia.items():
        assert json.loads(bytes_)["ekdosi_ylikon"] == yl.SEMVER, onoma
    assert a.index["ylika_synolo"]["sha256"]
    ekso = grapse(a, tmp_path / "ekso")
    assert any(p.name == "ylika_synolo.json" for p in ekso)


def test_metallaxeis_toy_sxhmatos_kokkines(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    synolo = json.loads(res.arxeia["ylika_synolo.json"])
    assert epikyrosi("synolo", synolo) == []
    for allagi in (
        lambda d: d.pop("ekdosi_ylikon"),
        lambda d: d.update(ekdosi_ylikon="1"),
        lambda d: d["ana_yliko"][0].update(ogkos_m3="x"),
        lambda d: d["ana_yliko"][0]["stoixeia"].append("ΛΑΘΟΣ"),
        lambda d: d["ana_posotita"][0].update(monada="ft"),
        lambda d: d.update(extra=1),
    ):
        k = copy.deepcopy(synolo)
        allagi(k)
        assert epikyrosi("synolo", k), allagi
    orofos = json.loads(res.arxeia["dedomena_3d_1.json"])
    assert epikyrosi("orofos", orofos) == []
    gid = next(iter(orofos["stoixeia"]))
    for allagi in (
        lambda d: d["stoixeia"][gid]["ylika"].update(eidos="alli"),
        lambda d: d["stoixeia"][gid]["posotites"].update(
            Qto_X={"A": {"timi": 1, "monada": "m", "pigi": "ΤΥΧΑΙΟ", "methodos": None}}
        ),
        lambda d: d["stoixeia"][gid]["taxinomisi"].append({"systima": "x"}),
        lambda d: d["stoixeia"][gid]["ylika"].pop("strosis"),
    ):
        k = copy.deepcopy(orofos)
        allagi(k)
        assert epikyrosi("orofos", k), allagi


def test_sketo_yliko_pairnei_olo_ton_ogko(tmp_path: Path) -> None:
    res = exagogi(ftiaxe(tmp_path / "a.ifc"))
    b = _stoixeio(res, "B1")["ylika"]
    assert b["eidos"] == "material" and b["strosis"][0]["ogkos_m3"] == pytest.approx(0.24, abs=0.001)
    ana = {e["yliko"]: e for e in json.loads(res.arxeia["ylika_synolo.json"])["ana_yliko"]}
    assert ana["Ξύλο"]["ogkos_m3"] == pytest.approx(0.24, abs=0.001) and ana["Ξύλο"]["kategoria"] == "wood"


def _mikro(**monades: Any) -> Any:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="M")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    for typos, prothema in monades.items():
        for u in f.by_type("IfcSIUnit"):
            if u.UnitType == typos:
                f.remove(u)
        ifcopenshell.api.unit.add_si_unit(f, unit_type=typos, prefix=prothema)
        ifcopenshell.api.unit.assign_unit(f, units=[f.by_type("IfcSIUnit")[-1]])
    return f


def test_klimakes_ana_megethos_mm_m2_m3() -> None:
    """Η προεπιλογή του assign_unit: μήκος mm, εμβαδό m², όγκος m³ (το πιο συνηθισμένο αρχείο)."""
    f = _mikro()
    kl = yl.klimakes(f)
    assert kl["m"] == pytest.approx(0.001) and kl["m2"] == pytest.approx(1.0) and kl["m3"] == pytest.approx(1.0)


def test_klimakes_ogkos_se_mm3() -> None:
    f = _mikro(VOLUMEUNIT="MILLI")
    assert yl.klimakes(f)["m3"] == pytest.approx(1e-9)


def test_taxinomisi_se_yliko_me_external_reference() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    m = ifcopenshell.api.material.add_material(f, name="Σκυρόδεμα")
    sy = f.createIfcClassification(Name="Uniclass 2015", Edition="2023")
    ref = f.createIfcClassificationReference(Identification="Pr_20_93", Name="Concrete", ReferencedSource=sy)
    f.createIfcExternalReferenceRelationship(RelatingReference=ref, RelatedResourceObjects=[m])
    assert yl._taxinomisi(m) == [
        {"systima": "Uniclass 2015", "ekdosi": "2023", "kodikos": "Pr_20_93", "titlos": "Concrete"}
    ]


def test_kmima_syntatikou_ogkos() -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="F")
    ifcopenshell.api.unit.assign_unit(f)
    el = ifcopenshell.api.root.create_entity(f, ifc_class="IfcColumn", name="S")
    q = ifcopenshell.api.pset.add_qto(f, product=el, name="Qto_ColumnBaseQuantities")
    ifcopenshell.api.pset.edit_qto(f, qto=q, properties={"NetVolume": 10.0})
    synt = []
    for onoma, kmima in (("Α", 0.7), ("Β", 0.3)):
        m = ifcopenshell.api.material.add_material(f, name=onoma)
        synt.append(f.createIfcMaterialConstituent(Name=onoma, Material=m, Fraction=kmima))
    cs = f.createIfcMaterialConstituentSet(Name="CS", MaterialConstituents=synt)
    f.createIfcRelAssociatesMaterial(GlobalId=ifcopenshell.guid.new(), RelatedObjects=[el], RelatingMaterial=cs)
    ylika, *_ = yl.stoixeio(el, None, 1.0, yl.klimakes(f))
    assert [x["ogkos_m3"] for x in ylika["strosis"]] == pytest.approx([7.0, 3.0])


def _stoixeio_synolou(
    klasi: str, strosis: list[tuple[str, str | None, float]], taxin: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "klasi": klasi,
        "ylika": {
            "strosis": [
                {"yliko": {"onoma": o, "kategoria": k}, "ogkos_m3": v, "emvado_m2": None} for o, k, v in strosis
            ]
        },
        "taxinomisi": taxin,
        "posotites": {},
    }


def test_synolo_idio_onoma_alli_kategoria_dyo_grammes() -> None:
    s = {"G1": _stoixeio_synolou("IfcWall", [("Χ", "concrete", 1.0), ("Χ", "steel", 2.0)], [])}
    assert [(e["yliko"], e["kategoria"]) for e in yl.synolo(s)["ana_yliko"]] == [("Χ", "concrete"), ("Χ", "steel")]


def test_synolo_kodikos_ylikou_athroizei_mono_tis_strosis_tou() -> None:
    t_yl = {
        "systima": "U",
        "ekdosi": "1",
        "kodikos": "Pr",
        "titlos": "c",
        "apo": "yliko",
        "yliko": "Σκυρόδεμα",
        "yliko_kategoria": None,
    }
    t_el = {
        "systima": "U",
        "ekdosi": "1",
        "kodikos": "EF",
        "titlos": "w",
        "apo": "stoixeio",
        "yliko": None,
        "yliko_kategoria": None,
    }
    s = {"G1": _stoixeio_synolou("IfcWall", [("Σκυρόδεμα", None, 2.4), ("Μόνωση", None, 0.6)], [t_yl, t_el])}
    ana = {e["kodikos"]: e["ogkos_m3"] for e in yl.synolo(s)["ana_taxinomisi"]}
    assert ana == {"Pr": 2.4, "EF": 3.0}


def test_klimaka_xronou_sto_klimakes() -> None:
    assert yl.klimakes(_mikro())["s"] == pytest.approx(1.0)


def test_synolo_kodikos_se_stoixeio_kai_typo_metraei_ogkou_mia_fora() -> None:
    kw = {"systima": "U", "ekdosi": "1", "kodikos": "EF", "titlos": "w", "yliko": None, "yliko_kategoria": None}
    taxin = [{**kw, "apo": "stoixeio"}, {**kw, "apo": "typos"}]
    s = {"G1": _stoixeio_synolou("IfcWall", [("Σκυρόδεμα", None, 2.4), ("Μόνωση", None, 0.6)], taxin)}
    assert {e["kodikos"]: e["ogkos_m3"] for e in yl.synolo(s)["ana_taxinomisi"]} == {"EF": 3.0}


def test_synolo_kodikos_se_stoixeio_kai_yliko_metraei_ogkou_mia_fora() -> None:
    kw = {"systima": "U", "ekdosi": "1", "kodikos": "EF", "titlos": "w"}
    taxin = [
        {**kw, "apo": "stoixeio", "yliko": None, "yliko_kategoria": None},
        {**kw, "apo": "yliko", "yliko": "Σκυρόδεμα", "yliko_kategoria": None},
    ]
    s = {"G1": _stoixeio_synolou("IfcWall", [("Σκυρόδεμα", None, 2.4), ("Μόνωση", None, 0.6)], taxin)}
    assert {e["kodikos"]: e["ogkos_m3"] for e in yl.synolo(s)["ana_taxinomisi"]} == {"EF": 3.0}


@pytest.mark.parametrize("typos", ["IfcMaterialLayerSet", "IfcMaterialLayerSetUsage"])
def test_taxinomisi_se_synolo_ylikon_apo_synolo_ylikon(typos: str) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="M")
    toichos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="T")
    s = ifcopenshell.api.material.add_material_set(f, name="Σ", set_type="IfcMaterialLayerSet")
    for onoma in ("Α", "Β"):
        ifcopenshell.api.material.add_layer(
            f, layer_set=s, material=ifcopenshell.api.material.add_material(f, name=onoma)
        )
    ifcopenshell.api.material.assign_material(f, products=[toichos], type=typos, material=s)
    sy = f.createIfcClassification(Name="U", Edition="1")
    ref = f.createIfcClassificationReference(Identification="EF", Name="w", ReferencedSource=sy)
    f.createIfcExternalReferenceRelationship(RelatingReference=ref, RelatedResourceObjects=[s])
    assert [(x["apo"], x["yliko"]) for x in yl.taxinomisi_stoixeiou(toichos)] == [("synolo_ylikon", None)]


@pytest.mark.parametrize(
    ("klasi", "set_type", "typos"),
    [
        ("IfcBeam", "IfcMaterialProfileSet", "IfcMaterialProfileSet"),
        ("IfcBeam", "IfcMaterialProfileSet", "IfcMaterialProfileSetUsage"),
        ("IfcColumn", "IfcMaterialConstituentSet", "IfcMaterialConstituentSet"),
    ],
)
def test_taxinomisi_se_synolo_profil_kai_constituent(klasi: str, set_type: str, typos: str) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="M")
    stoixeio = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name="Δ")
    s = ifcopenshell.api.material.add_material_set(f, name="Σ", set_type=set_type)
    for onoma in ("Α", "Β"):
        yliko = ifcopenshell.api.material.add_material(f, name=onoma)
        if set_type == "IfcMaterialProfileSet":
            prof = f.createIfcRectangleProfileDef("AREA", onoma, None, 0.3, 0.5)
            ifcopenshell.api.material.add_profile(f, profile_set=s, material=yliko, profile=prof)
        else:
            ifcopenshell.api.material.add_constituent(f, constituent_set=s, material=yliko)
    ifcopenshell.api.material.assign_material(f, products=[stoixeio], type=typos, material=s)
    sy = f.createIfcClassification(Name="U", Edition="1")
    ref = f.createIfcClassificationReference(Identification="EF", Name="w", ReferencedSource=sy)
    f.createIfcExternalReferenceRelationship(RelatingReference=ref, RelatedResourceObjects=[s])
    assert ifcopenshell.util.element.get_material(stoixeio, should_skip_usage=False).is_a(typos)
    assert [(x["apo"], x["yliko"]) for x in yl.taxinomisi_stoixeiou(stoixeio)] == [("synolo_ylikon", None)]


def test_synolo_kodikos_se_synolo_ylikon_pairnei_ogkou_olou_tou_stoixeiou() -> None:
    taxin = [
        {
            "systima": "U",
            "ekdosi": "1",
            "kodikos": "EF",
            "titlos": "w",
            "apo": "synolo_ylikon",
            "yliko": None,
            "yliko_kategoria": None,
        }
    ]
    s = {"G1": _stoixeio_synolou("IfcWall", [("Σκυρόδεμα", None, 2.4), ("Μόνωση", None, 0.6)], taxin)}
    assert {e["kodikos"]: e["ogkos_m3"] for e in yl.synolo(s)["ana_taxinomisi"]} == {"EF": 3.0}
