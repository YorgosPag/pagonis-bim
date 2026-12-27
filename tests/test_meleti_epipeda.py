"""ADR-0009: μεζονέτα = ένα JSON ανά ακίνητο, μία πλήρης μελέτη ανά επίπεδο (μόνο συνθετικό IFC στο tmp_path)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import pytest

from pagonis_bim.entoles_koina import bcf
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import kleidi as kl
from pagonis_bim.meleti.paragogi import (
    ARXEIO_BCF,
    PSET_MELETIS_AKINITOU,
    diavase,
    ektelese,
    elegxos_symvolaiou,
    evrimata_dokou_toixou,
    meleti_akinitou,
    orofoi_akinitou,
    parametroi,
)
from test_domatia import _xoros
from test_meleti_akiniton import ALLAGES, GEITONAS, _montelo, _pset
from test_symfiliosi import Mont

ME = "A-ME-2.05"
X0 = 20.0  # μακριά από τα άλλα ακίνητα του συνθετικού ορόφου
Kouti = tuple[float, float, float, float]


def _domatio_se(m: Mont, orofos: str, z: float, onoma: str, kat: str, k: Kouti) -> None:
    """Δωμάτιο της μεζονέτας, σε όποιον όροφο."""
    x0, y0, x1, y1 = k
    e = _xoros(m, onoma, orofos, (x0, y0, z, x1, y1, z + 2.85), "ΔΩΜΑΤΙΟ")
    e.LongName = onoma
    _pset(m, e, "Pset_SpaceCommon", {"Category": kat})
    _pset(m, e, "PGH_Δωμάτιο", {"Κωδικός_ακινήτου": ME})


def _montelo_mezonetas() -> Mont:
    """Το μονώροφο μοντέλο και μία μεζονέτα: όροφος 02 (z 6) υπνοδωμάτιο + λουτρό, όροφος 03 (z 9) σαλόνι + χολ."""
    m = _montelo()
    # ο πάνω χώρος γράφεται πρώτος: η σειρά των επιπέδων βγαίνει από τη στάθμη, όχι από τη σειρά στο αρχείο
    for orofos, z, (x1, y1) in (("03", 9.0, (X0 + 7, 5)), ("02", 6.0, (X0 + 8, 6))):
        e = _xoros(m, ME, orofos, (X0, 0, z, x1, y1, z + 2.85))
        e.LongName = f"Μεζονέτα {ME}"
        _pset(m, e, "PGH_Χώρος_ακινήτου", {"Κωδικός_ακινήτου": ME})
        if orofos == "02":
            _pset(m, e, PSET_MELETIS_AKINITOU, {"Parallagh": "Π1", "Ekdosi": "P07"})
        for onoma, k in {
            f"ΝΟΤΙΟΣ_{orofos}": (X0, -0.25, x1, 0),
            f"ΒΟΡΕΙΟΣ_{orofos}": (X0, y1, x1, y1 + 0.25),
            f"ΔΥΤΙΚΟΣ_{orofos}": (X0 - 0.25, 0, X0, y1),
            f"ΑΝΑΤΟΛΙΚΟΣ_{orofos}": (x1, 0, x1 + 0.25, y1),
        }.items():
            m.stoixeio("IfcWall", onoma, orofos, [(k[0], k[1], z, k[2], k[3], z + 3)])
        m.stoixeio("IfcDoor", f"ΠΟΡΤΑ_{orofos}", orofos, [(X0 + 1, -0.2, z, X0 + 2, -0.05, z + 2.2)])
    _domatio_se(m, "02", 6.0, "ΥΠΝΟΔΩΜΑΤΙΟ", "ΥΠΝΟΔΩΜΑΤΙΟ", (X0, 0, X0 + 5, 6))
    _domatio_se(m, "02", 6.0, "ΛΟΥΤΡΟ", "ΛΟΥΤΡΟ/WC", (X0 + 5.1, 0, X0 + 8, 6))
    _domatio_se(m, "03", 9.0, "ΣΑΛΟΝΙ – ΚΟΥΖΙΝΑ", "ΚΟΥΖΙΝΑ", (X0, 0, X0 + 7, 5))
    return m


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo_mezonetas().grapse(tmp_path_factory.mktemp("ifc") / "mezoneta.ifc")


def _thesi() -> dict[str, Any]:
    def orofos(fp: int, *akinita: tuple[str, float]) -> dict[str, Any]:
        return {
            "fp": fp,
            "arxeio": f"A-FP{fp:02d}_DOKIMI.dxf",
            "akinita": [{"kwd": k, "poly": [[x, 0], [x + 8, 0], [x + 8, 6], [x, 6]]} for k, x in akinita],
            "koinoxrista": [[[0, 6], [8, 6], [8, 9], [0, 9]]],
            "imiypaithrioi": [],
        }

    perigramma = [[0, 0], [28, 0], [28, 9], [0, 9]]
    return {
        "oikopedo": {"oria": [-5, -5, 35, 15], "grammes_C-PROP-SBCK": [[[-5, -5], [35, -5]]]},
        "ktiria": {"Α": perigramma, "Β": perigramma},
        "orofoi": [orofos(2, (GEITONAS, 8.25), (ME, X0)), orofos(3, (ME, X0))],
    }


@pytest.fixture(scope="module")
def exodos(ifc: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    f = tmp_path_factory.mktemp("meletes")
    ektelese(ifc, f, par=parametroi(ALLAGES), nimata=1, kanones=kn.diavase(None), thesi=_thesi())
    return f


@pytest.fixture(scope="module")
def mezoneta(exodos: Path) -> dict[str, Any]:
    d: dict[str, Any] = json.loads((exodos / f"{ME}.json").read_text("utf-8"))
    return d


def test_orofoi_apo_tis_stathmes(ifc: Path) -> None:
    par = parametroi(ALLAGES)
    m = diavase(ifcopenshell.open(str(ifc)), par, nimata=1)
    assert orofoi_akinitou(m, ME, par) == ["02", "03"]
    assert orofoi_akinitou(m, GEITONAS, par) == ["02"]
    with pytest.raises(ValueError, match="δεν υπάρχει στο IFC"):
        orofoi_akinitou(m, "A-ME-9.99", par)
    with pytest.raises(ValueError, match="δεν έχει επίπεδο στον όροφο 01"):
        meleti_akinitou(m, ME, par, orofos="01")
    assert evrimata_dokou_toixou(m, ME, par, "03") == []


def test_kathe_epipedo_exei_diki_tou_pliri_meleti(mezoneta: dict[str, Any]) -> None:
    kato, pano = mezoneta["epipeda"]
    assert [kato["orofos"], pano["orofos"]] == ["02", "03"]
    assert [kato["onoma"], pano["onoma"]] == ["2ος", "3ος"]
    assert [kato["stathmi_m"], pano["stathmi_m"]] == [6.0, 9.0]
    assert [kato["emvado"], pano["emvado"]] == [47.4, 35.0]
    assert "meleti" not in kato  # το κατώτερο είναι το ίδιο το αρχείο: καμία διπλή εγγραφή
    p = pano["meleti"]
    assert "epipeda" not in p
    assert {r["name"] for r in mezoneta["rooms"]} == {"ΥΠΝΟΔΩΜΑΤΙΟ", "ΛΟΥΤΡΟ"}
    assert {r["name"] for r in p["rooms"]} == {"ΣΑΛΟΝΙ – ΚΟΥΖΙΝΑ"}
    assert [a["code"] for a in mezoneta["anoigmata"]] == ["ΠΟΡΤΑ_02"]
    assert [a["code"] for a in p["anoigmata"]] == ["ΠΟΡΤΑ_03"]
    assert len(p["walls"]) >= 4 and not {w["global_id"] for w in p["walls"]} & {
        w["global_id"] for w in mezoneta["walls"]
    }
    assert p["epipla"] and p["paragogi"]["orofos"] == "03"
    assert p["paragogi"]["sha256_ifc"] == mezoneta["paragogi"]["sha256_ifc"]
    assert p["paragogi"]["global_id"] != mezoneta["paragogi"]["global_id"]


def test_symvolaio_kai_stoixeia_akinitou(mezoneta: dict[str, Any]) -> None:
    assert elegxos_symvolaiou(mezoneta) == []
    p = mezoneta["epipeda"][1]["meleti"]
    assert elegxos_symvolaiou(p) == []
    lathos = json.loads(json.dumps(mezoneta))
    del lathos["epipeda"][1]["meleti"]["rooms"]
    assert elegxos_symvolaiou(lathos)
    assert mezoneta["ekdosh"] == p["ekdosh"] == "P07"  # από τον χώρο του κατώτερου επιπέδου και στα δύο
    assert mezoneta["parallagh"] == p["parallagh"] == ""  # η επίπλωση είναι αυτόματη πρόταση (ADR-0016)
    for i, d in enumerate((mezoneta, p), 1):
        hier = dict(d["hier"])
        assert hier["ΕΠΙΠΕΔΟ"] == f"{i} από 2"
        assert hier["ΣΥΝΟΛΟ"].startswith("82,40 τ.μ.")
        assert d["arithmos"] == f"{ME}-ΚΜ-0{i}"


def test_elleipsi_mono_an_leipei_apo_ola_ta_epipeda(mezoneta: dict[str, Any]) -> None:
    p = mezoneta["epipeda"][1]["meleti"]
    for d in (mezoneta, p):
        keimeno = "\n".join(d["paragogi"]["elleipsi"])
        assert "δεν σχεδιάζεται ακόμη" not in keimeno
        assert "ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ" not in keimeno and "δωμάτιο ΛΟΥΤΡΟ" not in keimeno
        assert "δωμάτιο ΧΟΛ" in keimeno


def test_skarifima_ana_epipedo(mezoneta: dict[str, Any]) -> None:
    p = mezoneta["epipeda"][1]["meleti"]
    for d, fp in ((mezoneta, 2), (p, 3)):
        assert kl.elegxos(d["kleidi"]) == []
        assert d["kleidi"]["orofos2"]["fp"] == d["kleidi"]["axon"]["orofos_fp"] == fp
        assert d["kleidi"]["axon"]["orofoi_fp"] == [2, 3]


def test_themata_bcf_xorista_ana_epipedo(exodos: Path) -> None:
    themata = bcf.diavase(exodos / ARXEIO_BCF)
    guids = [t.guid for t in themata]
    assert len(guids) == len(set(guids))
    titloi = "\n".join(t.titlos for t in themata)
    assert f"{ME}-ΚΜ-01" in titloi and f"{ME}-ΚΜ-02" in titloi


def test_anafora_grafei_kathe_epipedo(exodos: Path) -> None:
    an = json.loads((exodos / "anafora_meletis.json").read_text("utf-8"))
    ana = {a["kodikos"]: a for a in an["akinita"]}
    assert an["plithos"] == len(ana) == 3
    assert [e["orofos"] for e in ana[ME]["epipeda"]] == ["03"]
    assert "epipeda" not in ana[GEITONAS]
    md = (exodos / "ANAFORA.md").read_text("utf-8")
    assert f"| {ME} | 02 |" in md and f"| {ME} | 03 |" in md


def test_monorofo_den_allazei(exodos: Path) -> None:
    d = json.loads((exodos / f"{GEITONAS}.json").read_text("utf-8"))
    assert "epipeda" not in d
    assert not {"ΕΠΙΠΕΔΟ", "ΣΥΝΟΛΟ"} & {k for k, _ in d["hier"]}
    assert d["arithmos"] == f"{GEITONAS}-ΚΜ-01"
