"""ΤΟΙΧ-02: σπάσιμο τοίχων σε συνδέσεις, υποστυλώματα και όρια χώρων, με τα στοιβαγμένα (συνθετικό IFC)."""

from __future__ import annotations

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
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.toixoi.kopsimo import kleisto, kopse, kopse_se, ogkos
from pagonis_bim.toixoi.spasimo import spasimo
from pagonis_bim.toixoi.typoi import orise_typous

Kouti = tuple[float, float, float, float, float, float]
_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip
# ίδιο κουτί με τις όψεις τριγωνισμένες από την άλλη διαγώνιο
_TRI_ALLO = [
    (0, 3, 1), (1, 3, 2), (4, 5, 7), (5, 6, 7), (0, 1, 4), (1, 5, 4),
    (1, 2, 5), (2, 6, 5), (2, 3, 6), (3, 7, 6), (3, 0, 7), (0, 4, 7),
]  # fmt: skip


def _mesh(
    koutia: list[Kouti], *, allo: bool = False, kena: tuple[int, ...] = ()
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    """Κουτιά σε ένα τριγωνικό στερεό (κοινές κορυφές)· ``allo``: κάθε δεύτερο κουτί με την άλλη διαγώνιο·
    ``kena``: κουτιά με ανάποδα τρίγωνα (κενό μέσα σε άλλο κουτί)."""
    simeia: list[tuple[float, float, float]] = []
    thesi: dict[tuple[float, float, float], int] = {}
    tri: list[tuple[int, ...]] = []
    for n, (x0, y0, z0, x1, y1, z1) in enumerate(koutia):
        idx = []
        for p in [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]:
            if p not in thesi:
                thesi[p] = len(simeia)
                simeia.append(p)
            idx.append(thesi[p])
        for t in _TRI_ALLO if allo and n % 2 else _TRI:
            tri.append(tuple(idx[i] for i in (t[::-1] if n in kena else t)))
    return simeia, tri


def _np(koutia: list[Kouti], *, allo: bool = False) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    s, t = _mesh(koutia, allo=allo)
    return np.asarray(s, dtype=np.float64), np.asarray(t, dtype=np.int64)


# ---------------------------------------------------------------- τομή στερεού


def test_kopse_kouti() -> None:
    p, t = _np([(0, 0, 0, 3850, 250, 840)])
    r = kopse_se(p, t, np.zeros(3), np.array([1.0, 0, 0]), [550.0, 800.0], 0.01)
    assert r is not None
    assert [round(ogkos(*k)) for k in r] == [550 * 250 * 840, 250 * 250 * 840, 3050 * 250 * 840]
    assert all(kleisto(*k, 0.01) for k in r)


def test_kopse_soylina_me_tripa() -> None:
    """Σωλήνας τετραγωνικής διατομής με τρύπα: το καπάκι κρατά την τρύπα."""
    exo = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    mesa = [(3.0, 3.0), (7.0, 3.0), (7.0, 7.0), (3.0, 7.0)]
    pts: list[tuple[float, float, float]] = []
    tri: list[tuple[int, int, int]] = []

    def neo(q: tuple[float, float, float]) -> int:
        pts.append(q)
        return len(pts) - 1

    o0, o1 = [neo((0, y, z)) for y, z in exo], [neo((20, y, z)) for y, z in exo]
    i0, i1 = [neo((0, y, z)) for y, z in mesa], [neo((20, y, z)) for y, z in mesa]
    for k in range(4):
        a, b = k, (k + 1) % 4
        tri += [(o0[a], o0[b], o1[b]), (o0[a], o1[b], o1[a]), (i0[a], i1[b], i0[b]), (i0[a], i1[a], i1[b])]
        tri += [(o0[a], i0[b], o0[b]), (o0[a], i0[a], i0[b]), (o1[a], o1[b], i1[b]), (o1[a], i1[b], i1[a])]
    p, t = np.asarray(pts, dtype=np.float64), np.asarray(tri, dtype=np.int64)
    if ogkos(p, t) < 0:
        t = t[:, [0, 2, 1]]
    r = kopse(p, t, np.array([5.0, 0, 0]), np.array([1.0, 0, 0]), 1e-3)
    assert r is not None and [ogkos(*k) for k in r] == pytest.approx([420.0, 1260.0])


def test_kopse_dyo_koutia_koini_opsi_allos_trigonismos() -> None:
    """Δύο κουτιά στο ίδιο πλέγμα, η κοινή όψη τριγωνισμένη αλλιώς από κάθε πλευρά (όπως στη μετατροπή)."""
    p, t = _np([(0, 0, 0, 3700, 100, 2850), (3700, 0, 0, 4150, 100, 2850)], allo=True)
    assert kleisto(p, t, 0.01)
    v = ogkos(p, t)
    for x in (2000.0, 3900.0, 3700.0):  # και ακριβώς πάνω στην κοινή όψη
        r = kopse(p, t, np.array([x, 0, 0]), np.array([1.0, 0, 0]), 0.01)
        assert r is not None and sum(ogkos(*k) for k in r) == pytest.approx(v)
        assert ogkos(*r[0]) == pytest.approx(x * 100 * 2850)


def test_kopse_skalopati_epipedo_trigono() -> None:
    """Γ σε όψη: η τομή περνά από οριζόντια παρειά του ενός κουτιού (τρίγωνα πάνω στο επίπεδο)."""
    p, t = _np([(-1, 0, 0, 0, 2, 1), (0, 0, 0, 1, 1, 1)])
    for x, anam in ((0.0, [2.0, 1.0]), (-0.5, [1.0, 2.0])):
        r = kopse(p, t, np.array([x, 0, 0]), np.array([1.0, 0, 0]), 1e-6)
        assert r is not None and [ogkos(*k) for k in r] == pytest.approx(anam)


def test_kopse_arnitai() -> None:
    p, t = _np([(0, 0, 0, 10, 1, 1)])
    assert kopse(p, t, np.array([20.0, 0, 0]), np.array([1.0, 0, 0]), 1e-6) is None  # δεν τέμνει
    assert kopse(p, t[:-2], np.array([5.0, 0, 0]), np.array([1.0, 0, 0]), 1e-6) is None  # ανοιχτό
    assert not kleisto(p, t[:-2], 1e-6)
    assert kopse_se(p, t[:-2], np.zeros(3), np.array([1.0, 0, 0]), [5.0], 1e-6) is None


# ---------------------------------------------------------------- συνθετικό μοντέλο

H, YANO, YSENAZ = 2500.0, 2800.0, 3000.0


class _Montelo:
    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="TOIX02")
        ifcopenshell.api.unit.assign_unit(f)  # mm
        model = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        self.orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
        ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
        ifcopenshell.api.aggregate.assign_object(f, products=[self.orofos], relating_object=ktirio)
        self.mat = ifcopenshell.api.material.add_material(f, name="Τούβλο")
        self.f = f

    def stoixeio(
        self,
        klasi: str,
        onoma: str,
        koutia: list[Kouti],
        *,
        metatopisi: tuple[float, float, float] = (0.0, 0.0, 0.0),
        allo: bool = False,
        kena: tuple[int, ...] = (),
        **idiotites: Any,
    ) -> Any:
        f = self.f
        el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **idiotites)
        if klasi == "IfcSpace":
            ifcopenshell.api.aggregate.assign_object(f, products=[el], relating_object=self.orofos)
        else:
            ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=self.orofos)
        m = np.eye(4)
        m[:3, 3] = metatopisi
        ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=False)
        dx, dy, dz = metatopisi
        topika = [(x0 - dx, y0 - dy, z0 - dz, x1 - dx, y1 - dy, z1 - dz) for x0, y0, z0, x1, y1, z1 in koutia]
        simeia, tri = _mesh(topika, allo=allo, kena=kena)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
        fs = f.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=[tuple(i + 1 for i in t) for t in tri]
        )
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        el.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        if klasi != "IfcSpace":
            ifcopenshell.api.material.assign_material(f, products=[el], material=self.mat)
            ps = ifcopenshell.api.pset.add_pset(f, product=el, name="Pset_Δοκιμή")
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Κωδικός": onoma})
        return el


def ftiaxe(diadromi: Path, *, me_keno: bool = False) -> Path:
    """Φορέας 4 m στο y 0…250 με Τ τοίχο (x 1000…1250), υποστύλωμα (x 3000…3300), χώρο ως x = 2000, πόρτα.

    Πάνω του: τοίχος _ΑΝΩ και σενάζ· έξω: ETICS από δύο κουτιά με κοινή όψη τριγωνισμένη αλλιώς.
    """
    m = _Montelo()
    foreas = m.stoixeio(
        "IfcWall", "ΤΟΙΧΟΣ_1", [(0, 0, 0, 4000, 250, H)], metatopisi=(1000.0, 0.0, 0.0), predefined_type="SOLIDWALL"
    )
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_2", [(1000, 250, 0, 1250, 2000, H)])
    m.stoixeio("IfcColumn", "ΚΟΛΩΝΑ_1", [(3000, 250, 0, 3300, 550, YSENAZ)])
    m.stoixeio("IfcSpace", "Χ1", [(1250, 250, 0, 2000, 2000, H)])
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_1_ΑΝΩ", [(0, 0, H, 4000, 250, YANO)])
    m.stoixeio("IfcBeam", "ΣΕΝΑΖ_1", [(0, 0, YANO, 4000, 250, YSENAZ)])
    m.stoixeio(
        "IfcCovering",
        "ETICS_1",
        [(0, -100, 0, 2500, 0, YSENAZ), (2500, -100, 0, 4000, 0, YSENAZ)],
        allo=True,
        predefined_type="CLADDING",
    )
    if me_keno:  # δεύτερο ETICS με εσωτερικό κενό (ανάποδο κουτί): δεν μαντεύουμε, μένει ακέραιο
        m.stoixeio(
            "IfcCovering",
            "ETICS_2",
            [(0, -300, 0, 4000, -100, YSENAZ), (500, -250, 500, 1500, -150, 1500)],
            kena=(1,),
            predefined_type="CLADDING",
        )
    f = m.f
    op = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="Ο1")
    ifcopenshell.api.geometry.edit_object_placement(f, product=op)
    simeia, tri = _mesh([(2200, -10, 0, 2800, 260, 2100)])
    cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
    fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, CoordIndex=[tuple(i + 1 for i in t) for t in tri])
    op.Representation = f.create_entity(
        "IfcProductDefinitionShape",
        Representations=[
            f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=m.soma,
                RepresentationIdentifier="Body",
                RepresentationType="Tessellation",
                Items=[fs],
            )
        ],
    )
    f.create_entity(
        "IfcRelVoidsElement", GlobalId=ifcopenshell.guid.new(), RelatingBuildingElement=foreas, RelatedOpeningElement=op
    )
    porta = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoor", name="Π1")
    f.create_entity(
        "IfcRelFillsElement", GlobalId=ifcopenshell.guid.new(), RelatingOpeningElement=op, RelatedBuildingElement=porta
    )
    p = diadromi / "montelo.ifc"
    f.write(str(p))
    return p


def _meri(f: Any, onoma: str) -> list[Any]:
    el = next(e for e in f.by_type("IfcProduct") if e.Name == onoma)
    return sorted((m for r in el.IsDecomposedBy for m in r.RelatedObjects), key=lambda x: str(x.Name))


def _x_kosmou(m: Any) -> tuple[float, float]:
    cl = np.asarray(m.Representation.Representations[0].Items[0].Coordinates.CoordList, dtype=np.float64)
    mat = np.asarray(upl.get_local_placement(m.ObjectPlacement), dtype=np.float64)
    x = (cl @ mat[:3, :3].T + mat[:3, 3])[:, 0]
    return round(float(x.min()), 1), round(float(x.max()), 1)


def test_spasimo(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    prin = eisodos.read_bytes()
    a = spasimo(eisodos, tmp_path / "exodos.ifc")
    assert eisodos.read_bytes() == prin  # η είσοδος μόνο διαβάζεται
    f = ifcopenshell.open(str(a.arxeio))
    # Τ (x 1000…1250) και υποστύλωμα (x 3000…3300): η λωρίδα κόμβου πάει στο μακρύτερο γειτονικό κομμάτι (εδώ το
    # δυτικό)· όριο χώρου στο x = 2000
    anamenomena = [(0.0, 1250.0), (1250.0, 2000.0), (2000.0, 3300.0), (3300.0, 4000.0)]
    for onoma in ("ΤΟΙΧΟΣ_1", "ΤΟΙΧΟΣ_1_ΑΝΩ", "ΣΕΝΑΖ_1", "ETICS_1"):
        meri = _meri(f, onoma)
        assert sorted(_x_kosmou(m) for m in meri) == anamenomena, onoma
        assert [m.Name for m in meri] == [f"{onoma}.0{i}" for i in range(1, 5)]
        gonios = next(e for e in f.by_type("IfcProduct") if e.Name == onoma)
        assert gonios.Representation is None
        assert {m.is_a() for m in meri} == {gonios.is_a()}
        assert all(uel.get_aggregate(m) == gonios and not m.ContainedInStructure for m in meri)
        assert all(uel.get_material(m).Name == "Τούβλο" for m in meri)
        assert all(uel.get_pset(m, "Pset_Δοκιμή")["Κωδικός"] == onoma for m in meri)
        assert gonios.IsDecomposedBy[0].Name == "ΤΟΙΧ-02"
    assert {m.PredefinedType for m in _meri(f, "ETICS_1")} == {"CLADDING"}
    assert _meri(f, "ΤΟΙΧΟΣ_2") == [] and _meri(f, "ΚΟΛΩΝΑ_1") == []
    # το άνοιγμα (x 2200…2800) και η πόρτα πάνε στο κομμάτι 2000…3300
    op = f.by_type("IfcOpeningElement")[0]
    meros = op.VoidsElements[0].RelatingBuildingElement
    assert _x_kosmou(meros) == (2000.0, 3300.0) and meros.Name.startswith("ΤΟΙΧΟΣ_1.")
    assert op.HasFillings[0].RelatedBuildingElement.Name == "Π1"
    # όγκοι ίσοι ανά όροφο και κλάση
    s = a.anafora["synopsi"]
    assert s["ogkoi_isoi"] and s["foreis_xorismenoi"] == 1 and s["meli_xorismena"] == 3 and s["meri"] == 16
    assert s["parakampsi"] == 0
    for x in a.anafora["ana_orofo"]["01"].values():
        assert x["ogkos_meta"] == pytest.approx(x["ogkos_prin"], abs=1e-5)
    assert a.anafora["ana_orofo"]["01"]["IfcWall"]["ogkos_prin"] == pytest.approx(
        (4 * 0.25 * 2.5) + (0.25 * 1.75 * 2.5) + (4 * 0.25 * 0.3), abs=1e-4
    )
    foreas = next(x for x in a.anafora["xorismena"] if x["onoma"] == "ΤΟΙΧΟΣ_1")
    assert foreas["rolos"] == "foreas"
    assert sorted(m["mikos_m"] for m in foreas["meri"]) == [0.7, 0.75, 1.25, 1.3]
    assert [x for x, _ in foreas["tomes_xy_m"]] == [1.25, 2.0, 3.3]
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(a.arxeio), logger, express_rules=True)
    assert logger.statements == []


def test_statheria_kai_deftero_perasma(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    a = spasimo(eisodos, tmp_path / "a.ifc")
    b = spasimo(eisodos, tmp_path / "b.ifc")
    assert a.arxeio.read_bytes() == b.arxeio.read_bytes()

    def ids(p: Path) -> set[str]:
        return {e.GlobalId for e in ifcopenshell.open(str(p)).by_type("IfcProduct")}

    g = spasimo(a.arxeio, tmp_path / "g.ifc")
    assert ids(g.arxeio) == ids(a.arxeio)
    assert g.anafora["xorismena"] == [] and g.anafora["synopsi"]["meri"] == 0


def test_typoi_sta_kommatia(tmp_path: Path) -> None:
    a = spasimo(ftiaxe(tmp_path), tmp_path / "a.ifc")
    d = orise_typous(a.arxeio, tmp_path / "t.ifc")
    f = ifcopenshell.open(str(tmp_path / "t.ifc"))
    meri = _meri(f, "ΤΟΙΧΟΣ_1") + _meri(f, "ΤΟΙΧΟΣ_1_ΑΝΩ")
    assert all(m.IsTypedBy[0].RelatingType.Name == "Τοίχος" for m in meri)
    assert d["typoi"] == {"Τοίχος": 8}
    assert [t.Name for t in f.by_type("IfcWallType")] == ["Τοίχος"]
    d2 = orise_typous(tmp_path / "t.ifc", tmp_path / "t2.ifc")  # δεύτερο πέρασμα: τίποτα νέο
    assert d2["typoi"] == {} and d2["omades_xoris_typo"] == []
    assert len(ifcopenshell.open(str(tmp_path / "t2.ifc")).by_type("IfcWallType")) == 1


def test_lathi(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        spasimo(eisodos, eisodos)
    with pytest.raises(FileNotFoundError):
        spasimo(tmp_path / "den_yparxei.ifc", tmp_path / "x.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    eisodos = ftiaxe(tmp_path)
    exodos = tmp_path / "ex" / "neo.ifc"
    assert main(["toixoi-spasimo", str(eisodos), str(exodos)]) == 0
    out = capsys.readouterr().out
    assert "χωρίστηκαν 1 τοίχοι + 3 στοιβαγμένα → 16 κομμάτια" in out and "ίσοι" in out
    anafora = json.loads((tmp_path / "ex" / "neo.ifc.toixoi_spasimo.json").read_text(encoding="utf-8"))
    assert anafora["synopsi"]["ogkoi_isoi"] is True
    assert main(["toixoi-spasimo", str(eisodos), str(exodos)]) == 2  # υπάρχει ήδη
    assert main(["toixoi-spasimo", str(eisodos), str(exodos), "--force"]) == 0
    prin = eisodos.read_bytes()
    assert main(["toixoi-spasimo", str(eisodos), str(eisodos), "--force"]) == 2  # ποτέ η είσοδος
    assert eisodos.read_bytes() == prin
    assert main(["toixoi-spasimo", str(eisodos), str(tmp_path / "neo.txt")]) == 2
    assert main(["toixoi-spasimo", str(eisodos), str(tmp_path / "public" / "neo.ifc")]) == 2
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    assert main(["toixoi-spasimo", str(eisodos), str(tmp_path / "repo" / "neo.ifc")]) == 2
    err = capsys.readouterr().err
    assert "ούτε με --force" in err and "git" in err


def test_keno_menei_akeraio(tmp_path: Path) -> None:
    a = spasimo(ftiaxe(tmp_path, me_keno=True), tmp_path / "a.ifc")
    f = ifcopenshell.open(str(a.arxeio))
    assert _meri(f, "ETICS_2") == [] and len(_meri(f, "ETICS_1")) == 4
    (p,) = [x for x in a.anafora["parakampsi"] if x["onoma"] == "ETICS_2"]
    assert "αρνητικό όγκο" in p["aitia"]
    assert a.anafora["synopsi"]["ogkoi_isoi"] and a.anafora["synopsi"]["parakampsi"] == 1
