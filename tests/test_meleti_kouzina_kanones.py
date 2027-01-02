"""ΚΟΥΖ-01 (#530): κουζίνα από IfcFurniture → έλεγχος χωρίς μετακίνηση· χωρίς κουζίνα → αυτόματη θέση με βαθμό.

Μόνο συνθετικά δωμάτια (εκ.). Οι τιμές των κανόνων από το ``kanones_domation.json`` (τμήμα ``kouzina``).
"""

from __future__ import annotations

from typing import Any

from shapely.geometry import LineString, Polygon

from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import kouzina_kanones as kz
from pagonis_bim.meleti.topothetisi import efarmose, topothetise
from test_meleti_topothetisi import _r

KK = kz.KanonesKouzinas.apo(kn.diavase(), 1.0)
DAPEDO = 90.0


def _ep(n: str, x0: float, y0: float, x1: float, y1: float, y1z: float = DAPEDO, xwros: str = "Κ") -> dict[str, Any]:
    return {"n": n, "xwros": xwros, "p": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "y0": 0, "y1": y1z}


def _seira(*kommatia: tuple[str, float], x0: float = 0.0) -> list[dict[str, Any]]:
    """Ευθεία σειρά στον τοίχο y = 0, από τα αριστερά προς τα δεξιά."""
    out = []
    for n, w in kommatia:
        out.append(_ep(n, x0, 0, x0 + w, 65 if n == "ΨΥΓΕΙΟ" else 60, 200 if n == "ΨΥΓΕΙΟ" else DAPEDO))
        x0 += w
    return out


def _prosoxes(ap: Any, xwros: str = "Κ") -> list[str]:
    return [m for s, m in ap.res if s == "ΠΡΟΣΟΧΗ" and m.startswith(f"{xwros}:")]


def _kouzina() -> dict[str, Any]:
    return {
        "rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 300)],
        "anoigmata": [
            {"typos": "ΠΟΡΤΑ", "line": [300, 300, 390, 300]},
            {"typos": "ΠΑΡΑΘΥΡΟ", "line": [0, 100, 0, 200]},
        ],
    }


KALI = (
    ("ΨΥΓΕΙΟ", 60),
    ("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60", 60),
    ("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", 60),
    ("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_90", 90),
    ("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", 60),
    ("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_40", 40),
)


# --- κανόνες σε μία διάσταση (kouzina_kanones.py) ---


def test_plevres_kai_paravaseis_seiras() -> None:
    seira = [
        kz.kommati(KK, "ΨΥΓΕΙΟ", 60, 200),
        kz.kommati(KK, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", 60, DAPEDO),
        kz.kommati(KK, "ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_40", 40, DAPEDO),
        kz.kommati(KK, "ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", 60, DAPEDO),
    ]
    plevres, psila = kz.plevres_seiras(seira)
    assert plevres["ΝΕΡΟΧΥΤΗΣ"] == [(0.0, 40.0)]  # αριστερά το ψυγείο (ψηλό): 0 εκ. πάγκου
    assert plevres["ΕΣΤΙΕΣ"] == [(40.0, 0.0)]  # ως το επόμενο κέντρο (νεροχύτης)
    assert psila == []
    keimena = " ".join(k for k, _ in kz.paravaseis(KK, plevres, psila))
    assert "νεροχύτη" in keimena and "εστίες" in keimena and "ψυγείο" in keimena


def test_psilo_anamesa_se_kentra() -> None:
    seira = [
        kz.kommati(KK, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", 60, DAPEDO),
        kz.kommati(KK, "ΨΥΓΕΙΟ", 60, 200),
        kz.kommati(KK, "ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", 60, DAPEDO),
    ]
    _, psila = kz.plevres_seiras(seira)
    assert psila == ["ΨΥΓΕΙΟ"]
    assert any("ψηλό" in k for k, _ in kz.paravaseis(KK, *kz.plevres_seiras(seira)))


def test_trigono_kai_dielefsi() -> None:
    kentra = {"ΝΕΡΟΧΥΤΗΣ": (0.0, 0.0), "ΕΣΤΙΕΣ": (300.0, 0.0), "ΨΥΓΕΙΟ": (0.0, 100.0)}
    par = kz.trigono(KK, kentra)
    assert len(par) == 3  # 300 > 270, 100 < 120 και η υποτείνουσα > 270
    trig = kz.trigono_polygono(KK, kentra)
    assert trig is not None
    assert kz.trigono_polygono(KK, {"ΝΕΡΟΧΥΤΗΣ": (0, 0), "ΕΣΤΙΕΣ": (100, 0), "ΨΥΓΕΙΟ": (200, 0)}) is None
    grammes = kz.grammes_dielefsis([LineString([(50, -50), (50, -10)]), LineString([(50, 150), (50, 190)])])
    assert kz.dielefsi(KK, grammes, trig)
    assert not kz.dielefsi(KK, grammes, Polygon([(200, 0), (300, 0), (300, 50), (200, 50)]))


# --- κουζίνα από το μοντέλο: έλεγχος, ποτέ μετακίνηση ---


def test_ifc_paravaseis_me_protasi_xwris_metakinisi() -> None:
    ifc = _seira(
        ("ΨΥΓΕΙΟ", 60), ("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", 60), ("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", 60), ("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60", 60)
    )
    ap = topothetise(_kouzina(), yparxonta=(ifc, []))
    assert _kommatia(ap) == []  # ο πάγκος του μοντέλου δεν μετακινείται ούτε διπλασιάζεται
    pr = [m for m in _prosoxes(ap) if KK.endeixi_ifc in m]
    assert any("νεροχύτη" in m for m in pr) and any("ψυγείο" in m for m in pr) and any("εστίες" in m for m in pr)
    assert all("— πρόταση:" in m for m in pr)


def test_ifc_kali_kouzina_xwris_prosoxh() -> None:
    ap = topothetise(_kouzina(), yparxonta=(_seira(*KALI), []))
    assert not any(KK.endeixi_ifc in m for m in _prosoxes(ap))


def test_ifc_xwris_kouzina_mpainei_aytomati() -> None:
    """Το μοντέλο έχει μόνο τραπέζι στον χώρο: ο πάγκος μπαίνει αυτόματα, χωρίς προσοχές «του μοντέλου»."""
    ap = topothetise(_kouzina(), yparxonta=([_ep("ΤΡΑΠΕΖΙ_Χ", 100, 230, 200, 290, 75)], []))
    assert _kommatia(ap)
    assert not any(KK.endeixi_ifc in m for m in _prosoxes(ap))


def test_ifc_stenos_diadromos_mprosta() -> None:
    d = {"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 160)], "anoigmata": []}
    pr = _prosoxes(topothetise(d, yparxonta=(_seira(*KALI), [])))
    assert any("ελεύθερο μπροστά" in m and "κάτω από 107" in m for m in pr)
    d = {"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 175)], "anoigmata": []}
    pr = _prosoxes(topothetise(d, yparxonta=(_seira(*KALI), [])))
    assert any("κάτω από 120" in m for m in pr)  # NKBA τηρείται, ADM όχι


def test_ifc_dielefsi_kai_parathyro() -> None:
    """Πόρτα – πόρτα μέσα από τον πάγκο της κουζίνας· παράθυρο πολύ μακριά."""
    d = {
        "rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 1200, 400)],
        "anoigmata": [
            {"typos": "ΠΟΡΤΑ", "line": [0, 60, 0, 140]},
            {"typos": "ΠΟΡΤΑ", "line": [1200, 60, 1200, 140]},
            {"typos": "ΠΑΡΑΘΥΡΟ", "line": [1200, 300, 1200, 380]},
        ],
    }
    pr = _prosoxes(topothetise(d, yparxonta=(_seira(*KALI, x0=100), [])))
    assert any("διέλευση" in m for m in pr)
    assert any("παράθυρο" in m for m in pr)


def test_efarmose_metra_tis_prosoxes_tou_ifc() -> None:
    d: dict[str, Any] = _kouzina() | {"res": [], "summary": {"SYGKROUSEIS": 0, "PROSOXH": 0}}
    ifc = _seira(("ΨΥΓΕΙΟ", 60), ("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", 60), ("ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60", 60))
    ap = efarmose(d, yparxonta=(ifc, []))
    assert d["summary"]["PROSOXH"] == sum(1 for r in ap.res if r[0] == "ΠΡΟΣΟΧΗ") > 0


# --- χωρίς κουζίνα στο μοντέλο: αυτόματη θέση με βαθμό ---


def _kommatia(ap: Any) -> list[dict[str, Any]]:
    return [e for e in ap.epipla if e["xwros"] == "Κ" and KK.anhkei(e["n"]) and e["y0"] < DAPEDO]


def test_auto_gwnia_otan_h_eftheia_den_xwraei() -> None:
    d = {"rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 260, 260)], "anoigmata": [{"typos": "ΠΟΡΤΑ", "line": [170, 260, 250, 260]}]}
    ap = topothetise(d)
    kom = _kommatia(ap)
    assert KK.onoma_gwnias in {e["n"] for e in kom}
    assert not any("πάγκος" in m for m in _prosoxes(ap))
    room = Polygon([(0, 0), (260, 0), (260, 260), (0, 260)])
    for i, a in enumerate(kom):
        ga = Polygon(a["p"])
        assert ga.difference(room).area <= 1
        assert all(ga.intersection(Polygon(b["p"])).area <= 1 for b in kom[i + 1 :]), a["n"]


def test_auto_eftheia_tirei_tous_kanones() -> None:
    """Ο πάγκος της ευθείας κουζίνας έχει τα πλατύσκαλα του NKBA (με πρόσθετα κομμάτια όπου χρειάζεται)."""
    ap = topothetise(_kouzina())
    kom = sorted(_kommatia(ap), key=lambda e: min(p[0] for p in e["p"]))
    assert KK.onoma_gwnias not in {e["n"] for e in kom}
    seira = [kz.kommati(KK, e["n"], abs(e["p"][1][0] - e["p"][0][0]), e["y1"]) for e in kom]
    assert kz.paravaseis(KK, *kz.plevres_seiras(seira)) == []


def test_auto_ygros_toixos() -> None:
    """Ο νεροχύτης στον τοίχο του λουτρού (κριτήριο βαθμού, όχι απαγόρευση)."""
    d = {
        "rooms": [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 500, 350), _r("Λ", "ΛΟΥΤΡΟ/WC", 0, 350, 250, 550)],
        "anoigmata": [{"typos": "ΠΟΡΤΑ", "line": [400, 0, 480, 0]}],
    }
    ap = topothetise(d)
    (ner,) = [e for e in ap.epipla if e["n"] == "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60"]
    assert Polygon(ner["p"]).distance(Polygon(d["rooms"][1]["p"])) <= KK.apostasi_ygrou
