"""ΡΟΗ-3D-07: οι αλλαγές του DXF περνούν στο IFC (μόνο συνθετικά, δύο διαφορετικά κτίρια)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.pset
import ifcopenshell.util.element as uel
import numpy as np
import pytest
from ezdxf.filemanagement import readfile

from pagonis_bim.cli import main
from pagonis_bim.dxf3d import exagage, stoixeia
from pagonis_bim.dxf3d.theasi import KATALIXI
from pagonis_bim.ifc_apo_dxf import Oria, stise
from pagonis_bim.plegma import plegmata
from test_dxf3d import _anoigma, _pset, _vafi, _yliko
from test_symfiliosi import Mont

Allagi = Callable[[Any, dict[str, Any]], None]


def _gemise(m: Mont, a: Any, k: Any) -> None:
    m.f.create_entity(
        "IfcRelFillsElement",
        GlobalId=ifcopenshell.guid.new(),
        RelatingOpeningElement=a,
        RelatedBuildingElement=k,
    )


def _ktirio(p: Path) -> Path:
    m = Mont([("00", 0.0), ("01", 3.0)])
    t = m.stoixeio("IfcWall", "Τ1", "00", [(0, 0, 0, 5, 0.2, 2.8)])
    t2 = m.stoixeio("IfcWall", "Τ2", "00", [(5, 0, 0, 5.2, 4, 2.8)])
    m.stoixeio("IfcCovering", "ΜΟΝΩΣΗ", "00", [(0, -0.05, 0, 5, 0, 2.8)])
    a = _anoigma(m, t, "ΑΝ1", "00", (1, 0, 0, 2, 0.2, 2.2))
    d = m.stoixeio("IfcDoor", "Π1", "00", [(1, 0.05, 0, 2, 0.15, 2.2)])
    _gemise(m, a, d)
    # η πόρτα έχει μέρος που δεν φαίνεται στο DXF
    x = m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ", "00", [(1.8, 0, 1, 1.9, 0.04, 1.1)])
    ifcopenshell.api.aggregate.assign_object(m.f, products=[x], relating_object=d)
    k = m.stoixeio("IfcColumn", "Κ1", "00", [(8, 8, 0, 8.4, 8.4, 3)])
    _pset(m, k, "Pset_ColumnCommon", LoadBearing=True)
    for e in (t, t2):
        _pset(m, e, "Pset_WallCommon", LoadBearing=False, FireRating="REI 60")
    q = ifcopenshell.api.pset.add_qto(m.f, product=t, name="Qto_WallBaseQuantities")
    ifcopenshell.api.pset.edit_qto(m.f, qto=q, properties={"Length": 5.0})
    _yliko(m, "Τούβλο", t, t2)
    _vafi(m, t, (1.0, 0.5, 0.0))
    m.stoixeio("IfcSlab", "ΠΛ1", "01", [(0, 0, 2.8, 6, 5, 3)])
    m.stoixeio("IfcWall", "Τ3", "01", [(0, 0, 3, 5, 0.2, 5.8)])
    return m.grapse(p)


def _allo_ktirio(p: Path) -> Path:
    """Άλλα ονόματα ορόφων, στάθμες και layer, τοίχος με δύο στρώσεις ως μέρη, στραμμένη πλάκα."""
    m = Mont([("ΙΣ", -2.5), ("ΟΡ-A", 0.4)])
    t = m.stoixeio("IfcWall", "W", "ΟΡ-A", [(0, 0, 0.4, 3, 0.1, 3)])
    t.Representation = None
    st = [m.stoixeio("IfcBuildingElementPart", f"S{i}", "ΟΡ-A", [(0, i / 10, 0.4, 3, (i + 1) / 10, 3)]) for i in (0, 1)]
    ifcopenshell.api.aggregate.assign_object(m.f, products=st, relating_object=t)
    k = m.stoixeio("IfcColumn", "K:1", "ΙΣ", [(1, 1, -2.5, 1.4, 1.4, 0.2)])
    m.stoixeio("IfcWall", "W0", "ΙΣ", [(0, 0, -2.5, 3, 0.2, 0.2)])
    m.f.create_entity(
        "IfcPresentationLayerAssignment", Name="ΚΟΛΟΝΕΣ", AssignedItems=[k.Representation.Representations[0]]
    )
    return m.grapse(p)


def _trexe(tmp: Path, allagi: Allagi, ktirio: Callable[[Path], Path] = _ktirio, **kw: Any) -> tuple[Any, Any, Any]:
    """(αρχικό, νέο, αναφορά)"""
    ifc = tmp / "D.ifc"
    if not ifc.exists():
        ktirio(ifc)
        exagage(ifc, tmp / "x", nimata=1)
    d = readfile(tmp / "x" / "D_3D.dxf")
    allagi(d, {stoixeia(e)["Name"]: e for e in d.modelspace()})
    d.saveas(tmp / "a.dxf")
    n = len(list(tmp.glob("N*.ifc")))
    prin = ifc.read_bytes()
    an = stise(tmp / "a.dxf", ifc, tmp / f"N{n}.ifc", nimata=1, **kw)
    assert ifc.read_bytes() == prin
    return ifcopenshell.open(str(ifc)), ifcopenshell.open(str(tmp / f"N{n}.ifc")), an


def _me(f: Any, onoma: str, klasi: str = "IfcProduct") -> Any:
    (e,) = [x for x in f.by_type(klasi) if x.Name == onoma]
    return e


def _oria(f: Any, e: Any) -> list[float]:
    v = plegmata(f, [e], nimata=1, xoris_anoigmata=True)[e.id()][0]
    return [round(float(x), 4) for x in (*v.min(0), *v.max(0))]


def _ola(f: Any) -> set[str]:
    return {e.GlobalId for e in f.by_type("IfcRoot")}


def _ti(an: Any, kentro: str) -> dict[str, str]:
    return {x["Name"]: x["ti"] for x in an[kentro]}


def _teentose(e: Any, apo: float, eos: float) -> None:
    e.set_points([(eos if abs(x - apo) < 1e-6 else x, y, *q) for x, y, *q in e.get_points()])


@pytest.mark.parametrize("ktirio", [_ktirio, _allo_ktirio])
def test_xoris_allagi_to_ifc_menei_idio(tmp_path: Path, ktirio: Callable[[Path], Path]) -> None:
    palio, neo, an = _trexe(tmp_path, lambda d, o: None, ktirio)
    assert palio.to_string().split("DATA;")[1] == neo.to_string().split("DATA;")[1]
    assert an["egkrisimo"] and not any(an[k] for k in ("efarmostikan", "epivevaiose", "den_efarmostikan", "agnosta"))


@pytest.mark.parametrize("dz", [0.0, 0.25])
def test_alli_seira_korifon_den_einai_allagi(tmp_path: Path, dz: float) -> None:
    """Όπως γράφει το AutoCAD μετά από άνοιγμα και αποθήκευση: άλλη αρχή στην πολυγραμμή, διπλές κορυφές ενωμένες."""

    def sfina(p: Path) -> Path:
        _ktirio(p)
        f = ifcopenshell.open(str(p))
        c = _me(f, "ΠΛ1").Representation.Representations[0].Items[0].Coordinates
        c.CoordList = [(x, y, z + (0.5 if z > 2.9 and x > 5 else 0.0)) for x, y, z in c.CoordList]
        f.write(str(p))
        return p

    def allagi(d: Any, o: dict[str, Any]) -> None:
        p = list(o["Τ1"].get_points())
        o["Τ1"].set_points([*p[1:], *p[:1]])
        with o["ΠΛ1"].edit_data() as q:
            v, t = np.array([tuple(x) for x in q.vertices]), [tuple(x) for x in q.faces]
            q.vertices, q.faces = v[::-1].tolist(), [tuple(len(v) - 1 - i for i in reversed(x)) for x in t[::-1]]
        for n in ("Τ1", "ΠΛ1"):
            o[n].translate(0, 0, dz)

    palio, neo, an = _trexe(tmp_path, allagi, sfina)
    assert {x["ti"] for x in an["efarmostikan"]} == ({"μετακινήθηκε κατά (0,000 , 0,000 , 0,250) m"} if dz else set())
    assert _me(neo, "ΠΛ1").Representation.to_string() == _me(palio, "ΠΛ1").Representation.to_string()


def test_porta_me_to_anoigma_tis(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        for n in ("Π1", "ΑΝ1"):
            o[n].translate(0.5, 0, 0)

    palio, neo, an = _trexe(tmp_path, allagi)
    assert _ola(palio) == _ola(neo) and an["egkrisimo"]
    for n in ("Π1", "ΑΝ1", "ΧΕΡΟΥΛΙ"):  # και το μέρος που δεν φαίνεται στο DXF
        a, b = _oria(palio, _me(palio, n)), _oria(neo, _me(neo, n))
        assert np.subtract(b, a) == pytest.approx([0.5, 0, 0, 0.5, 0, 0], abs=1e-4), n
    for n in ("Τ1", "Τ2", "Κ1"):
        assert _oria(palio, _me(palio, n)) == _oria(neo, _me(neo, n))


def test_porta_xoris_to_anoigma_tis_theli_apantisi(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        o["Π1"].translate(0.3, 0, 0)

    palio, neo, an = _trexe(tmp_path, allagi)
    porta = _me(palio, "Π1").GlobalId
    assert not an["egkrisimo"] and "χωρίς το άνοιγμά του «ΑΝ1»" in _ti(an, "epivevaiose")["Π1"]
    assert _oria(palio, _me(palio, "ΑΝ1")) == _oria(neo, _me(neo, "ΑΝ1"))
    palio, neo, an = _trexe(tmp_path, allagi, akolouthei=[porta])
    assert an["egkrisimo"] and _ti(an, "efarmostikan")["ΑΝ1"].startswith("ακολούθησε")
    assert _oria(neo, _me(neo, "ΑΝ1"))[0] == pytest.approx(1.3)
    with pytest.raises(ValueError, match="--akolouthei χωρίς άνοιγμα"):
        _trexe(tmp_path, lambda d, o: None, akolouthei=[porta])


def test_strofi(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        o["Κ1"].rotate_z(np.pi / 2)

    palio, neo, an = _trexe(tmp_path, allagi)
    a, b = _oria(palio, _me(palio, "Κ1")), _oria(neo, _me(neo, "Κ1"))
    assert b == pytest.approx([-a[4], a[0], a[2], -a[1], a[3], a[5]], abs=1e-4)
    assert _ti(an, "efarmostikan")["Κ1"] == "στράφηκε και μετακινήθηκε"
    assert "θέλει στατικό έλεγχο" in _ti(an, "statikos_elegxos")["Κ1"]


def test_toixos_pou_tentothike(tmp_path: Path) -> None:
    palio, neo, an = _trexe(tmp_path, lambda d, o: _teentose(o["Τ2"], 5.2, 5.3))
    assert _oria(neo, _me(neo, "Τ2"))[3] == pytest.approx(5.3)
    assert an["egkrisimo"] and not an["statikos_elegxos"]  # LoadBearing = false

    def makrys(d: Any, o: dict[str, Any]) -> None:
        o["Τ2"].translate(1, 0, 0)
        _teentose(o["Τ1"], 5, 6)

    palio, neo, an = _trexe(tmp_path, makrys)
    a, b = _me(palio, "Τ1"), _me(neo, "Τ1")
    assert a.GlobalId == b.GlobalId and _oria(neo, b) == pytest.approx([0, 0, 0, 6, 0.2, 2.8])
    assert "Qto_WallBaseQuantities" in _ti(an, "efarmostikan")["Τ1"]
    ps = uel.get_psets(b)
    assert ps["Pset_WallCommon"]["FireRating"] == "REI 60" and "Qto_WallBaseQuantities" not in ps
    assert uel.get_material(b).Name == "Τούβλο"
    (i,) = b.Representation.Representations[0].Items
    assert i.is_a("IfcExtrudedAreaSolid") and i.StyledByItem  # ίδιο χρώμα
    assert "τελείωνε στην άκρη" in _ti(an, "epivevaiose")["ΜΟΝΩΣΗ"]  # η μόνωση έμεινε στα 5 μέτρα


def test_anoigma_pou_den_kovei_pia(tmp_path: Path) -> None:
    _, _, an = _trexe(tmp_path, lambda d, o: _teentose(o["Τ1"], 0, 1.5))
    assert not an["egkrisimo"] and "κόβει μόνο κατά 50%" in _ti(an, "epivevaiose")["ΑΝ1"]
    _, _, an = _trexe(tmp_path, lambda d, o: _teentose(o["Τ1"], 0, 1.5), oria=Oria(kopsimo=0.4))
    assert an["egkrisimo"] and an["oria"] == {"epafi": 0.02, "sygkrousi": 0.001, "kopsimo": 0.4}
    with pytest.raises(ValueError, match="τα όρια"):
        Oria(kopsimo=1.2)


def test_antigrafo_neos_kodikos(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        for n in ("Τ1", "ΑΝ1", "Π1"):
            x = o[n].copy()
            d.modelspace().add_entity(x)
            x.translate(0, 0, 3)

    palio, neo, _ = _trexe(tmp_path, allagi)
    assert _ola(palio) < _ola(neo)
    (t,) = [e for e in neo.by_type("IfcWall") if e.Name == "Τ1" and e.GlobalId != _me(palio, "Τ1").GlobalId]
    assert _oria(neo, t) == pytest.approx([0, 0, 3, 5, 0.2, 5.8])
    assert uel.get_container(t).Name == "01" and uel.get_material(t).Name == "Τούβλο"
    assert uel.get_psets(t)["Pset_WallCommon"]["FireRating"] == "REI 60"
    (v,) = t.HasOpenings  # το αντίγραφο του ανοίγματος κόβει το αντίγραφο του τοίχου
    (g,) = v.RelatedOpeningElement.HasFillings
    assert g.RelatedBuildingElement.is_a("IfcDoor") and _oria(neo, g.RelatedBuildingElement)[2] == pytest.approx(3)
    assert len(g.RelatedBuildingElement.IsDecomposedBy[0].RelatedObjects) == 1
    # ίδιο σχέδιο, ίδιοι κωδικοί
    _, ksana, _ = _trexe(tmp_path, allagi)
    assert _ola(neo) == _ola(ksana)


def test_antigrafo_portas_xoris_anoigma(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        x = o["Π1"].copy()
        d.modelspace().add_entity(x)
        x.translate(2, 0, 0)

    _, _, an = _trexe(tmp_path, allagi)
    assert not an["egkrisimo"]
    (g,) = [x["GlobalId"] for x in an["epivevaiose"] if "αντίγραφο κουφώματος" in x["ti"]]
    _, neo, an = _trexe(tmp_path, allagi, akolouthei=[g])
    assert an["egkrisimo"], an["empodia"]
    assert len(_me(neo, "Τ1").HasOpenings) == 2
    (r,) = neo.by_guid(g).FillsVoids
    assert _oria(neo, r.RelatingOpeningElement)[0] == pytest.approx(3)


def test_diagrafi_mono_me_riti_epilogi(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        for n in ("Κ1", "Τ3"):
            d.modelspace().delete_entity(o[n])

    palio, neo, an = _trexe(tmp_path, lambda d, o: d.modelspace().delete_entity(o["Κ1"]))
    kol = _me(palio, "Κ1").GlobalId
    assert _ola(palio) == _ola(neo)
    assert an["diagrafikan_sto_sxedio"] == {
        "00": [{"GlobalId": kol, "IfcClass": "IfcColumn", "Name": "Κ1", "diagrafike": False}]
    }
    _, neo, an = _trexe(tmp_path, lambda d, o: d.modelspace().delete_entity(o["Κ1"]), diagrafi=[kol])
    assert not [e for e in neo.by_type("IfcColumn")] and "σβήστηκε" in _ti(an, "statikos_elegxos")["Κ1"]
    with pytest.raises(ValueError, match="υπάρχει στο σχέδιο"):
        _trexe(tmp_path, lambda d, o: None, diagrafi=[kol])
    # όροφος χωρίς κανέναν τοίχο: ο έλεγχος εισόδου σταματά
    with pytest.raises(ValueError, match="δεν βρέθηκαν τοίχοι"):
        _trexe(tmp_path, allagi)


def test_nea_mono_se_gnosto_layer(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        for layer in ("IfcWall", "ΣΗΜΕΙΩΣΕΙΣ", "IfcDoor"):
            e = d.modelspace().add_lwpolyline([(10, 0), (12, 0), (12, 0.2), (10, 0.2)], close=True)
            e.dxf.layer, e.dxf.elevation, e.dxf.thickness = layer, 3, 2.5

    palio, neo, an = _trexe(tmp_path, allagi)
    (g,) = {e.GlobalId for e in neo.by_type("IfcWall")} - _ola(palio)
    assert _oria(neo, neo.by_guid(g)) == pytest.approx([10, 0, 3, 12, 0.2, 5.5])
    assert neo.by_guid(g).ContainedInStructure[0].RelatingStructure.Name == "01"
    assert {x["layer"] for x in an["agnosta"]} == {"ΣΗΜΕΙΩΣΕΙΣ", "IfcDoor"}
    assert len(neo.by_type("IfcDoor")) == 1


def test_stoixeio_me_meri_metakinitai_alla_den_allazei_sxima(tmp_path: Path) -> None:
    palio, neo, an = _trexe(tmp_path, lambda d, o: o["W"].translate(0, 1, 0), _allo_ktirio)
    for n in ("S0", "S1"):
        assert _oria(neo, _me(neo, n))[1] == pytest.approx(_oria(palio, _me(palio, n))[1] + 1)

    def skala(d: Any, o: dict[str, Any]) -> None:
        o["W"].scale(2, 1, 1)

    palio, neo, an = _trexe(tmp_path, skala, _allo_ktirio)
    assert not an["egkrisimo"] and "αποτελείται από μέρη" in _ti(an, "den_efarmostikan")["W"]
    assert _oria(palio, _me(palio, "S0")) == _oria(neo, _me(neo, "S0"))


def test_arneitai(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ktirio(tmp_path / "D.ifc")
    exagage(ifc, tmp_path / "x", nimata=1)
    dxf, n = tmp_path / "x" / "D_3D.dxf", tmp_path / "N.ifc"
    assert main(["ifc-apo-dxf", str(tmp_path / "x" / f"D{KATALIXI}"), str(ifc), str(n)]) == 2
    assert "αρχείο θέασης" in capsys.readouterr().err
    assert main(["ifc-apo-dxf", str(dxf), str(ifc), str(ifc)]) == 2
    assert "υπάρχουν ήδη" in capsys.readouterr().err
    allo = _allo_ktirio(tmp_path / "E.ifc")
    assert main(["ifc-apo-dxf", str(dxf), str(allo), str(n)]) == 2
    assert "δεν βγήκε από το E.ifc" in capsys.readouterr().err
    assert not n.exists()
    assert main(["ifc-apo-dxf", str(dxf), str(ifc), str(n), "--nimata", "1"]) == 0
    an = json.loads((tmp_path / "N_apo_dxf.json").read_text(encoding="utf-8"))
    assert an["egkrisimo"] and "Εγκρίσιμο: ναι" in (tmp_path / "N_apo_dxf.txt").read_text(encoding="utf-8")
    assert not list(tmp_path.glob("*.tmp*"))


def test_aftoelegxos_den_afinei_lathos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pagonis_bim.ifc_apo_dxf import efarmogi

    monkeypatch.setattr(efarmogi.Efarmogi, "metakinise", lambda self, k: None)
    with pytest.raises(ValueError, match="αυτοέλεγχος βρήκε 1 διαφορές"):
        _trexe(tmp_path, lambda d, o: o["Κ1"].translate(1, 0, 0))
    assert not list(tmp_path.glob("N*"))


def test_allagi_orofou(tmp_path: Path) -> None:
    _, neo, an = _trexe(tmp_path, lambda d, o: o["Κ1"].translate(0, 0, 3))
    k = _me(neo, "Κ1")
    assert uel.get_container(k).Name == "01" and _oria(neo, k)[2] == pytest.approx(3)
    assert _ti(an, "epivevaiose")["Κ1"] == "πέρασε από τον όροφο «00» στον «01»"
