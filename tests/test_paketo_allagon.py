"""Πακέτο αλλαγών (ADR-0026): τι άλλαξε ανάμεσα σε δύο IFC, και μικρά GLB μόνο με αυτά. Φτιαχτά μοντέλα από κύβους.

Το meshoptimizer δεν είναι εξάρτηση του repository: όταν λείπει, μπαίνει κενό module για να φορτώσει ο παραγωγός."""

from __future__ import annotations

import contextlib
import importlib.util
import json
import sys
import types
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.type
import ifcopenshell.api.unit
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import numpy as np
import pytest

from pagonis_bim import paketo_allagon as pa
from pagonis_bim.cli import main
from pagonis_bim.glb_klasi import emploutismos as glb
from pagonis_bim.glb_orofon import fortose_paragogo
from pagonis_bim.paketo_allagon import apotypoma as apo
from pagonis_bim.paketo_allagon import layers, paketo, theseis, trigonismos

KYVOS_V = [(x, y, z) for z in (0.0, 1.0) for y in (0.0, 1.0) for x in (0.0, 1.0)]
KYVOS_T = [
    (1, 3, 4), (1, 4, 2), (5, 6, 8), (5, 8, 7), (1, 2, 6), (1, 6, 5),
    (3, 7, 8), (3, 8, 4), (1, 5, 7), (1, 7, 3), (2, 4, 8), (2, 8, 6),
]  # fmt: skip


@pytest.fixture(autouse=True)
def _meshopt(monkeypatch: pytest.MonkeyPatch) -> None:
    if importlib.util.find_spec("meshoptimizer") is None:
        monkeypatch.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))


class Montelo:
    """Ένας όροφος «01» με κύβους σε χιλιοστά. Κάθε στοιχείο βρίσκεται από το όνομά του."""

    def __init__(self) -> None:
        self.f = f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="Dokimi")
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
        m = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=m
        )
        ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        self.orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
        ifcopenshell.api.aggregate.assign_object(f, products=[self.orofos], relating_object=ktirio)

    def sxima(self, diastaseis: tuple[float, float, float], anapoda: bool = False) -> Any:
        v = [tuple(c * d for c, d in zip(k, diastaseis, strict=True)) for k in KYVOS_V]
        t = list(KYVOS_T)
        if anapoda:  # ίδιο σχήμα, άλλη σειρά κορυφών και τριγώνων, άλλη πρώτη κορυφή
            v, t = v[::-1], [(9 - b, 9 - c, 9 - a) for a, b, c in t[::-1]]
        s = self.f.create_entity(
            "IfcTriangulatedFaceSet", self.f.create_entity("IfcCartesianPointList3D", v), None, True, t
        )
        return self.f.create_entity("IfcShapeRepresentation", self.soma, "Body", "Tessellation", [s])

    def kyvos(
        self,
        onoma: str,
        thesi: tuple[float, float, float] = (0, 0, 0),
        diastaseis: tuple[float, float, float] = (1000, 1000, 1000),
        *,
        diadromi: str | None = None,
        klasi: str = "IfcBuildingElementProxy",
        **k: Any,
    ) -> Any:
        e = ifcopenshell.api.root.create_entity(self.f, ifc_class=klasi, name=onoma)
        if klasi != "IfcOpeningElement":
            ifcopenshell.api.spatial.assign_container(self.f, products=[e], relating_structure=self.orofos)
        m = np.eye(4)
        m[:3, 3] = thesi
        ifcopenshell.api.geometry.edit_object_placement(self.f, product=e, matrix=m, is_si=False)
        e.Representation = self.f.create_entity("IfcProductDefinitionShape", None, None, [self.sxima(diastaseis, **k)])
        if diadromi:
            self.idiotita(e, "PGH_C4D", {"Διαδρομή_C4D": diadromi, "Όνομα_C4D": diadromi.split("/")[-1]})
        return e

    def idiotita(self, e: Any, synolo: str, times: dict[str, Any]) -> None:
        d = uel.get_pset(e, synolo)
        p = self.f.by_id(d["id"]) if d else ifcopenshell.api.pset.add_pset(self.f, product=e, name=synolo)
        ifcopenshell.api.pset.edit_pset(self.f, pset=p, properties=times)

    def __getitem__(self, onoma: str) -> Any:
        return next(e for e in self.f.by_type("IfcElement") if e.Name == onoma)

    def grapse(self, p: Path) -> Path:
        self.f.write(str(p))
        return p

    @classmethod
    def apo(cls, p: Path) -> Montelo:
        m = cls.__new__(cls)
        m.f = ifcopenshell.open(str(p))
        m.soma = next(c for c in m.f.by_type("IfcGeometricRepresentationSubContext"))
        m.orofos = m.f.by_type("IfcBuildingStorey")[0]
        return m


@pytest.fixture()
def palio(tmp_path: Path) -> Path:
    m = Montelo()
    for i, onoma in enumerate(("STATHERO", "KINEITAI", "FEVGEI", "IDIOTITA", "YLIKO")):
        m.kyvos(onoma, (3000.0 * i, 0, 0))
    m.idiotita(m["IDIOTITA"], "Pset_D", {"Τιμή": "πριν"})
    return m.grapse(tmp_path / "palio.ifc")


def _vgale(palio: Path, neo: Path, **k: Any) -> tuple[dict[str, Any], Path]:
    ex = neo.parent / f"ex_{neo.stem}"
    return pa.paragogi([pa.Ktirio("A", palio, neo)], ex, **k)["ktiria"][0], ex


def _features(ex: Path) -> dict[str, dict[str, Any]]:
    apot: dict[str, dict[str, Any]] = {}
    for p in sorted(ex.glob("*.glb")):
        for ft in glb._features(glb.diavase_glb(p.read_bytes())[0]):
            apot[ft["n"]] = ft
    return apot


def test_idio_ifc_kanena_glb(palio: Path) -> None:
    k, ex = _vgale(palio, palio)
    assert k["synopsi"] == {"nea": 0, "efygan": 0, "allaxan": 0, "idia": 5, "olo_apo_orio": 0}
    assert (k["orofoi"], k["kryvontai"], k["stoixeia"]) == ([], [], {})
    assert [p.name for p in ex.iterdir()] == [pa.ARXEIO]


def test_mono_osa_allaxan(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    gid = {e.Name: e.GlobalId for e in m.f.by_type("IfcElement")}
    t = np.eye(4)
    t[:3, 3] = (3000, 500, 0)
    ifcopenshell.api.geometry.edit_object_placement(m.f, product=m["KINEITAI"], matrix=t, is_si=False)
    ifcopenshell.api.root.remove_product(m.f, product=m["FEVGEI"])
    m.idiotita(m["IDIOTITA"], "Pset_D", {"Τιμή": "μετά"})
    y = ifcopenshell.api.material.add_material(m.f, name="ΓΥΑΛΙ")
    ifcopenshell.api.material.assign_material(m.f, products=[m["YLIKO"]], material=y)
    neo = m.kyvos("NEO", (0, 5000, 3000))
    k, ex = _vgale(palio, m.grapse(tmp_path / "neo.ifc"))

    assert k["synopsi"] == {"nea": 1, "efygan": 1, "allaxan": 3, "idia": 1, "olo_apo_orio": 0}
    assert {n: k["stoixeia"][gid[n]]["eidi"] for n in ("KINEITAI", "IDIOTITA", "YLIKO")} == {
        "KINEITAI": ["geometria"],
        "IDIOTITA": ["idiotites"],
        "YLIKO": ["yliko"],
    }
    assert k["stoixeia"][gid["FEVGEI"]]["kat"] == "efyge"
    assert k["stoixeia"][neo.GlobalId]["kat"] == "neo"
    # κρύβονται όσα υπάρχουν στο ζωντανό: τα αλλαγμένα και αυτό που έφυγε, όχι το νέο
    assert k["kryvontai"] == sorted(gid[n] for n in ("KINEITAI", "FEVGEI", "IDIOTITA", "YLIKO"))
    assert k["idiotites"][gid["IDIOTITA"]]["Pset_D"] == {"Τιμή": "μετά"}

    fts = _features(ex)
    assert set(fts) == {"KINEITAI", "IDIOTITA", "YLIKO", "NEO"}
    # μέτρα της σελίδας: (x, y, z) του IFC → (x, z, −y)
    assert fts["KINEITAI"]["bb"] == pytest.approx([3, 0, -1.5, 4, 1, -0.5], abs=2e-3)
    assert fts["NEO"]["ifc"].startswith("IfcBuildingElementProxy")
    assert sum(o["bytes"] for o in k["orofoi"]) == sum(p.stat().st_size for p in ex.glob("*.glb"))
    assert json.loads((ex / pa.ARXEIO).read_text(encoding="utf-8"))["ktiria"][0] == k


def test_alli_seira_koryfon_den_einai_allagi(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    m["STATHERO"].Representation.Representations = [m.sxima((1000, 1000, 1000), anapoda=True)]
    m.idiotita(m["YLIKO"], "PGH_C4D", {"Αύξων_εξαγωγής": 77})
    k, _ = _vgale(palio, m.grapse(tmp_path / "seira.ifc"))
    # το νέο σύνολο ιδιοτήτων φαίνεται, ο αύξων αριθμός μέσα του όχι
    assert [s["onoma"] for s in k["stoixeia"].values()] == ["YLIKO"]
    m.idiotita(m["YLIKO"], "PGH_C4D", {"Αύξων_εξαγωγής": 78})
    k, _ = _vgale(tmp_path / "seira.ifc", m.grapse(tmp_path / "auxon.ifc"))
    assert k["synopsi"]["allaxan"] == 0


def test_anapodi_fora_trigonon_einai_allagi() -> None:
    v, t = np.array(KYVOS_V) * 1000, np.array(KYVOS_T) - 1
    assert apo.plegma(v, t) == apo.plegma(v, t[:, [1, 2, 0]][::-1])
    assert apo.plegma(v, t) != apo.plegma(v, t[:, [0, 2, 1]])


# Το αποτύπωμα γράφεται με δικές του, γρηγορότερες εκδοχές (#659)· πρέπει να δίνουν ό,τι και οι γενικές.
def test_plegma_idio_me_to_geniko_unique() -> None:
    tyxaia = np.random.default_rng(659)
    for _ in range(50):
        v = tyxaia.integers(-2, 3, (40, 3)).astype(float)  # πολλές συμπτώσεις κορυφών
        t = tyxaia.integers(0, 40, (60, 3))
        k, antistoixia = np.unique(v.astype(np.int64), axis=0, return_inverse=True)
        a = antistoixia.reshape(-1)[t]
        a = np.array([np.roll(g, -int(g.argmin())) for g in a])
        assert apo.plegma(v, t) == k.tobytes() + a[np.lexsort((a[:, 2], a[:, 1], a[:, 0]))].tobytes()


def test_axones_idioi_me_to_ifcopenshell() -> None:
    f, tyxaia = ifcopenshell.file(schema="IFC4X3"), np.random.default_rng(659)
    for i in range(200):
        o, z, x = (tyxaia.uniform(-1e5, 1e5, 3).tolist() for _ in range(3))
        p = f.create_entity(
            "IfcAxis2Placement3D",
            f.create_entity("IfcCartesianPoint", o),
            f.create_entity("IfcDirection", z) if i % 3 else None,
            f.create_entity("IfcDirection", x) if i % 5 else None,
        )
        # όχι bit προς bit: το `norm` του OpenBLAS αλλάζει κώδικα ανά επεξεργαστή
        a, b = theseis._axona(p), upl.get_axis2placement(p)
        assert np.array_equal(a[:, 3], b[:, 3]) and np.array_equal(a[3], b[3])  # η θέση περνά αυτούσια
        np.testing.assert_allclose(a[:3, :3], b[:3, :3], rtol=0, atol=1e-12)  # μετρημένη διαφορά 5e-16


def test_diadromi_opos_ti_dinei_to_get_pset() -> None:
    m = Montelo()
    dika_tou, tou_typou, kai_ta_dyo = (m.kyvos(o) for o in ("DIKA", "TYPOU", "DYO"))
    typos = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcBuildingElementProxyType")
    m.idiotita(typos, "PGH_C4D", {"Διαδρομή_C4D": "typos"})
    m.idiotita(dika_tou, "PGH_C4D", {"Διαδρομή_C4D": "dika"})
    m.idiotita(kai_ta_dyo, "PGH_C4D", {"Διαδρομή_C4D": "stoixeio"})
    ifcopenshell.api.type.assign_type(m.f, related_objects=[tou_typou, kai_ta_dyo], relating_type=typos)
    for e, perimeno in ((dika_tou, "dika"), (tou_typou, "typos"), (kai_ta_dyo, "stoixeio"), (m.kyvos("XORIS"), None)):
        assert apo._diadromi(e) == perimeno == (uel.get_pset(e, "PGH_C4D") or {}).get("Διαδρομή_C4D")


def test_opi_allazei_ton_forea(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    opi = m.kyvos("OPI", (-100, 250, 250), (1200, 500, 500), klasi="IfcOpeningElement")
    ifcopenshell.api.feature.add_feature(m.f, feature=opi, element=m["STATHERO"])
    k, ex = _vgale(palio, m.grapse(tmp_path / "opi.ifc"))
    assert [(s["onoma"], s["eidi"]) for s in k["stoixeia"].values()] == [("STATHERO", ["geometria"])]
    assert set(_features(ex)) == {"STATHERO"}
    assert _features(ex)["STATHERO"]["t"] > 12  # κομμένος


def test_omada_se_enan_ogko_vgainei_olokliri(tmp_path: Path) -> None:
    """Τα φυλλαράκια ενός ρολού είναι ένας όγκος στο 3D: αλλάζει ένα, κρύβονται και ξαναβγαίνουν όλα."""
    m = Montelo()
    for i in range(3):
        m.kyvos(f"F{i}", (0, 0, 100.0 * i), (1000, 20, 90), diadromi=f"ΟΡΟΦΟΣ_1/ΡΟΛΟ_1/ΦΥΛΛΑΡΑΚΙΑ/F{i}")
    m.kyvos("ALLO", (5000, 0, 0), diadromi="ΟΡΟΦΟΣ_1/ΡΟΛΟ_2/ΦΥΛΛΑΡΑΚΙΑ/ALLO")
    p = m.grapse(tmp_path / "p.ifc")
    omada = sorted(m[f"F{i}"].GlobalId for i in range(3))
    m["F1"].Representation.Representations = [m.sxima((1000, 15, 90))]
    k, ex = _vgale(p, m.grapse(tmp_path / "n.ifc"))
    assert k["synopsi"]["allaxan"] == 1
    assert k["kryvontai"] == omada
    [ft] = _features(ex).values()
    assert sorted(ft["gid"]) == omada


def test_oti_kryvei_to_kouti_den_vgainei(tmp_path: Path) -> None:
    m = Montelo()
    m.kyvos("KOUTI", (0, 0, 0), (1000, 200, 200), diadromi="ΟΡΟΦΟΣ_1/ΡΟΛΟ_1/ΚΟΥΤΙ_1")
    m.kyvos("AXONAS", (50, 50, 50), (900, 60, 60), diadromi="ΟΡΟΦΟΣ_1/ΡΟΛΟ_1/ΑΞΟΝΑΣ")
    p = m.grapse(tmp_path / "p.ifc")
    m["AXONAS"].Representation.Representations = [m.sxima((900, 70, 70))]
    k, ex = _vgale(p, m.grapse(tmp_path / "n.ifc"))
    [s] = k["stoixeia"].values()
    assert (s["onoma"], s["sto_glb"]) == ("AXONAS", False)
    assert _features(ex) == {}


def test_ypogeio_einai_dikos_tou_orofos(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    m.orofos.Name = "-1"
    m.kyvos("KATO", (0, 9000, -3000))
    k, ex = _vgale(palio, m.grapse(tmp_path / "ypogeio.ifc"))
    assert [(o["arxeio"], o["onoma"]) for o in k["orofoi"]] == [("A_-1.glb", "Υπόγειο")]
    assert _features(ex)["KATO"]["p"] == "ΥΠΟΓΕΙΟ/IfcBuildingElementProxy/KATO"


@pytest.mark.parametrize(
    ("ly", "klasi", "yliko", "onoma", "perimeno"),
    [
        ("ΤΟΙΧΟΠΟΙΙΕΣ", "IfcDoor", "ΘΥΡ_Α", "Χ", "ΚΟΥΦΩΜΑΤΑ"),
        ("ΤΟΙΧΟΠΟΙΙΕΣ", "IfcWall", "ΤΟΥΒΛΟ", "Χ", "ΤΟΙΧΟΠΟΙΙΕΣ"),
        ("ΠΕΡΙΦΡΑΞΗ", "IfcWall.SOLIDWALL", "-", "Χ", "ΠΕΡΙΦΡΑΞΗ_ΤΟΙΧΙΑ"),
        ("ΠΕΡΙΦΡΑΞΗ", "IfcRailing", "-", "Χ", "ΠΕΡΙΦΡΑΞΗ_ΚΑΓΚΕΛΑ"),
        ("-", "IfcSlab.FLOOR", "-", "ΠΟΔΙΑ_1", "ΚΟΥΦΩΜΑΤΑ"),
        ("-", "IfcSlab.FLOOR", "-", "Χ", "ΦΕΡΩΝ"),
        ("-", "IfcFurniture", "-", "Χ", "ΕΠΙΠΛΑ"),
        ("-", "IfcBuildingElementProxy", "-", "Χ", "-"),
    ],
)
def test_layer_tis_selidas(ly: str, klasi: str, yliko: str, onoma: str, perimeno: str) -> None:
    m = {"objs": [{"ly": ly, "ifc": klasi, "mat": yliko, "n": onoma}], "layers": {}}
    layers.efarmose(m, {"ΦΕΡΩΝ": [1, 0, 0]})
    assert m["objs"][0]["ly"] == perimeno
    assert list(m["layers"]) == [perimeno]


def test_xoroi_metrountai_xorista(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    x = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcSpace", name="Χώρος")
    ifcopenshell.api.aggregate.assign_object(m.f, products=[x], relating_object=m.orofos)
    k, _ = _vgale(palio, m.grapse(tmp_path / "xoros.ifc"))
    assert k["xoroi"] == {"nea": 1, "efygan": 0, "allaxan": 0}
    assert k["synopsi"]["nea"] == 0


def test_arthrosi_mpainei_sto_glb(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    m.kyvos("ΘΥΡΑ", (0, 9000, 0), klasi="IfcDoor").OperationType = "SINGLE_SWING_LEFT"
    _, ex = _vgale(palio, m.grapse(tmp_path / "thyra.ifc"))
    ft = _features(ex)["ΘΥΡΑ"]
    assert ft["operationType"] == "SINGLE_SWING_LEFT"
    assert "plaisio" in ft


def _montelo_rolou(p: Path) -> Montelo:
    """Δύο ρολά: κουτί, οδηγός και κουρτίνα χωρίς σχήμα με δύο φυλλαράκια το καθένα."""
    m = Montelo()

    def komvos(onoma: str, typos: str, meri: list[Any]) -> Any:
        e = ifcopenshell.api.root.create_entity(m.f, ifc_class="IfcShadingDevice", name=onoma)
        e.PredefinedType, e.ObjectType = "USERDEFINED", typos
        ifcopenshell.api.spatial.assign_container(m.f, products=[e], relating_structure=m.orofos)
        ifcopenshell.api.geometry.edit_object_placement(m.f, product=e, matrix=np.eye(4), is_si=False)
        ifcopenshell.api.aggregate.assign_object(m.f, products=meri, relating_object=e)
        return e

    for r in "AB":
        x = 0 if r == "A" else 5000
        meros = lambda n, z, d, x=x, r=r: m.kyvos(f"{n}_{r}", (x, 0, z), d, klasi="IfcShadingDevice")  # noqa: E731
        fylla = [meros(f"FYLLO{i}", 100 * i, (1000, 20, 90)) for i in range(2)]
        koyrtina = komvos(f"KOURTINA_{r}", "ΚΟΥΡΤΙΝΑ", fylla)
        meri = [meros("KASA", 2000, (1000, 200, 200)), meros("ODIGOS", 0, (20, 60, 2000)), koyrtina]
        komvos(f"ROLO_{r}", "ΡΟΛΟ", meri)
    m.grapse(p)
    return m


def _arthrosi_rolou(m: Montelo, onoma: str, thesi: float) -> None:
    times = {"JointType": "ROLL", "LowerLimit": 0.0, "UpperLimit": 1.2, "DefaultValue": thesi}
    m.idiotita(m[onoma], "PAGONIS_Arthrosi", times)


def test_allagi_arthrosis_stin_kourtina_ftanei_sta_fyllarakia(tmp_path: Path) -> None:
    """Η κουρτίνα δεν έχει σχήμα: η νέα της θέση φαίνεται μόνο αν βγουν ξανά τα φυλλαράκια που την κληρονομούν."""
    m = _montelo_rolou(tmp_path / "p.ifc")
    _arthrosi_rolou(m, "KOURTINA_A", 0.4)
    k, ex = _vgale(tmp_path / "p.ifc", m.grapse(tmp_path / "n.ifc"))
    fts = _features(ex)
    assert {n: ft["arth"][0]["DefaultValue"] for n, ft in fts.items() if "arth" in ft} == {
        "FYLLO0_A": 0.4,
        "FYLLO1_A": 0.4,
    }
    # όλο το ρολό μαζί, ώστε η σελίδα να το κινεί ως ένα· το άλλο ρολό δεν αγγίζεται
    assert set(fts) == {"FYLLO0_A", "FYLLO1_A", "KASA_A", "ODIGOS_A"}
    assert {ft["gid"] for ft in fts.values()} <= set(k["kryvontai"])
    assert {s["onoma"]: (s["eidi"], s["sto_glb"]) for s in k["stoixeia"].values()} == {
        "KOURTINA_A": (["idiotites"], False),
        "FYLLO0_A": (["idiotites"], True),
        "FYLLO1_A": (["idiotites"], True),
    }

    # και η αλλαγή μόνο της τιμής, σε ρολό που είχε ήδη άρθρωση
    _arthrosi_rolou(m, "KOURTINA_A", 0.7)
    _, ex = _vgale(tmp_path / "n.ifc", m.grapse(tmp_path / "n2.ifc"))
    assert _features(ex)["FYLLO1_A"]["arth"][0]["DefaultValue"] == 0.7


def test_allagi_enos_fyllarakiou_vgazei_olo_to_rolo(tmp_path: Path) -> None:
    m = _montelo_rolou(tmp_path / "p.ifc")
    ifcopenshell.api.root.remove_product(m.f, product=m["FYLLO0_B"])
    k, ex = _vgale(tmp_path / "p.ifc", m.grapse(tmp_path / "n.ifc"))
    assert set(_features(ex)) == {"FYLLO1_B", "KASA_B", "ODIGOS_B"}
    assert [(s["onoma"], s["kat"]) for s in k["stoixeia"].values()] == [("FYLLO0_B", "efyge")]


def test_allagi_koufomatos_ftanei_sto_fyllo(tmp_path: Path) -> None:
    """Η φορά του ανοιγόμενου φύλλου διαβάζεται από το κούφωμα: αλλάζει ο τρόπος λειτουργίας, βγαίνει και το φύλλο."""
    m = Montelo()
    thyra = m.kyvos("ΘΥΡΑ", klasi="IfcDoor")
    thyra.OperationType = "SLIDING_TO_LEFT"
    fyllo = m.kyvos("ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ", klasi="IfcMember")
    ifcopenshell.api.aggregate.assign_object(m.f, products=[fyllo], relating_object=thyra)
    p = m.grapse(tmp_path / "p.ifc")
    thyra.OperationType = "SINGLE_SWING_LEFT"
    _, ex = _vgale(p, m.grapse(tmp_path / "n.ifc"))
    assert _features(ex)["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ"]["fora"] == [0.0, 0.0, -1.0]


def test_orio_efygan_kai_kommeno_arxeio(palio: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = Montelo.apo(palio)
    ifcopenshell.api.root.remove_product(m.f, product=m["FEVGEI"])
    neo, ex = m.grapse(tmp_path / "neo.ifc"), tmp_path / "ex"
    entoli = ["paketo-allagon", str(ex), "--ktirio", "A", str(palio), str(neo)]
    assert main([*entoli, "--orio-efygan", "0"]) == 3
    assert not ex.exists()
    kommeno = tmp_path / "kommeno.ifc"
    kommeno.write_bytes(neo.read_bytes()[:-400])
    assert main(["paketo-allagon", str(ex), "--ktirio", "A", str(palio), str(kommeno)]) == 2
    assert "κομμένο" in capsys.readouterr().err
    assert not ex.exists()
    assert not list(tmp_path.glob("_paketo_*"))
    assert main([*entoli, "--orio-efygan", "1"]) == 0
    assert "έφυγαν 1" in capsys.readouterr().out
    assert main(entoli) == 2  # ο φάκελος έχει ήδη πακέτο


def test_apothiki_den_ksanaanoigei_to_palio(palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    m = Montelo.apo(palio)
    m.kyvos("NEO", (0, 5000, 0))
    neo, ap = m.grapse(tmp_path / "neo.ifc"), tmp_path / "apothiki"
    proto, _ = _vgale(palio, neo, apothiki=ap)
    anoixan: list[str] = []
    diavase = apo.diavase
    monkeypatch.setattr(apo, "diavase", lambda p: anoixan.append(p.name) or diavase(p))
    deytero = pa.paragogi([pa.Ktirio("A", palio, neo)], tmp_path / "ex2", apothiki=ap)["ktiria"][0]
    assert anoixan == []
    assert deytero == proto
    # αρχείο αποθήκης με άλλη μορφή δεν ισχύει
    monkeypatch.setattr(apo, "MORFI", apo.MORFI + 1)
    pa.apotypomata(palio, apothiki=ap)
    assert anoixan == ["palio.ifc"]


def test_o_paragogos_menei_opos_itan(palio: Path, tmp_path: Path) -> None:
    mod = fortose_paragogo()
    prin = dict(mod.SETTINGS)
    m = Montelo.apo(palio)
    m.kyvos("NEO", (0, 5000, 0))
    _vgale(palio, m.grapse(tmp_path / "neo.ifc"), paragogos=mod)
    assert prin == mod.SETTINGS


@pytest.mark.parametrize(
    ("ktiria", "exodos", "minima"),
    [
        ([], "ex", "ένα κτίριο"),
        (["A", "A"], "ex", "μία φορά"),
        (["Α/1"], "ex", "λατινικά"),
        (["A"], "public/ex", "public"),
    ],
)
def test_lathos_eisodos(palio: Path, tmp_path: Path, ktiria: list[str], exodos: str, minima: str) -> None:
    with pytest.raises(ValueError, match=minima):
        pa.paragogi([pa.Ktirio(o, palio, palio) for o in ktiria], tmp_path / exodos)
    assert paketo.ORIO_EFYGAN > 0


@pytest.mark.parametrize(
    ("klasi", "yliko", "onoma", "eidos", "perimeno"),
    [
        ("IfcMember", "ΚΟΥΦ_Α", "Χ", None, "ΚΟΥΦΩΜΑΤΑ"),
        ("IfcDoor", "ΘΥΡ_Α", "Χ", None, "ΚΟΥΦΩΜΑΤΑ"),
        ("IfcWall.SOLIDWALL", "ΤΟΥΒΛΟ", "ΠΟΔΙΑ_1", None, "ΤΟΙΧΟΠΟΙΙΕΣ"),
        ("IfcCovering.USERDEFINED", "ΜΑΡΜΑΡΟ", "Χ", "ΠΟΔΙΑ", "ΚΟΥΦΩΜΑΤΑ"),
        ("IfcCovering.USERDEFINED", "ΜΑΡΜΑΡΟ", "Χ", "COPING", "ΕΞΩΣΤΕΣ"),
        ("IfcCovering.INSULATION", "ΜΟΝ_ΠΕΤΡΟΒΑΜΒΑΚΑΣ", "Χ", None, "ΘΕΡΜΟΠΡΟΣΟΨΗ"),
        ("IfcCovering.INSULATION", "ΜΟΝ_XPS", "Χ", None, "ΣΤΕΓΗ"),
        ("IfcBeam", "ΦΕΡ_ΣΕΝΑΖ", "Χ", None, "ΣΕΝΑΖ_ΠΡΕΚΙΑ"),
        ("IfcSlab.FLOOR", "ΦΕΡ_ΣΚΥΡΟΔΕΜΑ", "Χ", None, "ΦΕΡΩΝ"),
        ("IfcBuildingElementProxy", "-", "Χ", None, "ΤΟΙΧΟΠΟΙΙΕΣ"),
    ],
)
def test_layer_otan_to_ifc_den_grafei_kanena(
    klasi: str, yliko: str, onoma: str, eidos: str | None, perimeno: str
) -> None:
    m = {"objs": [{"ly": "-", "ifc": klasi, "mat": yliko, "n": onoma, "gid": "g"}], "layers": {}}
    layers.efarmose(m, {}, {"g": eidos})
    assert m["objs"][0]["ly"] == perimeno


def _eksothisi(m: Montelo, diastaseis: tuple[float, float, float]) -> Any:
    """Το ίδιο κουτί με το `sxima`, γραμμένο ως εξώθηση ορθογωνίου."""
    f, (x, y, z) = m.f, diastaseis
    simeio = lambda *c: f.create_entity("IfcCartesianPoint", tuple(map(float, c)))  # noqa: E731
    profil = f.create_entity(
        "IfcRectangleProfileDef",
        ProfileType="AREA",
        Position=f.create_entity("IfcAxis2Placement2D", simeio(x / 2, y / 2)),
        XDim=float(x),
        YDim=float(y),
    )
    s = f.create_entity(
        "IfcExtrudedAreaSolid",
        profil,
        f.create_entity("IfcAxis2Placement3D", simeio(0, 0, 0)),
        f.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
        float(z),
    )
    return f.create_entity("IfcShapeRepresentation", m.soma, "Body", "SweptSolid", [s])


def _os_eksothisi(m: Montelo, onoma: str, diastaseis: tuple[float, float, float]) -> Any:
    e = m[onoma]
    e.Representation = m.f.create_entity("IfcProductDefinitionShape", None, None, [_eksothisi(m, diastaseis)])
    return e


def test_eksothisi_me_anoigma_vgainei_kommeni(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    e = _os_eksothisi(m, "STATHERO", (1000, 1000, 2000))
    s = e.Representation.Representations[0].Items[0]
    m.f.create_entity("IfcPresentationLayerAssignment", "ΣΤΕΓΗ", None, [s])
    opi = m.kyvos("OPI", (-100, 250, 250), (1200, 500, 500), klasi="IfcOpeningElement")
    opi.Representation = m.f.create_entity("IfcProductDefinitionShape", None, None, [_eksothisi(m, (1200, 500, 500))])
    ifcopenshell.api.feature.add_feature(m.f, feature=opi, element=e)
    neo = m.grapse(tmp_path / "eksothisi.ifc")
    prin = neo.read_bytes()
    k, ex = _vgale(palio, neo)
    [st] = k["stoixeia"].values()
    assert (st["onoma"], st["sto_glb"], k["kryvontai"]) == ("STATHERO", True, [e.GlobalId])
    ft = _features(ex)["STATHERO"]
    assert ft["bb"] == pytest.approx([0, 0, -1, 1, 2, 0], abs=2e-3)
    assert ft["t"] > 12  # η οπή κόπηκε
    assert "ΣΤΕΓΗ" in k["layers"]
    assert neo.read_bytes() == prin


def test_ta_trigona_menoun_mono_oso_xreiazontai(palio: Path) -> None:
    m = Montelo.apo(palio)
    e = _os_eksothisi(m, "STATHERO", (1000, 1000, 2000))
    s = e.Representation.Representations[0].Items[0]
    la = m.f.create_entity("IfcPresentationLayerAssignment", "ΣΤΕΓΗ", None, [s])
    opi = m.kyvos("OPI", (-100, 250, 250), (1200, 500, 500), klasi="IfcOpeningElement")
    ifcopenshell.api.feature.add_feature(m.f, feature=opi, element=e)
    rep = e.Representation
    with pytest.raises(RuntimeError, match="διακοπή"), trigonismos.trigona_sti_mnimi(m.f, {e.GlobalId}):
        [r] = e.Representation.Representations
        assert (r.Items[0].is_a(), e.HasOpenings) == ("IfcTriangulatedFaceSet", ())
        assert len(la.AssignedItems) == 2
        raise RuntimeError("διακοπή")
    assert (e.Representation, la.AssignedItems) == (rep, (s,))
    assert [r.RelatedOpeningElement for r in e.HasOpenings] == [opi]


@pytest.mark.parametrize("ti", ["trigonistis", "paragogos"])
def test_sxima_pou_den_vgainei_stamata_to_paketo(
    palio: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ti: str
) -> None:
    m = Montelo.apo(palio)
    _os_eksothisi(m, "STATHERO", (1000, 1000, 2000))
    if ti == "trigonistis":
        monkeypatch.setattr(trigonismos, "plegmata", lambda *_: {})
    else:
        monkeypatch.setattr(paketo, "trigona_sti_mnimi", lambda *_: contextlib.nullcontext())
    with pytest.raises(pa.XorisTrigona, match="STATHERO"):
        _vgale(palio, m.grapse(tmp_path / "neo.ifc"))
    assert not (tmp_path / "ex_neo").exists()


def test_allagmeno_pou_exase_to_sxima_tou_stamata_to_paketo(palio: Path, tmp_path: Path) -> None:
    m = Montelo.apo(palio)
    m["KINEITAI"].Representation = None
    with pytest.raises(pa.XorisTrigona, match="KINEITAI"):
        _vgale(palio, m.grapse(tmp_path / "keno.ifc"))
    # αν χωρίστηκε σε μέρη, έρχονται εκείνα στη θέση του
    meros = m.kyvos("MEROS", (3000, 0, 0))
    ifcopenshell.api.aggregate.assign_object(m.f, products=[meros], relating_object=m["KINEITAI"])
    k, ex = _vgale(palio, m.grapse(tmp_path / "meri.ifc"))
    assert set(_features(ex)) == {"MEROS"}
    assert m["KINEITAI"].GlobalId in k["kryvontai"]


def test_meri_rolou_pou_efygan_mia_plirisis_eggrafi(tmp_path: Path) -> None:
    """Ρολό που έφυγε: ένα μέρος λέει τι ήταν και πόσα, τα υπόλοιπα γράφονται μόνο για να τα κρύψει η σελίδα."""
    m = _montelo_rolou(tmp_path / "p.ifc")
    efygan = {m[n].GlobalId: n for n in ("FYLLO0_B", "FYLLO1_B")}
    for n in efygan.values():
        ifcopenshell.api.root.remove_product(m.f, product=m[n])
    k, _ = _vgale(tmp_path / "p.ifc", m.grapse(tmp_path / "n.ifc"))
    assert k["synopsi"]["efygan"] == 2
    assert set(k["stoixeia"]) == set(efygan) <= set(k["kryvontai"])
    plires, sketo = sorted(k["stoixeia"].values(), key=len, reverse=True)
    assert plires["meri"] == 2 and plires["onoma"] in efygan.values()
    assert sketo == {"kat": "efyge"}
