"""ΡΟΗ-3D-04 `apodeixi-eisagogis`: το IFC πάνω στο σχέδιο (μόνο συνθετικά, δύο διαφορετικά κτίρια)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.root
import pytest
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.filemanagement import readfile

from pagonis_bim.apodeixi import apodeixe, keimeno
from pagonis_bim.cli import main
from pagonis_bim.dxf3d import exagage, stoixeia
from test_dxf3d import _anoigma, _ktirio_a
from test_symfiliosi import Mont


@pytest.fixture
def a(tmp_path: Path) -> tuple[Path, Path]:
    ifc = _ktirio_a(tmp_path / "a.ifc")
    exagage(ifc, tmp_path, nimata=1)
    return ifc, tmp_path / "a_3D.dxf"


def _dxf(p: Path, f: Callable[[Any], None]) -> Path:
    d = readfile(p)
    f(d)
    d.saveas(q := p.with_name("allo.dxf"))
    return q


def _me(d: Any, onoma: str) -> Any:
    return next(e for e in d.modelspace() if stoixeia(e).get("Name") == onoma)


def _ap(r: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [(o["orofos"], x["ti"], x["eidos"]) for o in r["orofoi"] for x in o["apokliseis"]]


def test_idio_montelo_kamia_apoklisi(a: tuple[Path, Path], tmp_path: Path) -> None:
    r = apodeixe([a[1]], a[0], tmp_path / "x", nimata=1)
    assert r["synolo"] == 0 and [o["orofos"] for o in r["orofoi"]] == ["00", "01", "RF"]
    assert "Καμία απόκλιση" in keimeno(r)
    eikones = [tmp_path / "x" / o["eikona"] for o in r["orofoi"] if "eikona" in o]
    assert eikones and all(p.stat().st_size > 0 for p in eikones)


def test_neo_kai_svismena_sto_sxedio(a: tuple[Path, Path], tmp_path: Path) -> None:
    def f(d: Any) -> None:
        k = [(12, 0), (13, 0), (13, 1), (12, 1)]
        d.modelspace().add_lwpolyline(k, close=True, dxfattribs={"layer": "IfcWall", "elevation": 3, "thickness": 3})
        for onoma in ("Π-01", "ΠΛ-01"):
            d.modelspace().delete_entity(_me(d, onoma))

    r = apodeixe([_dxf(a[1], f)], a[0], tmp_path / "x", nimata=1)
    ap = _ap(r)
    assert ("01", "τοίχος", "leipei_apo_montelo") in ap
    assert ("01", "κούφωμα", "leipei_apo_sxedio") in ap and ("01", "πλάκα", "leipei_apo_sxedio") in ap
    assert "κούφωμα «Π-01»: υπάρχει στο μοντέλο, λείπει από το σχέδιο" in keimeno(r)


def test_metakinimenos_toixos(tmp_path: Path) -> None:
    def ktirio(y: float, onoma: str) -> Path:
        m = Mont([("Α", 0.0)])
        m.stoixeio("IfcWall", "Τ1", "Α", [(0, 0, 0, 6, 0.2, 3)])
        m.stoixeio("IfcWall", "Τ2", "Α", [(0, 4 + y, 0, 6, 4.2 + y, 3)])
        return m.grapse(tmp_path / onoma)

    exagage(ktirio(0.0, "p.ifc"), tmp_path, nimata=1)
    r = apodeixe([tmp_path / "p_3D.dxf"], ktirio(0.1, "n.ifc"), tmp_path / "x", nimata=1)
    [x] = r["orofoi"][0]["apokliseis"]
    assert (x["ti"], x["eidos"]) == ("τοίχος", "se_alli_thesi") and x["sto_montelo"] == ["Τ2"]
    assert "τοίχος «Τ2»: άλλη θέση ή μέγεθος" in keimeno(r)


def test_tentomenos_toixos_me_idia_kryfa_stoixeia(a: tuple[Path, Path], tmp_path: Path) -> None:
    """STRETCH: τα κρυφά στοιχεία γράφουν ακόμη το παλιό σχήμα, η απόδειξη κοιτά τη γεωμετρία."""

    def f(d: Any) -> None:
        e = next(e for e in d.modelspace().query("LWPOLYLINE") if stoixeia(e).get("IfcClass") == "IfcWall")
        xm = max(x for x, _ in e.get_points("xy"))
        e.set_points([(x + 0.5 * (x == xm), y) for x, y in e.get_points("xy")], format="xy")

    r = apodeixe([_dxf(a[1], f)], a[0], tmp_path / "x", nimata=1)
    assert any(ti == "τοίχος" and eidos != "leipei_apo_sxedio" for _, ti, eidos in _ap(r))


@pytest.mark.parametrize("me_kodiko", [True, False])
@pytest.mark.parametrize(
    ("dx", "dz", "keim"),
    [
        (0.3, 0.0, "άλλη θέση ή μέγεθος, απέχουν 0,30 m."),
        (0.0, 0.2, "άλλη θέση ή μέγεθος, ποδιά ή κάτω όψη στο μοντέλο 0,20 m πιο κάτω, πάνω όψη στο μοντέλο 0,20 m"),
        (0.015, 0.0, None),
        (5.0, 0.0, "άλλη θέση ή μέγεθος, απέχουν 5,00 m."),
    ],
)
def test_koufoma_pou_metakinithike(
    a: tuple[Path, Path], tmp_path: Path, dx: float, dz: float, keim: str | None, me_kodiko: bool
) -> None:
    """Το κούφωμα τέμνει ακόμη την παλιά του θέση, και το άνοιγμα στον τοίχο δεν άλλαξε."""

    def f(d: Any) -> None:
        e = _me(d, "Π-01")
        e.translate(dx, 0, dz)
        if not me_kodiko:
            e.set_xdata("PAGONIS_IFC", [(1000, "IfcClass"), (1000, "IfcWindow")])

    r = apodeixe([_dxf(a[1], f)], a[0], tmp_path / "x", nimata=1)
    ap = [x for x in _ap(r) if x[1] == "κούφωμα"]
    if dx > 1 and not me_kodiko:  # πολύ μακριά και χωρίς κωδικό: δεν ξέρουμε ότι είναι το ίδιο
        assert sorted(x[2] for x in ap) == ["leipei_apo_montelo", "leipei_apo_sxedio"]
    elif keim is None:
        assert ap == []
    else:
        assert ap == [("01", "κούφωμα", "se_alli_thesi")] and keim in keimeno(r)
        assert r["synolo"] == 1


def test_opi_plakas_pou_xathike(tmp_path: Path) -> None:
    """Οπή 12 εκ. στο σχέδιο, που η εισαγωγή την έχασε."""
    m = Mont([("ΟΡ-A", 0.4)])
    p = m.stoixeio("IfcSlab", "P", "ΟΡ-A", [(0, 0, 0.2, 12, 9, 0.4)])
    _anoigma(m, p, "ΟΠΗ", "ΟΡ-A", (5, 5, 0.1, 5.12, 5.12, 0.5))
    ifc = m.grapse(tmp_path / "b.ifc")
    exagage(ifc, tmp_path, nimata=1)
    assert apodeixe([tmp_path / "b_3D.dxf"], ifc, tmp_path / "x", nimata=1)["synolo"] == 0
    f: Any = ifcopenshell.open(str(ifc))
    ifcopenshell.api.root.remove_product(f, product=f.by_type("IfcOpeningElement")[0])
    f.write(str(tmp_path / "neo.ifc"))
    r = apodeixe([tmp_path / "b_3D.dxf"], tmp_path / "neo.ifc", tmp_path / "x", nimata=1)
    assert _ap(r) == [("ΟΡ-A", "πλάκα", "leipei_apo_sxedio")]
    [x] = r["orofoi"][0]["apokliseis"]
    assert x["embado_montelo"] == pytest.approx(0.014, abs=0.001) and x["sto_montelo"] == ["P"]


def _katopsi(p: Path, platos: float, *, kleisto: bool = True) -> Path:
    """Επίπεδη κάτοψη άλλου προγράμματος σε εκατοστά."""
    d = neo_dxf("R2018")
    d.header["$INSUNITS"] = 5
    k = [(0, 0), (800, 0), (800, platos), (0, platos)]
    d.modelspace().add_lwpolyline(k, close=kleisto, dxfattribs={"layer": "WALLS"})
    d.saveas(p)
    return p


def test_epipedi_katopsi_me_dika_tis_layers(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = Mont([("Α", 0.0), ("Β", 3.2)])
    for o, z in (("Α", 0.0), ("Β", 3.2)):
        m.stoixeio("IfcWall", f"W{o}", o, [(0, 0, z, 8, 0.25, z + 3)])
    ifc, roloi = m.grapse(tmp_path / "b.ifc"), tmp_path / "r.json"
    roloi.write_text(json.dumps({"τοίχοι": ["WALLS"]}), encoding="utf-8")
    k = tmp_path / "k.dxf"

    def trexe(*alla: str) -> int:
        x = ["apodeixi-eisagogis", str(ifc), str(k), "--exodos", str(tmp_path / "x"), "--roloi", str(roloi)]
        return main([*x, "--nimata", "1", *alla])

    def t() -> str:
        return (tmp_path / "x" / "apodeixi_eisagogis.txt").read_text(encoding="utf-8")

    _katopsi(k, 25)
    assert trexe() == 2 and "--orofos" in capsys.readouterr().err
    assert trexe("--orofos", "k.dxf=Γ") == 2
    assert trexe("--orofos", "k.dxf=Β") == 0
    assert "Όροφος Α\n  Δεν συγκρίθηκαν τοίχοι: δεν υπάρχει σχέδιο" in t()
    _katopsi(k, 35)
    assert trexe("--orofos", "k.dxf=Β") == 1
    _katopsi(k, 25, kleisto=False)
    assert trexe("--orofos", "k.dxf=Β") == 0
    assert "Δεν συγκρίθηκαν τοίχοι: στο σχέδιο δεν κλείνουν περίγραμμα" in t()


def test_epipedi_katopsi_monosi_kai_plaka(tmp_path: Path) -> None:
    """Η μόνωση δίπλα στον τοίχο δεν είναι τοίχος, και πλάκα χωρίς δικό της layer δεν βγαίνει ως απόκλιση."""
    m = Mont([("Α", 0.0)])
    m.stoixeio("IfcWall", "W", "Α", [(0, 0, 0, 8, 0.25, 3)])
    m.stoixeio("IfcSlab", "P", "Α", [(0, 0, -0.2, 8, 6, 0)])
    d = neo_dxf("R2018")
    d.header["$INSUNITS"] = 6
    for layer, (y0, y1) in {
        "A-WALL-PATT": (0, 0.25),
        "A-WALL": (2, 2.25),  # χαμηλό στηθαίο κάτω από την τομή: περίγραμμα χωρίς γραμμοσκίαση
        "A-WALL-INSU": (-0.1, 0),
        "A-FLOR-BALC": (-1, 6),
    }.items():
        k = [(0, y0), (8, y0), (8, y1), (0, y1)]
        if layer.endswith("PATT"):
            d.modelspace().add_hatch(dxfattribs={"layer": layer}).paths.add_polyline_path(k, is_closed=True)
        else:
            d.modelspace().add_lwpolyline(k, close=True, dxfattribs={"layer": layer})
    d.saveas(tmp_path / "k.dxf")
    r = apodeixe([tmp_path / "k.dxf"], m.grapse(tmp_path / "d.ifc"), tmp_path / "x", orofoi={"k.dxf": "Α"}, nimata=1)
    assert r["synolo"] == 0
    assert r["orofoi"][0]["den_sygkrithikan"] == ["πλάκες: δεν βρέθηκε το layer τους στο σχέδιο, δώσε το με --roloi"]


def test_xamili_kolona_kato_apo_stithaio(tmp_path: Path) -> None:
    """Κολόνα που τελειώνει ανάμεσα στα δύο ύψη τομής: κρίνεται το ίδιο στο σχέδιο και στο μοντέλο."""
    m = Mont([("RF", 6.0)])
    m.stoixeio("IfcColumn", "K", "RF", [(0, 0, 6, 0.5, 0.5, 7.4)])
    m.stoixeio("IfcWall", "Σ", "RF", [(0, 0, 7.4, 6, 0.15, 8)])
    ifc = m.grapse(tmp_path / "c.ifc")
    exagage(ifc, tmp_path, nimata=1)
    assert apodeixe([tmp_path / "c_3D.dxf"], ifc, tmp_path / "x", nimata=1)["synolo"] == 0
