"""ΜΕΛ-ΟΛΑ φάση 2γ: σύμβολα Η/Μ, υδραυλικών και κλιματισμού από κανόνες (συνθετικά δωμάτια και συνθετικό IFC)."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from shapely.geometry import LineString, Point, Polygon

from pagonis_bim.cli import main
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import symvola as sm
from pagonis_bim.meleti.paragogi import ektelese, parametroi
from pagonis_bim.meleti.topothetisi import efarmose as epiplose
from test_meleti_akiniton import AK, ALLAGES, _montelo
from test_meleti_topothetisi import ENDEIXI, _diamerisma, _r


def _me_epipla(d: dict[str, Any], ana_metro: float = 100.0) -> dict[str, Any]:
    epiplose(d, ana_metro=ana_metro)
    return d


def _simeio(s: dict[str, Any]) -> Any:
    if "x" in s and "z" in s:
        return Point(s["x"], s["z"])
    return Polygon([(s["x0"], s["z0"]), (s["x1"], s["z0"]), (s["x1"], s["z1"]), (s["x0"], s["z1"])])


def test_diamerisma_symvola() -> None:
    d = _me_epipla(_diamerisma())
    ap = sm.efarmose(d)
    assert d["symvola"] is ap.symvola and ap.symvola
    rooms = {r["name"]: Polygon(r["p"]) for r in d["rooms"]}
    eidh = Counter(s["t"] for s in ap.symvola)
    for t in ("sock", "switch", "light", "strip", "box", "szone", "round", "fan", "ac", "water", "drain", "slope"):
        assert eidh[t], t
    for s in ap.symvola:
        assert s["protasi"] == ENDEIXI and "y" in s
        if s["xwros"] in rooms and s["t"] not in ("szone",):
            assert rooms[s["xwros"]].buffer(1).contains(_simeio(s)), s
    # ύψη ρητά, από τους κανόνες hm.ypsh
    kan = kn.diavase()
    ypsh = {k: v["timi"] for k, v in kan["hm"]["ypsh"].items() if isinstance(v, dict)}
    assert all(s["y"] == ypsh["diakoptis"] for s in ap.symvola if s["t"] == "switch")
    labs = {s["lab"]: s["y"] for s in ap.symvola if s["t"] == "sock"}
    assert labs["2·0,70"] == 70 and labs["2·1,10"] == 110 and labs["2,20"] == 220 and labs["IP44"] == 120
    # Φ1 σε κάθε χώρο με κανόνες, Φ3 στο λουτρό, Φ2 πάνω από το τραπέζι, Φ4 στον καθρέφτη, Φ5 ταινία
    tags = Counter(s["tag"] for s in ap.symvola if s["t"] in ("light", "strip"))
    assert tags["Φ1"] == 3 and tags["Φ3"] == 1 and tags["Φ2"] == 1 and tags["Φ4"] == 1 and tags["Φ5"] >= 1
    trapezi = next(e for e in d["epipla"] if e["n"].startswith("ΤΡΑΠΕΖΙ"))
    f2 = next(s for s in ap.symvola if s.get("tag") == "Φ2")
    assert f2["y"] == trapezi["y1"] + 70
    assert Polygon(trapezi["p"]).contains(Point(f2["x"], f2["z"]))
    # υδραυλικά ανά είδος (H_WATER)
    nera = {s["apo"].split("_")[0]: s for s in ap.symvola if s["t"] == "water"}
    assert nera["ΛΕΚΑΝΗ"]["k"] == "ΚΑ" and nera["ΛΕΚΑΝΗ"]["y"] == [22, 100]
    assert nera["ΝΤΟΥΖΙΕΡΑ"]["k"] == "ΚΖ"
    assert sum(1 for s in ap.symvola if s["t"] == "slope") == 4
    # λουτρό χωρίς παράθυρο → ανεμιστήρας
    assert any(s["t"] == "fan" and s["xwros"] == "ΛΟΥΤΡΟ" for s in ap.symvola)
    # τεχνικό ντουλάπι: ΗΠ / ΚΔ / ΣΕ / ΣΥ + ζώνη συντήρησης
    assert sorted(s["lab"] for s in ap.symvola if s["t"] == "box") == ["ΗΠ", "ΚΔ", "ΣΕ", "ΣΥ"]
    # κλιματιστικά απέναντι από κρεβάτι και καναπέ, με κώνο· εξωτερική: δεν υπάρχει εξώστης → ΠΡΟΣΟΧΗ
    ac = [s for s in ap.symvola if s["t"] == "ac"]
    assert {s["xwros"] for s in ac} == {"ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ", "ΥΠΝΟΔΩΜΑΤΙΟ"}
    assert all(len(s["cone"]) == 4 and s["y"] == ypsh["klimatistiko"] for s in ac)
    prosoxh = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ"]
    assert any("εξωτερική μονάδα" in p for p in prosoxh)
    assert all(ENDEIXI in p for p in prosoxh)
    assert ap.res[0][0] == "INFO" and str(len(ap.symvola)) in ap.res[0][1]
    assert d["paragogi"]["symvola"]["endeixi"] == ENDEIXI
    assert d["summary"]["PROSOXH"] >= len(prosoxh)


def test_kouzina_tv_data() -> None:
    """Η TV παίρνει πρίζα «3» και πρίζα δεδομένων (RJ45) στον τοίχο της."""
    d = _me_epipla({"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 600, 400)], "anoigmata": [], "res": [], "summary": {}})
    ap = sm.symvola(d)
    data = [s for s in ap.symvola if s["t"] == "data"]
    assert len(data) == 1 and data[0]["lab"] == "TV+2×RJ45" and data[0]["y"] == 30
    assert any(s["t"] == "sock" and s["lab"] == "3" for s in ap.symvola)


def test_diakoptes_ana_porta() -> None:
    d = _me_epipla(_diamerisma())
    ap = sm.symvola(d)
    diak = [s for s in ap.symvola if s["t"] == "switch"]
    # 3 πόρτες σε απόσταση: χολ–σαλόνι (2 πλευρές), σαλόνι–υπνοδ. (2), υπνοδ.–λουτρό (2, του λουτρού έξω)
    assert len(diak) == 6
    loutrou = [s for s in diak if s.get("gia") == "ΛΟΥΤΡΟ"]
    assert len(loutrou) == 1 and loutrou[0]["xwros"] == "ΥΠΝΟΔΩΜΑΤΙΟ"
    assert all(s["xwros"] != "ΛΟΥΤΡΟ" for s in diak)
    for s in diak:
        p = Point(s["x"], s["z"])
        assert any(
            LineString([(a["line"][0], a["line"][1]), (a["line"][2], a["line"][3])]).distance(p) <= 40
            for a in d["anoigmata"]
            if len(a["line"]) == 4
        )
    # θερμοστάτες δίπλα στους διακόπτες σαλονιού / υπνοδωματίου· ανιχνευτής στο χολ
    rnd = Counter((s["lab"], s["xwros"]) for s in ap.symvola if s["t"] == "round")
    assert rnd[("Θ", "ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ")] == 1 and rnd[("Θ", "ΥΠΝΟΔΩΜΑΤΙΟ")] == 1
    assert rnd[("ΑΚ", "ΧΟΛ")] == 1


def test_eisodos_thyrotileorasi() -> None:
    """Η πόρτα του χολ προς τα έξω (ακουμπά ένα μόνο δωμάτιο) παίρνει θυροτηλεόραση δίπλα στον διακόπτη."""
    d = _diamerisma()
    d["anoigmata"].append({"typos": "ΠΟΡΤΑ", "line": [400, 520, 490, 520], "code": "ΕΞΩΠΟΡΤΑ"})
    ap = sm.symvola(_me_epipla(d))
    tt = [s for s in ap.symvola if s["t"] == "round" and s["lab"] == "ΘΤ"]
    assert len(tt) == 1 and tt[0]["xwros"] == "ΧΟΛ" and tt[0]["apo"] == "ΕΞΩΠΟΡΤΑ"


def test_exwstis_eksoteriki_monada() -> None:
    d = _me_epipla(_diamerisma())
    d["walls"] = [{"p": [[0, -20], [600, -20], [600, 0], [0, 0]]}]
    d["parapets"] = [[0, -170, 600, -165]]
    d["balc"] = [0, -170, 600, -20]
    ap = sm.symvola(d)
    ext = [s for s in ap.symvola if s["t"] == "acext"]
    assert len(ext) == 1 and ext[0]["x1"] - ext[0]["x0"] == pytest.approx(85.2, abs=0.11)
    assert ext[0]["z1"] - ext[0]["z0"] == pytest.approx(35, abs=0.11)
    assert ext[0]["z1"] == -35 and ext[0]["y"] == [30, pytest.approx(85.2)]  # αέρας πίσω και κάτω από τη μονάδα
    assert ext[0]["zone"] == [ext[0]["x0"], -100, ext[0]["x1"], -70]
    # μία γραμμή ανά εσωτερική: ορθογώνια απόσταση στην κάτοψη + υψομετρική διαφορά ως τα 2,40
    m = ((ext[0]["x0"] + ext[0]["x1"]) / 2, -35)
    ac = [s for s in ap.symvola if s["t"] == "ac"]
    assert ac and ext[0]["grammes_m"] == pytest.approx(
        [(abs(m[0] - (s["x0"] + s["x1"]) / 2) + abs(m[1] - (s["z0"] + s["z1"]) / 2)) / 100 + 2.1 for s in ac],
        abs=0.06,
    )
    # δύο εσωτερικές: multi-split, χωρίς παρατήρηση
    assert len(ac) == 2 and not [r[1] for r in ap.res if "εξωτερική μονάδα" in r[1]]


def test_eksoteriki_monada_mia_eswteriki() -> None:
    """Μία εσωτερική: ζεύγος split, γιατί το multi-split θέλει τουλάχιστον δύο."""
    d = _me_epipla(_diamerisma())
    d["epipla"] = [e for e in d["epipla"] if not e["n"].startswith("ΚΡΕΒΑΤΙ")]
    ap = sm.symvola(d | {"balc": [0, -170, 600, -20], "walls": [{"p": [[0, -20], [600, -20], [600, 0], [0, 0]]}]})
    ext = [s for s in ap.symvola if s["t"] == "acext"]
    assert len([s for s in ap.symvola if s["t"] == "ac"]) == 1 and len(ext) == 1
    assert ext[0]["x1"] - ext[0]["x0"] == pytest.approx(65.8, abs=0.11)
    assert ext[0]["z1"] - ext[0]["z0"] == pytest.approx(27.5, abs=0.11)
    assert ext[0]["y"] == [30, 85]
    assert len(ext[0]["grammes_m"]) == 1


def test_eksoteriki_monada_treis_eswterikes() -> None:
    """Τρεις εσωτερικές: μεγαλύτερο μοντέλο με δική του απόσταση μπροστά, χωρίς παρατήρηση."""
    d = _diamerisma()
    d["rooms"].append(_r("ΥΠΝΟΔΩΜΑΤΙΟ_2", "ΥΠΝΟΔΩΜΑΤΙΟ", 1100, 0, 1600, 350))
    d["anoigmata"].append({"typos": "ΠΟΡΤΑ", "line": [1450, 350, 1530, 350]})
    walls = [{"p": [[0, -20], [600, -20], [600, 0], [0, 0]]}]
    ap = sm.symvola(_me_epipla(d) | {"balc": [0, -170, 600, -20], "walls": walls})
    (ext,) = [s for s in ap.symvola if s["t"] == "acext"]
    assert len([s for s in ap.symvola if s["t"] == "ac"]) == len(ext["grammes_m"]) == 3
    assert ext["x1"] - ext["x0"] == pytest.approx(97.4, abs=0.11)
    assert ext["z1"] - ext["z0"] == pytest.approx(40.8, abs=0.11)
    assert ext["zone"][3] - ext["zone"][1] == pytest.approx(35, abs=0.11)
    assert ext["y"] == [30, pytest.approx(103.4)]
    assert not [r[1] for r in ap.res if "εξωτερική μονάδα" in r[1]]


@pytest.mark.parametrize(
    ("balc", "walls", "logos"),
    [
        ([0, 0, 0, 0], [], "δεν υπάρχει εξώστης"),
        ([0, -170, 600, -20], [], "κανένας εξωτερικός τοίχος"),
        ([0, -70, 600, -20], [{"p": [[0, -20], [600, -20], [600, 0], [0, 0]]}], "αποστάσεις"),
    ],
)
def test_eksoteriki_monada_xwris_thesi(balc: list[int], walls: list[dict[str, Any]], logos: str) -> None:
    """Χωρίς δεκτή θέση: γραμμή ΠΡΟΣΟΧΗ με τον λόγο και κανένα σύμβολο."""
    d = _me_epipla(_diamerisma()) | {"balc": balc, "walls": walls}
    ap = sm.symvola(d)
    assert not any(s["t"] == "acext" for s in ap.symvola)
    grammes = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "εξωτερική μονάδα" in r[1]]
    assert len(grammes) == 1 and logos in grammes[0]
    assert walls == [] or "η εξωτερική μονάδα για 2 εσωτερικές (85.2 × " in grammes[0]
    assert "λείπουν" not in grammes[0]


def test_eksoteriki_monada_stenos_toixos_akribes_minyma() -> None:
    """LOGOS_TOIXOS: το μήνυμα δίνει τι χρειάζεται, τι υπάρχει και πόσο λείπει, σε εκατοστά."""
    d = _me_epipla(_diamerisma())
    ap = sm.symvola(d | {"balc": [0, -170, 70, -20], "walls": [{"p": [[0, -20], [70, -20], [70, 0], [0, 0]]}]})
    assert not any(s["t"] == "acext" for s in ap.symvola)
    grammes = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "εξωτερική μονάδα" in r[1]]
    assert len(grammes) == 1
    assert "χρειάζεται 85.2 cm" in grammes[0]
    assert "ο μεγαλύτερος διαθέσιμος τοίχος έχει 70.0 cm" in grammes[0]
    assert "λείπουν 15.2 cm" in grammes[0]


def test_eksoteriki_monada_mia_eswteriki_stenos_toixos() -> None:
    """Ενικός «1 εσωτερική» (όχι «εσωτερικές») όταν η μονάδα δεν χωράει και υπάρχει μία εσωτερική."""
    d = _me_epipla(_diamerisma())
    d["epipla"] = [e for e in d["epipla"] if not e["n"].startswith("ΚΡΕΒΑΤΙ")]
    ap = sm.symvola(d | {"balc": [0, -170, 60, -20], "walls": [{"p": [[0, -20], [60, -20], [60, 0], [0, 0]]}]})
    assert not any(s["t"] == "acext" for s in ap.symvola)
    grammes = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "εξωτερική μονάδα" in r[1]]
    assert len(grammes) == 1
    assert "για 1 εσωτερική (65.8 × 27.5 cm)" in grammes[0]
    assert "χρειάζεται 65.8 cm" in grammes[0]
    assert "ο μεγαλύτερος διαθέσιμος τοίχος έχει 60.0 cm" in grammes[0]
    assert "λείπουν 5.8 cm" in grammes[0]


@pytest.mark.parametrize(
    ("balc", "toixos", "mikos"),
    [
        ([100, -170, 120, -20], (0, 600), "20.0"),
        ([-180, -170, 40, -20], (0, 600), "40.0"),
        ([-180, -170, 1, -20], (0, 600), "1.0"),
        ([-180, -170, 0, -20], (0, 600), None),  # μόνο αγγίζει τη γωνία: δεν υπάρχει τοίχος, άρα ούτε αριθμός
        ([-180, -170, -10, -20], (-180, 120), "20.0"),  # παλιό σφάλμα: «λείπουν -64.8 cm»
    ],
)
def test_eksoteriki_monada_metra_mono_pano_ston_exwsti(
    balc: list[int], toixos: tuple[int, int], mikos: str | None
) -> None:
    """Το διαθέσιμο μήκος σταματά στην άκρη του εξώστη και η διαφορά δεν βγαίνει ποτέ αρνητική."""
    a, b = toixos
    d = _me_epipla(_diamerisma())
    ap = sm.symvola(d | {"balc": balc, "walls": [{"p": [[a, -20], [b, -20], [b, 0], [a, 0]]}]})
    assert not any(s["t"] == "acext" for s in ap.symvola)
    (grammi,) = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "εξωτερική μονάδα" in r[1]]
    assert "λείπουν -" not in grammi
    if mikos is None:
        assert "λείπουν" not in grammi and "κανένας εξωτερικός τοίχος" in grammi
    else:
        assert f"έχει {mikos} cm, λείπουν {85.2 - float(mikos):.1f} cm" in grammi


def test_eksoteriki_monada_stenos_exwstis_platy_toixo() -> None:
    """Regression: ο εξώστης καλύπτει μέρος μόνο της ακμής του τοίχου, αλλά η μονάδα χωράει κανονικά
    (παλιό bug: απόρριψη όλης της ακμής αν ο εξώστης κάλυπτε λιγότερο από το μισό της επιφάνειάς της)."""
    d = _me_epipla(_diamerisma())
    walls = [{"p": [[0, -20], [600, -20], [600, 0], [0, 0]]}]
    ap = sm.symvola(d | {"balc": [0, -170, 120, -20], "walls": walls})
    assert any(s["t"] == "acext" for s in ap.symvola)
    assert not [r[1] for r in ap.res if "εξωτερική μονάδα" in r[1]]


@pytest.mark.parametrize(
    ("orio", "timi", "keimeno"),
    [
        ("megisto_mhkos_grammhs_m", 1, "πάνω από το όριο 1 m"),
        ("elaxisto_mhkos_grammhs_m", 50, "κάτω από το ελάχιστο 50 m"),
        ("megisth_ypsometriki_grammhs_m", 2, "υψομετρική διαφορά είναι 2.1 m"),
        ("megisto_mhkos_grammhs_multi_m", 1, "πάνω από το όριο 1 m"),
        ("elaxisto_mhkos_grammhs_multi_m", 50, "κάτω από το ελάχιστο 50 m"),
        ("megisth_ypsometriki_grammhs_multi_m", 2, "υψομετρική διαφορά είναι 2.1 m"),
        ("megisto_synoliko_mhkos_grammwn_multi_m", 1, "πάνω από το όριο 1 m"),
        ("megisto_mhkos_grammhs_multi3_m", 1, "πάνω από το όριο 1 m"),
        ("elaxisto_mhkos_grammhs_multi3_m", 50, "κάτω από το ελάχιστο 50 m"),
        ("megisth_ypsometriki_grammhs_multi3_m", 2, "υψομετρική διαφορά είναι 2.1 m"),
        ("megisto_synoliko_mhkos_grammwn_multi3_m", 1, "πάνω από το όριο 1 m"),
        ("eswterikes_ana_ekswterikh_multi3", 1, "δέχεται ως 1 εσωτερικές, το ακίνητο έχει 2"),
    ],
)
def test_eksoteriki_monada_oria_grammis(tmp_path: Path, orio: str, timi: float, keimeno: str) -> None:
    """Το σύμβολο μένει και γράφεται μία γραμμή ΠΡΟΣΟΧΗ για το όριο που παραβιάζεται."""
    f = tmp_path / "kan.json"
    # δύο εσωτερικές: τα όρια πλήθους διαλέγουν ποιου μοντέλου οι παράμετροι ελέγχονται
    oria = {
        "eswterikes_ana_ekswterikh": 1 if "_multi" in orio else 2,
        "eswterikes_ana_ekswterikh_multi": 1 if "_multi3" in orio else 2,
        orio: timi,
    }
    kan = {"hm": {"kanones_thesis": {k: {"timi": v, "pigi": "δοκιμή"} for k, v in oria.items()}}}
    f.write_text(json.dumps(kan, ensure_ascii=False), "utf-8")
    walls = [{"p": [[0, -20], [600, -20], [600, 0], [0, 0]]}]
    ap = sm.symvola(_me_epipla(_diamerisma()) | {"balc": [0, -170, 600, -20], "walls": walls}, kn.diavase(f))
    assert any(s["t"] == "acext" for s in ap.symvola)
    grammes = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ" and "εξωτερική μονάδα" in r[1]]
    assert len(grammes) == 1 and keimeno in grammes[0]


def test_xwris_ntoulapi_kai_xwris_epipla() -> None:
    d = {
        "rooms": [_r("Χ", "ΚΥΚΛΟΦΟΡΙΑ", 0, 0, 50, 50), _r("Α", "ΑΠΟΘΗΚΗ", 100, 0, 200, 100)],
        "anoigmata": [],
        "res": [],
        "summary": {"PROSOXH": 0},
        "epipla": [],
    }
    ap = sm.efarmose(d)
    prosoxh = [r[1] for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ"]
    assert any("λείπει το ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ" in p for p in prosoxh)
    assert not any(t["t"] == "ac" for t in ap.symvola)
    # η αποθήκη δεν έχει κανόνες: κανένα σύμβολο
    assert all(s["xwros"] == "Χ" for s in ap.symvola)
    assert d["summary"]["PROSOXH"] == len(prosoxh)


def test_kanones_ergou_allazoun_ypsos(tmp_path: Path) -> None:
    """ΠΑΡ-01: το ύψος του διακόπτη αλλάζει από το αρχείο του έργου."""
    f = tmp_path / "kan.json"
    f.write_text(
        json.dumps({"hm": {"ypsh": {"diakoptis": {"timi": 90, "pigi": "δοκιμή"}}}}, ensure_ascii=False), "utf-8"
    )
    d = _me_epipla(_diamerisma())
    ap = sm.symvola(d, kn.diavase(f))
    assert {s["y"] for s in ap.symvola if s["t"] == "switch"} == {90}


def test_klimaka_selidas() -> None:
    """Σελίδα σε μέτρα (ana_metro 1): οι θέσεις κλιμακώνονται, τα ύψη μένουν σε εκ."""
    d = {"rooms": [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 2.2, 2.3)], "anoigmata": [], "res": [], "summary": {"PROSOXH": 0}}
    epiplose(d, ana_metro=1.0)
    ap = sm.symvola(d, ana_metro=1.0)
    q = Polygon(d["rooms"][0]["p"])
    simeia = [s for s in ap.symvola if "x" in s and "z" in s]
    assert simeia and all(q.buffer(0.01).contains(Point(s["x"], s["z"])) for s in simeia)
    assert next(s for s in ap.symvola if s.get("tag") == "Φ3")["y"] == 270


# ------------------------------------------------------------------ συνθετικό IFC


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc_sym") / "synthetiko.ifc")


def test_ektelese_me_symvola(ifc: Path, tmp_path: Path) -> None:
    par = parametroi(ALLAGES)
    ap = ektelese(ifc, tmp_path / "ex", par=par, akinita=[AK], nimata=1, kanones=kn.diavase())
    d = ap.meletes[0].dedomena
    hm = [s for s in d["symvola"] if s["t"] != "dim"]  # οι διαστάσεις έρχονται από το IFC, όχι πρόταση
    assert hm and all(s["protasi"] == ENDEIXI for s in hm)
    assert ap.anafora["akinita"][0]["symvola"] == len(hm)
    assert d["paragogi"]["symvola"]["endeixi"] == ENDEIXI
    # χωρίς κανόνες: κανένα σύμβολο
    ap2 = ektelese(ifc, tmp_path / "ex2", par=par, akinita=[AK], nimata=1)
    assert {s["t"] for s in ap2.meletes[0].dedomena["symvola"]} == {"dim"}
    assert ap2.anafora["akinita"][0]["symvola"] == 0


def test_entoli_symvola(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    exodos = tmp_path / "out"
    argv = ["meleti-akiniton", str(ifc), str(exodos), "--parametroi", str(par), "--akinito", AK, "--nimata", "1"]
    assert main([*argv, "--epiplosi"]) == 0
    d = json.loads((exodos / f"{AK}.json").read_text("utf-8"))
    hm = sum(1 for s in d["symvola"] if s["t"] != "dim")
    assert f"{hm} σύμβολα Η/Μ" in capsys.readouterr().out


@pytest.mark.parametrize("mesa", [0.0, 0.4, -3.0])
def test_plati_krevatiou_ligo_mesa_ston_toixo(mesa: float) -> None:
    """Κρεβάτι με το κεφάλι λίγο μέσα στον τοίχο: πλάτη μένει το κεφάλι και όχι η πλαϊνή που τέμνει τον τοίχο."""
    from shapely.geometry import box

    a, b = sm.akmi_ston_toixo(box(0, 0, 400, 300), box(100, -mesa, 260, 200 - mesa))
    assert a[1] == b[1] == pytest.approx(-mesa)


def test_plati_apo_ti_dilosi_kai_oxi_apo_ton_kontinotero_toixo() -> None:
    """Γωνιακή ντουζιέρα που ακουμπά δύο τοίχους: η δηλωμένη ``vlepei`` ορίζει την πλάτη (ADR-0021)."""
    from shapely.geometry import box

    q, g = box(0, 0, 400, 300), box(0, 0, 80, 80)
    for vlepei, axonas in (("Β", 1), ("Α", 0)):
        a, b = sm.akmi_ston_toixo(q, g, vlepei)
        assert a[axonas] == b[axonas] == 0


def test_plati_epiplou_sti_mesi_tou_xorou() -> None:
    """Έπιπλο που δεν ακουμπά τοίχο: με δήλωση η πλευρά απέναντί της, χωρίς δήλωση η πιο κοντινή σε τοίχο."""
    from shapely.geometry import box

    q, g = box(0, 0, 600, 600), box(200, 120, 380, 210)
    assert {p[1] for p in sm.akmi_ston_toixo(q, g, "Ν")} == {210}
    assert {p[1] for p in sm.akmi_ston_toixo(q, g)} == {120}


@pytest.mark.parametrize("mhkos,vgainei", [(400, True), (260, False)])
def test_klimatistiko_ypnodwmatiou_ston_plaino_toixo(mhkos: float, vgainei: bool) -> None:
    """Πόρτα σε όλο τον τοίχο απέναντι από το κρεβάτι: πλαϊνός τοίχος, κώνος έξω από το κρεβάτι, ΠΡΟΣΟΧΗ."""
    from shapely.geometry import box

    krevati = {"n": "ΚΡΕΒΑΤΙ_160", "xwros": "ΔΩΜΑΤΙΟ", "p": [[60, 0], [220, 0], [220, 200], [60, 200]], "vlepei": "Β"}
    p = [[0, 0], [300, 0], [300, mhkos], [0, mhkos]]
    d = {
        "rooms": [{"name": "ΔΩΜΑΤΙΟ", "kwd": "Δ", "katigoria": "ΥΠΝΟΔΩΜΑΤΙΟ", "p": p}],
        "epipla": [krevati | {"y0": 0, "y1": 50}],
        "anoigmata": [{"line": [0, mhkos, 300, mhkos]}],
        "walls": [],
    }
    ap = sm.symvola(d)
    ac = [s for s in ap.symvola if s["t"] == "ac"]
    assert len(ac) == int(vgainei)
    if vgainei:
        (x, y), r, a0, a1 = ac[0]["cone"]
        akra = [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in (a0, a1)]
        assert Polygon([(x, y), *akra]).intersection(box(60, 0, 220, 200)).area < 1
        assert any("πλαϊνός τοίχος" in t[1] for t in ap.res)
    else:
        assert any("δεν χωρά στον τοίχο" in t[1] for t in ap.res)


def _ypnodwmatio(p: list[list[float]], anoigmata: list[dict[str, object]], hk: str = "2,75") -> dict[str, object]:
    """Κρεβάτι 90 × 200 με το προσκέφαλο στον κάτω τοίχο, μπροστά προς τα πάνω, και διάδρομος δεξιά του δωματίου."""
    x1 = max(q[0] for q in p)
    return {
        "rooms": [
            {"name": "ΔΩΜΑΤΙΟ", "kwd": "Δ", "katigoria": "ΥΠΝΟΔΩΜΑΤΙΟ", "p": p, "hk": hk},
            {"name": "Διάδρομος", "p": [[x1 + 10, 0], [x1 + 110, 0], [x1 + 110, 300], [x1 + 10, 300]], "hk": hk},
        ],
        "epipla": [
            {"n": "ΚΡΕΒΑΤΙ_90", "xwros": "ΔΩΜΑΤΙΟ", "p": [[10, 0], [100, 0], [100, 200], [10, 200]], "vlepei": "Β"}
            | {"y0": 0, "y1": 50}
        ],
        "anoigmata": [*anoigmata, {"line": [0, 300, x1, 300]}, {"line": [-5, 0, -5, 300]}],
        "walls": [],
    }


def _roi_sto_krevati(ac: dict[str, object]) -> float:
    (x, y), r, a0, a1 = ac["cone"]  # type: ignore[misc]
    akra = [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in (a0, a1)]
    return Polygon([(x, y), *akra]).intersection(Polygon([(10, 0), (100, 0), (100, 200), (10, 200)])).area / 18000


@pytest.mark.parametrize(("hl", "hk", "pou"), [(220, "2,75", "πάνω από την πόρτα"), (220, "2,58", "προσκέφαλου")])
def test_klimatistiko_panw_apo_porta_h_dipla_sto_proskefalo(hl: int, hk: str, pou: str) -> None:
    """Πρώτα πάνω από εσωτερική πόρτα, αν χωρά ως την οροφή· αλλιώς δίπλα στο κρεβάτι, ποτέ πάνω από αυτό."""
    p = [[0, 0], [400, 0], [400, 300], [0, 300]]
    # η πόρτα στον κάτω τοίχο, προς δεύτερο χώρο κάτω από το δωμάτιο· ο δεξιός τοίχος όλος άνοιγμα
    d = _ypnodwmatio(p, [{"line": [250, -5, 330, -5], "hl": hl}, {"line": [405, 0, 405, 300]}], hk)
    d["rooms"].append({"name": "ΧΩΛ", "p": [[200, -110], [400, -110], [400, -10], [200, -10]], "hk": hk})  # type: ignore[attr-defined]
    if "προσκέφαλου" in pou:
        d["anoigmata"][0]["line"] = [310, -5, 390, -5]  # type: ignore[index]
    ap = sm.symvola(d)
    ac = next(s for s in ap.symvola if s["t"] == "ac")
    assert _roi_sto_krevati(ac) <= 0.05
    assert ac["x0"] >= 100
    assert any(pou in t[1] for t in ap.res)
    assert ac["y"] == ([230, 260] if "πόρτα" in pou else [210, 240])


def test_klimatistiko_xwris_thesi_menei_xwris() -> None:
    """Στενό δωμάτιο: η μονάδα δεν χωρά δίπλα στο κρεβάτι και δεν μπαίνει ποτέ πάνω από το μαξιλάρι."""
    d = _ypnodwmatio([[0, 0], [170, 0], [170, 300], [0, 300]], [{"line": [175, 0, 175, 300]}])
    ap = sm.symvola(d)
    assert not [s for s in ap.symvola if s["t"] == "ac"]
    assert any("δεν χωρά στον τοίχο" in t[1] for t in ap.res)
