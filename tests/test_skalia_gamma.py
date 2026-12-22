"""ΣΚΑΛ-01 φάση 5: σκάλα Γ με πλατύσκαλο μέσα σε πολύγωνο (συνθετικά περιγράμματα, χωρίς πραγματικό IFC)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from pagonis_bim.cli import main
from pagonis_bim.skalia import KANONES, apo_simeia, elegxos, lyse_gamma

GAMMA = [(0.0, 0.0), (4.0, 0.0), (4.0, 0.9), (0.9, 0.9), (0.9, 3.0), (0.0, 3.0)]


def _metasximatise(pts: list[tuple[float, float]], gonia: float, kathrefti: bool) -> list[tuple[float, float]]:
    c, s = math.cos(math.radians(gonia)), math.sin(math.radians(gonia))
    out = []
    for x, y in pts:
        x = -x if kathrefti else x
        out.append((10 + x * c - y * s, 20 + x * s + y * c))
    return out


@pytest.mark.parametrize("gonia", [0, 90, 180, 270, 37])
@pytest.mark.parametrize("kathrefti", [False, True])
def test_gamma_mesa_sto_perigramma_se_kathe_prosanatolismo(gonia: float, kathrefti: bool) -> None:
    pg = apo_simeia(_metasximatise(GAMMA, gonia, kathrefti))
    ly = lyse_gamma(pg, 2.97)
    d = ly.diataxi
    assert d is not None and ly.eidopoiisi is None
    assert d.rixtia * d.ypsos == pytest.approx(2.97)
    assert d.k1 + d.k2 == d.rixtia and len(d.patimata) == d.rixtia - 1
    assert elegxos(list(d.skalia)) == []
    poly = Polygon(pg.polygono)
    for p in d.patimata:  # κάθε πάτημα μέσα στο περίγραμμα, τίποτα εκτός
        assert Polygon(p.gonies).difference(poly).area < 1e-9
    # τα πατήματα δεν επικαλύπτονται και καλύπτουν διαδοχικά (άθροισμα εμβαδών ≤ εμβαδόν περιγράμματος)
    synolo = sum(Polygon(p.gonies).area for p in d.patimata)
    assert synolo <= poly.area + 1e-9
    for i, p in enumerate(d.patimata):
        for q in d.patimata[i + 1 :]:
            assert Polygon(p.gonies).intersection(Polygon(q.gonies)).area < 1e-9


def test_gamma_platoskalo_kai_arithmisi() -> None:
    d = lyse_gamma(apo_simeia(GAMMA), 2.97).diataxi
    assert d is not None
    pl = d.patimata[d.k1 - 1]
    assert pl.arithmos == d.k1
    a = Polygon(pl.gonies)
    assert a.area == pytest.approx(d.platoskalo[0] * d.platoskalo[1])
    assert min(d.platoskalo) >= KANONES.platos_min
    assert [p.arithmos for p in d.patimata] == list(range(1, d.rixtia))


def test_gamma_den_xoraei() -> None:
    ly = lyse_gamma(apo_simeia([(0, 0), (2.0, 0), (2.0, 0.9), (0.9, 0.9), (0.9, 1.5), (0, 1.5)]), 2.97)
    assert ly.diataxi is None
    assert ly.eidopoiisi is not None and "δεν χωράει" in ly.eidopoiisi


def test_gamma_stenos_vrachionas() -> None:
    ly = lyse_gamma(apo_simeia([(0, 0), (4, 0), (4, 0.5), (0.5, 0.5), (0.5, 3), (0, 3)]), 2.97)
    assert ly.diataxi is None
    assert ly.eidopoiisi is not None and str(KANONES.platos_min) in ly.eidopoiisi


def test_gamma_sfalmata_scheamatos() -> None:
    with pytest.raises(ValueError, match="6 κορυφές"):
        lyse_gamma(apo_simeia([(0, 0), (4, 0), (4, 1), (0, 1)]), 2.97)
    with pytest.raises(ValueError, match="πλάγια ακμή"):
        lyse_gamma(apo_simeia([(0, 0), (4, 0), (4.5, 1), (1, 1), (1, 3), (0, 3)]), 2.97)
    with pytest.raises(ValueError, match="θετικό"):
        lyse_gamma(apo_simeia(GAMMA), 0)


def _dxf(tmp_path: Path, simeia: list[tuple[float, float]]) -> Path:
    import ezdxf

    doc = ezdxf.new()
    doc.layers.add("SKALA")
    doc.modelspace().add_lwpolyline(simeia, close=True, dxfattribs={"layer": "SKALA"})
    p = tmp_path / "g.dxf"
    doc.saveas(str(p))
    return p


def test_entoli_gamma(tmp_path: Path) -> None:
    src = _dxf(tmp_path, [(x * 100, y * 100) for x, y in GAMMA])
    out, an = tmp_path / "p.dxf", tmp_path / "a.json"
    base = ["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(src), "--stroma", "SKALA", "--monada", "cm"]
    assert main([*base, "--schima", "gamma", "--dxf-protasi", str(out), "--anafora", str(an)]) == 0
    r = json.loads(an.read_text(encoding="utf-8"))
    assert r["schima"] == "gamma" and r["lysi"]["rixtia"] == r["lysi"]["rixtia_skelos_1"] + r["lysi"]["rixtia_skelos_2"]
    assert sum(p["platoskalo"] for p in r["patimata"]) == 1
    assert out.exists()
    assert main([*base, "--schima", "gamma", "--dxf-protasi", str(out)]) == 2  # υπάρχει ήδη
    assert main(["skalia-diataxi", "--ypsos", "2.97", "--mikos", "5", "--platos", "1", "--schima", "gamma"]) == 2
