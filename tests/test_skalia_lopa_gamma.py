"""ΣΚΑΛ-01 φάση 7: σκάλα Γ με λοξά σκαλιά στη στροφή (συνθετικά περιγράμματα, χωρίς πραγματικό IFC)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from pagonis_bim.cli import main
from pagonis_bim.skalia import KANONES, apo_simeia, elegxos, lyse_gamma_lopa

GAMMA = [(0.0, 0.0), (4.0, 0.0), (4.0, 0.9), (0.9, 0.9), (0.9, 3.0), (0.0, 3.0)]


def _metasximatise(pts: list[tuple[float, float]], gonia: float, kathrefti: bool) -> list[tuple[float, float]]:
    c, s = math.cos(math.radians(gonia)), math.sin(math.radians(gonia))
    return [(10 + (-x if kathrefti else x) * c - y * s, 20 + (-x if kathrefti else x) * s + y * c) for x, y in pts]


@pytest.mark.parametrize("gonia", [0, 90, 180, 270, 37])
@pytest.mark.parametrize("kathrefti", [False, True])
def test_lopa_mesa_sto_perigramma_se_kathe_prosanatolismo(gonia: float, kathrefti: bool) -> None:
    pg = apo_simeia(_metasximatise(GAMMA, gonia, kathrefti))
    ly = lyse_gamma_lopa(pg, 2.97)
    d = ly.diataxi
    assert d is not None and ly.eidopoiisi is None
    assert d.rixtia * d.ypsos == pytest.approx(2.97)
    assert d.a + d.n_lopa + d.b == d.rixtia - 1 == len(d.patimata)
    assert elegxos(list(d.skalia)) == []
    poly = Polygon(pg.polygono)
    for p in d.patimata:
        assert Polygon(p.gonies).difference(poly).area < 1e-9
    for i, p in enumerate(d.patimata):
        for q in d.patimata[i + 1 :]:
            assert Polygon(p.gonies).intersection(Polygon(q.gonies)).area < 1e-9


def test_lopa_kanones_lopon_kai_gonia() -> None:
    d = lyse_gamma_lopa(apo_simeia(GAMMA), 2.97, 4).diataxi
    assert d is not None and d.n_lopa == 4
    lopa = d.skalia[d.a : d.a + d.n_lopa]
    assert all(s.esoteriko is not None and s.esoteriko >= KANONES.esoteriko_min - 1e-9 for s in lopa)
    assert all(s.patima >= KANONES.patima_min - 1e-9 for s in lopa)
    assert d.patima_lopon == pytest.approx((d.r_esoteriko + 0.6) * math.pi / 8)
    assert min(0.9, 0.9) >= d.r_esoteriko + KANONES.patima_apo_esoterikh - 1e-9  # η γραμμή βάδισης χωράει


def test_lopa_den_xoraei() -> None:
    pg = apo_simeia([(0, 0), (2.0, 0), (2.0, 0.9), (0.9, 0.9), (0.9, 1.5), (0, 1.5)])
    ly = lyse_gamma_lopa(pg, 2.97)
    assert ly.diataxi is None and "δεν χωράει στο περίγραμμα" in (ly.eidopoiisi or "")


def test_lopa_stenos_vrachionas() -> None:
    pg = apo_simeia([(0, 0), (4.0, 0), (4.0, 0.5), (0.5, 0.5), (0.5, 3.0), (0, 3.0)])
    ly = lyse_gamma_lopa(pg, 2.97)
    assert ly.diataxi is None and "μικρότερο από το ελάχιστο" in (ly.eidopoiisi or "")


def test_lopa_sfalmata() -> None:
    pg = apo_simeia(GAMMA)
    with pytest.raises(ValueError):
        lyse_gamma_lopa(pg, 0)
    with pytest.raises(ValueError):
        lyse_gamma_lopa(pg, 2.97, 0)


def _dxf(arxeio: Path) -> None:
    from ezdxf.filemanagement import new

    doc = new("R2010")
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline(GAMMA, close=True, dxfattribs={"layer": "SKALA"})
    doc.saveas(str(arxeio))


def test_entoli_lopa_gamma(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dxf, prot, anafora = tmp_path / "s.dxf", tmp_path / "p.dxf", tmp_path / "a.json"
    _dxf(dxf)
    arg = ["--dxf", str(dxf), "--stroma", "SKALA", "--schima", "gamma-lopa", "--lopa", "4"]
    kodikos = main(["skalia-diataxi", "--ypsos", "2.97", *arg, "--dxf-protasi", str(prot), "--anafora", str(anafora)])
    assert kodikos == 0 and "λοξά" in capsys.readouterr().out
    a = json.loads(anafora.read_text(encoding="utf-8"))
    assert a["schima"] == "gamma-lopa" and a["lysi"]["lopa"] == 4
    assert sum(1 for p in a["patimata"] if p["lopo"]) == 4 and all(p["ektos_m2"] == 0 for p in a["patimata"])
    assert prot.exists()


def test_entoli_lopa_den_xoraei_kai_chorish_dxf(tmp_path: Path) -> None:
    dxf = tmp_path / "s.dxf"
    from ezdxf.filemanagement import new

    doc = new("R2010")
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline(
        [(0, 0), (2.0, 0), (2.0, 0.9), (0.9, 0.9), (0.9, 1.5), (0, 1.5)], close=True, dxfattribs={"layer": "SKALA"}
    )
    doc.saveas(str(dxf))
    assert (
        main(["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(dxf), "--stroma", "SKALA", "--schima", "gamma-lopa"])
        == 1
    )
    assert main(["skalia-diataxi", "--ypsos", "2.97", "--mikos", "4", "--platos", "1", "--schima", "gamma-lopa"]) == 2
