"""ΜΕΛ-ΟΛΑ φάση 2ζ: σημάδια αναπτυγμάτων και ετικέτες κουφωμάτων (``pagonis_bim.meleti.anaptygmata``)."""

from __future__ import annotations

import copy
import math

from shapely.geometry import Point, Polygon

from pagonis_bim.meleti import anaptygmata as an
from pagonis_bim.meleti import kanones as kn
from test_meleti_elegxoi import _d, _kouti, _plires
from test_meleti_topothetisi import _r


def test_aftomati_protasi() -> None:
    d = _plires()
    d["symvola"] = [{"t": "elev", "x": 0, "z": 0, "lab": "παλιό"}, {"t": "sock", "x": 1, "z": 1}]
    prosoxi = d["summary"]["PROSOXH"]
    ap = an.efarmose(d)
    kan = kn.diavase()
    # ένα σημάδι ανά χώρο, με σύντομο όνομα από την κατηγορία και την ένδειξη της αυτόματης πρότασης
    lab = {e["xwros"]: e["lab"] for e in ap.elev}
    assert lab == {"ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ": "ΣΚ", "ΥΠΝΟΔΩΜΑΤΙΟ": "ΥΠ", "ΛΟΥΤΡΟ": "ΛΤ", "ΧΟΛ": "ΧΛ", "ΑΠΟΘΗΚΗ": "ΑΠ"}
    assert all(e["protasi"] == kn.timi(kan, "genika", "endeixi") for e in ap.elev + ap.dtag)
    # ορθογώνιος χώρος: 4 όψεις, Α βόρεια (+z), δεξιόστροφα
    sk = next(e for e in ap.elev if e["lab"] == "ΣΚ")
    assert [(o["gr"], o["gwnia"], o["mhkos"]) for o in sk["opseis"]] == [
        ("Α", 0.0, 600),
        ("Β", 90.0, 400),
        ("Γ", 180.0, 600),
        ("Δ", 270.0, 400),
    ]
    # το σημάδι μέσα στον χώρο και μακριά από τα έπιπλα του δαπέδου
    m = kn.timi(kan, "anaptygmata", "elaxisti_apostasi_elev_cm")
    for e in ap.elev:
        q = Polygon(next(r["p"] for r in d["rooms"] if r["name"] == e["xwros"]))
        p = Point(e["x"], e["z"])
        assert q.buffer(-m + 0.5).contains(p), e
        dap = [x for x in d["epipla"] if x.get("xwros") == e["xwros"] and float(x.get("y0", 0) or 0) < 145]
        assert all(Polygon(x["p"]).distance(p) >= m - 0.5 for x in dap), e
    # ετικέτες κουφωμάτων: κωδικός (αν υπάρχει) και πλάτος, μέσα στον χώρο
    eis = next(t for t in ap.dtag if t["code"] == "ΕΙΣΟΔΟΣ")
    assert eis["lab"] == "ΕΙΣΟΔΟΣ\n90" and eis["xwros"] == "ΧΟΛ" and (eis["x"], eis["z"]) == (30.0, 465.0)
    assert next(t for t in ap.dtag if t["z"] == 200.0)["lab"] == "200"
    # τα παλιά σημάδια αντικαθίστανται, τα άλλα σύμβολα μένουν
    assert [s["lab"] for s in d["symvola"] if s["t"] == "elev"] == [e["lab"] for e in ap.elev]
    assert any(s["t"] == "sock" for s in d["symvola"])
    assert ap.evrimata == [] and d["summary"]["PROSOXH"] == prosoxi
    assert d["paragogi"]["anaptygmata"] == {
        "apo": "pagonis_bim.meleti.anaptygmata",
        "elev": 5,
        "dtag": len(ap.dtag),
        "evrimata": 0,
    }
    assert ap.res[0][0] == "INFO" and "5 σημάδια" in ap.res[0][1]


def test_lokso_toixo_kai_klimaka() -> None:
    """Χώρος με λοξό τοίχο (45°), σε άλλη κλίμακα: πέντε όψεις, μήκη σε εκ."""
    k = 2.0
    q = [[x * k, y * k] for x, y in [(0, 0), (400, 0), (400, 300), (300, 400), (0, 400)]]
    d = _d([{"name": "Κ", "katigoria": "ΥΠΝΟΔΩΜΑΤΙΟ", "p": q}], [])
    d["anoigmata"] = [{"code": "Π1", "line": [0, 200 * k, 0, 290 * k], "hl": 220, "platos": 90}]
    ap = an.efarmose(d, ana_metro=200)
    (e,) = ap.elev
    assert [(o["gr"], o["gwnia"]) for o in e["opseis"]] == [
        ("Α", 0.0),
        ("Β", 45.0),
        ("Γ", 90.0),
        ("Δ", 180.0),
        ("Ε", 270.0),
    ]
    assert e["opseis"][1]["mhkos"] == round(100 * math.sqrt(2))
    assert e["opseis"][1]["toixoi"] == [[800.0, 600.0, 600.0, 800.0]]
    (t,) = ap.dtag
    assert t["lab"] == "Π1\n90 × 220" and t["xwros"] == "Κ" and (t["x"], t["z"]) == (60.0, 490.0)


def test_xwris_eleythero_simeio_kai_arithmisi() -> None:
    """Χώρος γεμάτος έπιπλα: σημάδι στο κέντρο + εύρημα BCF· ίδια κατηγορία δύο φορές: αρίθμηση."""
    d = _d(
        [
            _r("Υ1", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 0, 300, 300),
            _r("Υ2", "ΥΠΝΟΔΩΜΑΤΙΟ", 300, 0, 600, 300),
            _r("Ν", "", 0, 300, 90, 390),
        ],
        [_kouti("ΚΡΕΒΑΤΙ", "Υ2", 300, 0, 600, 300)],
    )
    ap = an.efarmose(d)
    assert [e["lab"] for e in ap.elev] == ["ΥΠ1", "ΥΠ2", "Ν"]
    (ev,) = ap.evrimata
    assert ev.elegxos == "anaptygma" and "Υ2" in ev.t and ev.refs == ["Υ2"] and len(ev.bbox) == 4
    assert d["summary"]["PROSOXH"] == 1 and d["evrimata"][-1]["elegxos"] == "anaptygma"


def test_parametroi() -> None:
    """ΠΑΡ-01: οι κανόνες έχουν πηγή· οι τιμές έρχονται από το αρχείο."""
    kan = copy.deepcopy(kn.diavase())
    kn.elegxe(kan)
    kan["anaptygmata"]["syntomografies"]["timi"]["ΚΟΥΖΙΝΑ"] = "ΚΖ"
    kan["anaptygmata"]["elaxisto_mhkos_toixou_cm"]["timi"] = 450
    ap = an.efarmose(_plires(), kan)
    sk = next(e for e in ap.elev if e["xwros"] == "ΣΑΛΟΝΙ_ΚΟΥΖΙΝΑ")
    assert sk["lab"] == "ΚΖ" and [o["gr"] for o in sk["opseis"]] == ["Α", "Β"]
    assert [o["gwnia"] for o in sk["opseis"]] == [0.0, 180.0]
