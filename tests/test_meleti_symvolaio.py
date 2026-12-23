"""ΜΕΛ-ΟΛΑ: η έξοδος του `meleti-akiniton` ακολουθεί το συμβόλαιο της σελίδας meleti.html (μόνο συνθετικά δεδομένα).

Το συμβόλαιο (``sxhmata/meleti_selida.schema.json``) είναι ο τύπος και το σχήμα κάθε πεδίου που διαβάζει η
``__start(D)``, όπως στη χειροποίητη A-DI-2.03: φύλλα πορτών με ``sec`` / ``h`` / ``c`` / ``o``, διαστάσεις
``{t:"dim", x0, z0, x1, z1, off, txt}``, ``{n, p}`` για πόρτες συσκευών / φύλλα ντουλάπας, πολύγωνα διαδρομών,
``L`` ακέραιο ίσο με την έκταση της γεωμετρίας.
"""

from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Any

import ifcopenshell
import pytest

from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti.paragogi import diavase, ektelese, elegxos_symvolaiou, meleti_akinitou, parametroi
from test_meleti_akiniton import AK, ALLAGES, Z, _montelo

# Δείγμα με το σχήμα της χειροποίητης μελέτης (συνθετικοί αριθμοί): το συμβόλαιο πρέπει να το δέχεται.
_FYLLO = [[0.0, 100.0], [80.0, 100.0], [56.6, 156.6], [0.0, 180.0]]
DEIGMA: dict[str, Any] = {
    "ekdosh": "01", "arithmos": "Χ-ΚΜ-01", "hmeromhnia": "01/01/2026", "parallagh": "π",
    "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0}, "res": [["OK", "κείμενο"]], "hier": [["ΕΡΓΟ", "Δ"]],
    "fields": [["α", "β", "γ", "δ"], ["α", "β", None, None]], "L": 600,
    "walls": [{"m": "ΟΡΘΟBLOCK", "p": [[0.0, 0.0], [600.0, 0.0], [600.0, -25.0]]}],
    "etics": [[0.0, -35.0, 600.0, -25.0]], "beams": [[0.0, 0.0, 10.0, 600]], "balc": [0.0, -150.0, 400.0, -25.0],
    "parapets": [[0.0, -150.0, 400.0, -145.0]], "oikodomikh_x": 160.9, "mat": {"ETICS": {"fc": "#fff"}},
    "rooms": [{"id": "Σ", "name": "Σ", "p": [[0, 0], [600, 0], [600, 400]], "area": 12.0, "lab": [300, 200],
               "zwnh": "ημέρας", "hk": "2,85", "fill": "#fff"}],
    "epipla": [{"n": "ΚΡΕΒΑΤΙ", "p": _FYLLO, "xwros": "Σ", "y0": 0, "y1": 45}],
    "zwnes": [{"n": "ζώνη", "p": _FYLLO}], "diadromh": [_FYLLO],
    "anoigmata": [
        {"n": "Π1 φύλλο 1", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "sec": _FYLLO, "line": [0.0, 100.0, 0.0, 260.0], "code": "Π1",
         "hl": 240, "h": [0.0, 100.0], "c": [0.0, 180.0], "o": [80.0, 100.0]},
        {"n": "Π1 φύλλο 2", "typos": "ΑΝΟΙΓΟΜΕΝΗ", "sec": _FYLLO, "line": None, "code": "Π1", "hl": 240,
         "h": [0.0, 260.0], "c": [0.0, 180.0], "o": [80.0, 260.0]},
    ],
    "portes_syskeywn": [{"n": "ΠΟΡΤΑ 60", "p": _FYLLO}], "fylla_ntoulapas": [{"n": "ΝΤΟΥΛΑΠΑ", "p": _FYLLO}],
    "ragues": [{"n": "Ρ", "fr": [[0.0, 0.0], [10.0, 0.0]], "phi": 0}],
    "symvola": [{"t": "dim", "x0": 0.0, "z0": 0.0, "x1": 600.0, "z1": 0.0, "off": -44, "txt": "600"},
                {"t": "light", "x": 1.0, "z": 2.0}],
    "krisimes": [["α", "β", 1, 2, [0, 0, 1, 1]]], "lintels": [[0.0, 0.0, 1.0, 1.0, 240, "Π1"]],
    "koufwmata": [["Π1", "Σ", "Πόρτα", "80 × 240", ""]], "apofash": ["α"], "walls3d": [{"p": []}],
    "themata": [{"b": [0, 0, 1, 1, 0, 1], "t": "θ"}], "metopes": [], "metopes_elegxos": [],
}  # fmt: skip


def _me_portes() -> Any:
    """Το συνθετικό ακίνητο του test_meleti_akiniton + εξώπορτα (βόρεια, προς τον κοινόχρηστο), δίφυλλη και
    παράθυρο (νότια, στον εξώστη)."""
    m = _montelo()
    m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΕΞΩΠΟΡΤΑ_Α", "02", [(1.0, 6.05, Z, 2.0, 6.2, Z + 2.2)])
    m.stoixeio("IfcDoor", "ΚΟΥΦΩΜΑ_ΜΠΑΛΚΟΝΟΠΟΡΤΑ_ΔΙΦΥΛΛΗ", "02", [(3.4, -0.2, Z, 4.6, -0.05, Z + 2.4)])
    m.stoixeio("IfcWindow", "ΚΟΥΦΩΜΑ_ΜΟΝΟ_1", "02", [(6.0, -0.2, Z + 1.0, 7.0, -0.05, Z + 2.2)])
    return m


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return Path(_me_portes().grapse(tmp_path_factory.mktemp("ifc_symv") / "synthetiko.ifc"))


@pytest.fixture(scope="module")
def dedomena(ifc: Path) -> dict[str, Any]:
    par = parametroi(ALLAGES)
    m = diavase(ifcopenshell.open(str(ifc)), par, nimata=1)
    return meleti_akinitou(m, AK, par, hmeromhnia="01/01/2026").dedomena


def test_deigma_xeiropoiitis_pernaei() -> None:
    assert elegxos_symvolaiou(DEIGMA) == []


def test_symvolaio_piasei_ta_palia_lathi() -> None:
    d = copy.deepcopy(DEIGMA)
    d["L"] = 926.2  # δεκαδικό και όχι η έκταση
    d["anoigmata"][0]["typos"] = "ΠΌΡΤΑ"  # με τόνο: ο έλεγχος «ΠΑΡΑΘ» / «ΑΝΟΙΓ» δεν το πιάνει
    d["anoigmata"][1]["sec"] = []  # η σελίδα κάνει addN(a.n, 'a', a.sec): χρειάζεται πολύγωνο
    del d["anoigmata"][1]["h"]
    d["symvola"][0]["off"] = "-44"
    d["portes_syskeywn"] = [{"n": "Π", "p": [[0, 0]]}]
    lathi = "\n".join(elegxos_symvolaiou(d))
    for x in ("L:", "anoigmata/0/typos", "anoigmata/1/sec", "anoigmata/1: 'h'", "symvola/0/off", "portes_syskeywn/0/p"):
        assert x in lathi, x
    d = copy.deepcopy(DEIGMA)
    d["L"] = 700
    assert any("έκταση x" in x for x in elegxos_symvolaiou(d))


def test_paragogos_akolouthei_to_symvolaio(dedomena: dict[str, Any]) -> None:
    assert elegxos_symvolaiou(dedomena) == []
    xs = [p[0] for r in dedomena["rooms"] for p in r["p"]]
    assert dedomena["L"] == round(max(xs) - min(xs)) and isinstance(dedomena["L"], int)


def test_fylla_porton(dedomena: dict[str, Any]) -> None:
    an = {a["n"]: a for a in dedomena["anoigmata"]}
    assert {a["typos"] for a in an.values()} == {"ΑΝΟΙΓΟΜΕΝΗ", "ΠΑΡΑΘΥΡΟ"}
    for a in an.values():
        if a["typos"] != "ΑΝΟΙΓΟΜΕΝΗ":
            assert "h" not in a and len(a["sec"]) >= 3
            continue
        assert a["sec"][0] == a["h"] and a["sec"][1] == a["o"] and a["sec"][-1] == a["c"]
        assert len(a["sec"]) == 2 + parametroi()["portes"]["tmimata_toxou"]
        aktina = math.dist(a["h"], a["o"])
        assert math.dist(a["h"], a["c"]) == pytest.approx(aktina, abs=0.2)
        assert all(math.dist(a["h"], p) == pytest.approx(aktina, abs=0.2) for p in a["sec"][1:])
    # δίφυλλη: δύο φύλλα με το μισό πλάτος, μεντεσέδες στα άκρα, η γραμμή μόνο στο πρώτο
    f1, f2 = an["ΚΟΥΦΩΜΑ_ΜΠΑΛΚΟΝΟΠΟΡΤΑ_ΔΙΦΥΛΛΗ φύλλο 1"], an["ΚΟΥΦΩΜΑ_ΜΠΑΛΚΟΝΟΠΟΡΤΑ_ΔΙΦΥΛΛΗ φύλλο 2"]
    assert f2["line"] is None and len(f1["line"]) == 4
    assert math.dist(f1["h"], f1["o"]) == pytest.approx(f1["platos"] / 2, abs=1)
    assert f1["o"] == pytest.approx(f2["o"], abs=0.2)
    # ανοίγουν προς το δωμάτιο (βόρεια, z μεγαλύτερο), όχι προς τον εξώστη· η εξώπορτα προς τα μέσα (νότια)
    assert f1["c"][1] > f1["h"][1] and f2["c"][1] > f2["h"][1]
    ex = an["ΠΟΡΤΑ_ΕΞΩΠΟΡΤΑ_Α"]
    assert ex["eisodos"] is True and ex["c"][1] < ex["h"][1]
    assert not any(a.get("eisodos") for n, a in an.items() if n != "ΠΟΡΤΑ_ΕΞΩΠΟΡΤΑ_Α")


def test_diastaseis(dedomena: dict[str, Any]) -> None:
    dim = [s for s in dedomena["symvola"] if s["t"] == "dim"]
    assert [s["txt"] for s in dim] == ["800", "600"]
    oriz, kath = dim
    assert oriz["z0"] == oriz["z1"] and kath["x0"] == kath["x1"]
    # έξω από τον εξώστη (νότια, z −150) και τον τοίχο (δυτικά, x −25 / −35 ETICS)
    assert oriz["z0"] + oriz["off"] < -150 and kath["x0"] + kath["off"] < -25


def test_ektelese_me_epiplosi_akolouthei_to_symvolaio(ifc: Path, tmp_path: Path) -> None:
    ap = ektelese(ifc, tmp_path / "ex", par=parametroi(ALLAGES), akinita=[AK], nimata=1, kanones=kn.diavase())
    d = ap.meletes[0].dedomena
    assert elegxos_symvolaiou(d) == []
    assert {s["t"] for s in d["symvola"]} >= {"dim"}
    # η είσοδος βρέθηκε από το όνομα: καμία ένδειξη «η είσοδος δεν προσδιορίστηκε»
    assert not any("είσοδος δεν προσδιορίστηκε" in r[1] for r in d["res"])
