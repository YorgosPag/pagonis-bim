"""ΜΕΛ-IFC.1α: σύγκριση χειροποίητου και παραγόμενου αρχείου μελέτης (#72)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.meleti import ARXEIO, epikyrosi, grapse, sygkrise, sygkrise_arxeia
from pagonis_bim.meleti.sygkrisi import ANOXES, _eidos_pediou, _kleidi_listas, _pedio

XEIROPOIITO: dict[str, Any] = {
    "vorras_deg": 12.5,
    "rooms": [
        {"id": "Χ1", "name": "Σαλόνι", "area": 24.31, "poly": [[0, 0], [5.2, 0], [5.2, 4.675]]},
        {"id": "Χ2", "name": "Κουζίνα", "area": 9.8, "poly": [[5.2, 0], [7.9, 0]]},
    ],
    "walls": [{"a": [0, 0], "b": [5.2, 0], "t": 0.25}, {"a": [5.2, 0], "b": [5.2, 4.675], "t": 0.1}],
    "krisimes": True,
}


def _paragomeno() -> dict[str, Any]:
    p = copy.deepcopy(XEIROPOIITO)
    p["rooms"].reverse()  # η σειρά δεν μετράει όταν υπάρχει κλειδί
    return p


def test_idia_entos_anoxis() -> None:
    p = _paragomeno()
    p["rooms"][1]["area"] = 24.32  # 0,01 τ.μ.: μέσα στην ανοχή
    p["walls"][0]["t"] = 0.2549
    a = sygkrise(XEIROPOIITO, p)
    assert a.idia
    assert a.dedomena["idia_fylla"] == 28  # όλα τα φύλλα: 1 + 9 + 7 + 10 + 1
    assert a.dedomena["ana_pedio"] == {}


def test_diafores_ana_eidos() -> None:
    p = _paragomeno()
    p["rooms"][1]["area"] = 24.5
    p["rooms"][0]["name"] = "Κουζίνα-τραπεζαρία"
    p["rooms"].append({"id": "Χ3", "area": 3.0})
    del p["walls"][1]
    p["vorras_deg"] = "12.5"
    p["krisimes"] = 1  # bool ≠ αριθμός
    p["etics"] = []
    a = sygkrise(XEIROPOIITO, p)
    assert not a.idia
    ana = {(d["diadromi"], d["eidos"]): d for d in a.dedomena["diafores"]}
    assert ana[("$.rooms[id=Χ1].area", "timi")]["apoklisi"] == pytest.approx(0.19)
    assert ana[("$.rooms[id=Χ2].name", "timi")]["paragomeno"] == "Κουζίνα-τραπεζαρία"
    assert ana[("$.rooms[id=Χ3]", "mono_paragomeno")]["paragomeno"] == "object"
    assert ana[("$.walls[1]", "mono_xeiropoiito")]["xeiropoiito"] == "object"
    assert ana[("$.vorras_deg", "typos")]["paragomeno"] == "string"
    assert ana[("$.krisimes", "typos")]["xeiropoiito"] == "boolean"
    assert ana[("$.etics", "mono_paragomeno")]["paragomeno"] == "array"
    assert a.dedomena["ana_pedio"] == {
        "etics": {"mono_paragomeno": 1},
        "krisimes": {"typos": 1},
        "rooms": {"mono_paragomeno": 1, "timi": 2},
        "vorras_deg": {"typos": 1},
        "walls": {"mono_xeiropoiito": 1},
    }
    assert [d["diadromi"] for d in a.dedomena["diafores"]] == sorted(d["diadromi"] for d in a.dedomena["diafores"])


def test_anoxi_rythmizetai_kai_elegxetai() -> None:
    p = _paragomeno()
    p["rooms"][1]["area"] = 24.32
    assert not sygkrise(XEIROPOIITO, p, anoxes={"emvado": 0.001}).idia
    assert sygkrise(XEIROPOIITO, p).dedomena["anoxes"] == ANOXES
    for kaki in (-0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="ανοχή"):
            sygkrise(XEIROPOIITO, p, anoxes={"emvado": kaki})
    with pytest.raises(ValueError, match="άγνωστο είδος"):
        sygkrise(XEIROPOIITO, p, anoxes={"allo": 1.0})


@pytest.mark.parametrize(
    ("xeir", "parag", "idio"),
    [
        ({"walls": [{"p": [[0, 0], [100, 0]]}]}, {"walls": [{"p": [[0, 0.4], [100, 0]]}]}, True),  # 0,4 εκ.
        ({"walls": [{"p": [[0, 0], [100, 0]]}]}, {"walls": [{"p": [[0, 1.5], [100, 0]]}]}, False),  # 1,5 εκ.
        ({"rooms": [{"id": "Χ1", "area": 10.0}]}, {"rooms": [{"id": "Χ1", "area": 10.02}]}, False),  # +0,02 τ.μ.
        ({"summary": {"SYGKROUSEIS": 2}}, {"summary": {"SYGKROUSEIS": 3}}, False),  # +1 πλήθος
        ({"epipla": [{"y0": 10, "y1": 50}]}, {"epipla": [{"y0": 10.9, "y1": 50}]}, True),  # μήκος
        ({"L": 900, "oikodomikh_x": 12.0}, {"L": 900.8, "oikodomikh_x": 12.5}, True),
        ({"lintels": [[0, 10, 20, 30, 40]]}, {"lintels": [[0.9, 10, 20, 30, 40]]}, True),
        ({"ragues": [{"phi": 179.95}]}, {"ragues": [{"phi": 0}]}, True),  # κύκλος 180°
        ({"ragues": [{"phi": 10.0}]}, {"ragues": [{"phi": 10.2}]}, False),
        ({"vorras_deg": 12.5}, {"vorras_deg": 12.52}, False),  # άγνωστο πεδίο: η αυστηρή 0,01
    ],
)
def test_anoxi_ana_eidos_pediou(xeir: dict[str, Any], parag: dict[str, Any], idio: bool) -> None:
    assert sygkrise(xeir, parag).idia is idio


def test_eidos_pediou() -> None:
    assert _eidos_pediou(("summary", "PROSOXH"), False) == "plithos"
    assert _eidos_pediou(("rooms", "area"), False) == "emvado"
    assert _eidos_pediou(("ragues", "phi"), False) == "gonia"
    assert _eidos_pediou(("walls", "p"), True) == "mikos"
    assert _eidos_pediou(("anoigmata", "hl"), False) == "mikos"
    assert _eidos_pediou(("walls", "t"), False) == "agnosto"
    assert _eidos_pediou((), False) == "agnosto"


def test_gonia_apoklisi_ston_kyklo() -> None:
    d = sygkrise({"ragues": [{"phi": 0.0}]}, {"ragues": [{"phi": 179.5}]}).dedomena["diafores"]
    assert [(x["diadromi"], x["apoklisi"]) for x in d] == [("$.ragues[0].phi", 0.5)]


def test_toixoi_me_alli_seira_tairiazoun_kata_thesi() -> None:
    """Τοίχοι χωρίς κλειδί, με πολύγωνο `p`, σε άλλη σειρά: ίδιοι."""
    t1 = {"p": [[0, 0], [300, 0], [300, 25], [0, 25]], "t": 0.25}
    t2 = {"p": [[300, 0], [300, 400], [325, 400], [325, 0]], "t": 0.25}
    t2_metak = {"p": [[300.5, 0], [300.5, 400], [325, 400], [325, 0]], "t": 0.25}
    a = sygkrise({"walls": [t1, t2]}, {"walls": [t2_metak, t1]})
    assert a.idia, a.dedomena["diafores"]
    xoris = sygkrise({"walls": [t1, t2]}, {"walls": [t2, t1]}, apostasi_thesis=0.0)
    assert xoris.idia  # ίδια κέντρα: ταιριάζουν και με μηδενική απόσταση


def test_kleidi_listas() -> None:
    assert _kleidi_listas([{"id": 1}], [{"id": 1}]) == "id"
    assert _kleidi_listas([{"global_id": "a", "id": 1}], [{"global_id": "a", "id": 2}]) == "global_id"
    assert _kleidi_listas([{"id": 1}, {"id": 1}], [{"id": 1}]) is None  # όχι μοναδικό
    assert _kleidi_listas([{"id": True}], [{"id": True}]) is None
    assert _kleidi_listas([{"id": 1}], [{"name": "x"}]) is None
    assert _kleidi_listas([1, 2], [1, 2]) is None
    assert _kleidi_listas([], [{"id": 1}]) is None


def test_listes_ana_thesi() -> None:
    a = sygkrise({"poly": [[0, 0], [1, 0]]}, {"poly": [[0, 0], [1, 1.5], [2, 0]]})
    diadromes = [(d["diadromi"], d["eidos"]) for d in a.dedomena["diafores"]]
    assert diadromes == [("$.poly[1][1]", "timi"), ("$.poly[2]", "mono_paragomeno")]
    assert sygkrise([1, "x", None], [1, "x", None]).idia


def test_pedio() -> None:
    assert _pedio("$.rooms[id=Χ1].area") == "rooms"
    assert _pedio("$.vorras_deg") == "vorras_deg"
    assert _pedio("$") == "$"
    assert sygkrise(1, 2).dedomena["ana_pedio"] == {"$": {"timi": 1}}


def test_ntetermismos_kai_metallaxeis_sxhmatos() -> None:
    p = _paragomeno()
    p["rooms"][0]["area"] = 10.0
    a1 = sygkrise(XEIROPOIITO, p)
    a2 = sygkrise(copy.deepcopy(XEIROPOIITO), copy.deepcopy(p))
    assert a1.periexomeno == a2.periexomeno
    assert epikyrosi(a1.dedomena) == []
    for metallaxi in (
        lambda d: d.update(ekdosi_sxhmatos=1),
        lambda d: d["anoxes"].update(mikos=-1),
        lambda d: d["anoxes"].pop("gonia"),
        lambda d: d.update(sha256_paragomenou="x"),
        lambda d: d["diafores"][0].update(eidos="allo"),
        lambda d: d["diafores"][0].pop("apoklisi"),
        lambda d: d["ana_pedio"].update(rooms={"allo": 1}),
        lambda d: d.update(peritto=1),
    ):
        d = copy.deepcopy(a1.dedomena)
        metallaxi(d)
        assert epikyrosi(d), metallaxi


def test_arxeia_kai_grapse(tmp_path: Path) -> None:
    x = tmp_path / "A-DI-2.03.json"
    p = tmp_path / "paragomeno.json"
    x.write_text(json.dumps(XEIROPOIITO, ensure_ascii=False), encoding="utf-8")
    p.write_text(json.dumps(_paragomeno(), ensure_ascii=False), encoding="utf-8")
    a = sygkrise_arxeia(x, p)
    assert a.idia
    arxeia = grapse(a, tmp_path / "exodos")
    assert [f.name for f in arxeia] == [ARXEIO, f"{ARXEIO}.sha256"]
    assert arxeia[0].read_bytes() == a.periexomeno
    assert arxeia[1].read_text(encoding="ascii") == f"{a.sha256}  {ARXEIO}\n"
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "Public" / "x")


def _anoigma(n: str, code: str, x: float, y: float, **kw: Any) -> dict[str, Any]:
    return {"n": n, "code": code, "sec": [[x, y], [x + 10, y], [x + 10, y + 80], [x, y + 80]], "hl": 210, **kw}


def test_anoigmata_tairiazoun_kata_thesi() -> None:
    """Χωρίς κοινό κλειδί (χειροποίητο «ΜΠ1» ↔ όνομα IFC) τα ανοίγματα ταιριάζουν στο κοντινότερο κέντρο."""
    xeir = {"anoigmata": [_anoigma("ΜΠΑΛΚΟΝΟΠΟΡΤΑ", "ΜΠ1", 0, 0), _anoigma("ΕΞΩΠΟΡΤΑ", "ΠΟ1", 500, 0)]}
    # αντίστροφη σειρά, μετατόπιση 5 εκ., άλλα ονόματα και global_id μόνο στο παραγόμενο
    parag = {
        "anoigmata": [
            _anoigma("Door-7", "Door-7", 505, 0, global_id="G2"),
            _anoigma("Door-3", "Door-3", 5, 0, global_id="G1", hl=220),
        ]
    }
    ana = {d["diadromi"]: d for d in sygkrise(xeir, parag).dedomena["diafores"]}
    assert ana["$.anoigmata[~ΜΠΑΛΚΟΝΟΠΟΡΤΑ].hl"]["paragomeno"] == 220
    assert ana["$.anoigmata[~ΕΞΩΠΟΡΤΑ].code"]["paragomeno"] == "Door-7"
    assert ana["$.anoigmata[~ΕΞΩΠΟΡΤΑ].global_id"]["eidos"] == "mono_paragomeno"
    assert not any(k.startswith("$.anoigmata[0]") or k.startswith("$.anoigmata[1]") for k in ana)
    assert sygkrise(xeir, parag).dedomena["apostasi_thesis"] == 30.0


def test_anoigmata_mono_sti_mia_pleura_kai_apostasi() -> None:
    xeir = {"anoigmata": [_anoigma("ΠΟ2", "ΠΟ2", 0, 0), _anoigma("ΠΟ3", "ΠΟ3", 300, 0)]}
    parag = {"anoigmata": [_anoigma("D", "D", 0, 0), _anoigma("D", "D", 900, 0)]}
    ana = {(d["diadromi"], d["eidos"]) for d in sygkrise(xeir, parag).dedomena["diafores"]}
    assert ("$.anoigmata[~ΠΟ3]", "mono_xeiropoiito") in ana
    assert ("$.anoigmata[~D·2]", "mono_paragomeno") in ana or ("$.anoigmata[~D]", "mono_paragomeno") in ana
    # απόσταση 0: μόνο τα ακριβώς ίδια κέντρα ταιριάζουν· μετατόπιση 5 εκ. → δύο μοναχικά
    ena = {"anoigmata": [_anoigma("Α", "Α", 0, 0)]}
    allo = {"anoigmata": [_anoigma("Β", "Β", 5, 0)]}
    eidi = sorted(d["eidos"] for d in sygkrise(ena, allo, apostasi_thesis=0.0).dedomena["diafores"])
    assert eidi == ["mono_paragomeno", "mono_xeiropoiito"]
    for kaki in (-1.0, float("nan")):
        with pytest.raises(ValueError, match="απόσταση"):
            sygkrise(ena, allo, apostasi_thesis=kaki)


def test_xwris_sec_menei_i_seira() -> None:
    xeir = {"anoigmata": [{"n": "Α", "code": "Α"}]}
    parag = {"anoigmata": [{"n": "Β", "code": "Β"}]}
    assert {d["diadromi"] for d in sygkrise(xeir, parag).dedomena["diafores"]} == {
        "$.anoigmata[0].code",
        "$.anoigmata[0].n",
    }


def _evrima(
    elegxos: str, refs: list[str], *, k: str = "E", t: str = "keimeno", bbox: list[float] | None = None
) -> dict[str, Any]:
    return {"k": k, "t": t, "elegxos": elegxos, "refs": refs, "bbox": [] if bbox is None else bbox}


def test_evrimata_tairiazoun_me_allh_seira_logw_kleidiou() -> None:
    """bim#491: το κλειδί `(elegxos, refs)` ταιριάζει ανεξάρτητα από τη σειρά της λίστας `evrimata`."""
    e1 = _evrima("asfaleia", ["GUID-1"], bbox=[0, 0, 2, 2])
    e2 = _evrima("prosvasimotita", ["GUID-2"], bbox=[10, 10, 12, 12])
    xeir = {"evrimata": [e1, e2]}
    parag = {"evrimata": [copy.deepcopy(e2), copy.deepcopy(e1)]}
    assert sygkrise(xeir, parag).idia


def test_evrimata_xwris_bbox_den_xalaei_tairiasma_allwn() -> None:
    """Εύρημα χωρίς `bbox` ταιριάζει μόνο με το κλειδί, χωρίς να χαλάει το ταίριασμα άλλου στοιχείου ίδιου κλειδιού."""
    me_bbox = _evrima("asfaleia", ["GUID-1"], t="exei-thesi", bbox=[0, 0, 2, 2])
    xoris_bbox = _evrima("asfaleia", ["GUID-1"], t="xwris-thesi")
    xeir = {"evrimata": [copy.deepcopy(me_bbox), copy.deepcopy(xoris_bbox)]}
    parag = {"evrimata": [copy.deepcopy(xoris_bbox), copy.deepcopy(me_bbox)]}  # άλλη σειρά
    assert sygkrise(xeir, parag).idia


def test_evrimata_diplo_kleidi_tairiazei_me_kontinotero_bbox() -> None:
    """Δύο ευρήματα με το ίδιο κλειδί ταιριάζουν κατά κοντινότερο κέντρο `bbox`, όχι κατά σειρά λίστας."""
    konta = _evrima("geometria", ["GUID-X"], t="eins", bbox=[-1, -1, 1, 1])  # κέντρο (0, 0)
    makria = _evrima("geometria", ["GUID-X"], t="zwei", bbox=[99, 99, 101, 101])  # κέντρο (100, 100)
    xeir = {"evrimata": [konta, makria]}
    # αντίστροφη σειρά· μόνο το μακρινό άλλαξε `t`
    makria_allagmeno = {**copy.deepcopy(makria), "t": "zwei-allagi"}
    parag = {"evrimata": [makria_allagmeno, copy.deepcopy(konta)]}
    diafores = sygkrise(xeir, parag).dedomena["diafores"]
    assert len(diafores) == 1
    assert diafores[0]["eidos"] == "keimeno"
    assert diafores[0]["paragomeno"] == "zwei-allagi"


def test_evrimata_allagi_keimenou_ginetai_diafora_keimeno() -> None:
    """Το `t` δεν ανήκει στο κλειδί ταιριάσματος· η αλλαγή του αναφέρεται ως `keimeno`, όχι `timi`."""
    e = _evrima("asfaleia", ["GUID-1"], t="παλιό κείμενο", bbox=[0, 0, 2, 2])
    xeir = {"evrimata": [e]}
    parag = {"evrimata": [{**copy.deepcopy(e), "t": "νέο κείμενο"}]}
    diafores = sygkrise(xeir, parag).dedomena["diafores"]
    assert len(diafores) == 1
    assert diafores[0]["eidos"] == "keimeno"
    assert diafores[0]["xeiropoiito"] == "παλιό κείμενο"
    assert diafores[0]["paragomeno"] == "νέο κείμενο"


def test_evrimata_idio_kleidi_me_refs_se_alli_seira() -> None:
    """Το κλειδί αγνοεί τη σειρά του `refs`· το ίδιο το πεδίο, αν αλλάξει σειρά, αναφέρεται κανονικά ως διαφορά."""
    xeir = {"evrimata": [_evrima("asfaleia", ["A", "B"], bbox=[0, 0, 2, 2])]}
    parag = {"evrimata": [_evrima("asfaleia", ["B", "A"], bbox=[0, 0, 2, 2])]}
    a = sygkrise(xeir, parag)
    assert not a.idia
    ana = {d["diadromi"]: d for d in a.dedomena["diafores"]}
    assert {d["eidos"] for d in ana.values()} == {"timi"}
    assert all(".refs[" in diadromi for diadromi in ana)


def test_evrimata_pragmatiki_prosthiki_kai_afairesi() -> None:
    """Ευρήματα με εντελώς διαφορετικό κλειδί είναι πραγματική προσθήκη/αφαίρεση, όχι ταίριασμα."""
    xeir = {"evrimata": [_evrima("asfaleia", ["GUID-1"], bbox=[0, 0, 2, 2])]}
    parag = {"evrimata": [_evrima("pyrasfaleia", ["GUID-2"], bbox=[0, 0, 2, 2])]}
    a = sygkrise(xeir, parag)
    ana = {(d["diadromi"], d["eidos"]) for d in a.dedomena["diafores"]}
    assert any(eidos == "mono_xeiropoiito" for _, eidos in ana)
    assert any(eidos == "mono_paragomeno" for _, eidos in ana)


def test_evrimata_diplo_kleidi_me_mikri_apoklisi_thesis_entos_anoxis() -> None:
    """Η ανοχή θέσης (`apostasi_thesis`) εφαρμόζεται και στο κέντρο του `bbox`, όχι μόνο σε πολύγωνα."""
    a1 = _evrima("geometria", ["GUID-X"], t="eins", bbox=[-1, -1, 1, 1])  # κέντρο (0, 0)
    a2 = _evrima("geometria", ["GUID-X"], t="zwei", bbox=[99, 99, 101, 101])  # κέντρο (100, 100)
    b1 = {**copy.deepcopy(a1), "bbox": [-0.5, -0.5, 1.5, 1.5]}  # κέντρο (0.5, 0.5): απόκλιση ≈0,71 < 30
    b2 = copy.deepcopy(a2)
    xeir = {"evrimata": [a1, a2]}
    parag = {"evrimata": [b1, b2]}
    assert sygkrise(xeir, parag).idia
