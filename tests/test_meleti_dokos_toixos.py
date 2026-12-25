"""Κενό / σχισμή ανάμεσα σε έκκεντρη δοκό και τοίχο (συνθετική γεωμετρία, καμία τιμή έργου)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from shapely.geometry import box

from pagonis_bim.meleti import dokos_toixos as dkt
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import Stoixeio, ektelese, parametroi
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo

Kouti = tuple[float, float, float, float, float, float]
ZONA = box(-1, -1, 6, 6)
PLAKA: Kouti = (-1, -1, 2.85, 6, 6, 3.0)
DOKOS: Kouti = (0, 0.125, 2.5, 4, 0.375, 3.0)


def _st(onoma: str, *koutia: Kouti) -> Stoixeio:
    kor: list[list[float]] = []
    tri: list[list[int]] = []
    for x0, y0, z0, x1, y1, z1 in koutia:
        n = len(kor)
        kor += [[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        edres = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)]
        for i in range(4):
            k = (i + 1) % 4
            edres += [(i, k, 4 + k), (i, 4 + k, 4 + i)]
        tri += [[n + a for a in e] for e in edres]
    p = (np.array(kor, dtype=float), np.array(tri, dtype=np.int64))
    e = SimpleNamespace(Name=onoma, GlobalId=onoma)
    return Stoixeio(e, float(p[0][:, 2].min()), float(p[0][:, 2].max()), p)


def _theseis(
    toixoi: list[Stoixeio],
    *,
    dokoi: tuple[Kouti, ...] = (DOKOS,),
    gemismata: tuple[Stoixeio, ...] = (),
    plakes: tuple[Kouti, ...] = (PLAKA,),
    **allages: Any,
) -> list[dkt.Thesi]:
    d = [_st(f"ΔΟΚΑΡΙ_{i}", k) for i, k in enumerate(dokoi, 1)]
    pl = [_st("ΠΛΑΚΑ", k) for k in plakes]
    return dkt.theseis(d, toixoi, [*d, *gemismata], pl, ZONA, parametroi(allages))


def test_keno_pano_apo_toixo() -> None:
    (th,) = _theseis([_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.25, 2.5))])
    assert (th.eidos, th.dokos, th.toixos, th.os_plaka) == (dkt.KENO, "ΔΟΚΑΡΙ_1", "ΤΟΙΧΟΣ", True)
    assert (th.platos, th.mikos, th.ypsos) == pytest.approx((0.125, 4.0, 0.35), abs=0.01)
    assert th.g.bounds == pytest.approx((0, 0, 4, 0.125), abs=1e-3)


def test_keno_xoris_plaka_metra_os_tin_koryfi_tis_dokou() -> None:
    (th,) = _theseis([_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.25, 2.5))], plakes=())
    assert not th.os_plaka
    assert th.ypsos == pytest.approx(0.5)
    assert "ως την πάνω στάθμη της δοκού" in dkt.evrima(th, []).t


def test_toixos_me_dyo_ypsi_dinei_keno_mono_sto_xamilo() -> None:
    (th,) = _theseis([_st("ΤΟΙΧΟΣ", (0, 0, 0, 2, 0.25, 2.5), (2, 0, 0, 4, 0.125, 2.85))])
    assert th.mikos == pytest.approx(2.0, abs=0.01)


def test_sxismi_dipla_ston_toixo() -> None:
    (th,) = _theseis([_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.1, 2.85))])
    assert th.eidos == dkt.SXISMI
    assert (th.platos, th.mikos) == pytest.approx((0.025, 4.0), abs=0.01)


@pytest.mark.parametrize(
    "toixos",
    [
        pytest.param((0, 0.125, 0, 4, 0.375, 2.5), id="ομόκεντρος"),
        pytest.param((0, 0.2, 0, 4, 0.3, 2.5), id="στενότερος κάτω από τη δοκό"),
        pytest.param((0, -0.125, 0, 4, 0.125, 2.85), id="ακουμπά"),
        pytest.param((0, -0.2, 0, 4, 0.0, 2.85), id="ανεξάρτητος"),
        pytest.param((1, -1, 0, 1.1, 0.375, 2.5), id="κάθετος"),
        pytest.param((0, 0, 0, 4, 0.25, 2.2), id="χαμηλός"),
        pytest.param((0, 0.122, 0, 4, 0.375, 2.5), id="ανοχή σχεδίασης"),
    ],
)
def test_xoris_evrima(toixos: Kouti) -> None:
    assert _theseis([_st("ΤΟΙΧΟΣ", toixos)]) == []


@pytest.mark.parametrize("toixos", [(0, 0, 0, 4, 0.25, 2.5), (0, 0, 0, 4, 0.1, 2.85)])
def test_gemisma_kleinei_ti_thesi(toixos: Kouti) -> None:
    gemisma = _st("ΣΕΝΑΖ", (0, 0, 2.5, 4, 0.125, 2.85))
    assert _theseis([_st("ΤΟΙΧΟΣ", toixos)], gemismata=(gemisma,)) == []


def test_oria_einai_parametroi() -> None:
    keno = [_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.25, 2.5))]
    sxismi = [_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.1, 2.85))]
    assert _theseis(keno, dokos_elaxisto_platos_m=0.2) == []
    assert _theseis(keno, dokos_elaxisto_mikos_m=5.0) == []
    assert _theseis(sxismi, dokos_megisto_platos_sxismis_m=0.01) == []


def test_idio_keno_mia_fora_se_epikalyptomenes_dokous() -> None:
    ths = _theseis([_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.25, 2.5))], dokoi=(DOKOS, DOKOS))
    assert len(ths) == 1


def test_grapse_plithi_kai_keimeno() -> None:
    (th,) = _theseis([_st("ΤΟΙΧΟΣ", (0, 0, 0, 4, 0.25, 2.5))])
    ev = dkt.evrima(th, [0.0, 0.0, 400.0, 12.5])
    assert ev.t.startswith("κενό 12,5 × 35 εκ. ως την πλάκα")
    d: dict[str, Any] = {"summary": {"PROSOXH": 2}, "evrimata": [{"k": "INFO"}], "res": []}
    dkt.grapse(d, [ev])
    assert d["summary"]["PROSOXH"] == 3
    assert d["evrimata"][1]["elegxos"] == dkt.ELEGXOS
    assert d["evrimata"][1]["refs"] == ["ΔΟΚΑΡΙ_1", "ΤΟΙΧΟΣ"]
    assert d["res"] == [["ΠΡΟΣΟΧΗ", ev.t]]


def test_ektelese_grafei_to_evrima_sti_selida(tmp_path: Path) -> None:
    m = _montelo()
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_ΧΑΜΗΛΟΣ", "02", [(5.5, 3.5, Z, 7, 3.75, Z + 2.5)])
    m.stoixeio("IfcBeam", "ΔΟΚΑΡΙ_ΕΚΚΕΝΤΡΟ", "02", [(5.5, 3.625, Z + 2.5, 7, 3.875, Z + 3)])
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΟΡΟΦΟΥ", "03", [(0, 0, Z + 2.85, 8, 6, Z + 3)])
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_ΠΑΤΑΡΙΟΥ", "02", [(5.5, 1.5, Z, 7, 1.75, Z + 2.5)])
    m.stoixeio("IfcBeam", "ΔΟΚΙΔΕΣ_ΠΑΤΑΡΙΟΥ", "02", [(5.5, 1.625, Z + 2.5, 7, 1.875, Z + 3)])
    ifc = m.grapse(tmp_path / "s.ifc")
    ap = ektelese(ifc, tmp_path / "ex", par=parametroi(ALLAGES), akinita=[AK], nimata=1, kanones=kn.diavase())
    d = json.loads((tmp_path / "ex" / f"{AK}.json").read_text("utf-8"))
    dika = [e for e in d["evrimata"] if "ΔΟΚΑΡΙ_ΕΚΚΕΝΤΡΟ" in e["refs"]]
    assert [e["elegxos"] for e in dika] == [dkt.ELEGXOS]
    assert not any("ΔΟΚΙΔΕΣ_ΠΑΤΑΡΙΟΥ" in e["refs"] for e in d["evrimata"])
    assert "μήκος 150 εκ." in dika[0]["t"]
    assert dika[0]["bbox"] == [550.0, 350.0, 700.0, 362.5]
    assert "κενό 12,5 × 35 εκ. ως την πλάκα" in dika[0]["t"]
    assert ap.anafora["akinita"][0]["prosoxi"] == sum(e["k"] == "ΠΡΟΣΟΧΗ" for e in d["evrimata"])
    synolo = d["summary"]["PROSOXH"]
    assert f"{synolo} προσοχή" in next(x for x in d["fields"] if x[0] == "Έλεγχος")[1]
    assert ["ΠΡΟΣΟΧΗ", dika[0]["t"]] in d["res"]
