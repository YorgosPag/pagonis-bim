"""ΣΚΑΛ-01 φάση 6: ορθοστάτες κάγκελου, κανόνας Κ-107 (συνθετικά δεδομένα)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon

from pagonis_bim.cli import main
from pagonis_bim.skalia import KANONES, apo_simeia, kagkelo, lyse_gamma
from pagonis_bim.skalia.topothetisi import Patima

GAMMA = [(0.0, 0.0), (4.0, 0.0), (4.0, 0.9), (0.9, 0.9), (0.9, 3.0), (0.0, 3.0)]


def _ευθύ(platos: float, n: int = 6, bathos: float = 0.28) -> list[Patima]:
    # ανάβαση κατά +x· αριστερά = +y
    return [
        Patima(i + 1, ((i * bathos, 0), ((i + 1) * bathos, 0), ((i + 1) * bathos, platos), (i * bathos, platos)), 0.0)
        for i in range(n)
    ]


def test_epano_sto_patima_otan_to_platos_to_epitrepei() -> None:
    st = kagkelo(_ευθύ(0.9), kathe=2)
    assert st and all(s.stirixi == "epano" for s in st)
    for s in st:
        assert 0 < s.thesi[1] < 0.9  # μέσα στο πάτημα
    assert {s.pleura for s in st} == {"aristera", "dexia"}
    aristera = [s for s in st if s.pleura == "aristera"]
    assert all(s.thesi[1] == pytest.approx(0.9 - 0.025) for s in aristera)


def test_plai_sto_soroki_otan_to_platos_den_epitrepei() -> None:
    platos = KANONES.platos_min + 0.05  # 2 ορθοστάτες θα άφηναν < platos_min
    st = kagkelo(_ευθύ(platos), kathe=2)
    assert st and all(s.stirixi == "plai" for s in st)
    for s in st:
        assert not (0 <= s.thesi[1] <= platos)  # έξω από το πάτημα


def test_mia_pleura_epitrepei_epano_sto_oriako_platos() -> None:
    platos = KANONES.platos_min + 0.05
    assert all(s.stirixi == "epano" for s in kagkelo(_ευθύ(platos), pleures=("dexia",)))


def test_epilogi_thesewn_arxi_telos_kathe() -> None:
    st = kagkelo(_ευθύ(0.9, n=7), pleures=("aristera",), kathe=3)
    assert [s.patima for s in st] == [1, 4, 7]
    assert [s.patima for s in kagkelo(_ευθύ(0.9, n=6), pleures=("aristera",), kathe=3)] == [1, 4, 6]


def test_sfalmata() -> None:
    with pytest.raises(ValueError, match="kathe"):
        kagkelo(_ευθύ(0.9), kathe=0)
    with pytest.raises(ValueError, match="άγνωστη πλευρά"):
        kagkelo(_ευθύ(0.9), pleures=("panw",))
    with pytest.raises(ValueError, match="platos_stylou"):
        kagkelo(_ευθύ(0.9), platos_stylou=0)
    with pytest.raises(ValueError, match="ένα μόνο πάτημα"):
        kagkelo(_ευθύ(0.9, n=1))
    assert kagkelo([], pleures=("aristera",)) == []
    assert kagkelo(_ευθύ(0.9), pleures=()) == []


def test_gamma_stylous_sto_platoskalo_kai_mesa_sto_perigramma() -> None:
    pg = apo_simeia(GAMMA)
    d = lyse_gamma(pg, 2.97).diataxi
    assert d is not None
    st = kagkelo(list(d.patimata), plateia={d.k1}, kathe=2)
    poly = Polygon(pg.polygono).buffer(1e-9)
    assert all(s.stirixi == "epano" and poly.contains(Point(s.thesi)) for s in st)
    pl = [s for s in st if s.patima == d.k1]
    assert len(pl) >= 3  # πλατύσκαλο: πλευρές και των δύο κατευθύνσεων
    assert len({(round(s.thesi[0], 3), round(s.thesi[1], 3)) for s in st}) == len(st)


def test_entoli_kagkelo(tmp_path: Path) -> None:
    import ezdxf
    from ezdxf.filemanagement import readfile

    doc = ezdxf.new()
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline([(x * 100, y * 100) for x, y in GAMMA], close=True, dxfattribs={"layer": "SKALA"})
    src, out, an = tmp_path / "g.dxf", tmp_path / "p.dxf", tmp_path / "a.json"
    doc.saveas(str(src))
    base = [
        "skalia-diataxi",
        "--ypsos",
        "2.97",
        "--dxf",
        str(src),
        "--stroma",
        "SKALA",
        "--monada",
        "cm",
        "--schima",
        "gamma",
    ]
    assert main([*base, "--kagkelo", "kai-oi-dyo", "--dxf-protasi", str(out), "--anafora", str(an)]) == 0
    r = json.loads(an.read_text(encoding="utf-8"))
    assert r["kagkelo"] and {s["stirixi"] for s in r["kagkelo"]} == {"epano"}
    kyklous = [e for e in readfile(str(out)).modelspace() if e.dxftype() == "CIRCLE"]
    assert len(kyklous) == len(r["kagkelo"])
    assert main([*base, "--kagkelo", "dexia"]) == 2  # θέλει --dxf-protasi
