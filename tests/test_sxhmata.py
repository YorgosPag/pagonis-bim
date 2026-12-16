"""JSON Schema για kanones_mitroo.json και kanones_parametroi.json (BLD-07): έγκυρο / άκυρο δείγμα ανά σχήμα,
συνέπεια σχήματος ↔ _SXHMA / _KATASTASEIS, επικύρωση του αντιγράφου στο vendor/."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from pagonis_bim.kanones.sxhma import SXHMATA, epikyrosi, epikyrosi_fakelou, sxhma

SNAPSHOT = Path(__file__).resolve().parents[1] / "vendor" / "c4d_snapshot"
MITROO = "kanones_mitroo.json"
PARAMETROI = "kanones_parametroi.json"

KANONAS: dict[str, Any] = {
    "kwdikos": "Κ-100",
    "egxeiridio": "§100",
    "nk_plan": "140",
    "json": "DOKIMI_KANONAS",
    "titlos": "Δοκιμαστικός κανόνας",
    "keimeno": "Κείμενο.",
    "simeia": ["1 πρώτο"],
    "entoli": {"pote": "16/12/2026 21:00", "frasi": "κάντο"},
    "vasi": "ISO 19650-1",
    "pedio": "όλα",
    "ekdosi": 1,
    "katastasi": "ΠΡΟΧΕΙΡΟΣ",
    "antikathista": [],
    "antikathistatai_apo": None,
    "istoriko": [{"ekdosi": 1, "pote": "16/12/2026 21:00", "allagi": "πρώτη"}],
}
MITROO_EGKYRO: dict[str, Any] = {
    "_PERIGRAFH": "μητρώο",
    "_SXHMA": {k: "" for k in KANONAS},
    "_KATASTASEIS": {"ΠΡΟΧΕΙΡΟΣ": "WIP", "ΕΓΚΕΚΡΙΜΕΝΟΣ": "Published", "ΚΑΤΑΡΓΗΜΕΝΟΣ": "Archived"},
    "_METAVASI": {"fasi": "Φ1"},
    "kanones": [KANONAS],
}
PARAMETROI_EGKYRO: dict[str, Any] = {
    "_PERIGRAFH": "παράμετροι",
    "_EKDOSH": "v1 — 16/12/2026",
    "_NOMIKH_BASH": {"X": "ν. 5306/2026"},
    "DOKIMI_KANONAS": {"PIGI": "Γιώργος 16/12", "KATASTASH": "ΙΣΧΥΕΙ", "TIMH": 10},
}


def _me(vasi: dict[str, Any], allagi: Any) -> dict[str, Any]:
    d = copy.deepcopy(vasi)
    allagi(d)
    return d


def test_ta_sxhmata_einai_egkyra_draft_2020_12():
    for onoma in SXHMATA:
        Draft202012Validator.check_schema(sxhma(onoma))


def test_egkyra_deigmata():
    assert epikyrosi(MITROO, MITROO_EGKYRO) == []
    assert epikyrosi(PARAMETROI, PARAMETROI_EGKYRO) == []
    # οι εναλλακτικές μορφές που υπάρχουν στο πραγματικό μητρώο: entoli λίστα, vasi λίστα, αντικατάσταση με κείμενο
    lista = _me(
        MITROO_EGKYRO,
        lambda d: d["kanones"][0].update(
            entoli=[KANONAS["entoli"], KANONAS["entoli"]], vasi=["ISO 1", "ISO 2"], antikathistatai_apo="Κ-077"
        ),
    )
    assert epikyrosi(MITROO, lista) == []


@pytest.mark.parametrize(
    ("allagi", "anamenomeno"),
    [
        (lambda d: d["kanones"][0].pop("pedio"), "Κ-100: 'pedio' is a required property"),
        (lambda d: d["kanones"][0].update(xeno=1), "Κ-100: Additional properties are not allowed ('xeno'"),
        (lambda d: d["kanones"][0].update(katastasi="ΔΟΚΙΜΗ"), "Κ-100 · katastasi: 'ΔΟΚΙΜΗ' is not one of"),
        (lambda d: d["kanones"][0].update(kwdikos="K-100"), "K-100 · kwdikos: 'K-100' does not match"),  # λατινικό K
        (lambda d: d["kanones"][0].update(ekdosi=0), "Κ-100 · ekdosi: 0 is less than the minimum of 1"),
        (lambda d: d["kanones"][0].update(istoriko=[]), "Κ-100 · istoriko: [] should be non-empty"),
        (lambda d: d["kanones"][0]["entoli"].pop("frasi"), "Κ-100 · entoli: {"),
        (lambda d: d.pop("_KATASTASEIS"), "$: '_KATASTASEIS' is a required property"),
        (lambda d: d.update(xeno=[]), "$: 'xeno' does not match any of the regexes"),
    ],
)
def test_akyro_mitroo(allagi, anamenomeno):
    eyrimata = epikyrosi(MITROO, _me(MITROO_EGKYRO, allagi))
    assert len(eyrimata) == 1 and eyrimata[0].startswith(anamenomeno), eyrimata


@pytest.mark.parametrize(
    ("allagi", "anamenomeno"),
    [
        (lambda d: d.pop("_EKDOSH"), "$: '_EKDOSH' is a required property"),
        (lambda d: d.update(_EKDOSH="138"), "$['_EKDOSH']: '138' does not match"),
        (lambda d: d.update(dokimi={"A": 1}), "$: 'dokimi' does not match"),  # μόνο κεφαλαία λατινικά
        (lambda d: d.update(KANONAS_KEIMENO="όχι αντικείμενο"), "$.KANONAS_KEIMENO: 'όχι αντικείμενο' is not of type"),
        (lambda d: d.update(KENOS={}), "$.KENOS: {} should be non-empty"),
        (lambda d: d["DOKIMI_KANONAS"].update(KATASTASH=1), "$.DOKIMI_KANONAS.KATASTASH: 1 is not of type 'string'"),
    ],
)
def test_akyres_parametroi(allagi, anamenomeno):
    eyrimata = epikyrosi(PARAMETROI, _me(PARAMETROI_EGKYRO, allagi))
    assert len(eyrimata) == 1 and eyrimata[0].startswith(anamenomeno), eyrimata


def test_sxhma_idio_me_to_sxhma_tou_arxeiou():
    """Τα πεδία και οι καταστάσεις του σχήματος = ό,τι δηλώνει το ίδιο το μητρώο (_SXHMA, _KATASTASEIS)."""
    mitroo = json.loads((SNAPSHOT / MITROO).read_text(encoding="utf-8"))
    kanonas = sxhma(MITROO)["$defs"]["kanonas"]
    assert set(kanonas["required"]) == set(mitroo["_SXHMA"])
    assert set(kanonas["properties"]["katastasi"]["enum"]) == set(mitroo["_KATASTASEIS"])


def test_antigrafo_vendor():
    """Το αντίγραφο του _CLAUDE: ακριβώς τα 3 δομικά ευρήματα της αναφοράς BLD-04 (τα διορθώνει ο Claude στην πηγή).

    Όταν έρθει νέο αντίγραφο με τις διορθώσεις, η λίστα αδειάζει και το τεστ αλλάζει μαζί του (ίδιο PR).
    """
    eyrimata = epikyrosi_fakelou(SNAPSHOT)
    assert eyrimata[PARAMETROI] == []
    assert [e.split(":")[0] for e in eyrimata[MITROO]] == ["Κ-086 · katastasi", "Κ-091", "Κ-092"]
    assert "'nomothesia' was unexpected" in eyrimata[MITROO][1]
    assert "'efarmogi', 'efarmogi_shm8', 'entoli2', 'entoli3' were unexpected" in eyrimata[MITROO][2]
