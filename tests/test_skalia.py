"""ΣΚΑΛ-01: κανονισμός σκαλιών και λύτης ευθέος σκέλους."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pagonis_bim.cli import main
from pagonis_bim.skalia import KANONES, Skalopati, elegxos, lyse


def test_elegxos_entaxei() -> None:
    assert elegxos([Skalopati(0.17, 0.29, 0.08)]) == []


def test_elegxos_parabaseis() -> None:
    ev = elegxos([Skalopati(0.20, 0.20, 0.05, 2.0)])
    assert {e.kanonas for e in ev} == {"ypsos", "patima", "esoteriko", "eleftheros_ypsos"}


def test_elegxos_dipli_synolo() -> None:
    assert [e.kanonas for e in elegxos([Skalopati(0.14, 0.25)])] == ["2Y+P"]


def test_lysi_xoraei() -> None:
    ly = lyse(ypsos_orofou=2.97, mikos=5.0, platos=0.9)
    d = ly.diataxi
    assert d is not None
    assert d.rixtia * d.ypsos == pytest.approx(2.97)
    assert elegxos(list(d.skalia)) == []
    assert d.mikos_skalas <= 5.0
    assert ly.eidopoiisi is None


def test_lysi_oxi_se_mikro_perigramma() -> None:
    ly = lyse(ypsos_orofou=2.97, mikos=2.0, platos=0.9)
    assert ly.diataxi is None
    assert ly.ypologismeno_mikos_elaxisto is not None
    assert ly.ypologismeno_mikos_elaxisto > 2.0
    assert ly.eidopoiisi is not None
    assert "δεν χωράει" in ly.eidopoiisi


def test_lysi_stenos_platos() -> None:
    ly = lyse(ypsos_orofou=2.97, mikos=5.0, platos=0.5)
    assert ly.diataxi is None
    assert ly.eidopoiisi is not None
    assert str(KANONES.platos_min) in ly.eidopoiisi


def test_lysi_adynato_ypsos() -> None:
    assert lyse(ypsos_orofou=0.05, mikos=5.0, platos=0.9).diataxi is None


def test_lysi_arnitika() -> None:
    with pytest.raises(ValueError, match="θετικά"):
        lyse(ypsos_orofou=0, mikos=5.0, platos=0.9)


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    anafora = tmp_path / "a.json"
    assert (
        main(["skalia-diataxi", "--ypsos", "2.97", "--mikos", "5", "--platos", "0.9", "--anafora", str(anafora)]) == 0
    )
    assert "ρίχτια" in capsys.readouterr().out
    assert json.loads(anafora.read_text(encoding="utf-8"))["lysi"]["rixtia"] > 0
    assert (
        main(["skalia-diataxi", "--ypsos", "2.97", "--mikos", "5", "--platos", "0.9", "--anafora", str(anafora)]) == 2
    )
    assert main(["skalia-diataxi", "--ypsos", "2.97", "--mikos", "2", "--platos", "0.9"]) == 1
    assert main(["skalia-diataxi", "--ypsos", "-1", "--mikos", "2", "--platos", "0.9"]) == 2


def test_lopa_diapason_kai_elegxos() -> None:
    from pagonis_bim.skalia import diapason_aktinas, skalopatia_lopon

    d = diapason_aktinas(ypsos=0.17, n=4, gonia_moires=90)
    assert d is not None
    for r in (d.elaxisti, (d.elaxisti + d.megisti) / 2, d.megisti):
        assert elegxos(skalopatia_lopon(ypsos=0.17, n=4, gonia_moires=90, r_esoteriko=r)) == []
    assert elegxos(skalopatia_lopon(ypsos=0.17, n=4, gonia_moires=90, r_esoteriko=d.elaxisti - 0.02))
    assert elegxos(skalopatia_lopon(ypsos=0.17, n=4, gonia_moires=90, r_esoteriko=d.megisti + 0.02))


def test_lopa_adynato_kai_arnitika() -> None:
    from pagonis_bim.skalia import diapason_aktinas, skalopatia_lopon

    assert diapason_aktinas(ypsos=0.17, n=1, gonia_moires=90) is None  # ένα σκαλί στις 90°: πάτημα > ανώτατο
    with pytest.raises(ValueError, match="gonia"):
        skalopatia_lopon(ypsos=0.17, n=0, gonia_moires=90, r_esoteriko=0.1)
    with pytest.raises(ValueError, match="gonia"):
        diapason_aktinas(ypsos=0.17, n=4, gonia_moires=0)


def _dxf(tmp_path: Path, simeia: list[tuple[float, float]], stroma: str = "SKALA", kleisti: bool = True) -> Path:
    import ezdxf

    doc = ezdxf.new()
    doc.layers.add(stroma)
    doc.modelspace().add_lwpolyline(simeia, close=kleisti, dxfattribs={"layer": stroma})
    p = tmp_path / "s.dxf"
    doc.saveas(str(p))
    return p


def test_perigramma_orthogonio_kai_klisi(tmp_path: Path) -> None:
    from pagonis_bim.skalia import diavase_perigramma

    p = diavase_perigramma(_dxf(tmp_path, [(0, 0), (400, 0), (400, 90), (0, 90)]), "SKALA", "cm")
    assert (round(p.mikos, 3), round(p.platos, 3), p.orthogonio) == (4.0, 0.9, True)
    # στραμμένο 45°: το ελάχιστο ορθογώνιο το βρίσκει ίδιο
    q = diavase_perigramma(_dxf(tmp_path, [(0, 0), (2.828, 2.828), (2.192, 3.464), (-0.636, 0.636)]), "SKALA")
    assert round(q.mikos, 2) == 4.0 and round(q.platos, 2) == 0.9
    # Γ-πολύγωνο: το ορθογώνιο είναι ανώτατο όριο, όχι ταύτιση
    g = diavase_perigramma(_dxf(tmp_path, [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]), "SKALA")
    assert g.orthogonio is False


def test_perigramma_sfalmata(tmp_path: Path) -> None:
    from pagonis_bim.skalia import apo_simeia, diavase_perigramma

    with pytest.raises(ValueError, match="0 κλειστές"):
        diavase_perigramma(_dxf(tmp_path, [(0, 0), (4, 0), (4, 1)], kleisti=False), "SKALA")
    with pytest.raises(ValueError, match="άγνωστη"):
        apo_simeia([(0, 0), (1, 0), (1, 1)], "km")
    with pytest.raises(ValueError, match="3 σημεία"):
        apo_simeia([(0, 0), (1, 0)])
    with pytest.raises(ValueError, match="έγκυρο"):
        apo_simeia([(0, 0), (1, 1), (1, 0), (0, 1)])


def test_entoli_dxf(tmp_path: Path) -> None:
    import argparse

    from pagonis_bim.entoles import skalia_diataxi as e

    p = _dxf(tmp_path, [(0, 0), (4, 0), (4, 1), (0, 1)])
    ap = e.parser(argparse.ArgumentParser().add_subparsers())
    ns = ap.parse_args(["--ypsos", "2.8", "--dxf", str(p), "--stroma", "SKALA", "--anafora", str(tmp_path / "a.json")])
    assert e.trexe(ns) in (0, 1)
    assert '"perigramma"' in (tmp_path / "a.json").read_text(encoding="utf-8")
    assert e.trexe(ap.parse_args(["--ypsos", "2.8", "--dxf", str(p)])) == 2
    assert e.trexe(ap.parse_args(["--ypsos", "2.8"])) == 2


def test_topothetisi_orthogonio_kai_dxf_protasi(tmp_path: Path) -> None:
    from ezdxf.filemanagement import readfile

    from pagonis_bim.skalia import apo_simeia, grapse_dxf, topothetise

    per = apo_simeia([(0, 0), (500, 0), (500, 90), (0, 90)], "cm")
    d = lyse(ypsos_orofou=2.97, mikos=per.mikos, platos=per.platos).diataxi
    assert d is not None
    ps = topothetise(per, d)
    assert len(ps) == d.rixtia - 1
    assert all(p.ektos == 0 for p in ps)
    assert max(x for p in ps for x, _ in p.gonies) == pytest.approx(d.mikos_skalas)
    out = tmp_path / "protasi.dxf"
    grapse_dxf(out, per, ps, "cm")
    doc = readfile(str(out))
    assert len(doc.modelspace().query('LWPOLYLINE[layer=="SKALA_PROTASI"]')) == len(ps)


def test_topothetisi_mi_orthogonio_ektos() -> None:
    from pagonis_bim.skalia import apo_simeia, topothetise

    per = apo_simeia([(0, 0), (5, 0), (5, 0.9), (2, 0.9), (2, 0.7), (0, 0.7)])  # σκαλοπάτι στη γωνία
    d = lyse(ypsos_orofou=2.97, mikos=per.mikos, platos=per.platos).diataxi
    assert d is not None
    assert any(p.ektos > 0 for p in topothetise(per, d))
    with pytest.raises(ValueError, match="γωνίες"):
        from pagonis_bim.skalia import Perigramma

        topothetise(Perigramma(5, 1, 5, True), d)


def test_entoli_dxf_protasi(tmp_path: Path) -> None:
    src = _dxf(tmp_path, [(0, 0), (500, 0), (500, 90), (0, 90)])
    out = tmp_path / "p.dxf"
    base = ["skalia-diataxi", "--ypsos", "2.97", "--dxf", str(src), "--stroma", "SKALA", "--monada", "cm"]
    assert main([*base, "--dxf-protasi", str(out), "--anafora", str(tmp_path / "a.json")]) == 0
    assert out.exists()
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["patimata"]
    assert main([*base, "--dxf-protasi", str(out)]) == 2  # υπάρχει ήδη
    assert main([*base, "--dxf-protasi", str(src), "--force"]) == 2  # ποτέ το αρχικό
    assert main(["skalia-diataxi", "--ypsos", "2.97", "--mikos", "5", "--platos", "1", "--dxf-protasi", "x.dxf"]) == 2
