"""Είσοδοι ελέγχου ΝΟΚ από IFC χωρίς PGH_C4D (ifc_se_nok_eisodoi.py 1.1): όροφος, layer και ομάδα από το ίδιο το IFC.

Όλα τα μοντέλα είναι συνθετικά κουτιά που φτιάχνονται εδώ· καμία γεωμετρία έργου."""

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.layer
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.unit
import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "vendor" / "claude_bim" / "ifc_se_nok_eisodoi.py"


@pytest.fixture(scope="module")
def nok() -> ModuleType:
    spec = importlib.util.spec_from_file_location(SCRIPT.stem, SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Montelo:
    """Μικρό IFC σε χιλιοστά, με ορόφους ανά 3 μ. από το −3,00· το z των κουτιών από τη στάθμη του ορόφου."""

    def __init__(self, orofoi: tuple[int, ...] = (0, 1)) -> None:
        self.f = ifcopenshell.api.project.create_file(version="IFC4X3")
        self._neo("IfcProject", "ΔΟΚΙΜΗ")
        ifcopenshell.api.unit.assign_unit(self.f, length={"is_metric": True, "raw": "MILLIMETERS"})
        ctx = ifcopenshell.api.context.add_context(self.f, context_type="Model")
        self.body = ifcopenshell.api.context.add_context(
            self.f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx
        )
        self.orofoi = {n: self._neo("IfcBuildingStorey", f"{n:02d}") for n in orofoi}
        for n, st in self.orofoi.items():
            st.Elevation = -3000.0 + n * 3000.0

    def _neo(self, klasi: str, onoma: str) -> Any:
        return ifcopenshell.api.root.create_entity(self.f, ifc_class=klasi, name=onoma)

    def _kouti(self, d: tuple[float, float, float], trigona: bool) -> Any:
        f, (dx, dy, dz) = self.f, d
        if trigona:
            pts = [(x, y, z) for z in (0.0, dz) for x, y in ((0.0, 0.0), (dx, 0.0), (dx, dy), (0.0, dy))]
            T = [(1, 3, 2), (1, 4, 3), (5, 6, 7), (5, 7, 8), (1, 2, 6), (1, 6, 5)]
            T += [(2, 3, 7), (2, 7, 6), (3, 4, 8), (3, 8, 7), (4, 1, 5), (4, 5, 8)]
            item = f.createIfcTriangulatedFaceSet(f.createIfcCartesianPointList3D(pts), None, True, T)
            return f.createIfcShapeRepresentation(self.body, "Body", "Tessellation", [item])
        kentro = f.createIfcAxis2Placement2D(f.createIfcCartesianPoint((dx / 2, dy / 2)))
        profil = f.createIfcRectangleProfileDef("AREA", None, kentro, dx, dy)
        item = f.createIfcExtrudedAreaSolid(profil, None, f.createIfcDirection((0.0, 0.0, 1.0)), dz)
        return f.createIfcShapeRepresentation(self.body, "Body", "SweptSolid", [item])

    def stoixeio(
        self,
        klasi: str,
        onoma: str,
        orofos: int,
        thesi: tuple[float, float, float],
        d: tuple[float, float, float],
        layer: str | None = None,
        trigona: bool = True,
    ) -> Any:
        el = self._neo(klasi, onoma)
        ifcopenshell.api.spatial.assign_container(self.f, products=[el], relating_structure=self.orofoi[orofos])
        M = np.eye(4)
        M[:3, 3] = (thesi[0], thesi[1], thesi[2] + self.orofoi[orofos].Elevation)
        ifcopenshell.api.geometry.edit_object_placement(self.f, product=el, matrix=M, is_si=False)
        rep = self._kouti(d, trigona)
        ifcopenshell.api.geometry.assign_representation(self.f, product=el, representation=rep)
        if layer:
            la = ifcopenshell.api.layer.add_layer(self.f, name=layer)
            ifcopenshell.api.layer.assign_layer(self.f, items=[rep], layer=la)
        return el

    def grapse(self, p: Path) -> str:
        self.f.write(str(p))
        return str(p)


TOIXOS = (4000.0, 250.0, 3000.0)
PLAKA = (4000.0, 4000.0, 150.0)


def _vasi(trigona: bool = True) -> Montelo:
    m = Montelo()
    for n in (0, 1):
        m.stoixeio("IfcWall", f"ΤΟΙΧΟΣ_{n}", n, (0, 0, 0), TOIXOS, trigona=trigona)
        m.stoixeio("IfcSlab", f"ΠΛΑΚΑ_{n}", n, (0, 0, -150), PLAKA, trigona=trigona)
    return m


def _diadromes(nok: ModuleType, m: Montelo, p: Path) -> dict[str, tuple[str, str]]:
    _, E = nok.load(m.grapse(p))
    return {e["path"].split("/")[-1]: (e["ly"], e["path"]) for e in E}


def test_layer_kai_diadromi_apo_klasi(nok, tmp_path):
    """Χωρίς PGH_C4D και layer: κλάση, όνομα, σύνολο και σύστημα δίνουν ό,τι διαβάζει το nok_fylla.py."""
    m = _vasi()
    k = (300.0, 300.0, 3000.0)
    m.stoixeio("IfcColumn", "ΚΟΛΩΝΑ", 1, (0, 0, 0), k)
    m.stoixeio("IfcWall", "ΤΟΙΧΕΙΟ_1", 1, (0, 0, 0), k)
    feron = m.stoixeio("IfcWall", "ΦΕΡΩΝ_ΤΟΙΧΟΣ", 1, (0, 0, 0), k)
    ps = ifcopenshell.api.pset.add_pset(m.f, product=feron, name="Pset_WallCommon")
    ifcopenshell.api.pset.edit_pset(m.f, pset=ps, properties={"LoadBearing": True})
    m.stoixeio("IfcBeam", "ΔΟΚΑΡΙ", 1, (0, 0, 2500), k)
    m.stoixeio("IfcBeam", "ΠΡΕΚΙ_1", 1, (0, 0, 2200), k)
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΨΗΛΑ", 1, (0, 0, 2300), PLAKA)
    m.stoixeio("IfcFurniture", "ΤΡΑΠΕΖΙ", 1, (0, 0, 0), k)
    m.stoixeio("IfcPipeSegment", "ΣΩΛΗΝΑΣ", 1, (0, 0, 0), k)
    omvria = m.stoixeio("IfcPipeSegment", "ΚΑΤΑΚΟΡΥΦΗ 1/2", 1, (0, 0, 0), k)
    sys_ = m._neo("IfcDistributionSystem", "ΟΜΒΡΙΑ")
    sys_.PredefinedType = "RAINWATER"
    ifcopenshell.api.group.assign_group(m.f, products=[omvria], group=sys_)
    parathyro = m._neo("IfcWindow", "ΠΑΡΑΘΥΡΟ")
    ifcopenshell.api.spatial.assign_container(m.f, products=[parathyro], relating_structure=m.orofoi[1])
    telaro = m.stoixeio("IfcMember", "ΤΕΛΑΡΟ", 1, (0, 0, 900), k)
    ifcopenshell.api.aggregate.assign_object(m.f, products=[telaro], relating_object=parathyro)

    d = _diadromes(nok, m, tmp_path / "a.ifc")
    assert d["ΤΟΙΧΟΣ_0"] == ("ΤΟΙΧΟΠΟΙΙΕΣ", "ΙΣΟΓΕΙΟ/ΤΟΙΧΟΠΟΙΙΕΣ/ΤΟΙΧΟΣ_0")
    assert d["ΠΛΑΚΑ_1"] == ("ΦΕΡΩΝ", "ΟΡΟΦΟΣ_1/ΠΛΑΚΕΣ/ΠΛΑΚΑ_1")
    assert d["ΠΛΑΚΑ_ΨΗΛΑ"] == ("ΦΕΡΩΝ", "ΟΡΟΦΟΣ_1/ΠΛΑΚΕΣ/ΣΤΕΓΑΣΤΡΟ/ΠΛΑΚΑ_ΨΗΛΑ")
    assert d["ΚΟΛΩΝΑ"] == ("ΦΕΡΩΝ", "ΟΡΟΦΟΣ_1/ΚΟΛΩΝΕΣ/ΚΟΛΩΝΑ")
    assert d["ΤΟΙΧΕΙΟ_1"] == ("ΦΕΡΩΝ", "ΟΡΟΦΟΣ_1/ΤΟΙΧΕΙΑ/ΤΟΙΧΕΙΟ_1")
    assert d["ΦΕΡΩΝ_ΤΟΙΧΟΣ"][1] == "ΟΡΟΦΟΣ_1/ΤΟΙΧΕΙΑ/ΦΕΡΩΝ_ΤΟΙΧΟΣ"
    assert d["ΔΟΚΑΡΙ"][1] == "ΟΡΟΦΟΣ_1/ΔΟΚΑΡΙΑ/ΔΟΚΑΡΙ"
    assert d["ΠΡΕΚΙ_1"][0] == "ΣΕΝΑΖ_ΠΡΕΚΙΑ"
    assert d["ΤΡΑΠΕΖΙ"][0] == "ΕΠΙΠΛΩΣΗ"
    assert d["ΣΩΛΗΝΑΣ"][0] == "ΔΙΚΤΥΑ"
    assert d["ΚΑΤΑΚΟΡΥΦΗ 1-2"][0] == "ΥΔΡΟΡΡΟΕΣ"  # η «/» του ονόματος δεν σπάει τη διαδρομή
    assert d["ΤΕΛΑΡΟ"][0] == "ΚΟΥΦΩΜΑΤΑ"


def test_presentation_layer_kai_skip(nok, tmp_path):
    """Γνωστό layer του IFC υπερισχύει της κλάσης, άγνωστο όχι· έπιπλα, δίκτυα, θερμοπρόσοψη εκτός κάτοψης."""
    m = _vasi()
    d = (500.0, 500.0, 500.0)
    m.stoixeio("IfcCovering", "ΠΛΑΚΑΚΙ_ΕΞΩΣΤΗ", 1, (0, 0, 0), d, layer="ΔΑΠΕΔΑ")
    m.stoixeio("IfcCovering", "ΚΟΡΔΟΝΙ_1", 1, (0, 0, 0), d, layer="ΕΞΩΣΤΕΣ")
    m.stoixeio("IfcWall", "ΞΕΝΟ", 1, (0, 0, 0), d, layer="A-WALL")
    m.stoixeio("IfcCovering", "ΜΟΝΩΣΗ", 1, (0, 0, 0), d, layer="ΘΕΡΜΟΠΡΟΣΟΨΗ")
    m.stoixeio("IfcFurniture", "ΚΑΡΕΚΛΑ", 1, (0, 0, 0), d, layer="ΔΑΠΕΔΑ")
    m.stoixeio("IfcPipeSegment", "ΣΩΛΗΝΑΣ", 1, (0, 0, 0), d)
    p = tmp_path / "a.ifc"
    e = _diadromes(nok, m, p)
    assert e["ΠΛΑΚΑΚΙ_ΕΞΩΣΤΗ"][0] == "ΔΑΠΕΔΑ"
    assert e["ΚΟΡΔΟΝΙ_1"] == ("ΕΞΩΣΤΕΣ", "ΟΡΟΦΟΣ_1/ΠΛΑΚΕΣ/ΚΟΡΔΟΝΙ_1")
    assert e["ΞΕΝΟ"][0] == "ΤΟΙΧΟΠΟΙΙΕΣ"
    assert e["ΚΑΡΕΚΛΑ"][0] == "ΕΠΙΠΛΩΣΗ"
    r = nok.paragogi(str(p), str(tmp_path / "od"))
    assert r["orofoi"] == {0: 2, 1: 5, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0}
    katopsi = (tmp_path / "od" / "katopsi_montelou.txt").read_text(encoding="utf-8")
    for onoma in ("ΜΟΝΩΣΗ", "ΚΑΡΕΚΛΑ", "ΣΩΛΗΝΑΣ"):
        assert onoma not in katopsi


def test_kathe_geometria_idio_apotelesma(nok, tmp_path):
    """Εξώθηση (IfcExtrudedAreaSolid) και τριγωνισμένο πλέγμα δίνουν το ίδιο πλαίσιο, σε εκ. του C4D."""
    E = []
    for i, trigona in enumerate((True, False)):
        _, e = nok.load(_vasi(trigona).grapse(tmp_path / f"{i}.ifc"))
        E.append({x["path"]: x for x in e})
    assert set(E[0]) == set(E[1]) and len(E[0]) == 4
    for k, e in E[0].items():
        assert E[1][k]["bb"] == pytest.approx(e["bb"], abs=1e-3)
    assert E[1]["ΙΣΟΓΕΙΟ/ΤΟΙΧΟΠΟΙΙΕΣ/ΤΟΙΧΟΣ_0"]["bb"] == pytest.approx(
        (nok.TX, nok.TX + 400, -300, 0, nok.TZ, nok.TZ + 25), abs=1e-3
    )


def test_ifc_se_metra(nok, tmp_path):
    """Μονάδα μήκους μέτρο: ίδιες συντεταγμένες και όροφοι με το IFC σε χιλιοστά."""
    p = tmp_path / "mm.ifc"
    _vasi().grapse(p)
    metra = ifcopenshell.util.unit.convert_file_length_units(ifcopenshell.open(str(p)), "METER")
    metra.write(str(tmp_path / "m.ifc"))
    a, b = ({e["path"]: e["bb"] for e in nok.load(str(tmp_path / x))[1]} for x in ("mm.ifc", "m.ifc"))
    assert set(a) == set(b)
    for k in a:
        assert b[k] == pytest.approx(a[k], abs=1e-3)


def test_opes_den_einai_yliko(nok, tmp_path):
    m = _vasi()
    m.stoixeio("IfcColumn", "ΚΟΛΩΝΑ", 1, (0, 0, 0), (300.0, 300.0, 3000.0))
    toixos = m.f.by_type("IfcWall")[0]
    opi = m._neo("IfcOpeningElement", "ΟΠΗ")
    ifcopenshell.api.geometry.assign_representation(m.f, product=opi, representation=m._kouti((100.0,) * 3, True))
    m.f.createIfcRelVoidsElement(ifcopenshell.guid.new(), None, None, None, toixos, opi)
    assert "ΟΠΗ" not in _diadromes(nok, m, tmp_path / "a.ifc")


def test_orofos_xoris_apotypoma_sfalma(nok, tmp_path):
    """Όροφος που έχει στοιχεία αλλά κανένα αποτύπωμα: ValueError με τον όροφο, και κανένα κενό αρχείο πίσω του."""
    m = Montelo((0, 1, 2))
    for n in (0, 1):
        m.stoixeio("IfcWall", f"ΤΟΙΧΟΣ_{n}", n, (0, 0, 0), TOIXOS)
    m.stoixeio("IfcFurniture", "ΤΡΑΠΕΖΙ", 2, (0, 0, 0), (500.0,) * 3)
    od = tmp_path / "od"
    with pytest.raises(ValueError, match=r"0 αντικείμενα.*όροφοι χωρίς αποτύπωμα: 2 "):
        nok.paragogi(m.grapse(tmp_path / "a.ifc"), str(od))
    assert list(od.iterdir()) == []


def test_adeio_montelo_sfalma(nok, tmp_path):
    with pytest.raises(ValueError, match="σύνολο κάτοψης 0"):
        nok.paragogi(Montelo().grapse(tmp_path / "a.ifc"), str(tmp_path / "od"))


def test_orofos_ektos_vimatos_sfalma(nok, tmp_path):
    m = _vasi()
    m.orofoi[1].Elevation = 1400.0
    with pytest.raises(ValueError, match="εκτός βήματος"):
        nok.load(m.grapse(tmp_path / "a.ifc"))
