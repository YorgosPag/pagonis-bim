"""ΡΟΗ-3D-06: το αρχείο θέασης του `dxf-3d` και το φράγμα στην επιστροφή (μόνο συνθετικά IFC)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from ezdxf.filemanagement import readfile

from pagonis_bim.cli import main
from pagonis_bim.dxf3d import APPID, exagage, grapse_xdata, stoixeia
from pagonis_bim.dxf3d import emfanisi as em
from pagonis_bim.dxf3d.theasi import KATALIXI, arnisou_theasi, einai_theasi
from pagonis_bim.plegma import plegmata
from test_dxf3d import _anoigma, _ktirio_xromata, _vafi
from test_symfiliosi import Mont


@pytest.fixture
def ktirio(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    ifc, g = _ktirio_xromata(tmp_path / "D.ifc")
    exagage(ifc, tmp_path / "x", nimata=1)
    return ifc, g


def _theasi(p: Path) -> Path:
    return p / "x" / f"D{KATALIXI}"


def _ogkos(e: Any) -> float:
    v = np.array([tuple(x) for x in e.vertices])
    return abs(sum(float(np.linalg.det(v[list(f)])) for f in e.faces)) / 6


def test_kleista_plegmata_me_kommena_anoigmata(ktirio: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    _, g = ktirio
    d = readfile(_theasi(tmp_path))
    o = {stoixeia(e)["GlobalId"]: e for e in d.modelspace()}
    assert set(o) == {g["Τ"], g["ΤΖ"], g["Κ"]}  # χωρίς χώρο και άνοιγμα
    assert {e.dxftype() for e in o.values()} == {"MESH"}
    assert _ogkos(o[g["Τ"]]) == pytest.approx((4 * 3 - 1) * 0.2)
    akmes: dict[frozenset[int], int] = {}
    for f in o[g["Τ"]].faces:
        for a, b in zip(f, (*f[1:], f[0]), strict=True):
            akmes[frozenset((a, b))] = akmes.get(frozenset((a, b)), 0) + 1
    assert set(akmes.values()) == {2}  # κλειστό
    assert o[g["Τ"]].dxf.layer == "ΚΟΙΝΟ" and o[g["ΤΖ"]].transparency == pytest.approx(0.6, abs=0.01)
    assert em.poiotita_fotismou(d) == em.ANA_OPSI and not d.audit().errors


@pytest.mark.parametrize("arxeio", ["D_3D.dxf", f"D{KATALIXI}"])
def test_ta_oria_tou_sxediou_einai_tou_ktiriou(
    arxeio: str, ktirio: tuple[Path, dict[str, str]], tmp_path: Path
) -> None:
    d = readfile(tmp_path / "x" / arxeio)
    simeia = np.array([tuple(v) for e in readfile(_theasi(tmp_path)).modelspace() for v in e.vertices])
    a, b = (np.array(tuple(d.header[k])) for k in ("$EXTMIN", "$EXTMAX"))
    assert (a <= simeia.min(0) + 1e-6).all() and (b >= simeia.max(0) - 1e-6).all()  # όλο το κτίριο μέσα
    assert (b - a).max() < 10  # και όχι οι κενές τιμές 1e20


def test_kathe_meros_me_to_diko_tou_xroma(tmp_path: Path) -> None:
    m = Mont([("00", 0.0)])
    t = m.stoixeio("IfcWall", "Τ", "00", [(0, 0, 0, 4, 0.2, 3)])
    _anoigma(m, t, "ΑΝ", "00", (1, 0, 1, 2, 0.2, 2))
    p = m.stoixeio("IfcWindow", "Π", "00", [(1, 0, 1, 2, 0.02, 2)])
    p.Representation = None
    plaisio = m.stoixeio("IfcMember", "ΚΑΣΑ", "00", [(1, 0.05, 1, 2, 0.1, 1.1)])
    tzami = m.stoixeio("IfcPlate", "ΤΖΑΜΙ", "00", [(1, 0.07, 1.1, 2, 0.08, 2)])
    _vafi(m, plaisio, (0.0, 0.0, 1.0))
    _vafi(m, tzami, (0.0, 1.0, 1.0), 0.5)
    ifcopenshell.api.aggregate.assign_object(m.f, products=[plaisio, tzami], relating_object=p)
    exagage(m.grapse(tmp_path / "D.ifc"), tmp_path / "x", nimata=1)
    o = {stoixeia(e)["Name"]: e for e in readfile(_theasi(tmp_path)).modelspace()}
    assert set(o) == {"Τ", "ΚΑΣΑ", "ΤΖΑΜΙ"}
    assert (o["ΚΑΣΑ"].dxf.true_color, o["ΤΖΑΜΙ"].dxf.true_color) == (0x0000FF, 0x00FFFF)
    assert o["ΚΑΣΑ"].dxf.layer == o["ΤΖΑΜΙ"].dxf.layer == "IfcWindow"  # το layer του παραθύρου


@pytest.mark.parametrize("entoli", ["dxf-elegxos", "apodeixi-eisagogis"])
def test_i_epistrofi_to_arneitai(
    entoli: str, ktirio: tuple[Path, dict[str, str]], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ifc, _ = ktirio
    p, e = str(_theasi(tmp_path)), tmp_path / "e"
    orisma = [p, "--ifc", str(ifc)] if entoli == "dxf-elegxos" else [str(ifc), p, "--nimata", "1"]
    assert main([entoli, *orisma, "--exodos", str(e)]) != 0
    if entoli == "dxf-elegxos":
        t = (e / "elegxos_eisodou.txt").read_text(encoding="utf-8")
        assert "δεν επιστρέφει στο μοντέλο" in t and "Επιβεβαίωσε" not in t
    else:
        assert "δεν επιστρέφει στο μοντέλο" in capsys.readouterr().err


@pytest.mark.parametrize("se_block", [False, True])
def test_kommati_theasis_mesa_se_allo_arxeio(
    se_block: bool, ktirio: tuple[Path, dict[str, str]], tmp_path: Path
) -> None:
    d = neo_dxf("R2018")
    x = d.blocks.new("ΞΕΝΟ") if se_block else d.modelspace()
    d.appids.new(APPID)
    pigi = readfile(_theasi(tmp_path)).modelspace()[0]
    grapse_xdata(x.add_lwpolyline([(0, 0), (1, 0), (1, 1)]), stoixeia(pigi), {})
    if se_block:
        assert not einai_theasi(d)  # ορισμός που δεν χρησιμοποιείται δεν μετρά
        d.modelspace().add_blockref("ΞΕΝΟ", (0, 0))
    with pytest.raises(ValueError, match="κομμάτια από αρχείο θέασης"):
        arnisou_theasi(d, "allo.dxf")


def test_to_arxeio_epexergasias_pernaei(ktirio: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    arnisou_theasi(readfile(tmp_path / "x" / "D_3D.dxf"), "D_3D.dxf")


def test_epanalamvanomeno_sxima_mia_fora(tmp_path: Path) -> None:
    m = Mont([("00", 0.0)])
    skala = [(0.1 * i, 0.0, 0.0, 0.1 * i + 0.05, 0.1, 0.1 * (i + 1)) for i in range(10)]  # 120 τρίγωνα
    ola = [m.stoixeio("IfcDiscreteAccessory", f"Χ{i}", "00", skala) for i in range(3)]
    for i, e in enumerate(ola):
        w = np.eye(4)
        c, s = np.cos(0.7 * i), np.sin(0.7 * i)
        w[:3, :3] = [[c, -s, 0], [s, c, 0], [0, 0, 1]] if i < 2 else [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
        w[:3, 3] = 3 * i, 1, 0.5 * i
        ifcopenshell.api.geometry.edit_object_placement(m.f, product=e, matrix=w)
    ifc = m.grapse(tmp_path / "D.ifc")
    exagage(ifc, tmp_path / "x", nimata=1)
    d = readfile(_theasi(tmp_path))
    o = {stoixeia(e)["GlobalId"]: e for e in d.modelspace()}
    assert {e.dxftype() for e in o.values()} == {"INSERT"} and len({e.dxf.name for e in o.values()}) == 1
    f = ifcopenshell.open(str(ifc))
    for g in o:
        e = f.by_guid(g)
        v = plegmata(f, [e], nimata=1)[e.id()][0]
        (q,) = o[g].virtual_entities()
        k = np.array([tuple(p) for p in q.vertices])
        apostasi = np.linalg.norm(k[:, None] - v[None], axis=2)
        assert max(apostasi.min(0).max(), apostasi.min(1).max()) < 1e-4  # κάθε κορυφή στη θέση της
        assert stoixeia(o[g])["Arxeio"] == "ΘΕΑΣΗ, δεν επιστρέφει"
    # και το σχήμα μέσα στο block: μετά από EXPLODE μένει μόνο αυτό
    (q,) = d.blocks[next(iter(o.values())).dxf.name]
    assert stoixeia(q)["Arxeio"] == "ΘΕΑΣΗ, δεν επιστρέφει"


def test_fyllarakia_pagomena_kai_tzamia_diafana(tmp_path: Path) -> None:
    m = Mont([("00", 0.0)])
    k = {
        o: m.stoixeio(klasi, n, "00", [(i, 0, 0, i + 0.9, 0.02, 1)])
        for i, (klasi, n, o) in enumerate(
            [
                ("IfcShadingDevice", "Φ", "ΦΥΛΛΑΡΑΚΙ"),
                ("IfcShadingDevice", "Κ", "ΚΟΥΤΙ"),
                ("IfcPlate", "ΤΖ", "ΥΑΛΟΠΙΝΑΚΑΣ"),
                ("IfcPlate", "ΤΖ2", "ΥΑΛΟΠΙΝΑΚΑΣ "),
            ]
        )
    }
    for o, e in k.items():
        e.ObjectType = o.strip()
        _vafi(m, e, (0.2, 0.2, 0.2), 0.95 if e.Name == "ΤΖ2" else 0.0)
    ifc = m.grapse(tmp_path / "D.ifc")
    an = exagage(ifc, tmp_path / "x", nimata=1)
    d = readfile(_theasi(tmp_path))
    e = {stoixeia(x)["Name"]: x for x in d.modelspace()}
    pagomena = {y.dxf.name for y in d.layers if y.is_frozen()}
    assert e["Φ"].dxf.layer in pagomena and not {e[n].dxf.layer for n in ("Κ", "ΤΖ", "ΤΖ2")} & pagomena
    assert e["ΤΖ"].transparency == pytest.approx(0.7, abs=0.01)
    assert e["ΤΖ2"].transparency == pytest.approx(0.9, abs=0.01)  # του IFC, στο όριο του AutoCAD
    assert e["Κ"].transparency == 0
    (evrima,) = [v for x, v in an["evrimata"].items() if x.startswith("τζάμι αδιαφανές")]
    assert len(evrima) == 1 and "«ΤΖ»" in evrima[0]
    exagage(ifc, tmp_path / "x", nimata=1, diafaneia_tzamion=0, force=True)
    e = {stoixeia(x)["Name"]: x for x in readfile(_theasi(tmp_path)).modelspace()}
    assert e["ΤΖ"].transparency == 0
