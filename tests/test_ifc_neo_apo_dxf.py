"""ΡΟΗ-3D-08: IFC από το μηδέν, από DXF χωρίς αρχικό IFC (μόνο συνθετικά)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import ifcopenshell.validate
import numpy as np
import pytest
from ezdxf import units
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.filemanagement import readfile
from shapely.geometry import box

from pagonis_bim.cli import main
from pagonis_bim.dxf3d import exagage, stoixeia
from pagonis_bim.dxf3d.montelo import diavase, xroma
from pagonis_bim.dxf3d.theasi import KATALIXI
from pagonis_bim.ifc_apo_dxf import Proepiloges, stise_apo_miden
from pagonis_bim.ifc_apo_dxf.sxima import Soma, _idio_me_plegma
from test_ifc_apo_dxf import _allo_ktirio, _ktirio, _me, _oria, _ti


def _dxf(tmp: Path, ktirio: Callable[[Path], Path] = _ktirio, allagi: Any = None) -> tuple[Path, Path]:
    ifc = ktirio(tmp / "D.ifc")
    exagage(ifc, tmp / "x", nimata=1)
    p = tmp / "x" / "D_3D.dxf"
    if allagi:
        d = readfile(p)
        allagi(d, {stoixeia(e)["Name"]: e for e in d.modelspace()})
        d.saveas(p)
    return ifc, p


def _xeno(tmp: Path, monada: int = units.CM, allagi: Any = None) -> Path:
    """Κάτοψη άλλου προγράμματος σε εκατοστά: κλειστά περιγράμματα χωρίς ύψος, δύο όροφοι στη στάθμη τους."""
    d = neo_dxf("R2018")
    d.units = monada
    m = d.modelspace()

    def orth(layer: str, x0: float, y0: float, x1: float, y1: float, z: float, h: float = 0.0) -> None:
        e = m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": layer})
        e.dxf.elevation, e.dxf.thickness = z, h

    for z in (0, 320):
        orth("A-WALL", 0, 0, 600, 25, z)
        orth("A-DOOR", 100, 10, 190, 15, z)
        orth("A-GLAZ", 300, 10, 420, 15, z)
        orth("A-FLOR-BALC", 0, 0, 600, 400, z)
    orth("S-COLS", 700, 0, 740, 40, 0, 250)
    if allagi:
        allagi(m)
    d.saveas(tmp / "xeno.dxf")
    return tmp / "xeno.dxf"


OROFOI = {"ΙΣΟΓΕΙΟ": 0.0, "Α": 3.2}


@pytest.mark.parametrize("ktirio", [_ktirio, _allo_ktirio])
def test_apo_to_diko_mas_dxf(tmp_path: Path, ktirio: Callable[[Path], Path]) -> None:
    ifc, dxf = _dxf(tmp_path, ktirio)
    an = stise_apo_miden(dxf, tmp_path / "N.ifc", nimata=1)
    palio, neo = ifcopenshell.open(str(ifc)), ifcopenshell.open(str(tmp_path / "N.ifc"))
    a, b = ({s.gid: s for s in diavase(p, 1).stoixeia} for p in (ifc, tmp_path / "N.ifc"))
    assert a.keys() == b.keys() and an["kratisan_kodiko"] == len(a) and an["egkrisimo"]
    for g, s in a.items():
        e, n = palio.by_guid(g), neo.by_guid(g)
        assert (n.is_a(), n.Name, b[g].orofos, b[g].layer) == (e.is_a(), e.Name, s.orofos, s.layer)
        assert b[g].psets == s.psets and b[g].idio["Material"] == s.idio["Material"]
        assert b[g].idio["HostGlobalId"] == s.idio["HostGlobalId"]
        assert b[g].idio["Height"] == pytest.approx(s.idio["Height"])
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(neo, log)
    assert not log.statements


def test_xroma_kai_koma_toy_toixou(tmp_path: Path) -> None:
    _, dxf = _dxf(tmp_path)
    stise_apo_miden(dxf, tmp_path / "N.ifc", nimata=1)
    f = ifcopenshell.open(str(tmp_path / "N.ifc"))
    x = xroma(_me(f, "Τ1"))
    assert x is not None and x.rgb == 0xFF8000 and xroma(_me(f, "Τ2")) is None  # το ουδέτερο γκρι δεν είναι χρώμα
    (r,) = _me(f, "Τ1").HasOpenings
    assert r.RelatedOpeningElement.HasFillings[0].RelatedBuildingElement.Name == "Π1"


def test_idio_arxeio_idioi_kodikoi_kai_antigrafo_me_neo(tmp_path: Path) -> None:
    def allagi(d: Any, o: dict[str, Any]) -> None:
        d.modelspace().add_entity(c := o["Κ1"].copy())
        c.translate(2, 0, 0)

    _, dxf = _dxf(tmp_path, allagi=allagi)
    an = [stise_apo_miden(dxf, tmp_path / f"N{i}.ifc", nimata=1) for i in (0, 1)]
    g = [{e.GlobalId for e in ifcopenshell.open(str(tmp_path / f"N{i}.ifc")).by_type("IfcRoot")} for i in (0, 1)]
    assert g[0] == g[1]
    assert an[0]["stithikan"]["IfcColumn"] == 2 and "πήρε νέο κωδικό" in _ti(an[0], "epivevaiose")["Κ1"]
    assert "νέο αντίγραφο, θέλει στατικό έλεγχο" in _ti(an[0], "statikos_elegxos")["Κ1"]


def test_porta_xoris_to_anoigma_tis_den_egkrinetai(tmp_path: Path) -> None:
    _, dxf = _dxf(tmp_path, allagi=lambda d, o: o["Π1"].translate(0.3, 0, 0))
    an = stise_apo_miden(dxf, tmp_path / "N.ifc", nimata=1)
    assert not an["egkrisimo"] and "χωρίς το άνοιγμά του «ΑΝ1»" in _ti(an, "epivevaiose")["Π1"]
    f = ifcopenshell.open(str(tmp_path / "N.ifc"))
    assert _oria(f, _me(f, "Π1"))[0] == pytest.approx(1.3)  # μένει όπου τη δείχνει το σχέδιο


def test_sxedio_allou_programmatos_se_ekatosta(tmp_path: Path) -> None:
    an = stise_apo_miden(_xeno(tmp_path), tmp_path / "N.ifc", orofoi=OROFOI, nimata=1)
    f = ifcopenshell.open(str(tmp_path / "N.ifc"))
    assert an["stithikan"] == {"IfcColumn": 1, "IfcDoor": 2, "IfcSlab": 2, "IfcWall": 2, "IfcWindow": 2}
    y = {
        (uel.get_container(e).Name, e.is_a()): (o[2], o[5])
        for k in ("IfcWall", "IfcSlab", "IfcDoor", "IfcWindow", "IfcColumn")
        for e in f.by_type(k)
        for o in [_oria(f, e)]
    }
    assert y["ΙΣΟΓΕΙΟ", "IfcWall"] == (0, 3.2) and y["Α", "IfcWall"] == (3.2, 6.2)  # ως την επόμενη στάθμη, και 3 m
    assert y["ΙΣΟΓΕΙΟ", "IfcSlab"] == (-0.2, 0) and y["ΙΣΟΓΕΙΟ", "IfcDoor"] == (0, 2.2)
    assert y["Α", "IfcWindow"] == (4.1, 5.5) and y["ΙΣΟΓΕΙΟ", "IfcColumn"] == (0, 2.5)  # έχει δικό του ύψος
    # κάθε κούφωμα έκοψε τον τοίχο του σε όλο το πάχος, στο δικό του μέτρο
    for w in f.by_type("IfcWall"):
        o = sorted(_oria(f, r.RelatedOpeningElement) for r in w.HasOpenings)
        assert [(q[0], q[1], q[3], q[4]) for q in o] == [(1, 0, 1.9, 0.25), (3, 0, 4.2, 0.25)]
    ti = [x["ti"] for x in an["epivevaiose"]]
    assert sum("δεν έχει ύψος στο σχέδιο" in t for t in ti) == 8 and sum("δεν είχε άνοιγμα" in t for t in ti) == 4
    assert an["egkrisimo"] and not an["statikos_elegxos"]


def test_proepiloges_allazoun_kai_elegxontai(tmp_path: Path) -> None:
    an = stise_apo_miden(
        _xeno(tmp_path), tmp_path / "N.ifc", orofoi=OROFOI, nimata=1, proepiloges=Proepiloges(ypsos_portas=2.05)
    )
    assert an["proepiloges"]["ypsos_portas"] == 2.05 and "μπήκε 2,05 m" in str(an["epivevaiose"])
    with pytest.raises(ValueError, match="θετικές"):
        Proepiloges(paxos_plakas=0)


def test_oti_den_egine_stoixeio_grafetai(tmp_path: Path) -> None:
    def allagi(m: Any) -> None:
        m.add_lwpolyline([(0, 900), (100, 900), (100, 950)], dxfattribs={"layer": "A-WALL"})
        m.add_circle((50, 50), 10, dxfattribs={"layer": "ΕΠΙΠΛΑ"})

    dxf = _xeno(tmp_path, allagi=allagi)
    an = stise_apo_miden(dxf, tmp_path / "N.ifc", orofoi=OROFOI, nimata=1)
    assert not an["egkrisimo"] and {x["layer"] for x in an["agnosta"]} == {"A-WALL", "ΕΠΙΠΛΑ"}
    an = stise_apo_miden(dxf, tmp_path / "N2.ifc", orofoi=OROFOI, nimata=1, agnoise=["ΕΠΙΠΛΑ"])
    assert [x["layer"] for x in an["agnosta"]] == ["A-WALL"]
    with pytest.raises(ValueError, match="δεν υπάρχει: ΑΛΛΟ"):
        stise_apo_miden(dxf, tmp_path / "N3.ifc", orofoi=OROFOI, agnoise=["ΑΛΛΟ"])


def test_stamata_xoris_na_grapsei(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, dxf = _dxf(tmp_path)
    n = tmp_path / "N.ifc"
    for p, orisma, ti in (
        (_xeno(tmp_path), [], "ποιος όροφος"),
        (_xeno(tmp_path), ["--orofos", "Α"], "ΟΝΟΜΑ=ΣΤΑΘΜΗ"),
        (tmp_path / "x" / f"D{KATALIXI}", [], "δεν επιστρέφει"),
    ):
        assert main(["ifc-neo-apo-dxf", str(p), str(n), *orisma]) == 2
        assert ti in capsys.readouterr().err and not n.exists()
    assert main(["ifc-neo-apo-dxf", str(dxf), str(n), "--nimata", "1"]) == 0 and n.exists()
    assert main(["ifc-neo-apo-dxf", str(dxf), str(n), "--nimata", "1"]) == 2  # υπάρχει ήδη


def test_idio_stereo_os_prismata_kai_os_plegma() -> None:
    def kouti(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, n: int) -> tuple[Any, Any]:
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        t = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4)]
        t += [(2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
        return v, [tuple(n + i for i in w) for w in t]

    def plegma(*k: tuple[float, ...]) -> Any:
        v, t = [], []
        for x in k:
            a, b = kouti(*x, len(v))
            v, t = [*v, *a], [*t, *b]
        return np.array(v, dtype=float), np.array(t)

    # ένα Γ: σε δύο στρώσεις ως πρίσματα, σε άλλα δύο κουτιά ως πλέγμα
    s = Soma(prismata=((box(0, 0, 3, 1), 0, 1), (box(0, 0, 1, 1), 1, 3)))
    assert _idio_me_plegma(s, plegma((0, 0, 0, 1, 1, 3), (1, 0, 0, 3, 1, 1)))
    assert not _idio_me_plegma(s, plegma((0, 0, 0, 1, 1, 3), (1, 0, 0, 3, 1, 0.95)))  # λείπει μια φέτα
    assert not _idio_me_plegma(s, plegma((0, 0, 0, 1, 1, 3), (1, 0, 0, 3, 1.05, 1)))  # περισσεύει
    me_trypa = Soma(prismata=((box(0, 0, 3, 1).difference(box(1, 0.4, 1.3, 0.6)), 0, 1),))
    assert not _idio_me_plegma(me_trypa, plegma((0, 0, 0, 3, 1, 1)))


def test_koufoma_pou_den_eixe_anoigma_menei_etsi_kai_to_antigrafo_kovei(tmp_path: Path) -> None:
    def ktirio(p: Path) -> Path:
        _ktirio(p)
        f = ifcopenshell.open(str(p))
        f.remove(f.by_type("IfcRelFillsElement")[0])
        f.write(str(p))
        return p

    def allagi(d: Any, o: dict[str, Any]) -> None:
        d.modelspace().add_entity(c := o["Π1"].copy())
        c.translate(2, 0, 0)

    _, dxf = _dxf(tmp_path, ktirio, allagi)
    an = stise_apo_miden(dxf, tmp_path / "N.ifc", nimata=1)
    f = ifcopenshell.open(str(tmp_path / "N.ifc"))
    gemata = {len(e.FillsVoids): e for e in f.by_type("IfcDoor")}
    assert gemata.keys() == {0, 1} and an["nea_anoigmata"] == 1
    a = _oria(f, gemata[1].FillsVoids[0].RelatingOpeningElement)
    assert a == pytest.approx([3, 0, 0, 4, 0.2, 2.2])
    ti = " ".join(x["ti"] for x in an["epivevaiose"])
    assert "ούτε στην εξαγωγή" in ti and "δεν είχε άνοιγμα στο σχέδιο" in ti
