"""ΜΕΛ-IFC.1α: σύγκριση χειροποίητου και παραγόμενου αρχείου μελέτης (#72)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.meleti import ARXEIO, epikyrosi, grapse, sygkrise, sygkrise_arxeia
from pagonis_bim.meleti.sygkrisi import EIDI, _kleidi_listas, _pedio, _sygkritis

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
    a = sygkrise(XEIROPOIITO, p, {"sygkrisi_anoxes": {"emvado": 0.001}})
    assert not a.idia
    # μερική αλλαγή: οι υπόλοιπες ανοχές μένουν στην προεπιλογή, και γράφονται όλες στην αναφορά
    assert a.dedomena["anoxes"] == {
        "mikos": 1.0,
        "emvado": 0.001,
        "plithos": 0.0,
        "gonia": 0.1,
        "geografiko": 0.00001,
        "agnosto": 0.01,
    }
    for kaki in (-0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="ανοχή"):
            sygkrise(XEIROPOIITO, p, {"sygkrisi_anoxes": {"mikos": kaki}})
    with pytest.raises(ValueError, match="άγνωστο είδος"):
        sygkrise(XEIROPOIITO, p, {"sygkrisi_anoxes": {"varos": 1}})


@pytest.mark.parametrize("kaki", ["0.5", True, None, [1], {"timi": 1}, 10**400])
def test_anoxi_kai_apostasi_mono_arithmos(kaki: object) -> None:
    with pytest.raises(ValueError, match="ανοχή mikos"):
        sygkrise({}, {}, {"sygkrisi_anoxes": {"mikos": kaki}})
    with pytest.raises(ValueError, match="απόσταση"):
        sygkrise({}, {}, {"sygkrisi_apostasi_thesis_cm": kaki})


@pytest.mark.parametrize("k", ["sygkrisi_anoxes", "sygkrisi_pedia"])
@pytest.mark.parametrize("kaki", ["mikos", 1.0, None, ["mikos"], []])
def test_ana_eidos_mono_antikeimeno(k: str, kaki: object) -> None:
    with pytest.raises(ValueError, match=f"{k} πρέπει να είναι αντικείμενο"):
        sygkrise({}, {}, {k: kaki})


@pytest.mark.parametrize("kaki", ["walls.*.p", None, 1, {"walls.*.p": 1}, ["walls.*.p", 1], ["walls.*.p", ""]])
def test_protypa_mono_lista_keimenon(kaki: object) -> None:
    """Κείμενο αντί για λίστα έσπαγε σε χαρακτήρες: το «*» έπιανε κάθε πεδίο και εμβαδόν 10 → 10,5 έβγαινε ίδιο."""
    a, b = {"rooms": [{"id": "Χ1", "area": 10.0}]}, {"rooms": [{"id": "Χ1", "area": 10.5}]}
    for eidos in ("mikos", "emvado", "plithos", "gonia"):
        with pytest.raises(ValueError, match=rf"sygkrisi_pedia\.{eidos} πρέπει να είναι λίστα"):
            sygkrise(a, b, {"sygkrisi_pedia": {eidos: kaki}})
    for k in ("sygkrisi_polygona", "sygkrisi_gonies_360", "sygkrisi_listes_xoris_kleidi"):
        with pytest.raises(ValueError, match=f"{k} πρέπει να είναι λίστα"):
            sygkrise(a, b, {k: kaki})
    assert not sygkrise(a, b, {"sygkrisi_pedia": {"mikos": ["walls.*.p"]}}).idia


def test_agnosti_parametros_sygkrisis() -> None:
    with pytest.raises(ValueError, match="άγνωστη παράμετρος σύγκρισης: sygkrisi_anoxi"):
        sygkrise({}, {}, {"sygkrisi_anoxi": {"mikos": 1.0}})
    assert sygkrise({}, {}, {"alli_parametros": 1}).idia  # οι υπόλοιπες παράμετροι της μελέτης δεν αφορούν εδώ


def test_gonia_apoklisi_ston_kyklo() -> None:
    d = sygkrise({"ragues": [{"phi": 0.0}]}, {"ragues": [{"phi": 179.5}]}).dedomena["diafores"]
    assert [(x["diadromi"], x["apoklisi"]) for x in d] == [("$.ragues[0].phi", 0.5)]


def test_idia_kentra_tairiazoun_me_miden_apostasi() -> None:
    t1 = {"p": [[0, 0], [300, 0], [300, 25], [0, 25]], "t": 0.25}
    t2 = {"p": [[300, 0], [300, 400], [325, 400], [325, 0]], "t": 0.25}
    assert sygkrise({"walls": [t1, t2]}, {"walls": [t2, t1]}, {"sygkrisi_apostasi_thesis_cm": 0.0}).idia


SELIDA: dict[str, Any] = {
    "L": 600,
    "summary": {"PROSOXH": 3},
    "rooms": [{"id": "Χ1", "area": 12.0, "p": [[0, 0], [400, 0], [400, 300], [0, 300]]}],
    "walls": [
        {"m": "Α", "p": [[0, 0], [400, 0], [400, 25], [0, 25]]},
        {"m": "Β", "p": [[0, 25], [25, 25], [25, 300], [0, 300]]},
        {"m": "Γ", "p": [[375, 25], [400, 25], [400, 300], [375, 300]]},
    ],
    "etics": [[0, -10, 400, 0], [-10, 0, 0, 300]],
    "lintels": [[100, 0, 200, 25, 220, "ΜΠ1"], [300, 0, 380, 25, 220, "ΜΠ2"]],
    "epipla": [
        {"n": "ΚΑΤΩ", "p": [[50, 50], [110, 50], [110, 110], [50, 110]], "y0": 0, "y1": 90},
        {"n": "ΠΑΝΩ", "p": [[50, 50], [110, 50], [110, 110], [50, 110]], "y0": 145, "y1": 215},
    ],
    "ragues": [{"n": "Ρ", "phi": 0}],
    "anoigmata": [{"n": "ΘΥ1", "platos": 90, "hl": 220}],
    "symvola": [{"t": "dim", "x0": 0, "z0": 0, "x1": 400, "z1": 0, "off": -60, "txt": "400"}],
    "geo": {"lat": 40.0, "lon": 20.0},
}


def _diadromes(xeir: object, parag: object) -> list[str]:
    return [d["diadromi"] for d in sygkrise(xeir, parag).dedomena["diafores"]]


@pytest.mark.parametrize(
    ("allagi", "diafora"),
    [
        (lambda d: d.update(L=600.4), None),
        (lambda d: d.update(L=601), None),
        (lambda d: d.update(L=601.5), "$.L"),
        (lambda d: d["walls"][0]["p"][1].__setitem__(0, 400.4), None),
        (lambda d: d["walls"][0]["p"][1].__setitem__(0, 401.5), "$.walls[~#0].p[1][0]"),
        (lambda d: d["epipla"][0].update(y1=91.5), "$.epipla[~ΚΑΤΩ].y1"),
        (lambda d: d["rooms"][0].update(area=12.01), None),
        (lambda d: d["rooms"][0].update(area=12.02), "$.rooms[id=Χ1].area"),
        (lambda d: d["summary"].update(PROSOXH=4), "$.summary.PROSOXH"),
        (lambda d: d["ragues"][0].update(phi=179.95), None),
        (lambda d: d["ragues"][0].update(phi=179.5), "$.ragues[0].phi"),
        *[
            (lambda d, k=k, dx=dx, pinakas=pinakas: d[pinakas][0].update({k: SELIDA[pinakas][0][k] + dx}), diafora)
            for pinakas, etiketa, pedia in (
                ("anoigmata", "0", ("platos", "hl")),
                ("symvola", "~dim", ("x0", "z0", "x1", "z1", "off")),
            )
            for k in pedia
            for dx, diafora in ((0.4, None), (1.5, f"$.{pinakas}[{etiketa}].{k}"))
        ],
        *[
            (lambda d, k=k, dx=dx: d["geo"].update({k: SELIDA["geo"][k] + dx}), diafora)
            for k in ("lat", "lon")
            for dx, diafora in ((0.000009, None), (0.00002, f"$.geo.{k}"), (0.009, f"$.geo.{k}"))
        ],
    ],
)
def test_anoxi_ana_eidos_pediou(allagi: Any, diafora: str | None) -> None:
    p = copy.deepcopy(SELIDA)
    allagi(p)
    assert _diadromes(SELIDA, p) == ([] if diafora is None else [diafora])


def test_agnosto_pedio_menei_stin_afstiri_anoxi() -> None:
    assert _diadromes({"neo": {"x": 1.0}}, {"neo": {"x": 1.4}}) == ["$.neo.x"]


def test_alli_seira_idia_stoixeia() -> None:
    """Τοίχοι, ΕΤΙΣ, υπέρθυρα και έπιπλα με άλλη σειρά και μετατόπιση 0,4 εκ.: καμία διαφορά."""
    p = copy.deepcopy(SELIDA)
    for k in ("walls", "etics", "lintels", "epipla"):
        p[k].reverse()
    for w in p["walls"]:
        w["p"] = [[x + 0.4, z] for x, z in w["p"]]
    assert _diadromes(SELIDA, p) == []


@pytest.mark.parametrize(
    ("xeir", "parag", "idio"),
    [
        ({"lintels": [[0, 10, 20, 30, 40]]}, {"lintels": [[0.9, 10, 20, 30, 40]]}, True),
        ({"L": 900, "oikodomikh_x": 12.0}, {"L": 900.8, "oikodomikh_x": 12.5}, True),
        ({"ragues": [{"phi": 10.0}]}, {"ragues": [{"phi": 10.2}]}, False),
        ({"vorras_deg": 12.5}, {"vorras_deg": 12.52}, False),  # άγνωστο πεδίο: η αυστηρή 0,01
    ],
)
def test_anoxi_se_memonomena_pedia(xeir: dict[str, Any], parag: dict[str, Any], idio: bool) -> None:
    assert sygkrise(xeir, parag).idia is idio


@pytest.mark.parametrize("pedio", ["etics", "beams", "lintels", "parapets"])
def test_orthogonia_se_alli_seira(pedio: str) -> None:
    """Ορθογώνια χωρίς κλειδί: ίδια σε άλλη σειρά, και μία πραγματική αλλαγή βγαίνει μία φορά, στο δικό της."""
    a = [[0, 0, 400, 10], [0, 100, 10, 400], [200, 100, 210, 400]]
    b = [[x + 0.4 for x in r] for r in (a[2], a[0], a[1])]
    assert _diadromes({pedio: a}, {pedio: b}) == []
    b[1][2] += 5
    assert _diadromes({pedio: a}, {pedio: b}) == [f"$.{pedio}[~#0][2]"]
    b.append([900, 0, 950, 10])
    d = sygkrise({pedio: a}, {pedio: b}).dedomena["diafores"]
    assert [x["eidos"] for x in d] == ["timi", "mono_paragomeno"]


def test_koino_global_id_prin_apo_tin_apostasi() -> None:
    """Ο τοίχος με το ίδιο GlobalId προηγείται από έναν νέο χωρίς GlobalId που έπεσε στην παλιά του θέση."""

    def toixos(x: float, **kw: str) -> dict[str, Any]:
        return {"p": [[x, 0], [x + 10, 0], [x + 10, 400], [x, 400]], **kw}

    a = {"walls": [toixos(0, GlobalId="G1")]}
    b = {"walls": [toixos(0), toixos(20, GlobalId="G1")]}
    d = sygkrise(a, b).dedomena["diafores"]
    assert [x["eidos"] for x in d].count("mono_paragomeno") == 1
    assert {x["apoklisi"] for x in d if x["eidos"] == "timi"} == {20.0}


def test_global_id_mono_sti_mia_pleura_kai_neos_toixos() -> None:
    p = copy.deepcopy(SELIDA)
    for i, w in enumerate(p["walls"]):
        w["global_id"] = f"G{i}"
    p["walls"].insert(0, {"m": "Δ", "p": [[200, 25], [210, 25], [210, 300], [200, 300]], "global_id": "G9"})
    ana = {(d["diadromi"], d["eidos"]) for d in sygkrise(SELIDA, p).dedomena["diafores"]}
    assert ana == {(f"$.walls[~#{i}].global_id", "mono_paragomeno") for i in range(3)} | {
        ("$.walls[~#0·2]", "mono_paragomeno")
    }


def test_global_id_yperisxyei_tis_thesis() -> None:
    """Άλλο GlobalId στην ίδια θέση = άλλο στοιχείο· ίδιο GlobalId ταιριάζει και όταν το στοιχείο μετακινήθηκε."""

    def toixos(g: str | None, x: float) -> dict[str, Any]:
        w: dict[str, Any] = {"p": [[x, 0], [x + 10, 0], [x + 10, 100], [x, 100]]}
        return w if g is None else {**w, "global_id": g}

    ana = _diadromes({"walls": [toixos("A", 0)]}, {"walls": [toixos("B", 0)]})
    assert ana == ["$.walls[global_id=A]", "$.walls[global_id=B]"]
    # το ένα στοιχείο δεν έχει GlobalId: η λίστα ταιριάζει κατά θέση, αλλά το κοινό GlobalId προηγείται
    xeir = {"walls": [toixos("A", 0), toixos(None, 500)]}
    parag = {"walls": [toixos(None, 500), toixos("A", 200)]}
    assert set(_diadromes(xeir, parag)) == {f"$.walls[~#0].p[{i}][0]" for i in range(4)}


def test_polygono_alli_arxi_kai_fora() -> None:
    p = copy.deepcopy(SELIDA)
    q = p["walls"][0]["p"]
    p["walls"][0]["p"] = (q[2:] + q[:2])[::-1]
    p["rooms"][0]["p"] = p["rooms"][0]["p"][1:] + p["rooms"][0]["p"][:1]
    assert _diadromes(SELIDA, p) == []
    p["walls"][0]["p"] = q[:3]  # άλλο πλήθος κορυφών: παραμένει διαφορά
    assert _diadromes(SELIDA, p) != []


def test_xoroi_me_allo_kodiko_tairiazoun_kata_thesi() -> None:
    p = copy.deepcopy(SELIDA)
    p["rooms"][0]["id"] = "Α-01"
    assert _diadromes(SELIDA, p) == ["$.rooms[~#0].id"]


def test_metra_den_tairiazoun_kata_thesi() -> None:
    """Ορθογώνια σε πεδίο που δεν δηλώθηκε ως μήκος σε εκ. μένουν στη σειρά τους και στην αυστηρή ανοχή."""
    a, b = [0.0, 0.0, 4.0, 1.0], [5.0, 0.0, 9.0, 1.0]
    assert _diadromes({"kleidi": [a, b]}, {"kleidi": [a, b]}) == []
    assert "$.kleidi[0][0]" in _diadromes({"kleidi": [a, b]}, {"kleidi": [b, a]})


def test_kleidi_listas() -> None:
    assert _kleidi_listas([{"id": 1}], [{"id": 1}]) == "id"
    assert _kleidi_listas([{"global_id": "a", "id": 1}], [{"global_id": "a", "id": 2}]) == "global_id"
    assert _kleidi_listas([{"id": 1}, {"id": 1}], [{"id": 1}]) is None  # όχι μοναδικό
    assert _kleidi_listas([{"id": True}], [{"id": True}]) is None
    assert _kleidi_listas([{"id": 1}], [{"name": "x"}]) is None
    assert _kleidi_listas([1, 2], [1, 2]) is None
    assert _kleidi_listas([], [{"id": 1}]) is None


def test_listes_ana_thesi() -> None:
    a = sygkrise({"poly": [[0, 0], [1, 0]]}, {"poly": [[0, 0], [1, 0.5], [2, 0]]})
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
        lambda d: d.update(ekdosi_sxhmatos=4),
        *(lambda d, e=e: d["anoxes"].update({e: -1}) for e in (*EIDI, "agnosto")),
        lambda d: d["anoxes"].pop("gonia"),
        lambda d: d["anoxes"].pop("geografiko"),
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
    eidi = sorted(d["eidos"] for d in sygkrise(ena, allo, {"sygkrisi_apostasi_thesis_cm": 0.0}).dedomena["diafores"])
    assert eidi == ["mono_paragomeno", "mono_xeiropoiito"]
    for kaki in (-1.0, float("nan")):
        with pytest.raises(ValueError, match="απόσταση"):
            sygkrise(ena, allo, {"sygkrisi_apostasi_thesis_cm": kaki})


def test_xwris_sec_menei_i_seira() -> None:
    xeir = {"anoigmata": [{"n": "Α", "code": "Α"}]}
    parag = {"anoigmata": [{"n": "Β", "code": "Β"}]}
    assert {d["diadromi"] for d in sygkrise(xeir, parag).dedomena["diafores"]} == {
        "$.anoigmata[0].code",
        "$.anoigmata[0].n",
    }


def _dokos(x: float, z: float, platos: float, vathos: float) -> list[float]:
    """Ορθογώνιο με κέντρο το (x, z)."""
    return [x - platos / 2, z - vathos / 2, x + platos / 2, z + vathos / 2]


def test_kseno_global_id_den_zeygaronei_sti_thesi() -> None:
    """Διαφορετικό GlobalId στην ίδια θέση, σε λίστα που ταιριάζει κατά θέση: δύο μοναχικά, όχι ζευγάρι."""

    def toixos(x: float, **kw: str) -> dict[str, Any]:
        return {"p": [[x, 0], [x + 10, 0], [x + 10, 400], [x, 400]], **kw}

    # ο δεύτερος τοίχος δεν έχει GlobalId, άρα η λίστα δεν έχει κοινό κλειδί
    a = {"walls": [toixos(0, GlobalId="G1"), toixos(500)]}
    b = {"walls": [toixos(0, global_id="G2"), toixos(500)]}
    d = [(x["diadromi"], x["eidos"]) for x in sygkrise(a, b).dedomena["diafores"]]
    assert d == [("$.walls[~#0]", "mono_xeiropoiito"), ("$.walls[~#0·2]", "mono_paragomeno")]


@pytest.mark.parametrize(("x", "zeygos"), [(30.0, True), (30.01, False)])
def test_orio_apostasis_thesis(x: float, zeygos: bool) -> None:
    """Ακριβώς στην προεπιλογή των 30 εκ. ταιριάζει, λίγο παραπάνω όχι."""
    d = sygkrise({"beams": [_dokos(0, 0, 20, 20)]}, {"beams": [_dokos(x, 0, 20, 20)]}).dedomena["diafores"]
    assert {e["eidos"] for e in d} == ({"timi"} if zeygos else {"mono_xeiropoiito", "mono_paragomeno"})


def test_dekata_den_kerdizoun_ta_pedia() -> None:
    """Κάτω και πάνω ντουλάπι στην ίδια θέση: μετατόπιση δεκάτων δεν αλλάζει ποιο είναι ποιο."""

    def ntoulapi(x: float, ypos: int) -> dict[str, Any]:
        return {"p": [[x, 0], [x + 60, 0], [x + 60, 60], [x, 60]], "y0": ypos}

    a = {"epipla": [ntoulapi(0, 0), ntoulapi(0.3, 150)]}
    b = {"epipla": [ntoulapi(0, 150), ntoulapi(0.3, 0)]}  # χωρίς στρογγύλευση κερδίζει το λάθος ύψος
    assert _diadromes(a, b) == []


def test_omokentra_ksexorizoun_kata_megethos() -> None:
    mikri, megali = _dokos(0, 0, 20, 20), _dokos(0, 0, 300, 20)
    assert _diadromes({"beams": [mikri, megali]}, {"beams": [megali, mikri]}) == []


@pytest.mark.parametrize(("a", "b"), [(float("nan"), 1.0), (1.0, float("nan")), (float("inf"), float("inf"))])
def test_mi_peperasmeni_timi_den_einai_idia(a: float, b: float) -> None:
    s = _sygkritis({})
    assert s.sygkrine(a, b, "$.L", ("L",)) == 0
    assert [(d["eidos"], d["apoklisi"]) for d in s.diafores] == [("timi", None)]


# ------------------------------------------------------------------ ευρήματα: ταυτότητα, όχι σειρά ή κείμενο


def _ev(elegxos: str, refs: list[str], bbox: list[float], t: str = "κείμενο") -> dict[str, Any]:
    return {"k": "ΣΥΓΚΡΟΥΣΗ", "t": t, "elegxos": elegxos, "refs": refs, "bbox": bbox}


def _syg_ev(a: list[dict[str, Any]], b: list[dict[str, Any]], **par: Any) -> list[tuple[str, str]]:
    an = sygkrise({"evrimata": a}, {"evrimata": b}, par)
    return [(d["diadromi"], d["eidos"]) for d in an.dedomena["diafores"]]


EV = [
    _ev("2", ["ΤΡΑΠΕΖΙ", "ΚΑΡΕΚΛΑ"], [0, 0, 50, 50]),
    _ev("2", ["ΚΑΡΕΚΛΑ", "ΚΑΡΕΚΛΑ"], [100, 0, 150, 50]),
    _ev("4", ["Π1", "ΤΡΑΠΕΖΙ"], [0, 0, 50, 50]),
]


def test_evrimata_i_seira_den_metra() -> None:
    assert _syg_ev(EV, EV[::-1]) == []
    assert _syg_ev(EV, [{**e, "refs": e["refs"][::-1]} for e in EV]) == []


def test_evrimata_xoris_bbox_mono_me_to_kleidi() -> None:
    xoris = _ev("7", ["ΧΟΛ"], [])
    assert _syg_ev([xoris, *EV], [*EV, xoris]) == []
    # δεν πιάνει εύρημα με άλλο κλειδί, και τα υπόλοιπα ταιριάζουν κανονικά
    assert _syg_ev([xoris, *EV], [*EV, _ev("7", ["ΛΟΥΤΡΟ"], [])]) == [
        ("$.evrimata[7|ΛΟΥΤΡΟ]", "mono_paragomeno"),
        ("$.evrimata[7|ΧΟΛ]", "mono_xeiropoiito"),
    ]


def test_evrimata_xoris_bbox_den_pairnei_to_zeygari_allou() -> None:
    """Ίδιο κλειδί, ένα χωρίς ``bbox``: τα δύο με θέση ταιριάζουν πρώτα, το κενό μένει μόνο του."""
    me, keno = _ev("2", ["Α", "Β"], [0, 0, 50, 50], "ω"), _ev("2", ["Α", "Β"], [], "α")
    diafores = _syg_ev([keno, me], [{**me, "t": "α"}])
    assert sorted(e for _, e in diafores) == ["keimeno", "mono_xeiropoiito"]


def test_evrimata_diplo_kleidi_kata_thesi() -> None:
    a = _ev("2", ["ΚΑΡΕΚΛΑ", "ΚΑΡΕΚΛΑ"], [0, 0, 50, 50], "α")
    b = _ev("2", ["ΚΑΡΕΚΛΑ", "ΚΑΡΕΚΛΑ"], [300, 0, 350, 50], "β")
    assert _syg_ev([a, b], [b, a]) == []
    assert _syg_ev([a, b], [b]) == [("$.evrimata[2|ΚΑΡΕΚΛΑ,ΚΑΡΕΚΛΑ]", "mono_xeiropoiito")]


def test_evrimata_anoxi_thesis_apo_parametro() -> None:
    a, b = [_ev("2", ["Α", "Β"], [0, 0, 50, 50])], [_ev("2", ["Α", "Β"], [20, 0, 70, 50])]
    assert {e for _, e in _syg_ev(a, b)} == {"timi"}  # ίδιο εύρημα, άλλο bbox
    assert [e for _, e in _syg_ev(a, b, sygkrisi_apostasi_thesis_cm=10)] == ["mono_xeiropoiito", "mono_paragomeno"]
    makria = [_ev("2", ["Α", "Β"], [500, 0, 550, 50])]
    assert [e for _, e in _syg_ev(a, makria)] == ["mono_xeiropoiito", "mono_paragomeno"]


def test_evrimata_allo_keimeno() -> None:
    b = [{**EV[0], "t": "άλλη διατύπωση"}, *EV[1:]]
    an = sygkrise({"evrimata": EV}, {"evrimata": b})
    (d,) = an.dedomena["diafores"]
    assert (d["eidos"], d["xeiropoiito"], d["paragomeno"]) == ("keimeno", "κείμενο", "άλλη διατύπωση")
    assert d["diadromi"] == "$.evrimata[2|ΚΑΡΕΚΛΑ,ΤΡΑΠΕΖΙ].t"
    assert an.dedomena["ana_pedio"] == {"evrimata": {"keimeno": 1}}
    # άλλο πεδίο κειμένου παραμένει διαφορά τιμής
    assert [e for _, e in _syg_ev(EV, [{**EV[0], "k": "ΠΡΟΣΟΧΗ"}, *EV[1:]])] == ["timi"]


@pytest.mark.parametrize("refs", [None, "ΧΟΛ"])
def test_evrimata_xoris_lista_refs_san_apli_lista(refs: str | None) -> None:
    """Χωρίς λίστα ``refs`` δεν υπάρχει ταυτότητα ευρήματος: ισχύει ο γενικός κανόνας λιστών, με άλλη διαδρομή."""

    def e(t: str) -> dict[str, Any]:
        x = _ev("7", [], [], t)
        del x["refs"]
        return x if refs is None else {**x, "refs": refs}

    assert _syg_ev([e("α"), e("β")], [e("α"), e("β")]) == []
    assert _syg_ev([e("α"), e("β")], [e("α"), e("γ")]) == [("$.evrimata[1].t", "keimeno")]
    # ούτε χωρίς κωδικό ελέγχου (έχουν bbox: ταιριάζουν κατά θέση, όχι με ταυτότητα)
    xoris = [{**x, "elegxos": None} for x in EV]
    ((diadromi, eidos),) = _syg_ev(xoris, [*xoris[:2], {**xoris[2], "t": "γ"}])
    assert eidos == "keimeno" and "|" not in diadromi
    # αρκεί ένα στοιχείο χωρίς λίστα, σε οποιαδήποτε πλευρά
    assert all("|" not in d for d, _ in _syg_ev([*EV, e("α")], [*EV[::-1], e("α")]))


def test_evrimata_prosthiki_kai_afairesi() -> None:
    neo = _ev("5", ["Π1", "ΨΥΓΕΙΟ"], [0, 0, 50, 50])
    assert _syg_ev(EV, [neo, *EV]) == [("$.evrimata[5|Π1,ΨΥΓΕΙΟ]", "mono_paragomeno")]
    assert _syg_ev(EV, EV[1:]) == [("$.evrimata[2|ΚΑΡΕΚΛΑ,ΤΡΑΠΕΖΙ]", "mono_xeiropoiito")]
    # ίδια θέση, άλλο στοιχείο: άλλο εύρημα
    allo = [{**EV[0], "refs": ["ΤΡΑΠΕΖΙ", "ΨΥΓΕΙΟ"]}, *EV[1:]]
    assert sorted(e for _, e in _syg_ev(EV, allo)) == ["mono_paragomeno", "mono_xeiropoiito"]


def test_evrimata_idia_anafora_se_kathe_seira() -> None:
    a = [_ev("2", ["Α", "Α"], [10 * i, 0, 10 * i + 50, 50], f"τ{i}") for i in range(3)] + [_ev("2", ["Α", "Α"], [])]
    b = [_ev("2", ["Α", "Α"], [10 * i + 5, 0, 10 * i + 55, 50], f"υ{i}") for i in range(4)]
    assert _syg_ev(a, b) == _syg_ev(a[::-1], b[::-1])


def test_evrimata_keno_me_keno_prin_apo_keno_me_thesi() -> None:
    """Χωρίς κοντινό ταίρι: το κενό ``bbox`` πάει στο κενό, ακόμη κι αν το κείμενο μοιάζει με του άλλου."""
    a = [_ev("2", ["Α", "Β"], [], "α")]
    b = [_ev("2", ["Α", "Β"], [0, 0, 50, 50], "α"), _ev("2", ["Α", "Β"], [], "β")]
    assert sorted(e for _, e in _syg_ev(a, b)) == ["keimeno", "mono_paragomeno"]


# ------------------------------------------------------------------ λίστες χωρίς κλειδί: ταυτότητα, θέση, πολυσύνολο


def _symv(t: str, x: float, z: float, **kw: Any) -> dict[str, Any]:
    return {"t": t, "x": x, "z": z, **kw}


def _kris(lab: str, v: float, x0: float, z0: float, x1: float, z1: float) -> list[Any]:
    return [lab, v, 90.0, "πηγή", [x0, z0, x1, z1]]


LISTES: dict[str, list[Any]] = {
    "symvola": [
        _symv("sock", 0, 0, ang=0.0),
        _symv("sock", 100, 0, ang=90.0),
        _symv("light", 100, 0, tag="Φ1"),
        {"t": "strip", "x0": 0, "z0": 200, "x1": 80, "z1": 200, "tag": "Τ"},
    ],
    "krisimes": [_kris("α", 95.0, 0, 0, 95, 0), _kris("β", 120.0, 0, 300, 120, 300)],
    "res": [["ΟΚ", "ένα"], ["ΟΚ", "δύο"], ["ΠΡΟΣΟΧΗ", "τρία"], ["ΟΚ", "ένα"]],
}
NEA = {"symvola": _symv("fan", 300, 300), "krisimes": _kris("γ", 70.0, 500, 0, 570, 0), "res": ["ΟΚ", "νέο"]}


def _syg_l(pedio: str, a: list[Any], b: list[Any], **par: Any) -> list[tuple[str, str]]:
    an = sygkrise({pedio: a}, {pedio: b}, par)
    return [(d["diadromi"], d["eidos"]) for d in an.dedomena["diafores"]]


@pytest.mark.parametrize("pedio", ["symvola", "krisimes", "res"])
def test_xoris_kleidi_eisagogi_sti_mesi_kai_seira(pedio: str) -> None:
    """Νέο στοιχείο στη μέση = μία διαφορά και προς τις δύο κατευθύνσεις· η σειρά δεν μετρά ποτέ."""
    a, nea = LISTES[pedio], NEA[pedio]
    onoma = {"symvola": "~fan", "krisimes": "~γ", "res": "~ΟΚ|νέο"}[pedio]
    me = [a[0], nea, *a[1:]]
    assert _syg_l(pedio, a, a[::-1]) == []
    assert _syg_l(pedio, a, me) == [(f"$.{pedio}[{onoma}]", "mono_paragomeno")]
    assert _syg_l(pedio, me, a[::-1]) == [(f"$.{pedio}[{onoma}]", "mono_xeiropoiito")]


def test_xoris_kleidi_idia_anafora_se_kathe_seira() -> None:
    """Όλη η αναφορά (ετικέτες και τιμές) μένει ίδια σε κάθε σειρά, με πολλά στοιχεία ίδιου είδους."""
    a = [_symv("sock", x, 0, ang=0.0) for x in (0, 100, 200)]
    b = [_symv("sock", x, 0, ang=45.0 if x == 0 else 0.0) for x in (0, 100, 200, 300, 400)]

    def anafora(xeir: list[Any], parag: list[Any]) -> Any:
        return sygkrise({"symvola": xeir}, {"symvola": parag}).dedomena["diafores"]

    protypo = anafora(a, b)
    assert sorted(d["eidos"] for d in protypo) == ["mono_paragomeno", "mono_paragomeno", "timi"]
    assert anafora(a[::-1], b) == protypo
    assert anafora(a, b[::-1]) == protypo
    # δύο υποψήφια στην ίδια ακριβώς απόσταση: πάντα το ίδιο ζευγάρι
    isa = [_symv("sock", -10, 0, ang=45.0), _symv("sock", 10, 0, ang=60.0)]
    assert anafora(a[:1], isa) == anafora(a[:1], isa[::-1])


def test_xoris_kleidi_kontinoteri_thesi_prin_apo_ta_pedia() -> None:
    a = [_symv("sock", 0, 0, y=30, lab="α")]
    b = [_symv("sock", 20, 0, y=30, lab="α"), _symv("sock", 1, 0, y=31, lab="α")]
    assert [e for _, e in _syg_l("symvola", a, b)] == ["mono_paragomeno"]


def test_xoris_kleidi_idio_kentro_allo_megethos() -> None:
    """Ίδιο κέντρο: ταιριάζει το ίδιο μέγεθος, ακόμη κι αν το άλλο έχει περισσότερα ίδια πεδία."""
    a = {"t": "strip", "x0": 0, "z0": 0, "x1": 80, "z1": 0, "tag": "Τ1", "lab": "α", "y": 30}
    idio_megethos = {**a, "tag": "Τ2", "lab": "β", "y": 60}
    allo_megethos = {**a, "x0": -20, "x1": 100}
    for b in ([idio_megethos, allo_megethos], [allo_megethos, idio_megethos]):
        assert sorted(_syg_l("symvola", [a], b)) == [
            ("$.symvola[~strip].lab", "timi"),
            ("$.symvola[~strip].tag", "timi"),
            ("$.symvola[~strip].y", "timi"),
            ("$.symvola[~strip·2]", "mono_paragomeno"),
        ]


def test_xoris_kleidi_tmima_pou_metakinithike() -> None:
    """Τμήμα x0/z0–x1/z1 έχει θέση: μετακίνηση 10 εκ. είναι αλλαγή τιμής, όχι νέο στοιχείο."""
    a = {"t": "strip", "x0": 0, "z0": 0, "x1": 80, "z1": 0}
    assert _syg_l("symvola", [a], [{**a, "z0": 10, "z1": 10}]) == [
        ("$.symvola[~strip].z0", "timi"),
        ("$.symvola[~strip].z1", "timi"),
    ]


def test_xoris_kleidi_polysynolo_metra_ta_dipla() -> None:
    assert _syg_l("res", LISTES["res"], LISTES["res"][:3]) == [("$.res[~ΟΚ|ένα·2]", "mono_xeiropoiito")]
    # άλλο κείμενο χωρίς θέση δεν είναι «αλλαγή»: ένα αφαιρέθηκε, ένα προστέθηκε
    assert _syg_l("res", [["ΟΚ", "α"]], [["ΟΚ", "β"]]) == [
        ("$.res[~ΟΚ|α]", "mono_xeiropoiito"),
        ("$.res[~ΟΚ|β]", "mono_paragomeno"),
    ]


def test_xoris_kleidi_xoris_thesi_me_anoxi() -> None:
    """Στοιχεία χωρίς θέση είναι ίδια μέσα στην ανοχή του πεδίου τους."""
    a, b = [{"t": "q", "y": 10}], [{"t": "q", "y": 10.9}, {"t": "q", "y": 10}]
    assert _syg_l("symvola", a, b[:1]) == []
    assert _syg_l("symvola", a, [{"t": "q", "y": 11.1}]) != []
    assert _syg_l("symvola", [{"t": "q", "y": 10.9}], b) == [("$.symvola[~q·2]", "mono_paragomeno")]


def test_xoris_kleidi_global_id() -> None:
    """Ίδια θέση με άλλο GlobalId ⇒ άλλο στοιχείο· ίδιο GlobalId ⇒ το ίδιο, όσο μακριά κι αν πήγε."""
    a, b = _symv("sock", 0, 0, global_id="A"), _symv("sock", 0, 0, global_id="B")
    assert [e for _, e in _syg_l("symvola", [a], [b])] == ["mono_xeiropoiito", "mono_paragomeno"]
    makria = _symv("sock", 500, 0, global_id="A")
    assert _syg_l("symvola", [a, _symv("fan", 9, 9)], [_symv("sock", 0, 0), makria]) == [
        ("$.symvola[~fan]", "mono_xeiropoiito"),
        ("$.symvola[~sock].x", "timi"),
        ("$.symvola[~sock·2]", "mono_paragomeno"),
    ]
    # χωρίς θέση: ούτε το πολυσύνολο ζευγαρώνει ξένα GlobalId
    assert len(_syg_l("symvola", [{"t": "q", "global_id": "A"}], [{"t": "q", "global_id": "B"}])) == 2


def test_xoris_kleidi_koino_id_kai_allo_id_stin_idia_thesi() -> None:
    """Κοινό `id` κρατά το ζευγάρι μακριά από την ανοχή· με άλλο `id` αποφασίζει η θέση."""
    a = [_symv("sock", 0, 0, id="1"), _symv("sock", 200, 0, id="2")]
    b = [_symv("sock", 90, 0, id="1"), _symv("sock", 200, 0, id="9")]
    assert [e for _, e in _syg_l("symvola", a, b)] == ["timi", "timi"]
    # τα ίδια id με αντίθετα GlobalId: υπερισχύει το GlobalId
    a = [_symv("sock", 0, 0, id="1", global_id="A"), _symv("sock", 9, 0, id="2")]
    b = [_symv("sock", 0, 0, id="1", global_id="B"), _symv("sock", 9, 0, id="2")]
    assert [e for _, e in _syg_l("symvola", a, b)] == ["mono_xeiropoiito", "mono_paragomeno"]


@pytest.mark.parametrize(("x", "eidi"), [(30.0, ["timi"]), (30.01, ["mono_xeiropoiito", "mono_paragomeno"])])
def test_xoris_kleidi_orio_apostasis(x: float, eidi: list[str]) -> None:
    a, b = [_symv("sock", 0, 0)], [_symv("sock", x, 0)]
    assert [e for _, e in _syg_l("symvola", a, b)] == eidi
    assert len(_syg_l("symvola", a, b, sygkrisi_apostasi_thesis_cm=5.0)) == 2


def test_xoris_kleidi_allo_eidos_symvolou_den_zeygaronei() -> None:
    a, b = [_symv("sock", 0, 0)], [_symv("switch", 0, 0)]
    assert _syg_l("symvola", a, b) == [
        ("$.symvola[~sock]", "mono_xeiropoiito"),
        ("$.symvola[~switch]", "mono_paragomeno"),
    ]


def test_xoris_kleidi_idia_thesi_apofasizoun_ta_pedia() -> None:
    """Δύο πρίζες στο ίδιο σημείο: ταιριάζουν με το ίδιο ύψος, όχι με τη σειρά. Το ίδιο και δύο κρίσιμες αποστάσεις."""
    a = [_symv("sock", 0, 0, y=30), _symv("sock", 0, 0, y=110)]
    b = [_symv("sock", 0, 0, y=110, ang=90.0), _symv("sock", 0, 0, y=30, ang=5.0)]
    assert [d for d, _ in _syg_l("symvola", a, b)] == ["$.symvola[~sock].ang", "$.symvola[~sock·2].ang"]
    ka = [_kris("α", 95.0, 0, 0, 95, 0), _kris("β", 95.0, 0, 0, 95, 0)]
    kb = [_kris("β", 99.0, 0, 0, 95, 0), _kris("α", 98.0, 0, 0, 95, 0)]
    assert [d for d, _ in _syg_l("krisimes", ka, kb)] == ["$.krisimes[~α][1]", "$.krisimes[~β][1]"]


@pytest.mark.parametrize(
    ("allagi", "idio"),
    [
        ({"ang": 359.95}, True),
        ({"ang": 1.0}, False),
        ({"ang": 180.0}, False),  # φορά: η αντίθετη κατεύθυνση δεν είναι η ίδια
        ({"opseis": [{"gwnia": 0.02}]}, True),
        ({"opseis": [{"gwnia": 179.98}]}, False),
        ({"cone": [[10.9, 0], 200.9, -0.05, 90.0]}, True),
        ({"cone": [[10.0, 0], 200.0, 180.0, 90.0]}, False),
        ({"cone": [[10.0, 0], 200.0, 0.0, 270.0]}, False),
        ({"cone": [[11.1, 0], 200.0, 0.0, 90.0]}, False),
        ({"cone": [[10.0, 0], 201.1, 0.0, 90.0]}, False),
    ],
)
def test_gonies_360(allagi: dict[str, Any], idio: bool) -> None:
    a = _symv("s", 0, 0, ang=0.0, opseis=[{"gwnia": 359.98}], cone=[[10.0, 0], 200.0, 360.0, 90.0])
    assert (_syg_l("symvola", [a], [{**a, **allagi}]) == []) is idio


def test_gonia_359_kai_1_apexoun_2_moires() -> None:
    a, b = [_symv("s", 0, 0, ang=359.0)], [_symv("s", 0, 0, ang=1.0)]
    (d,) = sygkrise({"symvola": a}, {"symvola": b}).dedomena["diafores"]
    assert d["apoklisi"] == 2.0
    assert _syg_l("symvola", a, b, sygkrisi_anoxes={"gonia": 2.0}) == []


def test_plevra_mentese_den_einai_mikos() -> None:
    """Το ``hg`` είναι δείκτης πλευράς (0 / 1): με ανοχή μήκους 1 εκ. θα χανόταν το φύλλο που ανοίγει ανάποδα."""
    m = {"n": "Ν", "hg": 0}
    assert _syg_l("metopes", [m], [{**m, "hg": 1}]) == [("$.metopes[0].hg", "timi")]


def test_listes_xoris_kleidi_apo_parametro() -> None:
    a = LISTES["res"]
    assert _syg_l("res", a, a[1:] + a[:1], sygkrisi_listes_xoris_kleidi=[]) != []
