"""ΘΚΕ-04 (ADR-0006): κλειστό κέλυφος και μόνωση κάθε όψης προς τα έξω, σε μικρά συνθετικά IFC."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest
from shapely.geometry import box

from pagonis_bim.cli import main
from pagonis_bim.keluphos.kanonas import ARXEIO, ARXEIO_MD, Parametroi, exagogi, fortose_parametrous
from pagonis_bim.keluphos.tomes import Soma, anoigma, kelyfi, tomi_stereou
from test_keluphos import _mesh, _tri

Kouti = tuple[float, float, float, float, float, float]
# (κλάση, όνομα, κουτιά σε χιλ., predefined type)
St = tuple[str, str, list[Kouti], str | None]

# Δωμάτιο 6,00 × 5,00 (εξωτερικά) με τοίχους 25 εκ. ύψους 2,80· πόρτα στον νότο, παράθυρο στην ανατολή.
# Το δυτικό τμήμα (x < 0) είναι ημιυπαίθριος με χαμηλό στηθαίο και ελεύθερο υποστύλωμα.
VORAS: St = ("IfcWall", "ΤΟΙΧΟΣ_Β", [(0, 4750, 0, 6000, 5000, 2800)], None)
DYSI: St = ("IfcWall", "ΤΟΙΧΟΣ_Δ", [(0, 250, 0, 250, 4750, 2800)], None)
NOTOS: St = (
    "IfcWall",
    "ΤΟΙΧΟΣ_Ν",
    [(0, 0, 0, 2000, 250, 2800), (3000, 0, 0, 6000, 250, 2800), (2000, 0, 2200, 3000, 250, 2800)],
    None,
)
ANATOLI: St = (
    "IfcWall",
    "ΤΟΙΧΟΣ_Α",
    [
        (5750, 250, 0, 6000, 2000, 2800),
        (5750, 3000, 0, 6000, 4750, 2800),
        (5750, 2000, 0, 6000, 3000, 1000),
        (5750, 2000, 2200, 6000, 3000, 2800),
    ],
    None,
)
# η κάσα αφήνει αρμό 3 εκ. σε κάθε πλευρά του ανοίγματος
PORTA: St = ("IfcDoor", "ΠΟΡΤΑ", [(2030, 80, 0, 2970, 150, 2170)], None)
PARATHYRO: St = ("IfcWindow", "ΠΑΡΑΘΥΡΟ", [(5850, 2030, 1000, 5920, 2970, 2170)], None)
TOIXOI = [VORAS, DYSI, NOTOS, ANATOLI, PORTA, PARATHYRO]
MON_V: St = ("IfcCovering", "M_Β", [(-100, 5000, 0, 6100, 5100, 2800)], "INSULATION")
MON_D: St = ("IfcCovering", "M_Δ", [(-100, 0, 0, 0, 5000, 2800)], "INSULATION")
MON_N: St = (
    "IfcCovering",
    "M_Ν",
    [(-100, -100, 0, 2000, 0, 2800), (3000, -100, 0, 6100, 0, 2800), (2000, -100, 2200, 3000, 0, 2800)],
    "INSULATION",
)
MON_A: St = (
    "IfcCovering",
    "M_Α",
    [
        (6000, 0, 0, 6100, 2000, 2800),
        (6000, 3000, 0, 6100, 5000, 2800),
        (6000, 2000, 0, 6100, 3000, 1000),
        (6000, 2000, 2200, 6100, 3000, 2800),
    ],
    "INSULATION",
)
MONOSI = [MON_V, MON_D, MON_N, MON_A]
STITHAIO: St = ("IfcWall", "ΣΤΗΘΑΙΟ", [(-2000, 0, 0, -1850, 5000, 1000)], "PARAPET")
STYLOS: St = ("IfcColumn", "ΣΤΥΛΟΣ", [(-1900, 2300, 0, -1500, 2700, 2800)], None)
XOROS = ("ΔΩΜΑΤΙΟ", (250, 250, 0, 5750, 4750, 2800), False)
IMI = ("ΗΜΙΥΠΑΙΘΡΙΟΣ", (-1850, 0, 0, 0, 5000, 2800), True)


def _strofi(simeia: list[tuple[float, float, float]], moires: float) -> list[tuple[float, float, float]]:
    c, s = math.cos(math.radians(moires)), math.sin(math.radians(moires))
    return [(c * x - s * y, s * x + c * y, z) for x, y, z in simeia]


def ftiaxe(
    fakelos: Path,
    stoixeia: list[St],
    xoroi: list[tuple[str, Kouti, bool]] | None = None,
    moires: float = 0.0,
    ypsos: float = 0.0,
) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KEL")
    monades = ifcopenshell.api.unit.assign_unit(f)  # χιλιοστά
    monades.Units = sorted(monades.Units, key=lambda u: u.id())
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofoi = []
    for i, onoma in enumerate(("Α", "Β")):
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.Elevation = ypsos + 3000.0 * i
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi.append(o)

    def geometria(el: Any, koutia: list[Kouti]) -> None:
        ifcopenshell.api.geometry.edit_object_placement(f, product=el)
        simeia, tri = _mesh(koutia)
        simeia = [(x, y, z + ypsos) for x, y, z in _strofi(simeia, moires)]
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
        fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=tri)
        sr = f.create_entity("IfcShapeRepresentation", soma, "Body", "Tessellation", [fs])
        el.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])

    for klasi, onoma, koutia, typos in stoixeia:
        el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, predefined_type=typos)
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofoi[0])
        geometria(el, koutia)
    for onoma, kouti, ektos in [XOROS, IMI] if xoroi is None else xoroi:
        x = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSpace", name=onoma)
        ifcopenshell.api.aggregate.assign_object(f, products=[x], relating_object=orofoi[0])
        geometria(x, [kouti])
        ps = ifcopenshell.api.pset.add_pset(f, product=x, name="Pset_SpaceCommon")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": ektos})
    p = fakelos / "kel.ifc"
    f.write(str(p))
    return p


def _ev(p: Path, par: Parametroi | None = None, **k: Any) -> list[dict[str, Any]]:
    ev: list[dict[str, Any]] = exagogi(p, par, **k)[0]["evrimata"]
    return ev


def _me(neo: St, lista: list[St]) -> list[St]:
    """Η λίστα με το στοιχείο ίδιου ονόματος αλλαγμένο."""
    assert any(x[1] == neo[1] for x in lista)
    return [neo if x[1] == neo[1] else x for x in lista]


@pytest.mark.parametrize("moires", [0.0, 30.0])
@pytest.mark.parametrize("ypsos", [0.0, -6000.0])
def test_kleisto_kai_monomeno_xoris_evrimata(tmp_path: Path, moires: float, ypsos: float) -> None:
    """Στηθαίο και ελεύθερο υποστύλωμα χωρίς μόνωση, αρμοί κάσας 3 εκ.: κανένα εύρημα, και σε στραμμένο κτίριο."""
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI, STITHAIO, STYLOS], moires=moires, ypsos=ypsos)
    d, js, md = exagogi(p)
    assert d["evrimata"] == []
    assert [o["onoma"] for o in d["orofoi"]] == ["Α"]
    assert any("KEL-XORIS-XOROUS" in a for a in d["anafores"])  # ο όροφος Β δεν έχει χώρους
    assert "Κέλυφος: κλειστό." in md.decode("utf-8")
    assert exagogi(p)[1:] == (js, md)  # ίδιο IFC ⇒ ίδια bytes


@pytest.mark.parametrize(("keno", "evrima"), [(20, False), (29, True)])
def test_keno_anamesa_se_toixous(tmp_path: Path, keno: int, evrima: bool) -> None:
    """Κενό 2,9 εκ. ανάμεσα σε δύο τοίχους: διαρροή στα τρία ύψη, στη σωστή θέση. Κενό 2 εκ.: ανοχή."""
    voras: St = (
        "IfcWall",
        "ΤΟΙΧΟΣ_Β",
        [(0, 4750, 0, 4000, 5000, 2800), (4000 + keno, 4750, 0, 6000, 5000, 2800)],
        None,
    )
    ev = [e for e in _ev(ftiaxe(tmp_path, [*_me(voras, TOIXOI), *MONOSI])) if e["kodikos"] == "KEL-ANOIXTO"]
    assert [e["ypsos_tomis_m"] for e in ev] == ([0.5, 1.2, 1.9] if evrima else [])
    for e in ev:
        assert e["stenotero_m"] == pytest.approx(0.029, abs=0.0015)
        assert e["thesi_m"][:2] == pytest.approx([4.0145, 4.875], abs=0.03)
        assert [x["onoma"] for x in e["xoroi"]] == ["ΔΩΜΑΤΙΟ"]


def test_dyo_anoigmata_kai_keno_mono_xamila(tmp_path: Path) -> None:
    """Πόρτα που λείπει και κενό ως 1,00 μ.: δύο ευρήματα χαμηλά (πρώτα το φαρδύ), ένα πιο ψηλά."""
    voras: St = (
        "IfcWall",
        "ΤΟΙΧΟΣ_Β",
        [(0, 4750, 0, 4000, 5000, 2800), (4100, 4750, 0, 6000, 5000, 2800), (4000, 4750, 1000, 4100, 5000, 2800)],
        None,
    )
    st = [x for x in _me(voras, TOIXOI) if x[1] != "ΠΟΡΤΑ"]
    ev = [e for e in _ev(ftiaxe(tmp_path, [*st, *MONOSI])) if e["kodikos"] == "KEL-ANOIXTO"]
    ana = {y: sorted(e["stenotero_m"] for e in ev if e["ypsos_tomis_m"] == y) for y in (0.5, 1.2, 1.9)}
    assert ana[0.5] == pytest.approx([0.1, 1.0], abs=0.003)
    assert ana[1.2] == ana[1.9] == pytest.approx([1.0], abs=0.003)


def test_monosi_pros_imiypaithrio_poy_leipei(tmp_path: Path) -> None:
    """Ο τοίχος προς τον ημιυπαίθριο θέλει μόνωση σε όλο το ύψος, και πίσω από στηθαίο που τον κρύβει."""
    kleistos_imi: St = (
        "IfcWall",
        "ΣΤΗΘΑΙΟ",
        [(-2000, 0, 0, -1850, 5000, 1000), (-1850, 0, 0, 0, 150, 1000), (-1850, 4850, 0, 0, 5000, 1000)],
        "PARAPET",
    )
    st = [x for x in [*TOIXOI, *MONOSI] if x[1] != "M_Δ"]
    ev = _ev(ftiaxe(tmp_path, [*st, kleistos_imi]))
    assert {e["kodikos"] for e in ev} == {"KEL-MONOSI-LEIPEI"}
    assert min(e["z_m"][0] for e in ev) == 0.0
    assert max(e["z_m"][1] for e in ev) == pytest.approx(2.8)
    for e in ev:
        assert e["x_m"] == pytest.approx([-0.1, 0.0], abs=0.002)
        assert e["y_m"][1] - e["y_m"][0] > 4.6


def test_doko_xoris_monosi(tmp_path: Path) -> None:
    """Λείπει η μόνωση μόνο στη ζώνη του δοκαριού: ένα κουτί στη σωστή θέση."""
    voras: St = ("IfcWall", "ΤΟΙΧΟΣ_Β", [(0, 4750, 0, 6000, 5000, 2300)], None)
    dokos: St = ("IfcBeam", "ΔΟΚΟΣ", [(0, 4750, 2300, 6000, 5000, 3000)], None)
    mon: St = ("IfcCovering", "M_Β", [(-100, 5000, 0, 6100, 5100, 2300)], "INSULATION")
    (e,) = _ev(ftiaxe(tmp_path, [*_me(voras, TOIXOI), dokos, *_me(mon, MONOSI)]))
    assert e["kodikos"] == "KEL-MONOSI-LEIPEI"
    assert e["x_m"] == pytest.approx([0.0, 6.0], abs=0.11)
    assert e["y_m"] == pytest.approx([5.0, 5.1], abs=0.002)
    assert e["z_m"] == pytest.approx([2.3, 2.8])


def test_orfani_kai_peritti_monosi(tmp_path: Path) -> None:
    """Μόνωση στο κενό = σφάλμα· μόνωση σε χαμηλό στηθαίο = προειδοποίηση· κάτω από πλάκα = σωστή."""
    keno: St = ("IfcCovering", "M_ΚΕΝΟ", [(8000, 0, 0, 8100, 2000, 2800)], "INSULATION")
    stith: St = ("IfcCovering", "M_ΣΤΗΘ", [(-2100, 0, 0, -2000, 5000, 1000)], "INSULATION")
    plaka: St = ("IfcSlab", "ΠΛΑΚΑ", [(-2000, 0, 2800, 6000, 5000, 3000)], "FLOOR")
    orofi: St = ("IfcCovering", "M_ΟΡΟΦΗ", [(-1800, 100, 2700, -100, 4900, 2800)], "INSULATION")
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI, STITHAIO, keno, stith, plaka, orofi])
    ev = _ev(p)
    assert {(e["kodikos"], e["onoma"], e["varytita"]) for e in ev} == {
        ("KEL-MONOSI-ORFANI", "M_ΚΕΝΟ", "sfalma"),
        ("KEL-MONOSI-PERITTI", "M_ΣΤΗΘ", "proeidopoiisi"),
    }
    orf = next(e for e in ev if e["onoma"] == "M_ΚΕΝΟ")
    assert (orf["x_m"], orf["y_m"], orf["z_m"]) == ([8.0, 8.1], [0.0, 2.0], [0.0, 2.8])


def test_mesotoixia_den_thelei_monosi(tmp_path: Path) -> None:
    p = ftiaxe(tmp_path, [x for x in [*TOIXOI, *MONOSI] if x[1] != "M_Β"])
    assert {e["kodikos"] for e in _ev(p)} == {"KEL-MONOSI-LEIPEI"}
    assert _ev(p, Parametroi(mesotoixies=((-1.0, 5.0, 7.0, 9.0),))) == []


def test_to_perigramma_diamerismatos_den_einai_xoros(tmp_path: Path) -> None:
    """Το διαμέρισμα πιάνει τοίχους και ημιυπαίθριο: μετρά το δωμάτιό του, είτε το δηλώνει η σύνθεση είτε όχι."""
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI], [XOROS, IMI, ("ΔΙΑΜ", (-1850, 0, 0, 6000, 5000, 2800), False)])
    assert _ev(p) == []
    f = ifcopenshell.open(str(p))
    ana = {s.Name: s for s in f.by_type("IfcSpace")}
    ifcopenshell.api.aggregate.assign_object(
        f, products=[ana["ΔΩΜΑΤΙΟ"], ana["ΗΜΙΥΠΑΙΘΡΙΟΣ"]], relating_object=ana["ΔΙΑΜ"]
    )
    f.write(str(p))
    assert _ev(p) == []
    # χωρίς το δωμάτιο, το περίγραμμα είναι ο μόνος χώρος και ελέγχεται
    assert _ev(ftiaxe(tmp_path, [*TOIXOI, *MONOSI], [IMI, ("ΔΙΑΜ", (-1850, 0, 0, 6000, 5000, 2800), False)]))


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI])
    exodos = tmp_path / "exodos"
    assert main(["kelyfos-kanonas", str(p), str(exodos), "--anatheorisi", "P99"]) == 0
    d = json.loads((exodos / ARXEIO).read_text("utf-8"))
    assert d["pigi_ifc"]["anatheorisi"] == "P99"
    assert (exodos / ARXEIO_MD).is_file() and (exodos / f"{ARXEIO}.sha256").is_file()
    ryth = tmp_path / "r.json"
    ryth.write_text('{"anoxi_kenou_m": 0.0, "armos_koufomatos_m": 0}', "utf-8")
    assert main(["kelyfos-kanonas", str(p), str(exodos), "--rythmiseis", str(ryth), "--orofos", "Α"]) == 1
    assert "Στενότερο σημείο" in (exodos / ARXEIO_MD).read_text("utf-8")  # οι αρμοί της κάσας, χωρίς την προέκταση
    # τίποτα προς έλεγχο δεν είναι «καθαρό»
    assert main(["kelyfos-kanonas", str(p), str(exodos), "--orofos", "Β"]) == 2
    assert main(["kelyfos-kanonas", str(p), str(exodos), "--orofos", "Ω"]) == 2
    assert main(["kelyfos-kanonas", str(p), str(tmp_path / "public")]) == 2
    assert main(["kelyfos-kanonas", str(tmp_path / "den.ifc"), str(exodos)]) == 2
    assert "✗ kelyfos-kanonas" in capsys.readouterr().err


@pytest.mark.parametrize(
    "keimeno",
    [
        '{"agnosto": 1}',
        "[]",
        '{"vima_m": 0}',
        '{"anoxi_kenou_m": -1}',
        '{"anoxi_kenou_m": "x"}',
        '{"ypsi_tomis_m": []}',
        '{"mesotoixies": [[1, 0, 0, 1]]}',
    ],
)
def test_lathos_rythmiseis(tmp_path: Path, keimeno: str) -> None:
    r = tmp_path / "r.json"
    r.write_text(keimeno, "utf-8")
    with pytest.raises(ValueError):
        fortose_parametrous(r)


def test_tomi_me_opi_kai_epikalyptomena_sterea() -> None:
    """Οπή μένει οπή· δύο στερεά του ίδιου στοιχείου που επικαλύπτονται ενώνονται (δεν ακυρώνονται)."""
    exo, mesa = _tri([(0, 0, 0, 3000, 3000, 1000)]), _tri([(1000, 1000, 0, 2000, 2000, 1000)])
    solinas = np.concatenate([exo, mesa])  # ένα στερεό με δύο δακτυλίους: ισοτιμία
    assert tomi_stereou(solinas, 0.5)[0].area == pytest.approx(8.0)
    assert tomi_stereou(solinas, 2.0)[0].is_empty
    s = Soma("S", None, "IfcWall", [_tri([(0, 0, 0, 2000, 1000, 1000)]), _tri([(1000, 0, 0, 3000, 1000, 1000)])])
    assert s.tomi(0.5).area == pytest.approx(3.0)
    assert s.tomi(1.5).is_empty and not s.asafes


def test_anoixto_plegma_den_metra_kai_dilonetai(tmp_path: Path) -> None:
    """Στερεό που του λείπει όψη: η τομή του δηλώνεται αβέβαιη στις αναφορές, δεν περνά σιωπηλά."""
    exo, mesa = _tri([(0, 0, 0, 3000, 3000, 1000)]), _tri([(1000, 1000, 0, 2000, 2000, 1000)])
    n = np.cross(mesa[:, 1] - mesa[:, 0], mesa[:, 2] - mesa[:, 0])
    s = Soma("S", None, "IfcCovering", [np.concatenate([exo, mesa[~((n[:, 0] < 0) & (abs(n[:, 0]) > 0.5))]])])
    assert s.tomi(0.5).area == pytest.approx(9.0)  # ο δακτύλιος δεν κλείνει, άρα δεν ξεχωρίζει οπή
    assert s.asafes
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI])
    f = ifcopenshell.open(str(p))
    fs = next(e for e in f.by_type("IfcCovering") if e.Name == "M_Β").Representation.Representations[0].Items[0]
    fs.CoordIndex = [t for i, t in enumerate(fs.CoordIndex) if i not in (6, 7)]  # λείπει η ανατολική όψη
    f.write(str(p))
    d = exagogi(p)[0]
    assert any("KEL-ANOIXTO-PLEGMA" in a and "M_Β" in a for a in d["anafores"])
    assert "KEL-MONOSI-LEIPEI" in {e["kodikos"] for e in d["evrimata"]}  # αβέβαιη μόνωση δεν μετρά ως μόνωση


def test_anoigma_strammeno() -> None:
    v = np.asarray(_strofi([(0, 0, 0), (1, 0, 0), (1, 0.1, 2), (0, 0.1, 2)], 30.0))
    for topiki in (0.0, 30.0):  # και όταν το placement δεν έχει τη στροφή
        a = anoigma("K", v, topiki)
        assert a.orthogonio().area == pytest.approx(0.1, abs=1e-6)
        assert a.orthogonio(0.036).area == pytest.approx(0.1 * 1.072, abs=1e-6)
    toixos = box(-1, -0.1, 2, 0.2)
    b = anoigma("K", np.asarray([(0, 0, 0), (1, 0.1, 2)]), 0.0)
    assert b.se_olo_to_paxos(toixos, 0.08, 0.22, 0.05).bounds == pytest.approx((-0.05, -0.1, 1.05, 0.2))
    assert b.se_olo_to_paxos(box(5, 5, 6, 6), 0.08, 0.22, 0.05).area == pytest.approx(0.1)


def test_sarosi_ypsous_kleistoy_stereou() -> None:
    """Κεκλιμένο κλειστό πρίσμα σε πολλά ύψη, και εκεί που η τομή πέφτει ακριβώς στο μισό χιλιοστό: δεν χάνεται."""
    s = _tri([(0, 0, 0, 300, 200, 1000)])
    s[:, :, 0] += s[:, :, 2] * 0.7 + 0.1
    s[:, :, 1] += s[:, :, 2] * 0.3
    for z in np.arange(1, 1000) * 0.001:
        g, asafes = tomi_stereou(s, float(z))
        assert g.area == pytest.approx(0.06, abs=0.002) and not asafes, z


def test_keno_mesa_se_ena_stoixeio_monosis(tmp_path: Path) -> None:
    """Η μόνωση ενός στοιχείου διακόπτεται ανάμεσα στο κάτω και στο πάνω άκρο του: ένα εύρημα, στο ύψος του κενού."""
    mon: St = (
        "IfcCovering",
        "M_Β",
        [(-100, 5000, 0, 6100, 5100, 1100), (-100, 5000, 1300, 6100, 5100, 2800)],
        "INSULATION",
    )
    (e,) = _ev(ftiaxe(tmp_path, [*TOIXOI, *_me(mon, MONOSI)]))
    assert (e["kodikos"], e["z_m"]) == ("KEL-MONOSI-LEIPEI", [1.1, 1.3])


def _xamilo(ypsos: int, plevra: int = 4000) -> list[St]:
    """Τετράγωνο δωμάτιο με τοίχους 25 εκ. ύψους ``ypsos``, χωρίς μόνωση."""
    p = plevra
    return [
        ("IfcWall", "N", [(0, 0, 0, p, 250, ypsos)], None),
        ("IfcWall", "B", [(0, p - 250, 0, p, p, ypsos)], None),
        ("IfcWall", "D", [(0, 250, 0, 250, p - 250, ypsos)], None),
        ("IfcWall", "A", [(p - 250, 250, 0, p, p - 250, ypsos)], None),
    ]


@pytest.mark.parametrize("ypsos", [1400, 1800])
def test_xamiloi_xoroi_elegxontai(tmp_path: Path, ypsos: int) -> None:
    """Χώροι χαμηλότεροι από την ψηλότερη τομή (1,90): η μόνωση ελέγχεται, δεν περνά σιωπηλά."""
    p = ftiaxe(tmp_path, _xamilo(ypsos), [("X", (250, 250, 0, 3750, 3750, ypsos), False)])
    d = exagogi(p)[0]
    assert len([e for e in d["evrimata"] if e["kodikos"] == "KEL-MONOSI-LEIPEI"]) == 4
    assert d["den_elegxthikan"] == []


def test_xamilos_xoros_dipla_se_psilo(tmp_path: Path) -> None:
    """Ένας χαμηλός χώρος σε όροφο με κανονικούς δεν χάνεται από το κλειστό περίγραμμα."""
    dyt: list[St] = [
        ("IfcWall", "XN", [(8000, 0, 0, 12000, 250, 1800)], None),
        ("IfcWall", "XB", [(8000, 3750, 0, 12000, 4000, 1800)], None),
        ("IfcWall", "XD", [(8000, 250, 0, 8250, 3750, 1800)], None),
        ("IfcWall", "XA", [(11750, 250, 0, 12000, 3750, 1800)], None),
    ]
    xoroi = [XOROS, IMI, ("ΧΑΜΗΛΟΣ", (8250, 250, 0, 11750, 3750, 1800), False)]
    ev = _ev(ftiaxe(tmp_path, [*TOIXOI, *MONOSI, *dyt], xoroi))
    assert {e["kodikos"] for e in ev} == {"KEL-MONOSI-LEIPEI"} and len(ev) == 4
    assert min(e["x_m"][0] for e in ev) == pytest.approx(7.9, abs=0.002)


def test_keno_kleisto_perigramma_den_einai_katharo(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Χώρος κάτω από το ελάχιστο εμβαδό: η μόνωση δεν μπορεί να ελεγχθεί, άρα κωδικός 2 και αναφορά."""
    p = ftiaxe(tmp_path, _xamilo(2800, 1000), [("X", (250, 250, 0, 750, 750, 2800), False)])
    d = exagogi(p)[0]
    assert d["den_elegxthikan"] == ["Α"]
    assert any("KEL-XORIS-PERIGRAMMA" in a for a in d["anafores"])
    assert main(["kelyfos-kanonas", str(p), str(tmp_path / "ex")]) == 2
    assert "KEL-XORIS-PERIGRAMMA" in capsys.readouterr().err
    d = exagogi(p, Parametroi(elaxisto_emvado_klistou_m2=0.1))[0]
    assert d["den_elegxthikan"] == [] and "KEL-MONOSI-LEIPEI" in {e["kodikos"] for e in d["evrimata"]}


def test_orofos_pou_zitithike_kai_den_elegxthike(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p, ex = str(ftiaxe(tmp_path, [*TOIXOI, *MONOSI])), tmp_path / "ex"
    assert main(["kelyfos-kanonas", p, str(ex), "--orofos", "Α", "--orofos", "Β"]) == 2
    assert "KEL-XORIS-XOROUS" in capsys.readouterr().err
    d = json.loads((ex / ARXEIO).read_text("utf-8"))  # η αναφορά γράφεται για ό,τι ελέγχθηκε
    assert d["den_elegxthikan"] == ["Β"] and [o["onoma"] for o in d["orofoi"]] == ["Α"]
    assert "Δεν ελέγχθηκαν" in (ex / ARXEIO_MD).read_text("utf-8")
    # χωρίς --orofos, όροφος χωρίς χώρους είναι μόνο αναφορά
    assert main(["kelyfos-kanonas", p, str(ex)]) == 0
    assert "KEL-XORIS-XOROUS" in capsys.readouterr().err


def _anoigma_ifc(f: Any, se: Any, kouti: Kouti) -> None:
    """Οπή (IfcOpeningElement) με σχήμα κουτί, στο στοιχείο ``se``."""
    a = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement")
    ifcopenshell.api.geometry.edit_object_placement(f, product=a)
    a.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[_soma(f, [[kouti]])])
    ifcopenshell.api.feature.add_feature(f, feature=a, element=se)


def _soma(f: Any, items: list[list[Kouti]]) -> Any:
    ctx = next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body")
    fs = []
    for koutia in items:
        simeia, tri = _mesh(koutia)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, x)) for x in simeia])
        fs.append(f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=tri))
    return f.create_entity("IfcShapeRepresentation", ctx, "Body", "Tessellation", fs)


def test_anoigma_toy_gonea_kovei_to_meros(tmp_path: Path) -> None:
    """Τοίχος που αναλύεται σε μέρη, με το άνοιγμα δηλωμένο στον γονέα: η οπή υπάρχει και στο μέρος."""
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI])
    f = ifcopenshell.open(str(p))
    toixos = next(e for e in f.by_type("IfcWall") if e.Name == "ΤΟΙΧΟΣ_Β")
    meros = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingElementPart", name="ΠΥΡΗΝΑΣ")
    ifcopenshell.api.geometry.edit_object_placement(f, product=meros)
    meros.Representation, toixos.Representation = toixos.Representation, None
    ifcopenshell.api.aggregate.assign_object(f, products=[meros], relating_object=toixos)
    f.write(str(p))
    assert _ev(p) == []
    _anoigma_ifc(f, toixos, (2000, 4000, 0, 3000, 6000, 2200))
    f.write(str(p))
    ev = [e for e in _ev(p) if e["kodikos"] == "KEL-ANOIXTO"]
    assert [e["stenotero_m"] for e in ev] == pytest.approx([1.0] * 3, abs=0.003)


def test_epikalyptomena_antikeimena_me_anoigma(tmp_path: Path) -> None:
    """Τοίχος με δύο στερεά που επικαλύπτονται και μια οπή: από τον πυρήνα γεωμετρίας βγαίνουν ένα πλέγμα, αλλά η
    επικάλυψη δεν γίνεται κενό."""
    p = ftiaxe(tmp_path, [*TOIXOI, *MONOSI])
    f = ifcopenshell.open(str(p))
    toixos = next(e for e in f.by_type("IfcWall") if e.Name == "ΤΟΙΧΟΣ_Β")
    dyo: list[list[Kouti]] = [[(0, 4750, 0, 4000, 5000, 2800)], [(3000, 4750, 0, 6000, 5000, 2800)]]
    toixos.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[_soma(f, dyo)])
    _anoigma_ifc(f, toixos, (1000, 4000, 2300, 1500, 6000, 2500))
    f.write(str(p))
    assert _ev(p) == []


def test_kelyfi_plegmatos() -> None:
    """Χωριστά κελύφη = χωριστά στερεά· κέλυφος με αντίθετη φορά μέσα σε άλλο = κοιλότητα· ανοιχτά = ένα πλέγμα."""

    def enwse(*koutia: Kouti) -> tuple[Any, Any]:
        simeia, tri = _mesh(list(koutia))
        return np.asarray(simeia) / 1000, np.asarray(tri) - 1

    v, t = enwse((0, 0, 0, 2000, 1000, 1000), (1000, 0, 0, 3000, 1000, 1000))
    assert Soma("S", None, "IfcWall", kelyfi(v, t)).tomi(0.5).area == pytest.approx(3.0)
    v, t = enwse((0, 0, 0, 3000, 3000, 3000), (1000, 1000, 1000, 2000, 2000, 2000), (5000, 0, 0, 6000, 1000, 3000))
    t[12:24] = t[12:24, ::-1]
    s = Soma("S", None, "IfcWall", kelyfi(v, t))
    assert len(s.sterea) == 2 and s.tomi(1.5).area == pytest.approx(9.0)
    assert len(kelyfi(v, t[[i for i in range(len(t)) if i not in (0, 13, 26)]])) == 1
    assert len(kelyfi(v[t].reshape(-1, 3), np.arange(3 * len(t)).reshape(-1, 3))) == 1  # χωρίς κοινές κορυφές


def test_keklimeni_kato_pareia_dokou(tmp_path: Path) -> None:
    """Η τομή της κεκλιμένης κάτω παρειάς ενός δοκαριού δεν είναι όψη τοίχου· από ποια κλίση και πάνω, παράμετρος."""
    voras: St = ("IfcWall", "ΤΟΙΧΟΣ_Β", [(0, 4750, 0, 6000, 5000, 2300)], None)
    dokos: St = ("IfcBeam", "ΔΟΚΟΣ", [(0, 4750, 2300, 6000, 5400, 3000)], None)
    mon: St = ("IfcCovering", "M_Β", [(-100, 5000, 0, 6100, 5100, 2300)], "INSULATION")
    p = ftiaxe(tmp_path, [*_me(voras, TOIXOI), dokos, *_me(mon, MONOSI)])
    f = ifcopenshell.open(str(p))
    k = f.by_type("IfcBeam")[0].Representation.Representations[0].Items[0].Coordinates
    # από (y 4750, z 2300) ως (y 5400, z 2700): κλίση 32° από το οριζόντιο
    k.CoordList = [(x, y, 2700.0 if (y, z) == (5400.0, 2300.0) else z) for x, y, z in k.CoordList]
    f.write(str(p))
    assert _ev(p) == []
    assert {e["kodikos"] for e in _ev(p, Parametroi(megisti_klisi_opsis_moires=70.0))} == {"KEL-MONOSI-LEIPEI"}
    with pytest.raises(ValueError, match="megisti_klisi"):
        Parametroi(megisti_klisi_opsis_moires=90.0).elegxos()


@pytest.mark.parametrize(
    ("koufoma", "mon", "z"),
    [
        # παράθυρο 8 εκ. έξω από το πρόσωπο: λείπει η μόνωση στην ποδιά · στο πρέκι
        (("IfcWindow", "ΠΑΡΑΘΥΡΟ", [(5850, 2030, 1000, 6080, 2970, 2170)], None), "M_Α_ΠΟΔΙΑ", [0.0, 1.0]),
        (("IfcWindow", "ΠΑΡΑΘΥΡΟ", [(5850, 2030, 1000, 6080, 2970, 2170)], None), "M_Α_ΠΡΕΚΙ", [2.2, 2.8]),
        # πόρτα 6 εκ. έξω από το πρόσωπο: λείπει στο πρέκι
        (("IfcDoor", "ΠΟΡΤΑ", [(2030, -60, 0, 2970, 150, 2170)], None), "M_Ν_ΠΡΕΚΙ", [2.2, 2.8]),
    ],
)
def test_koufoma_pou_proexei_den_kryvei_ti_monosi(tmp_path: Path, koufoma: St, mon: str, z: list[float]) -> None:
    """Το κούφωμα που εξέχει από τον τοίχο κρύβει την όψη μόνο στο δικό του ύψος."""
    leipei = {
        "M_Α_ΠΟΔΙΑ": (6000, 2000, 0, 6100, 3000, 1000),
        "M_Α_ΠΡΕΚΙ": (6000, 2000, 2200, 6100, 3000, 2800),
        "M_Ν_ΠΡΕΚΙ": (2000, -100, 2200, 3000, 0, 2800),
    }[mon]
    st = _me(koufoma, [*TOIXOI, *MONOSI])
    assert _ev(ftiaxe(tmp_path, st)) == []
    st = [(k, o, [x for x in kk if x != leipei], t) for k, o, kk, t in st]
    (e,) = _ev(ftiaxe(tmp_path, st))
    assert e["kodikos"] == "KEL-MONOSI-LEIPEI" and e["z_m"] == pytest.approx(z, abs=0.035)  # ζώνες ως elaxisto_ypsos_m


def _allakse(p: Path, allagi: Any) -> Path:
    f = ifcopenshell.open(str(p))
    allagi(f)
    f.write(str(p))
    return p


def test_orofos_xoris_stathmi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Όροφος με Elevation = None: κωδικός 2, δεν παραλείπεται σιωπηλά, και το όνομά του είναι γνωστό."""

    def allagi(f: Any) -> None:
        next(o for o in f.by_type("IfcBuildingStorey") if o.Name == "Β").Elevation = None

    p, ex = str(_allakse(ftiaxe(tmp_path, [*TOIXOI, *MONOSI]), allagi)), str(tmp_path / "ex")
    assert main(["kelyfos-kanonas", p, ex]) == 2
    assert "KEL-XORIS-STATHMI" in capsys.readouterr().err
    d = json.loads((tmp_path / "ex" / ARXEIO).read_text("utf-8"))
    assert d["den_elegxthikan"] == ["Β"] and [o["onoma"] for o in d["orofoi"]] == ["Α"]
    assert main(["kelyfos-kanonas", p, ex, "--orofos", "Α"]) == 0
    assert main(["kelyfos-kanonas", p, ex, "--orofos", "Β"]) == 2
    assert "KEL-XORIS-STATHMI" in capsys.readouterr().err


def test_ypsos_xoris_kanena_empodio(tmp_path: Path) -> None:
    """Τοίχοι 1,40 γύρω από χώρο 2,80: στο 1,90 δεν υπάρχει τίποτα. Εύρημα, και ο επόμενος όροφος ελέγχεται."""
    xoros = (250, 250, 0, 3750, 3750, 2800)
    pano: list[St] = [(k, f"{o}2", [(*x[:2], 3000, *x[3:5], 5800) for x in kk], t) for k, o, kk, t in _xamilo(2800)]
    p = ftiaxe(
        tmp_path, [*_xamilo(1400), *pano], [("X", xoros, False), ("Y", (*xoros[:2], 3000, 3750, 3750, 5800), False)]
    )
    d, _, md = exagogi(p)
    assert [o["onoma"] for o in d["orofoi"]] == ["Α", "Β"]
    ev = [e for e in d["evrimata"] if e["kodikos"] == "KEL-ANOIXTO"]
    assert [(e["orofos"], e["ypsos_tomis_m"], e["stenotero_m"]) for e in ev] == [("Α", 1.9, None)]
    assert ev[0]["xoroi"][0]["onoma"] == "X" and "κανένα εμπόδιο" in ev[0]["keimeno"]
    assert "| 1.90 |" in md.decode("utf-8")


P_YALOPETASMA: St = (
    "IfcCurtainWall",
    "ΥΑΛΟΠΕΤΑΣΜΑ",
    [(0, 0, 0, 100, 5000, 2800), (5900, 0, 0, 6000, 5000, 2800), (100, 4900, 0, 5900, 5000, 2800)],
    None,
)


@pytest.mark.parametrize("moires", [0.0, 30.0])
def test_mi_orthogonio_koufoma(tmp_path: Path, moires: float) -> None:
    """Υαλοπέτασμα σε σχήμα Π: κλείνει μόνο εκεί που υπάρχει, όχι όλο το ορθογώνιό του."""
    xoros = [("X", (100, 0, 0, 5900, 4900, 2800), False)]
    d = exagogi(ftiaxe(tmp_path, [P_YALOPETASMA], xoros, moires=moires))[0]
    ev = [e for e in d["evrimata"] if e["kodikos"] == "KEL-ANOIXTO"]
    assert [e["stenotero_m"] for e in ev] == pytest.approx(
        [5.8] * 3, abs=0.1
    )  # το αποτύπωμα μεγαλώνει ολόγυρα κατά τον αρμό
    assert any("KEL-KOUFOMA-SXHMA" in a for a in d["anafores"])
    notos: St = ("IfcWall", "ΤΟΙΧΟΣ_Ν", [(0, -250, 0, 6000, 0, 2800)], None)
    mon: St = ("IfcCovering", "M_Ν", [(-100, -350, 0, 6100, -250, 2800)], "INSULATION")
    akres: St = ("IfcCovering", "M_ΑΚ", [(-100, -250, 0, 0, 0, 2800), (6000, -250, 0, 6100, 0, 2800)], "INSULATION")
    assert _ev(ftiaxe(tmp_path, [P_YALOPETASMA, notos, mon, akres], xoros, moires=moires)) == []


def test_dokos_pano_apo_yalopetasma_pou_proexei(tmp_path: Path) -> None:
    """Και το μη ορθογώνιο κούφωμα κρύβει ό,τι είναι πίσω του μόνο στο δικό του ύψος."""
    yalo: St = ("IfcCurtainWall", "Y", [(k[0], k[1], 0, k[3], k[4], 2300) for k in P_YALOPETASMA[2]], None)
    dokos: St = ("IfcBeam", "ΔΟΚΟΣ", [(80, 4670, 2300, 5920, 4920, 2800)], None)
    notos: St = ("IfcWall", "ΤΟΙΧΟΣ_Ν", [(0, -250, 0, 6000, 0, 2800)], None)
    ev = _ev(ftiaxe(tmp_path, [yalo, dokos, notos], [("X", (100, 0, 0, 5900, 4670, 2800), False)]))
    assert any(e["kodikos"] == "KEL-MONOSI-LEIPEI" and e["y_m"] == pytest.approx([4.92, 5.02], abs=0.01) for e in ev)


@pytest.mark.parametrize("ektos", [False, True])
def test_xoros_xoris_geometria(tmp_path: Path, capsys: pytest.CaptureFixture[str], ektos: bool) -> None:
    """Χώρος του ορόφου χωρίς γεωμετρία: κωδικός 2, και το Markdown δεν λέει σκέτο «κανένα εύρημα»."""

    def allagi(f: Any) -> None:
        next(x for x in f.by_type("IfcSpace") if x.Name == "ΤΥΦΛΟΣ").Representation = None

    xoroi = [XOROS, IMI, ("ΤΥΦΛΟΣ", (8000, 0, 0, 9000, 1000, 2800), ektos)]
    p = _allakse(ftiaxe(tmp_path, [*TOIXOI, *MONOSI], xoroi), allagi)
    assert main(["kelyfos-kanonas", str(p), str(tmp_path / "ex")]) == 2
    assert "ΤΥΦΛΟΣ" in capsys.readouterr().err
    d, _, md = exagogi(p)
    assert d["den_elegxthikan"] == ["Α"]
    assert d["orofoi"][0]["xoroi_xoris_elegxo"] == [{"onoma": "ΤΥΦΛΟΣ", "aitia": "χωρίς γεωμετρία"}]
    keimeno = md.decode("utf-8")
    assert "Μόνωση: κανένα εύρημα." not in keimeno and "Κέλυφος: κλειστό." not in keimeno
    assert keimeno.count("δεν ελέγχθηκαν: ΤΥΦΛΟΣ (χωρίς γεωμετρία)") == 2


def test_mikros_xoros_xoris_perigramma_sto_markdown(tmp_path: Path) -> None:
    """Χώρος κάτω από το ελάχιστο εμβαδό δίπλα σε κανονικό: κωδικός 0, αλλά η αναφορά λέει ότι δεν ελέγχθηκε."""
    mikro: list[St] = [
        ("IfcWall", "m", [(8000, 0, 0, 9000, 250, 2800), (8000, 750, 0, 9000, 1000, 2800)], None),
        ("IfcWall", "n", [(8000, 250, 0, 8250, 750, 2800), (8750, 250, 0, 9000, 750, 2800)], None),
    ]
    xoroi = [XOROS, IMI, ("ΦΡΕΑΤΙΟ", (8250, 250, 0, 8750, 750, 2800), False)]
    d, _, md = exagogi(ftiaxe(tmp_path, [*TOIXOI, *MONOSI, *mikro], xoroi))
    assert d["evrimata"] == [] and d["den_elegxthikan"] == []
    assert "δεν ελέγχθηκαν: ΦΡΕΑΤΙΟ (χωρίς κλειστό περίγραμμα)" in md.decode("utf-8")
    assert "Μόνωση: κανένα εύρημα." not in md.decode("utf-8")
    assert "Κέλυφος: κλειστό." in md.decode("utf-8")


def test_perigramma_pou_den_kalyptetai_olo(tmp_path: Path) -> None:
    """Διαμέρισμα που το 63 % του είναι δωμάτιο με IfcSpace: δεν μετρά ως χώρος, και το υπόλοιπο γράφεται."""
    xoroi = [("ΔΩΜΑΤΙΟ", (250, 250, 0, 3750, 4750, 2800), False), IMI, ("ΔΙΑΜ", XOROS[1], False)]
    d, _, md = exagogi(ftiaxe(tmp_path, [*TOIXOI, *MONOSI], xoroi))
    (a,) = [a for a in d["anafores"] if "KEL-PERIGRAMMA-XOROU" in a]
    assert "ΔΙΑΜ" in a and "9.00 m²" in a and "x 3.750 … 5.750" in a
    assert "ΔΙΑΜ (ακάλυπτο κομμάτι 9.00 m²)" in md.decode("utf-8")
    # καλυμμένο ολόκληρο, εκτός από τοίχους και ημιυπαίθριο: αναφέρεται χωρίς ακάλυπτο κομμάτι
    xoroi = [XOROS, IMI, ("ΔΙΑΜ", (-1850, 0, 0, 6000, 5000, 2800), False)]
    d = exagogi(ftiaxe(tmp_path, [*TOIXOI, *MONOSI], xoroi))[0]
    assert ["0.00 m²" in a for a in d["anafores"] if "KEL-PERIGRAMMA-XOROU" in a] == [True]
    assert d["orofoi"][0]["xoroi_xoris_elegxo"] == []
