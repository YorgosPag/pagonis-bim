"""ΚΟΥΦ-P12-01 (#368): οπές + νέα κουφώματα από πρότυπα, σε ΣΥΝΘΕΤΙΚΟ IFC (κανένα δεδομένο του έργου)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.element
import ifcopenshell.util.placement
import numpy as np
import pytest

from pagonis_bim.entoles import koufomata_prosthiki as entoli
from pagonis_bim.koufomata.opes import _rythmiseis, elegxos, orio
from pagonis_bim.koufomata.prosthiki import arxeio_anaforas, guid, prosthiki

_TRIGONA = [
    (1, 3, 2), (1, 4, 3), (5, 6, 7), (5, 7, 8), (1, 2, 6), (1, 6, 5),
    (2, 3, 7), (2, 7, 6), (3, 4, 8), (3, 8, 7), (4, 1, 5), (4, 5, 8),
]  # fmt: skip


def ftiaxe(diadromi: Path) -> None:
    """Δύο όροφοι (01 στο 0, 02 στα 3 μ.). Τοίχοι: Τ_Α κατά X (y 0–0.2), Τ_Β κατά Y (x 10–10.2, στραμμένος 90°),
    Τ_Γ κατά X στον 02. Κουφώματα ΧΩΡΙΣ οπή: πόρτα Π1.01 (tessellation, pset, υλικό) και παράθυρο Κ1.01 (σύνολο με
    δύο μέρη) στον Τ_Α· πόρτα Π9.01 μακριά από κάθε τοίχο. Φάση 2 (κομμένος τοίχος, όπως στο P11): Π7.01 κάτω από
    πρέκι (κενό 0,25), Κ7.01 πάνω από ποδιά (κενό 0,26), Π8.01 με πρέκι 0,50 πιο πάνω (εκτός ανοχής), Π6.01 με
    πρέκι μόνο στον όροφο 02 (άλλος όροφος)."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="ΚΟΥΦ-P12")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="Α")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofoi = {}
    for onoma, z in (("01", 0.0), ("02", 3.0)):
        s = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        ifcopenshell.api.aggregate.assign_object(f, products=[s], relating_object=ktirio)
        m = np.eye(4)
        m[2, 3] = z
        ifcopenshell.api.geometry.edit_object_placement(f, product=s, matrix=m)
        s.Elevation = z * 1000.0
        orofoi[onoma] = s

    def thesi(e: Any, x: float, y: float, z: float, strofi: bool = False) -> None:
        m = np.eye(4)
        if strofi:
            m[:2, :2] = [[0.0, -1.0], [1.0, 0.0]]
        m[:3, 3] = (x, y, z)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)

    def toixos(
        onoma: str, orofos: str, x: float, y: float, z: float, mikos: float, strofi: bool = False, ypsos: float = 3.0
    ) -> None:
        e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofoi[orofos])
        rep = ifcopenshell.api.geometry.add_wall_representation(
            f, context=ctx, length=mikos, height=ypsos, thickness=0.2
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        thesi(e, x, y, z, strofi)

    def kouti(klasi: str, onoma: str, x: float, y: float, z: float, d: tuple[float, float, float]) -> Any:
        """Κουτί tessellation (μονάδες αρχείου = χιλ.), με τοποθέτηση στο (x, y, z) μ."""
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        a, b, c = (v * 1000.0 for v in d)
        pts = [(0, 0, 0), (a, 0, 0), (a, b, 0), (0, b, 0), (0, 0, c), (a, 0, c), (a, b, c), (0, b, c)]
        fs = f.createIfcTriangulatedFaceSet(f.createIfcCartesianPointList3D(pts), None, True, _TRIGONA, None)
        rep = f.createIfcShapeRepresentation(ctx, "Body", "Tessellation", [fs])
        e.Representation = f.createIfcProductDefinitionShape(None, None, [rep])
        thesi(e, x, y, z)
        return e

    toixos("Τ_Α", "01", 0.0, 0.0, 0.0, 6.0)
    toixos("Τ_Β", "01", 10.2, 0.0, 0.0, 6.0, strofi=True)  # κατά +Y, πάχος προς −X: x 10.0–10.2
    toixos("Τ_Γ", "02", 0.0, 0.0, 3.0, 6.0)

    porta = kouti("IfcDoor", "ΠΟΡΤΑ", 3.0, 0.05, 0.0, (0.9, 0.1, 2.1))
    porta.Tag, porta.PredefinedType, porta.OperationType = "Π1.01", "DOOR", "SINGLE_SWING_LEFT"
    ifcopenshell.api.spatial.assign_container(f, products=[porta], relating_structure=orofoi["01"])
    pset = ifcopenshell.api.pset.add_pset(f, product=porta, name="Pset_DoorCommon")
    ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"Reference": "Π1.01", "IsExternal": False})
    yliko = ifcopenshell.api.material.add_material(f, name="ΞΥΛΟ")
    ifcopenshell.api.material.assign_material(f, products=[porta], material=yliko)

    par = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWindow", name="ΚΟΥΦΩΜΑ")
    par.Tag = "Κ1.01"
    ifcopenshell.api.geometry.edit_object_placement(f, product=par)
    ifcopenshell.api.spatial.assign_container(f, products=[par], relating_structure=orofoi["01"])
    meri = [
        kouti("IfcMember", "ΚΑΣΑ", 1.0, 0.05, 0.9, (1.2, 0.1, 1.2)),
        kouti("IfcPlate", "ΤΖΑΜΙ", 1.05, 0.09, 0.95, (1.1, 0.02, 1.1)),
    ]
    ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=par)

    monaxi = kouti("IfcDoor", "ΜΟΝΑΧΗ", 20.0, 0.0, 0.0, (0.9, 0.1, 2.1))
    monaxi.Tag = "Π9.01"
    ifcopenshell.api.spatial.assign_container(f, products=[monaxi], relating_structure=orofoi["01"])

    # φάση 2: ο τοίχος είναι ήδη κομμένος, μένει μόνο πρέκι / ποδιά
    toixos("ΠΡΕΚΙ_7", "01", 30.0, 0.0, 2.35, 2.0, ypsos=0.65)
    toixos("ΠΟΔΙΑ_7", "01", 40.0, 0.0, 0.0, 2.0, ypsos=0.6)
    toixos("ΠΡΕΚΙ_8", "01", 50.0, 0.0, 2.6, 2.0, ypsos=0.4)
    toixos("ΠΡΕΚΙ_6", "02", 60.0, 0.0, 2.35, 2.0, ypsos=0.65)  # όροφος 02, στο ύψος του 01: δεν μετρά
    toixos("ΠΡΕΚΙ_5", "01", 70.0, 0.0, 2.07, 2.0, ypsos=0.65)  # μπαίνει 3 εκ. μέσα στην πόρτα: επικάλυψη
    toixos("ΠΡΕΚΙ_4", "01", 80.0, 0.0, 2.35, 2.0, ypsos=0.65)  # πάνω από κούφωμα ΧΩΡΙΣ όροφο: δεν μετρά
    for tag, klasi, x, z, d, orofos in (
        ("Π7.01", "IfcDoor", 30.5, 0.0, (0.9, 0.1, 2.1), "01"),
        ("Κ7.01", "IfcWindow", 40.5, 0.86, (1.0, 0.1, 1.2), "01"),
        ("Π8.01", "IfcDoor", 50.5, 0.0, (0.9, 0.1, 2.1), "01"),
        ("Π6.01", "IfcDoor", 60.5, 0.0, (0.9, 0.1, 2.1), "01"),
        ("Π5.01", "IfcDoor", 70.5, 0.0, (0.9, 0.1, 2.1), "01"),
        ("Π4.01", "IfcDoor", 80.5, 0.0, (0.9, 0.1, 2.1), None),
    ):
        e = kouti(klasi, tag, x, 0.05, z, d)
        e.Tag = tag
        if orofos is not None:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofoi[orofos])
    f.write(str(diadromi))


LISTA = {
    "koufomata": [
        {
            "kodikos": "Π1.02",
            "klasi": "IfcDoor",
            "orofos": "01",
            "protypo": "Π1.01",
            "x": 10.1,
            "y": 3.0,
            "platos": 1.0,
        },
        {"kodikos": "Κ2.01", "klasi": "IfcWindow", "orofos": "02", "protypo": "Κ1.01", "x": 2.0, "y": 0.1},
        {
            "kodikos": "Κ2.02",
            "klasi": "IfcWindow",
            "orofos": "02",
            "protypo": "Κ1.01",
            "x": 0.7,
            "y": 0.1,
            "z": 1.0,
            "ypsos": 1.0,
        },
        {
            "kodikos": "Π2.04",
            "klasi": "IfcDoor",
            "orofos": "02",
            "protypo": "Π1.01",
            "x": 4.0,
            "y": 0.1,
            "anapoda": True,
        },
        {
            "kodikos": "Π2.05",
            "klasi": "IfcDoor",
            "orofos": "02",
            "protypo": "Π1.01",
            "x": 5.3,
            "y": 0.1,
            "katoptro": True,
        },
        {"kodikos": "Π1.03", "klasi": "IfcDoor", "orofos": "01", "protypo": "ΧΧ.99", "x": 1.0, "y": 0.1},
        {"kodikos": "Π0.01", "klasi": "IfcDoor", "orofos": "ΥΠΟΓΕΙΟ", "protypo": "Π1.01", "x": 1.0, "y": 0.1},
    ]
}


@pytest.fixture(scope="module")
def periptosi(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    d = tmp_path_factory.mktemp("prosthiki")
    eisodos, lista = d / "eisodos.ifc", d / "lista.json"
    ftiaxe(eisodos)
    lista.write_text(json.dumps(LISTA, ensure_ascii=False), encoding="utf-8")
    exodos = d / "exodos.ifc"
    an = prosthiki(eisodos, exodos, lista=lista)
    return {"d": d, "eisodos": eisodos, "lista": lista, "exodos": exodos, "an": an, "f": ifcopenshell.open(str(exodos))}


def _tag(f: Any, tag: str) -> Any:
    (e,) = [x for k in ("IfcDoor", "IfcWindow") for x in f.by_type(k) if x.Tag == tag]
    return e


def test_synolo_kai_sha(periptosi: dict[str, Any]) -> None:
    an = periptosi["an"]
    assert an["synolo"] == {
        "nea_koufomata": 5,
        "koufomata_idi": 0,
        "koufomata_sfalma": 2,
        "nees_opes": 10,
        "opes_idi": 0,
        "foreas_preki": 2,
        "foreas_podia": 1,
        "xoris_forea": 4,
        "xoris_geometria": 0,
    }
    import hashlib

    for k in ("eisodos", "lista", "exodos"):
        assert an[k]["sha256"] == hashlib.sha256(periptosi[k].read_bytes()).hexdigest()
    assert json.loads(arxeio_anaforas(periptosi["exodos"]).read_text(encoding="utf-8")) == an
    lathi = {g["kodikos"]: g["aitia"] for g in an["nea_koufomata"] if g["energeia"] == "sfalma"}
    assert "πρότυπο" in lathi["Π1.03"] and "ΥΠΟΓΕΙΟ" in lathi["Π0.01"]


def test_elegxos_opon_kathara(periptosi: dict[str, Any], tmp_path: Path) -> None:
    """Ο έλεγχος ΚΟΥΦ-ΟΠΗ-01 στην έξοδο: όλα με οπή και φορέα, μέσα στα όρια· μόνο η μοναχική πόρτα χωρίς οπή."""
    a = elegxos(periptosi["exodos"])
    s = a["synolo"]
    assert (s["koufomata"], s["me_opi"], s["koufoma_xoris_opi"], s["ektos_orion"], s["opi_xoris_forea"]) == (
        14,
        10,
        4,
        0,
        0,
    )
    f = periptosi["f"]
    toixoi = {w.Name: w.GlobalId for w in f.by_type("IfcWall")}
    forea = {k["tag"]: k["foreas"] for k in a["koufomata"]}
    assert forea == {
        "Π1.01": toixoi["Τ_Α"],
        "Κ1.01": toixoi["Τ_Α"],
        "Π1.02": toixoi["Τ_Β"],
        "Κ2.01": toixoi["Τ_Γ"],
        "Κ2.02": toixoi["Τ_Γ"],
        "Π2.04": toixoi["Τ_Γ"],
        "Π2.05": toixoi["Τ_Γ"],
        "Π9.01": None,
        "Π7.01": toixoi["ΠΡΕΚΙ_7"],
        "Κ7.01": toixoi["ΠΟΔΙΑ_7"],
        "Π8.01": None,
        "Π6.01": None,
        "Π5.01": toixoi["ΠΡΕΚΙ_5"],
        "Π4.01": None,
    }


def test_opi_se_olo_to_paxos(periptosi: dict[str, Any]) -> None:
    f, r = periptosi["f"], _rythmiseis()
    porta = _tag(f, "Π1.01")
    (lo, hi) = orio(r, ifcopenshell.util.element.get_filled_void(porta))
    assert lo == pytest.approx((3.0, -0.01, 0.0), abs=1e-6)
    assert hi == pytest.approx((3.9, 0.21, 2.1), abs=1e-6)


def test_neo_se_strammeno_toixo_me_klimaka(periptosi: dict[str, Any]) -> None:
    f, r = periptosi["f"], _rythmiseis()
    p = _tag(f, "Π1.02")
    (lo, hi) = orio(r, p)
    # πλάτος 1.0 κατά Y γύρω από το 3.0, βάθος 0.1 στη μέση του πάχους (x 10.0–10.2), ύψος ίδιο
    assert lo == pytest.approx((10.05, 2.5, 0.0), abs=1e-6)
    assert hi == pytest.approx((10.15, 3.5, 2.1), abs=1e-6)
    assert (p.OverallWidth, p.PredefinedType, p.OperationType) == (pytest.approx(1000.0), "DOOR", "SINGLE_SWING_LEFT")
    assert p.GlobalId == guid("kouf:Π1.02")
    assert ifcopenshell.util.element.get_container(p).Name == "01"
    assert ifcopenshell.util.element.get_psets(p)["Pset_DoorCommon"]["Reference"] == "Π1.02"
    assert ifcopenshell.util.element.get_material(p).Name == "ΞΥΛΟ"


def test_neo_synolo_ston_allo_orofo(periptosi: dict[str, Any]) -> None:
    f, r = periptosi["f"], _rythmiseis()
    k = _tag(f, "Κ2.01")
    meri = ifcopenshell.util.element.get_decomposition(k)
    assert sorted(m.Name for m in meri) == ["ΚΑΣΑ", "ΤΖΑΜΙ"]
    assert all(m.Tag is None for m in meri)
    (lo, hi) = orio(r, k)
    assert lo == pytest.approx((1.4, 0.05, 3.9), abs=1e-6)
    assert hi == pytest.approx((2.6, 0.15, 5.1), abs=1e-6)
    assert ifcopenshell.util.element.get_container(k).Name == "02"


def test_z_sxetiko_me_ti_stathmi_kai_ypsos(periptosi: dict[str, Any]) -> None:
    """`z` = κάτω πλευρά από τη στάθμη του ορόφου (02 στα 3 μ.): z 1.0 ⇒ 4.0 απόλυτο· `ypsos` 1.0 από 1.2."""
    f, r = periptosi["f"], _rythmiseis()
    k = _tag(f, "Κ2.02")
    (lo, hi) = orio(r, k)
    assert lo == pytest.approx((0.1, 0.05, 4.0), abs=1e-6)
    assert hi == pytest.approx((1.3, 0.15, 5.0), abs=1e-6)
    assert ifcopenshell.util.element.get_container(k).Name == "02"
    gr = {g["kodikos"]: g for g in periptosi["an"]["nea_koufomata"]}
    assert gr["Κ2.02"]["klimaka"] == [1.0, pytest.approx(1.0 / 1.2, abs=1e-4)]
    assert k.OverallHeight == pytest.approx(1000.0)


def _ogkos(r: Any, e: Any) -> float:
    """Προσημασμένος όγκος (μ³) του πλέγματος: > 0 μόνο αν οι όψεις κοιτούν προς τα έξω."""
    g = ifcopenshell.geom.create_shape(r, e).geometry
    V = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3)
    F = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
    return float(np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6.0)


@pytest.mark.parametrize(
    ("tag", "proti_koryfi", "topiki"),
    [
        ("Π2.04", (4450.0, 150.0, 3000.0), (0.0, 0.0, 0.0)),  # anapoda: στροφή 180°, η γωνία στο απέναντι άκρο
        ("Π2.05", (5750.0, 50.0, 3000.0), (900.0, 0.0, 0.0)),  # katoptro: η αρχή στην απέναντι πλευρά κατά x
    ],
)
def test_anapoda_katoptro(
    periptosi: dict[str, Any], tag: str, proti_koryfi: tuple[float, float, float], topiki: tuple[float, float, float]
) -> None:
    """Θέση της πρώτης κορυφής (χιλ., κόσμος και τοπικά) και φορά όψεων: ίδιος θετικός όγκος με το πρότυπο."""
    f, r = periptosi["f"], _rythmiseis()
    p = _tag(f, tag)
    (item,) = p.Representation.Representations[0].Items
    assert item.Coordinates.CoordList[0] == pytest.approx(topiki, abs=1e-6)
    M = ifcopenshell.util.placement.get_local_placement(p.ObjectPlacement)
    assert (M @ [*item.Coordinates.CoordList[0], 1.0])[:3] == pytest.approx(proti_koryfi, abs=1e-6)
    (lo, hi) = orio(r, p)
    assert hi[0] - lo[0] == pytest.approx(0.9, abs=1e-6) and lo[2] == pytest.approx(3.0, abs=1e-6)
    assert _ogkos(r, p) == pytest.approx(_ogkos(r, _tag(f, "Π1.01")), abs=1e-9)
    assert _ogkos(r, p) == pytest.approx(0.9 * 0.1 * 2.1, abs=1e-9)


def test_preki_podia_stin_anafora(periptosi: dict[str, Any]) -> None:
    """Φάση 2: πρέκι / ποδιά σημειώνονται στην αναφορά· εκτός ανοχής ή σε άλλον όροφο μένουν «χωρίς φορέα»."""
    op = {g["tag"]: g for g in periptosi["an"]["opes"]}
    assert (op["Π7.01"]["foreas_eidos"], op["Π7.01"]["keno_m"], op["Π7.01"]["simeiosi"]) == (
        "preki",
        pytest.approx(0.25, abs=1e-6),
        "φορέας: πρέκι",
    )
    assert (op["Κ7.01"]["foreas_eidos"], op["Κ7.01"]["simeiosi"]) == ("podia", "φορέας: ποδιά")
    assert op["Κ7.01"]["keno_m"] == pytest.approx(0.26, abs=1e-6)
    assert {op[t]["energeia"] for t in ("Π8.01", "Π6.01", "Π9.01")} == {"xoris_forea"}
    assert "foreas_eidos" not in op["Π1.01"]
    assert periptosi["an"]["parametroi"]["anoxi_preki_podia_xil"] == 300.0


def test_preki_podia_apenergopoiisi(periptosi: dict[str, Any], tmp_path: Path) -> None:
    an = prosthiki(periptosi["eisodos"], tmp_path / "x.ifc", anoxi_preki_podia_xil=0.0)
    s = an["synolo"]
    assert (s["foreas_preki"], s["foreas_podia"], s["xoris_forea"]) == (0, 0, 7)


def test_epikalypsi_kai_xoris_orofo(periptosi: dict[str, Any], tmp_path: Path) -> None:
    """Χωριστή κατακόρυφη ανοχή: πρέκι 3 εκ. μέσα στην πόρτα περνά με 50 χιλ., όχι με 0 (ούτε με μεγάλη οριζόντια
    ανοχή). Κούφωμα χωρίς όροφο δεν παίρνει ποτέ φορέα πρέκι / ποδιά."""
    op = {g["tag"]: g for g in periptosi["an"]["opes"]}
    assert (op["Π5.01"]["foreas_eidos"], op["Π5.01"]["keno_m"]) == ("preki", 0.0)
    assert op["Π4.01"]["energeia"] == "xoris_forea"
    assert periptosi["an"]["parametroi"]["epikalypsi_preki_podia_xil"] == 50.0
    an = prosthiki(periptosi["eisodos"], tmp_path / "x.ifc", epikalypsi_preki_podia_xil=0.0, anoxi_forea_xil=100.0)
    op = {g["tag"]: g for g in an["opes"]}
    assert op["Π5.01"]["energeia"] == "xoris_forea"
    assert op["Π7.01"]["foreas_eidos"] == "preki"


def test_parametros_me_pigi() -> None:
    """ΠΑΡ-01: η ανοχή έχει τιμή ΚΑΙ πηγή στο parametroi.json (όχι μαγικός αριθμός)."""
    from pagonis_bim.koufomata import prosthiki as mod

    d = json.loads((Path(mod.__file__).parent / "parametroi.json").read_text(encoding="utf-8"))
    assert d["anoxi_preki_podia_xil"]["timi"] == mod.ANOXI_PREKI_PODIA_XIL == 300.0
    assert "#368" in d["anoxi_preki_podia_xil"]["pigi"]
    assert d["epikalypsi_preki_podia_xil"]["timi"] == mod.EPIKALYPSI_PREKI_PODIA_XIL == 50.0
    assert "#368" in d["epikalypsi_preki_podia_xil"]["pigi"]


def test_idempotent(periptosi: dict[str, Any], tmp_path: Path) -> None:
    """Ξανατρέχει πάνω στην έξοδό του: τίποτα νέο, ίδιο πλήθος οντοτήτων."""
    ek2 = tmp_path / "ek2.ifc"
    an = prosthiki(periptosi["exodos"], ek2, lista=periptosi["lista"])
    s = an["synolo"]
    assert (s["nea_koufomata"], s["koufomata_idi"], s["nees_opes"], s["opes_idi"]) == (0, 5, 0, 10)
    f1, f2 = periptosi["f"], ifcopenshell.open(str(ek2))
    for k in (
        "IfcDoor",
        "IfcWindow",
        "IfcOpeningElement",
        "IfcRelVoidsElement",
        "IfcRelFillsElement",
        "IfcPropertySet",
    ):
        assert len(f2.by_type(k)) == len(f1.by_type(k)), k


def test_ntetermenistiko_globalid(periptosi: dict[str, Any], tmp_path: Path) -> None:
    ek = tmp_path / "ksana.ifc"
    prosthiki(periptosi["eisodos"], ek, lista=periptosi["lista"])
    f1, f2 = periptosi["f"], ifcopenshell.open(str(ek))
    for k in ("IfcRoot",):
        assert sorted(x.GlobalId for x in f1.by_type(k)) == sorted(x.GlobalId for x in f2.by_type(k)), k
    assert ek.read_bytes() == periptosi["exodos"].read_bytes().replace(b"exodos.ifc", b"ksana.ifc")


def test_arnisi(periptosi: dict[str, Any], tmp_path: Path) -> None:
    eis = periptosi["eisodos"]
    with pytest.raises(ValueError, match="ΝΕΟ"):
        prosthiki(eis, eis)
    with pytest.raises(ValueError, match="public"):
        prosthiki(eis, tmp_path / "public" / "x.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        prosthiki(eis, periptosi["exodos"])


def test_entoli(periptosi: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sub = argparse.ArgumentParser().add_subparsers()
    p = entoli.parser(sub)
    a = p.parse_args([str(periptosi["eisodos"]), str(tmp_path / "e.ifc"), "--lista", str(periptosi["lista"])])
    assert entoli.trexe(a) == 1  # δύο γραμμές με λάθος + πόρτα χωρίς φορέα
    assert "νέα κουφώματα 5" in capsys.readouterr().out
    a = p.parse_args([str(tmp_path / "den.ifc"), str(tmp_path / "e2.ifc")])
    assert entoli.trexe(a) == 2


def _arthrosi(f: Any, e: Any, idiotites: list[Any]) -> None:
    pset = f.createIfcPropertySet(ifcopenshell.guid.new(), None, "PAGONIS_Arthrosi", None, idiotites)
    f.createIfcRelDefinesByProperties(ifcopenshell.guid.new(), None, None, None, [e], pset)


def _tria(f: Any, onoma: str, klasi: str, v: tuple[float, ...]) -> Any:
    return f.createIfcPropertyListValue(onoma, None, [f.create_entity(klasi, float(x)) for x in v], None)


@pytest.fixture(scope="module")
def me_arthroseis(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """Το ίδιο συνθετικό IFC, με PAGONIS_Arthrosi (ADR-0014) στην πόρτα-πρότυπο (μεντεσές στη γωνία της, άξονας Z,
    λίστες και IfcLengthMeasure σε χιλ.) και στο τζάμι του παραθύρου-προτύπου (ParentGlobalId = η κάσα)."""
    d = tmp_path_factory.mktemp("arthroseis")
    eisodos, lista = d / "eisodos.ifc", d / "lista.json"
    ftiaxe(eisodos)
    f = ifcopenshell.open(str(eisodos))
    porta = _tag(f, "Π1.01")
    porta.OverallWidth, porta.OverallHeight = 900.0, 2100.0  # το πλαίσιο της σελίδας θέλει πλάτος / ύψος
    _arthrosi(
        f,
        porta,
        [
            f.createIfcPropertySingleValue("JointType", None, f.createIfcLabel("REVOLUTE"), None),
            _tria(f, "AxisLocation", "IfcLengthMeasure", (0.0, 0.0, 0.0)),
            _tria(f, "AxisDirection", "IfcReal", (0.0, 0.0, 1.0)),
            f.createIfcPropertySingleValue("UpperLimit", None, f.createIfcPlaneAngleMeasure(1.5), None),
        ],
    )
    (kasa,) = [m for m in f.by_type("IfcMember") if m.Name == "ΚΑΣΑ"]
    (tzami,) = [m for m in f.by_type("IfcPlate") if m.Name == "ΤΖΑΜΙ"]
    _arthrosi(
        f,
        tzami,
        [
            f.createIfcPropertySingleValue("JointType", None, f.createIfcLabel("PRISMATIC"), None),
            _tria(f, "AxisLocation", "IfcLengthMeasure", (0.0, 0.0, 0.0)),
            _tria(f, "AxisDirection", "IfcReal", (1.0, 0.0, 0.0)),
            f.createIfcPropertySingleValue("ParentGlobalId", None, f.createIfcLabel(kasa.GlobalId), None),
            f.createIfcPropertySingleValue("UpperLimit", None, f.createIfcLengthMeasure(800.0), None),
        ],
    )
    typos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWindowType", name="ΤΥΠΟΣ Κ")
    typos.PartitioningType = "SINGLE_PANEL"
    typos.HasPropertySets = [
        f.createIfcWindowPanelProperties(
            ifcopenshell.guid.new(), None, None, None, "SIDEHUNGLEFTHAND", "LEFT", None, None, None
        )
    ]
    f.createIfcRelDefinesByType(ifcopenshell.guid.new(), None, None, None, [_tag(f, "Κ1.01")], typos)
    f.write(str(eisodos))
    epipleon = [
        # πλάτος 1,8 από 1,2 (κλίμακα 1,5) στον Τ_Α: η διαδρομή του συρόμενου τζαμιού 0,8 → 1,2
        {
            "kodikos": "Κ1.03",
            "klasi": "IfcWindow",
            "orofos": "01",
            "protypo": "Κ1.01",
            "x": 5.0,
            "y": 0.1,
            "platos": 1.8,
        },
        {
            "kodikos": "Κ1.04",
            "klasi": "IfcWindow",
            "orofos": "01",
            "protypo": "Κ1.01",
            "x": 10.1,
            "y": 5.0,
            "katoptro": True,
        },
    ]
    lista.write_text(json.dumps({"koufomata": LISTA["koufomata"] + epipleon}, ensure_ascii=False), encoding="utf-8")
    an = prosthiki(eisodos, d / "exodos.ifc", lista=lista)
    return {"f": ifcopenshell.open(str(d / "exodos.ifc")), "an": an, "d": d, "lista": lista}


def _arth_tou(f: Any, tag: str) -> dict[str, Any]:
    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc

    (a,) = arthroseis_ifc(f)[_tag(f, tag).GlobalId]["arth"]
    return dict(a)


def test_mentesedes_akolouthoun_to_neo_koufoma(me_arthroseis: dict[str, Any]) -> None:
    """Οι μεντεσέδες (#368, «τα φύλλα ανοίγουν στη σελίδα»): ο άξονας περνά από τον ίδιο μετασχηματισμό με τη
    γεωμετρία· κόσμος 3D (Y πάνω) όπως τον διαβάζει το glb-arthroseis."""
    f = me_arthroseis["f"]
    assert _arth_tou(f, "Π1.01")["AxisLocation"] == pytest.approx([3.0, 0.0, -0.05])
    # στραμμένος τοίχος, πλάτος 1,0: η γωνία του προτύπου πάει στο y = 3,0 − 0,5
    a = _arth_tou(f, "Π1.02")
    assert (a["AxisLocation"], a["AxisDirection"]) == (pytest.approx([10.15, 0.0, -2.5]), pytest.approx([0, 1, 0]))
    assert a["UpperLimit"] == pytest.approx(1.5)
    # ανάποδα (180°): η γωνία στην απέναντι παρειά και στον όροφο 02
    assert _arth_tou(f, "Π2.04")["AxisLocation"] == pytest.approx([4.45, 3.0, -0.15])
    assert _tag(f, "Π2.04").OperationType == "SINGLE_SWING_LEFT"


def test_katoptro_antistrefei_fora_kai_axona(me_arthroseis: dict[str, Any]) -> None:
    """Κάτοπτρο (det < 0): LEFT → RIGHT και ο άξονας περιστροφής αντίθετος, ώστε τα ίδια όρια να ανοίγουν το φύλλο."""
    f = me_arthroseis["f"]
    a = _arth_tou(f, "Π2.05")
    assert (a["AxisLocation"], a["AxisDirection"]) == (pytest.approx([5.75, 3.0, -0.05]), pytest.approx([0, -1, 0]))
    assert _tag(f, "Π2.05").OperationType == "SINGLE_SWING_RIGHT"


def test_meri_arthrosi_me_neo_gonea(me_arthroseis: dict[str, Any]) -> None:
    """Το ParentGlobalId του τζαμιού δείχνει στη ΝΕΑ κάσα του ίδιου κουφώματος, όχι στην κάσα του προτύπου."""
    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc

    f = me_arthroseis["f"]
    apo = arthroseis_ifc(f)
    k2 = _tag(f, "Κ2.01")
    meri = {m.Name: m for m in ifcopenshell.util.element.get_parts(k2)}
    (a,) = apo[meri["ΤΖΑΜΙ"].GlobalId]["arth"]
    assert a["ParentGlobalId"] == meri["ΚΑΣΑ"].GlobalId
    assert a["AxisDirection"] == pytest.approx([1, 0, 0])


def _plaisio(f: Any, tag: str) -> dict[str, Any]:
    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc

    return dict(arthroseis_ifc(f)[_tag(f, tag).GlobalId])


@pytest.mark.parametrize(
    ("tag", "y"),
    [("Π1.02", [-1, 0, 0]), ("Π2.04", [0, 0, 1]), ("Π2.05", [0, 0, -1])],
)
def test_plaisio_neas_portas_sti_gonia(me_arthroseis: dict[str, Any], tag: str, y: list[int]) -> None:
    """#385: νέα πόρτα (στραμμένος τοίχος με κλίμακα, ανάποδα, κάτοπτρο) έχει πλαίσιο στη γωνία της, δεξιόστροφο,
    +x κατά το πλάτος, +y η φορά ανοίγματος. Ο μεντεσές που βγάζει το OperationType (όπως το `protypaApoOperationType`:
    LEFT → x0, RIGHT → x1) πέφτει ακριβώς στον άξονα του `PAGONIS_Arthrosi`."""
    f = me_arthroseis["f"]
    d = _plaisio(f, tag)
    pl, op = d["plaisio"], d["operationType"]
    x, yy, z = (np.array(pl[k]) for k in ("x", "y", "z"))
    assert np.linalg.det(np.c_[x, yy, z]) == pytest.approx(1.0)
    assert list(yy) == pytest.approx(y) and list(z) == pytest.approx([0, 1, 0])
    mentesés = np.array(pl["arxi"]) + (x * pl["platos"] if op.endswith("RIGHT") else 0.0)
    assert list(mentesés) == pytest.approx(_arth_tou(f, tag)["AxisLocation"], abs=1e-6)


def test_syromeno_klimakonetai(me_arthroseis: dict[str, Any]) -> None:
    """Πλάτος × 1,5: η διαδρομή του συρόμενου (PRISMATIC, IfcLengthMeasure) × 1,5· η γωνία της πόρτας (Π1.02,
    πλάτος × 1,11) μένει ίδια."""
    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc

    f = me_arthroseis["f"]
    apo = arthroseis_ifc(f)
    for tag, diadromi in (("Κ1.01", 0.8), ("Κ1.03", 1.2), ("Κ2.01", 0.8)):
        meri = {m.Name: m for m in ifcopenshell.util.element.get_parts(_tag(f, tag))}
        (a,) = apo[meri["ΤΖΑΜΙ"].GlobalId]["arth"]
        assert a["UpperLimit"] == pytest.approx(diadromi), tag
    assert _arth_tou(f, "Π1.02")["UpperLimit"] == pytest.approx(1.5)


def test_katoptro_allazei_ton_typo(me_arthroseis: dict[str, Any], tmp_path: Path) -> None:
    """Κάτοπτρο: ο τύπος γίνεται κατοπτρισμένο αντίγραφο (SIDEHUNGLEFTHAND → RIGHTHAND, PanelPosition LEFT → RIGHT)·
    χωρίς κάτοπτρο ο ίδιος τύπος. Δεύτερη εκτέλεση: κανένας νέος τύπος."""
    f = me_arthroseis["f"]
    assert _plaisio(f, "Κ1.03")["operationType"] == "SIDEHUNGLEFTHAND"
    assert ifcopenshell.util.element.get_type(_tag(f, "Κ1.03")).Name == "ΤΥΠΟΣ Κ"
    t = ifcopenshell.util.element.get_type(_tag(f, "Κ1.04"))
    assert (t.Name, t.RepresentationMaps) == ("ΤΥΠΟΣ Κ (κάτοπτρο)", None)
    (pan,) = [p for p in t.HasPropertySets if p.is_a("IfcWindowPanelProperties")]
    assert (pan.OperationType, pan.PanelPosition) == ("SIDEHUNGRIGHTHAND", "RIGHT")
    assert _plaisio(f, "Κ1.04")["operationType"] == "SIDEHUNGRIGHTHAND"
    assert ifcopenshell.util.element.get_type(_tag(f, "Κ1.01")).HasPropertySets[0].OperationType == "SIDEHUNGLEFTHAND"
    ek = tmp_path / "ksana.ifc"
    prosthiki(me_arthroseis["d"] / "exodos.ifc", ek, lista=me_arthroseis["lista"])
    assert len(ifcopenshell.open(str(ek)).by_type("IfcWindowType")) == 2


def test_axislocation_monadiki_timi_sfalma(tmp_path: Path) -> None:
    """AxisLocation ως IfcPropertySingleValue δεν χωρά τριάδα: ρητό σφάλμα στη γραμμή, τίποτα μισό στο αρχείο."""
    eis = tmp_path / "e.ifc"
    ftiaxe(eis)
    f = ifcopenshell.open(str(eis))
    _arthrosi(
        f,
        _tag(f, "Π1.01"),
        [
            f.createIfcPropertySingleValue("JointType", None, f.createIfcLabel("REVOLUTE"), None),
            f.createIfcPropertySingleValue("AxisLocation", None, f.createIfcLengthMeasure(0.0), None),
        ],
    )
    f.write(str(eis))
    lista = tmp_path / "l.json"
    lista.write_text(json.dumps({"koufomata": [LISTA["koufomata"][0]]}, ensure_ascii=False), encoding="utf-8")
    an = prosthiki(eis, tmp_path / "x.ifc", lista=lista)
    (g,) = an["nea_koufomata"]
    assert g["energeia"] == "sfalma" and "AxisLocation" in g["aitia"] and "IfcPropertyListValue" in g["aitia"]
    assert len(ifcopenshell.open(str(tmp_path / "x.ifc")).by_type("IfcDoor")) == len(f.by_type("IfcDoor"))
