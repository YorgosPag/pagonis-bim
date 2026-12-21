"""ΤΟΙΧ-01: χωρισμός ενιαίων ζωνών τοιχοποιίας σε ένα IfcWall ανά συνεκτικό κομμάτι (συνθετικό IFC της μετατροπής)."""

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
import ifcopenshell.util.element as uel
import ifcopenshell.validate
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.toixoi import kommatia, ogkos, synektikotita, xorismos
from pagonis_bim.toixoi.goneies import lorides

Kouti = tuple[float, float, float, float, float, float]
_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _mesh(koutia: list[Kouti]) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Κουτιά σε ένα τριγωνικό στερεό· κορυφές με ίδιες συντεταγμένες γίνονται κοινές (όπως η μετατροπή)."""
    simeia: list[tuple[float, float, float]] = []
    thesi: dict[tuple[float, float, float], int] = {}
    tri: list[tuple[int, int, int]] = []
    for x0, y0, z0, x1, y1, z1 in koutia:
        k = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        idx = []
        for p in k:
            if p not in thesi:
                thesi[p] = len(simeia)
                simeia.append(p)
            idx.append(thesi[p])
        tri.extend((idx[a] + 1, idx[b] + 1, idx[c] + 1) for a, b, c in _TRI)
    return simeia, tri


ZONI: list[Kouti] = [
    (0.0, 0.0, 0.0, 4000.0, 100.0, 3000.0),  # ευθύγραμμος
    (0.0, 2000.0, 0.0, 3000.0, 2100.0, 3000.0),  # ευθύγραμμος, δεν ακουμπά τον πρώτο
    (6000.0, 0.0, 0.0, 7000.0, 100.0, 3000.0),  # Γ: δύο κουτιά με κοινές κορυφές
    (6900.0, 100.0, 0.0, 7000.0, 1000.0, 3000.0),
]


def ftiaxe(diadromi: Path, *, me_anoigma: bool = False, anoigma: Kouti | None = None) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="TOIX")
    ifcopenshell.api.unit.assign_unit(f)  # mm
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    orofos.Elevation = 3000.0
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    xroma = f.create_entity("IfcColourRgb", Red=0.8, Green=0.4, Blue=0.3)
    skiasi = f.create_entity("IfcSurfaceStyleShading", SurfaceColour=xroma)
    styl = f.create_entity("IfcSurfaceStyle", Name="Τούβλο", Side="BOTH", Styles=[skiasi])
    mat = ifcopenshell.api.material.add_material(f, name="Τούβλο 10")

    def toixos(onoma: str, koutia: list[Kouti]) -> Any:
        t = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name=onoma, predefined_type="PARTITIONING")
        ifcopenshell.api.spatial.assign_container(f, products=[t], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=t)
        simeia, tri = _mesh(koutia)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
        fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=tri)
        f.create_entity("IfcStyledItem", Item=fs, Styles=[styl])
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        t.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        f.create_entity("IfcPresentationLayerAssignment", Name="ΤΟΙΧΟΠΟΙΙΕΣ", AssignedItems=[sr])
        ifcopenshell.api.material.assign_material(f, products=[t], material=mat)
        ps = ifcopenshell.api.pset.add_pset(f, product=t, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": False, "LoadBearing": False})
        aykson = 10 * (len(f.by_type("IfcWall")))
        pc = ifcopenshell.api.pset.add_pset(f, product=t, name="PGH_C4D")
        ifcopenshell.api.pset.edit_pset(f, pset=pc, properties={"Αύξων_εξαγωγής": aykson, "Layer_C4D": "Χ"})
        return t

    toixos("ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1", ZONI)
    monos = toixos("ΤΟΙΧΟΣ_ΜΟΝΟΣ", [ZONI[0]])
    if me_anoigma:
        zoni2 = toixos("ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ", ZONI[:2])
        op = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="Ο1")
        if anoigma is not None:
            ifcopenshell.api.geometry.edit_object_placement(f, product=op)
            simeia, tri = _mesh([anoigma])
            cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
            fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=tri)
            op.Representation = f.create_entity(
                "IfcProductDefinitionShape",
                Representations=[
                    f.create_entity(
                        "IfcShapeRepresentation",
                        ContextOfItems=soma,
                        RepresentationIdentifier="Body",
                        RepresentationType="Tessellation",
                        Items=[fs],
                    )
                ],
            )
            porta = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoor", name="Π1")
            f.create_entity(
                "IfcRelFillsElement",
                GlobalId=ifcopenshell.guid.new(),
                RelatingOpeningElement=op,
                RelatedBuildingElement=porta,
            )
        f.create_entity(
            "IfcRelVoidsElement",
            GlobalId=ifcopenshell.guid.new(),
            RelatingBuildingElement=zoni2,
            RelatedOpeningElement=op,
        )
    eksothesi = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="ΕΞΩΘΗΣΗ")
    ifcopenshell.api.spatial.assign_container(f, products=[eksothesi], relating_structure=orofos)
    ifcopenshell.api.geometry.edit_object_placement(f, product=eksothesi)
    rep = ifcopenshell.api.geometry.add_wall_representation(f, context=soma, length=2.0, height=3.0, thickness=0.1)
    ifcopenshell.api.geometry.assign_representation(f, product=eksothesi, representation=rep)
    assert monos is not None
    p = diadromi / "toixoi.ifc"
    f.write(str(p))
    return p


def test_kommatia_kai_ogkos() -> None:
    simeia, tri = _mesh(ZONI)
    s = np.asarray(simeia, dtype=np.float64)
    t = np.asarray(tri, dtype=np.int64) - 1
    assert sorted(len(o) for o in kommatia(t, s)) == [12, 12, 24]
    assert ogkos(s, t) == pytest.approx((4000 * 100 + 3000 * 100 + 1000 * 100 + 100 * 900) * 3000)


def test_xorismos_zonis(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    prin = eisodos.read_bytes()
    a = xorismos(eisodos, tmp_path / "exodos.ifc")
    assert eisodos.read_bytes() == prin  # η είσοδος μόνο διαβάζεται
    f = ifcopenshell.open(str(a.arxeio))
    zoni = next(w for w in f.by_type("IfcWall") if w.Name == "ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1")
    assert zoni.Representation is None
    meri = [m for r in zoni.IsDecomposedBy for m in r.RelatedObjects]
    assert len(meri) == 4  # δύο ευθύγραμμοι + το Γ σε δύο τοίχους (φάση 2)
    assert {m.Name for m in meri} == {f"ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1_0{i}" for i in (1, 2, 3, 4)}
    ly = f.by_type("IfcPresentationLayerAssignment")[0]
    for m in meri:
        assert m.PredefinedType == "PARTITIONING"
        assert not m.ContainedInStructure and uel.get_aggregate(m) == zoni
        assert uel.get_material(m).Name == "Τούβλο 10"
        assert uel.get_pset(m, "Pset_WallCommon")["LoadBearing"] is False
        sr = m.Representation.Representations[0]
        assert sr in ly.AssignedItems
        assert [s.Styles[0].Name for s in f.get_inverse(sr.Items[0]) if s.is_a("IfcStyledItem")] == ["Τούβλο"]
        assert len(sr.Items[0].Coordinates.CoordList) == 8
    assert uel.get_container(zoni).Name == "01"
    # μόνο αναφερόμενα σημεία· η παλιά αναπαράσταση έφυγε από το layer
    assert all(len(r.Items[0].Coordinates.CoordList) < 30 for r in ly.AssignedItems)
    o = a.anafora["ana_orofo"]["01"]
    assert o["toixoi_prin"] == 3 and o["toixoi_meta"] == 6
    assert o["ogkos_meta"] == pytest.approx(o["ogkos_prin"])
    assert o["mi_eythygramma"] == 0
    assert a.anafora["goneies"] == [{"global_id": zoni.GlobalId, "onoma": zoni.Name, "lorides": 2}]
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(a.arxeio), logger, express_rules=True)
    assert logger.statements == []
    assert a.anafora["xorismenoi"] == [{"global_id": zoni.GlobalId, "onoma": zoni.Name, "meri": 4}]
    assert [p["onoma"] for p in a.anafora["parakampsi"]] == ["ΕΞΩΘΗΣΗ"]


def test_globalid_statheria_kai_deftero_perasma(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    a = xorismos(eisodos, tmp_path / "a.ifc")
    b = xorismos(eisodos, tmp_path / "b.ifc")

    def ids(p: Path) -> set[str]:
        return {w.GlobalId for w in ifcopenshell.open(str(p)).by_type("IfcWall")}

    assert ids(a.arxeio) == ids(b.arxeio)
    g = xorismos(a.arxeio, tmp_path / "g.ifc")
    assert ids(g.arxeio) == ids(a.arxeio) and g.anafora["xorismenoi"] == []


def _parakampsi(a: Any, onoma: str) -> str:
    return str(next(p for p in a.anafora["parakampsi"] if p["onoma"] == onoma)["aitia"])


def test_anoigma_xoris_geometria_den_aggizetai(tmp_path: Path) -> None:
    a = xorismos(ftiaxe(tmp_path, me_anoigma=True), tmp_path / "e.ifc")
    assert _parakampsi(a, "ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ").startswith("άνοιγμα χωρίς γεωμετρία")
    assert [s["onoma"] for s in synektikotita(a.arxeio)] == ["ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ"]


def test_anoigma_ektos_kommation_den_aggizetai(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path, me_anoigma=True, anoigma=(9000.0, 9000.0, 0.0, 9900.0, 9100.0, 2100.0))
    a = xorismos(eisodos, tmp_path / "e.ifc")
    assert _parakampsi(a, "ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ").startswith("άνοιγμα εκτός κάθε κομματιού")
    o = a.anafora["ana_orofo"]["01"]
    assert o["ogkos_meta"] == pytest.approx(o["ogkos_prin"])


def test_anoigma_pigainei_sto_meros_tou(tmp_path: Path) -> None:
    """Πόρτα στον δεύτερο (απομακρυσμένο) τοίχο της ζώνης: το άνοιγμα και το κούφωμα πάνε στο σωστό μέρος."""
    eisodos = ftiaxe(tmp_path, me_anoigma=True, anoigma=(1000.0, 1990.0, 0.0, 1900.0, 2110.0, 2100.0))
    assert {s["onoma"] for s in synektikotita(eisodos)} == {"ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1", "ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ"}
    a = xorismos(eisodos, tmp_path / "e.ifc")
    f = ifcopenshell.open(str(a.arxeio))
    op = f.by_type("IfcOpeningElement")[0]
    meros = op.VoidsElements[0].RelatingBuildingElement
    assert meros.Name.startswith("ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ_") and uel.get_aggregate(meros).Name == "ΖΩΝΗ_ΜΕ_ΑΝΟΙΓΜΑ"
    ys = np.asarray(meros.Representation.Representations[0].Items[0].Coordinates.CoordList)[:, 1]
    assert ys.min() == 2000.0  # ο τοίχος στο y = 2000…2100
    assert op.HasFillings[0].RelatedBuildingElement.Name == "Π1"
    assert a.anafora["anoigmata"] == [{"anoigma": op.GlobalId, "meros": meros.GlobalId}]
    assert synektikotita(a.arxeio) == []  # κριτήριο #108: κανένας τοίχος με ασύνδετα κομμάτια
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(str(a.arxeio), logger, express_rules=True)
    assert logger.statements == []


def test_lathi(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        xorismos(eisodos, eisodos)
    with pytest.raises(FileNotFoundError):
        xorismos(tmp_path / "den_yparxei.ifc", tmp_path / "x.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eisodos = ftiaxe(tmp_path)
    assert main(["toixoi", str(eisodos), str(tmp_path / "ex" / "neo.ifc")]) == 0
    out = capsys.readouterr().out
    assert "χωρίστηκαν 1" in out
    anafora = json.loads((tmp_path / "ex" / "neo.ifc.toixoi.json").read_text(encoding="utf-8"))
    assert anafora["ana_orofo"]["01"]["toixoi_meta"] == 6
    assert main(["toixoi", str(eisodos), str(eisodos)]) == 2


def _np(koutia: list[Kouti], gonia: float = 0.0) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    simeia, tri = _mesh(koutia)
    s = np.asarray(simeia, dtype=np.float64)
    c, si = np.cos(gonia), np.sin(gonia)
    s[:, :2] = s[:, :2] @ np.asarray([[c, si], [-si, c]])
    return s, np.asarray(tri, dtype=np.int64) - 1


def _diastaseis(lor: list[Any]) -> list[tuple[int, int]]:
    """(μήκος, πάχος) σε mm ανά λωρίδα, ταξινομημένα."""
    out = []
    for p, _ in lor:
        d = sorted(np.hypot(*(p[i, :2] - p[0, :2])) for i in (1, 3))
        out.append((round(d[1]), round(d[0])))
    return sorted(out)


@pytest.mark.parametrize("gonia", [0.0, 0.5235987755982988, 1.2])
def test_gamma_se_dyo_eythygrammous(gonia: float) -> None:
    s, t = _np(ZONI[2:], gonia)
    lor = lorides(s, t, 1.0, ogkos(s, t))
    assert isinstance(lor, list)
    assert _diastaseis(lor) == [(900, 100), (1000, 100)]  # ο ένας περνά από τη γωνία, ο άλλος κουμπώνει
    assert sum(ogkos(p, tr) for p, tr in lor) == pytest.approx(ogkos(s, t))


def test_tau_kai_diaforetika_paxi() -> None:
    # Τ: οριζόντιος 5 m × 25 εκ. και κάθετος 10 εκ. που ξεκινά από τη μέση του (κοινή επιφάνεια, όχι κοινές κορυφές)
    tau: list[Kouti] = [(0.0, 0.0, 0.0, 5000.0, 250.0, 3000.0), (2000.0, 250.0, 0.0, 2100.0, 3250.0, 3000.0)]
    s, t = _np(tau)
    lor = lorides(s, t, 1.0, ogkos(s, t))
    assert isinstance(lor, list) and _diastaseis(lor) == [(3000, 100), (5000, 250)]


def test_metavlito_ypsos_menei_akeraio() -> None:
    # Γ με τον έναν βραχίονα χαμηλότερο κατά 1 m στη μισή του έκταση ⇒ ο όγκος των πρισμάτων δεν ταιριάζει
    g: list[Kouti] = [(0.0, 0.0, 0.0, 4000.0, 100.0, 3000.0), (3900.0, 100.0, 0.0, 4000.0, 1000.0, 3000.0)]
    s, t = _np(g)
    psila = s[:, 0] < 2000
    s[psila & (s[:, 2] > 0), 2] = 2000.0
    lor = lorides(s, t, 1.0, ogkos(s, t))
    assert isinstance(lor, str) and lor.startswith("μεταβλητό ύψος")


def test_loxos_den_xorizetai() -> None:
    # κάτοψη τραπεζίου (λοξή πλευρά) ⇒ όχι ορθογωνική
    simeia = [(0, 0), (4000, 0), (3000, 1000), (0, 1000)]
    s = np.asarray([(x, y, z) for z in (0.0, 3000.0) for x, y in simeia], dtype=np.float64)
    t = np.asarray(
        [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)], dtype=np.int64
    )  # fmt: skip
    assert "ορθογωνική" in str(lorides(s, t, 1.0, ogkos(s, t)))


def test_ena_orthogonio_kai_kenh_katopsi() -> None:
    s, t = _np([ZONI[0]])
    assert lorides(s, t, 1.0, ogkos(s, t)) == "ένα μόνο ορθογώνιο"
    katheto = np.asarray([(0, 0, 0), (1000, 0, 0), (1000, 0, 3000)], dtype=np.float64)
    assert lorides(katheto, np.asarray([(0, 1, 2)]), 1.0, 1.0) == "η κάτοψη δεν είναι ένα πολύγωνο"


def test_parakampsi_gonias_stin_anafora(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    zoni = next(w for w in f.by_type("IfcWall") if w.Name == "ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1")
    fs = zoni.Representation.Representations[0].Items[0]
    cl = [list(p) for p in fs.Coordinates.CoordList]
    for p in cl:  # ο κάθετος βραχίονας του Γ γίνεται λοξός (μετακίνηση της άκρης του)
        if p[1] == 1000.0:
            p[0] += 300.0
    fs.Coordinates.CoordList = [tuple(p) for p in cl]
    p2 = tmp_path / "loxo.ifc"
    f.write(str(p2))
    a = xorismos(p2, tmp_path / "loxo_ex.ifc")
    assert a.anafora["ana_orofo"]["01"]["mi_eythygramma"] == 1
    assert [g["onoma"] for g in a.anafora["goneies_parakampsi"]] == ["ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1"]


def test_cli_toixoi_elegxos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """#108: η εντολή toixoi-elegxos (πρόταση του PR #156): JSON ανά όροφο, κωδικός 1 πριν, 0 μετά τον χωρισμό."""
    eisodos = ftiaxe(tmp_path)
    assert main(["toixoi-elegxos", str(eisodos)]) == 1
    prin = json.loads(capsys.readouterr().out)
    assert prin["pigi_ifc"]["arxeio"] == eisodos.name and len(prin["pigi_ifc"]["sha256"]) == 64
    assert [(e["onoma"], e["orofos"]) for e in prin["toixoi_me_asyndeta"]] == [("ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1", "01")]
    assert prin["toixoi_me_asyndeta"][0]["kommatia"] >= 2
    assert prin["ana_orofo"]["01"]["me_asyndeta"] == 1
    assert prin["ana_orofo"]["01"]["toixoi"] >= 1
    a = xorismos(eisodos, tmp_path / "neo.ifc")
    assert main(["toixoi-elegxos", str(a.arxeio)]) == 0
    meta = json.loads(capsys.readouterr().out)
    assert meta["toixoi_me_asyndeta"] == [] and meta["ana_orofo"]["01"]["me_asyndeta"] == 0
    assert main(["toixoi-elegxos", str(tmp_path / "den.ifc")]) == 2
    assert "toixoi-elegxos" in capsys.readouterr().err
    keimeno = tmp_path / "keimeno.ifc"
    keimeno.write_text("δεν είναι IFC\n", encoding="utf-8")
    assert main(["toixoi-elegxos", str(keimeno)]) == 2  # όχι 1 («βρέθηκαν»), όχι traceback
    assert "toixoi-elegxos" in capsys.readouterr().err


def test_typoi_sta_meri(tmp_path: Path) -> None:
    from pagonis_bim.toixoi.typoi import onoma_typou, orise_typous

    assert onoma_typou("ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_3") == "Εσωτερικός 10"
    assert onoma_typou("ΤΟΙΧΟΠΟΙΙΑ_ΕΡΚΕΡ_2") == "Έρκερ"
    assert onoma_typou("ΑΛΛΟ_1") is None
    src = ftiaxe(tmp_path / "a.ifc")
    f0 = ifcopenshell.open(str(src))
    for w in f0.by_type("IfcWall"):
        w.Name = "ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1"
    f0.write(str(src))
    xor = tmp_path / "x.ifc"
    xorismos(src, xor)
    ex = tmp_path / "t.ifc"
    d = orise_typous(xor, ex)
    f = ifcopenshell.open(str(ex))
    assert [t.Name for t in f.by_type("IfcWallType")] == ["Εσωτερικός 10"]
    meri = [w for w in f.by_type("IfcWall") if w.Decomposes]
    assert meri and all(w.IsTypedBy[0].RelatingType.Name == "Εσωτερικός 10" for w in meri)
    assert d["typoi"]["Εσωτερικός 10"] == len(meri)
    with pytest.raises(ValueError):
        orise_typous(xor, xor)


def test_aykson_exagogis_monadikos_sta_meri(tmp_path: Path) -> None:
    eisodos = ftiaxe(tmp_path)
    a = xorismos(eisodos, tmp_path / "exodos.ifc")
    f = ifcopenshell.open(str(a.arxeio))
    prin = ifcopenshell.open(str(eisodos))
    megistos = max((uel.get_pset(w, "PGH_C4D") or {}).get("Αύξων_εξαγωγής", 0) for w in prin.by_type("IfcWall"))
    timai = [(uel.get_pset(w, "PGH_C4D") or {}).get("Αύξων_εξαγωγής") for w in f.by_type("IfcWall")]
    timai = [t for t in timai if t is not None]
    assert len(timai) == len(set(timai))  # κανένας διπλός
    zoni = next(w for w in f.by_type("IfcWall") if w.Name == "ΕΣΩΤ_ΤΟΙΧΟΠΟΙΙΕΣ_10_1")
    meri = [m for r in zoni.IsDecomposedBy for m in r.RelatedObjects]
    nea = sorted(uel.get_pset(m, "PGH_C4D")["Αύξων_εξαγωγής"] for m in meri)
    assert nea == [megistos + i for i in range(1, 5)]
    assert all(uel.get_pset(m, "PGH_C4D")["Layer_C4D"] == "Χ" for m in meri)
    b = xorismos(eisodos, tmp_path / "exodos2.ifc")
    assert a.arxeio.read_bytes() == b.arxeio.read_bytes()
