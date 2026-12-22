"""ΣΚΑΛ-01 φάση 8: κάγκελο (Κ-107) σε σκάλα Γ με λοξά σκαλιά (συνθετικά περιγράμματα)."""

from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path

import ezdxf
import pytest
from shapely.geometry import Point, Polygon

from pagonis_bim.cli import main
from pagonis_bim.skalia import KANONES, apo_simeia, kagkelo_lopa, lyse_gamma_lopa

GAMMA = [(0.0, 0.0), (4.0, 0.0), (4.0, 1.2), (1.2, 1.2), (1.2, 3.0), (0.0, 3.0)]


def _metasximatise(pts: list[tuple[float, float]], gonia: float, kathrefti: bool) -> list[tuple[float, float]]:
    c, s = math.cos(math.radians(gonia)), math.sin(math.radians(gonia))
    return [(10 + (-x if kathrefti else x) * c - y * s, 20 + (-x if kathrefti else x) * s + y * c) for x, y in pts]


@pytest.mark.parametrize("gonia", [0, 90, 37])
@pytest.mark.parametrize("kathrefti", [False, True])
def test_stuloi_lopon_sta_dyo_akra_tis_aktinas(gonia: float, kathrefti: bool) -> None:
    pg = apo_simeia(_metasximatise(GAMMA, gonia, kathrefti))
    d = lyse_gamma_lopa(pg, 2.97, 4).diataxi
    assert d is not None
    st = kagkelo_lopa(d)
    lopa = [s for s in st if d.a < s.patima <= d.a + d.n_lopa]
    assert len(lopa) == 2 * d.n_lopa  # ένας ανά πλευρά και σκαλί
    assert {s.pleura for s in lopa} == {"aristera", "dexia"}
    for s in lopa:
        r = math.dist(s.thesi, d.kentro)
        # εσωτερικός: κοντά στο στύλο (r ± μισό πλάτος)· εξωτερικός: πάνω ή λίγο έξω από το περίγραμμα
        assert r < d.r_esoteriko + 0.03 or r > 0.5
    # ένα μόνο πλευρά από κάθε λοξό είναι η εσωτερική (κοντά στο κέντρο στροφής)
    for j in range(d.n_lopa):
        ra = sorted(math.dist(s.thesi, d.kentro) for s in lopa if s.patima == d.a + 1 + j)
        assert ra[0] < d.r_esoteriko + 0.03 < ra[1]


def test_stuloi_epano_otan_xorai_to_platos() -> None:
    pg = apo_simeia(GAMMA)
    d = lyse_gamma_lopa(pg, 2.97, 4).diataxi
    assert d is not None
    poly = Polygon(pg.polygono)
    for s in kagkelo_lopa(d):
        if s.stirixi == "epano":
            assert poly.buffer(1e-6).contains(Point(s.thesi))


def test_stuloi_plai_otan_den_xorai() -> None:
    pg = apo_simeia([(0, 0), (4, 0), (4, 0.9), (0.9, 0.9), (0.9, 3.0), (0, 3.0)])
    d = lyse_gamma_lopa(pg, 2.97, 4).diataxi
    assert d is not None
    st = [
        s
        for s in kagkelo_lopa(d, kanones=dataclasses.replace(KANONES, platos_min=1.3))
        if d.a < s.patima <= d.a + d.n_lopa
    ]
    assert {s.stirixi for s in st} == {"plai"}


def test_sfalmata_kai_mia_pleura() -> None:
    d = lyse_gamma_lopa(apo_simeia(GAMMA), 2.97, 4).diataxi
    assert d is not None
    with pytest.raises(ValueError):
        kagkelo_lopa(d, pleures=("panw",))
    with pytest.raises(ValueError):
        kagkelo_lopa(d, platos_stylou=0)
    assert {s.pleura for s in kagkelo_lopa(d, pleures=("dexia",))} == {"dexia"}


def test_entoli_kagkelo_lopa(tmp_path: Path) -> None:
    dxf = tmp_path / "s.dxf"
    doc = ezdxf.new("R2018")
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline(GAMMA, close=True, dxfattribs={"layer": "SKALA"})
    doc.saveas(dxf)
    prot, an = tmp_path / "p.dxf", tmp_path / "a.json"
    base = ["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(dxf), "--stroma", "SKALA", "--schima", "gamma-lopa"]
    assert (
        main([*base, "--lopa", "4", "--kagkelo", "kai-oi-dyo", "--dxf-protasi", str(prot), "--anafora", str(an)]) == 0
    )
    r = json.loads(an.read_text(encoding="utf-8"))
    assert r["kagkelo"]
    kyklous = [e for e in ezdxf.readfile(str(prot)).modelspace() if e.dxftype() == "CIRCLE"]
    assert len(kyklous) == len(r["kagkelo"])
    assert main([*base, "--kagkelo", "dexia"]) == 2  # θέλει --dxf-protasi
