"""ΣΤΗΘ-01 (#343): κάγκελο ή στηθαίο σε κάθε ελεύθερη άκρη πλάκας (συνθετικά IFC σε m ή mm· το IFC μόνο διαβάζεται)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.stithaia import Parametroi, anamenomena, elegxos, elegxos_arxeiou

_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip

# (κλάση, όνομα, κουτί (x0, y0, z0, x1, y1, z1) σε μέτρα, PredefinedType, υλικό)
Stoixeio = tuple[str, str, tuple[float, ...], str | None, str | None]

PLAKA = ("IfcSlab", "ΠΛΑΚΑ ΟΡΟΦΟΥ", (0, 0, 3.0, 10, 8, 3.2), "FLOOR", None)
EXOSTIS = ("IfcSlab", "ΕΞΩΣΤΗΣ Α", (0, -1.5, 3.0, 4, 0, 3.2), None, None)
KAGKELO = ("IfcRailing", "ΚΑΓΚΕΛΟ_1", (0, -1.5, 3.2, 4, -1.45, 4.2), "GUARDRAIL", "ΑΛΟΥΜΙΝΙΟ")
STITHAIO = ("IfcWall", "ΣΤΗΘΑΙΟ_1", (0, -1.5, 3.2, 0.1, 0, 4.1), "PARAPET", None)
KAGKELO_LATHOS = ("IfcRailing", "ΚΑΓΚΕΛΟ_Χ", (20, 5, 18.0, 30, 5.05, 19.0), "GUARDRAIL", "ΥΛΙΚΟ_ΥΔΡΟΡΡΟΗΣ")
TOIXOS_OPSIS = ("IfcWall", "ΤΟΙΧΟΣ", (4, -1.5, 3.0, 4.2, 0, 6.0), None, None)
TOIXOS_YPSOMENOS = ("IfcWall", "ΤΟΙΧΟΣ ΨΗΛΑ", (4, -1.5, 3.23, 4.2, 0, 4.8), None, None)  # βάση 3εκ πάνω απ' την πλάκα
PLAKA_PANO = ("IfcSlab", "ΠΛΑΚΑ ΠΑΝΩ", (0, 0, 3.2, 10, 8, 3.4), "FLOOR", None)  # άγγιγμα στάθμης


def ftiaxe(diadromi: Path, stoixeia: Sequence[Stoixeio], onoma: str = "akres.ifc", monada: str = "METERS") -> Path:
    """Συνθετικό IFC· με `monada="MILLIMETERS"` οι συντεταγμένες γράφονται σε χιλιοστά (ίδια γεωμετρία)."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="STITH")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": monada})
    k = 1000.0 if monada == "MILLIMETERS" else 1.0
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Α ΟΡΟΦΟΣ")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for klasi, onoma_el, (x0, y0, z0, x1, y1, z1), typos, yliko in stoixeia:
        el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_el, predefined_type=typos)
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=np.eye(4), is_si=True)
        simeia = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        if x0 == x1 or y0 == y1:  # επίπεδο στοιχείο (μηδενικό πάχος): δύο τρίγωνα κατακόρυφα
            simeia = [(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)]
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(float(c) * k for c in s) for s in simeia])
        tri = _TRI if len(simeia) == 8 else [(0, 1, 2), (0, 2, 3)]
        fs = f.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=cl, CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in tri]
        )
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        el.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        if yliko is not None:
            m = ifcopenshell.api.material.add_material(f, name=yliko)
            ifcopenshell.api.material.assign_material(f, products=[el], material=m)
    p = diadromi / onoma
    f.write(str(p))
    return p


def _kodikoi(d: dict[str, Any]) -> list[tuple[str, str | None]]:
    return [(e["kodikos"], e["onoma"]) for e in d["evrimata"]]


def _akres(d: dict[str, Any]) -> dict[tuple[float, ...], Any]:
    """Τύπος ανά άκρη, με κλειδί το μέσο της (x, y) — ανεξάρτητο από τη σειρά των πλευρών."""
    return {
        tuple(round((a + b) / 2, 2) for a, b in zip(x["apo_m"], x["eos_m"], strict=True)): x["typos"]
        for x in d["akres"]
    }


def test_kagkelo_stithaio_xoris(tmp_path: Path) -> None:
    d = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO]))))
    assert d["plakes"] == 1 and d["kagkela"] == 1
    # βόρεια άκρη ακουμπά την πλάκα του ορόφου (κλειστή)· νότια κάγκελο, δυτική στηθαίο, ανατολική τίποτα
    assert _akres(d) == {(2.0, -1.5): "kagkelo", (0.0, -0.75): "stithaio", (4.0, -0.75): None}
    assert _kodikoi(d) == [("STITH-XORIS", "ΕΞΩΣΤΗΣ Α")]
    assert d["sfalmata"] == 1 and d["proeidopoiiseis"] == 0


def test_idio_apotelesma_se_xiliosta(tmp_path: Path) -> None:
    """IFC σε mm: ίδιες άκρες (σε m), ίδια ευρήματα με το αρχείο σε m."""
    stoixeia = [PLAKA, EXOSTIS, KAGKELO, STITHAIO, TOIXOS_OPSIS, KAGKELO_LATHOS]
    m = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, stoixeia))))
    mm = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, stoixeia, "akres_mm.ifc", "MILLIMETERS"))))
    assert _akres(mm) == _akres(m) and _kodikoi(mm) == _kodikoi(m) and len(m["akres"]) == len(mm["akres"])
    fi = ifcopenshell.open(str(tmp_path / "akres_mm.ifc"))  # φρουρός: το αρχείο είναι πράγματι σε χιλιοστά
    assert max(abs(c) for pl in fi.by_type("IfcCartesianPointList3D") for c in sum(pl.CoordList, ())) > 1000


def test_toixos_opsis_kleinei_akri(tmp_path: Path) -> None:
    d = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, TOIXOS_OPSIS]))))
    assert (4.0, -0.75) not in _akres(d)
    assert d["evrimata"] == []


def test_yliko_thesi_kai_parapet(tmp_path: Path) -> None:
    xamilos = ("IfcWall", "ΧΑΜΗΛΟΣ", STITHAIO[2], None, None)
    d = elegxos(
        ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, xamilos, TOIXOS_OPSIS, KAGKELO_LATHOS])))
    )
    assert _akres(d)[(0.0, -0.75)] == "stithaio"
    assert _kodikoi(d) == [
        ("STITH-EKTOS", "ΚΑΓΚΕΛΟ_Χ"),
        ("STITH-PARAPET", "ΧΑΜΗΛΟΣ"),
        ("STITH-YLIKO", "ΚΑΓΚΕΛΟ_Χ"),
    ]
    assert d["sfalmata"] == 1 and d["proeidopoiiseis"] == 2


def test_toixos_katou_orofou_den_einai_stithaio(tmp_path: Path) -> None:
    """Τοίχος του κάτω ορόφου κάτω από την ανατολική άκρη: τελειώνει στην πλάκα, δεν είναι στηθαίο της."""
    katw = ("IfcWall", "ΤΟΙΧΟΣ ΚΑΤΩ", (4, -1.5, 0.0, 4.2, 0, 3.0), "PARAPET", None)
    d = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, katw]))))
    assert _akres(d)[(4.0, -0.75)] is None
    assert _kodikoi(d) == [("STITH-XORIS", "ΕΞΩΣΤΗΣ Α")]
    # με μεγαλύτερη ανοχή βάσης (παράμετρος) μετρά ξανά ως στηθαίο
    d = elegxos(ifcopenshell.open(str(tmp_path / "akres.ifc")), Parametroi(anoxi_vasis=3.5))
    assert _akres(d)[(4.0, -0.75)] == "stithaio"


@pytest.mark.parametrize(
    ("onoma", "elegxetai"),
    [("ΔΩΜΑ", True), ("ΔΩΜΑ_Β", True), ("Πλάκα δώματος", True), ("ΔΩΜΑΤΙΟ 2", False), ("δωμάτια", False)],
)
def test_doma_olokliri_lexi(tmp_path: Path, onoma: str, elegxetai: bool) -> None:
    plaka = ("IfcSlab", onoma, (0, -1.5, 3.0, 4, 0, 3.2), None, None)
    d = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, plaka]))))
    assert d["plakes"] == (1 if elegxetai else 0)


def test_kagkelo_allou_ypsous_ektos(tmp_path: Path) -> None:
    """Κάγκελο ακριβώς πάνω από τη νότια άκρη σε κάτοψη αλλά 6 m ψηλότερα (άλλος όροφος): STITH-EKTOS."""
    psilo = ("IfcRailing", "ΚΑΓΚΕΛΟ_Ψ", (0, -1.5, 9.2, 4, -1.45, 10.2), "GUARDRAIL", "ΑΛΟΥΜΙΝΙΟ")
    d = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, TOIXOS_OPSIS, psilo]))))
    assert _kodikoi(d) == [("STITH-EKTOS", "ΚΑΓΚΕΛΟ_Ψ")]
    assert _akres(d)[(2.0, -1.5)] == "kagkelo"


def test_kagkelo_xoris_paxos(tmp_path: Path) -> None:
    epipedo = ("IfcRailing", "ΚΑΓΚΕΛΟ_0", (4.0, -1.5, 3.2, 4.0, 0, 4.2), "GUARDRAIL", "ΑΛΟΥΜΙΝΙΟ")
    d = elegxos(ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, epipedo]))))
    assert _kodikoi(d) == [("STITH-PAXOS", "ΚΑΓΚΕΛΟ_0"), ("STITH-XORIS", "ΕΞΩΣΤΗΣ Α")]
    assert d["kagkela"] == 2


def test_anamenomeno_typos(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, TOIXOS_OPSIS])))
    gid = next(s.GlobalId for s in f.by_type("IfcSlab") if s.Name == "ΕΞΩΣΤΗΣ Α")
    d = elegxos(f, Parametroi(anamenomena={gid: "kagkelo"}))
    # η δυτική άκρη έχει στηθαίο ενώ όλη η πλάκα αναμένεται με κάγκελο
    assert _kodikoi(d) == [("STITH-TYPOS", "ΕΞΩΣΤΗΣ Α")]
    akri = next(x["akri"] for x in d["akres"] if x["typos"] == "stithaio")
    d = elegxos(f, Parametroi(anamenomena={gid: "kagkelo", f"{gid}:{akri}": "stithaio"}))
    assert d["evrimata"] == []


def test_anoxi_vasis_toixou_parametros(tmp_path: Path) -> None:
    """ΑΛΛΑΓΕΣ #369 επόμενο βήμα: anoxi_vasis_toixou (πρώην 0.05) είναι παράμετρος, όχι σταθερά."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, TOIXOS_YPSOMENOS])))
    me_anoxi = elegxos(f, Parametroi(anoxi_vasis_toixou=0.05))
    assert (4.0, -0.75) not in _akres(me_anoxi) and me_anoxi["evrimata"] == []  # η βάση μέσα στην ανοχή: κλείνει
    xoris_anoxi = elegxos(f, Parametroi(anoxi_vasis_toixou=0))
    assert _akres(xoris_anoxi)[(4.0, -0.75)] is None  # εκτός ανοχής: η άκρη μένει ελεύθερη, χωρίς κάγκελο/στηθαίο
    assert ("STITH-XORIS", "ΕΞΩΣΤΗΣ Α") in _kodikoi(xoris_anoxi)


def test_anoxi_ypsous_parametros(tmp_path: Path) -> None:
    """ΑΛΛΑΓΕΣ #369 επόμενο βήμα: anoxi_ypsous (πρώην 1e-3) είναι παράμετρος, όχι σταθερά."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path, [PLAKA_PANO, EXOSTIS, KAGKELO, STITHAIO])))
    me_anoxi = elegxos(f, Parametroi(anoxi_ypsous=1e-3))
    assert (2.0, 0.0) not in _akres(me_anoxi)  # επαφή στάθμης μέσα στην ανοχή: κοινό ύψος, κλείνει
    xoris_anoxi = elegxos(f, Parametroi(anoxi_ypsous=0))
    assert _akres(xoris_anoxi)[(2.0, 0.0)] is None  # καμία ανοχή: δεν θεωρείται πια κοινό ύψος, η άκρη μένει ελεύθερη
    assert ("STITH-XORIS", "ΕΞΩΣΤΗΣ Α") in _kodikoi(xoris_anoxi)


def test_parametroi_kai_anamenomena() -> None:
    assert anamenomena(["A=kagkelo", "B:3=stithaio"]) == {"A": "kagkelo", "B:3": "stithaio"}
    with pytest.raises(ValueError, match="GID"):
        anamenomena(["A3"])
    with pytest.raises(ValueError, match="αναμενόμενος"):
        Parametroi(anamenomena={"A": "tzami"})
    with pytest.raises(ValueError, match="θετικές"):
        Parametroi(zoni=0)
    with pytest.raises(ValueError, match="θετικές"):
        Parametroi(anoxi_vasis=-0.1)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO])
    prin = hashlib.sha256(ifc.read_bytes()).hexdigest()
    anafora = tmp_path / "akres.json"
    assert main(["akres-plakon", str(ifc), "--anafora", str(anafora)]) == 1
    assert "STITH-XORIS" in capsys.readouterr().out
    d = json.loads(anafora.read_text(encoding="utf-8"))
    assert d["pigi_ifc"]["sha256"] == prin == hashlib.sha256(ifc.read_bytes()).hexdigest()
    assert d["parametroi"]["pigi"].startswith("χωρίς πηγή")
    assert d["akres"] == elegxos_arxeiou(ifc)["akres"]  # ίδιο IFC ⇒ ίδιο αποτέλεσμα
    assert main(["akres-plakon", str(ifc), "--anafora", str(anafora)]) == 2  # υπάρχει ήδη
    assert main(["akres-plakon", str(ifc), "--anafora", str(ifc), "--force"]) == 2  # ποτέ πάνω στο IFC
    assert main(["akres-plakon", str(ifc), "--anafora", str(tmp_path / "public" / "a.json")]) == 2
    ok = ftiaxe(tmp_path, [PLAKA, EXOSTIS, KAGKELO, STITHAIO, TOIXOS_OPSIS], "ok.ifc")
    assert main(["akres-plakon", str(ok)]) == 0
    assert main(["akres-plakon", str(tmp_path / "den_yparxei.ifc")]) == 2
