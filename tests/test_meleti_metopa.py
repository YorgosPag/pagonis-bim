"""ΜΕΛ-ΟΛΑ φάση 2στ: μέτωπα επίπλων και κρίσιμες αποστάσεις (``pagonis_bim.meleti.metopa``), σε συνθετικά δεδομένα."""

from __future__ import annotations

import copy
import math
from typing import Any

from shapely.geometry import Polygon

from pagonis_bim.meleti import elegxoi, metopa, symvola, topothetisi
from pagonis_bim.meleti import kanones as kn
from test_meleti_elegxoi import _d, _kouti, _plires
from test_meleti_topothetisi import _diamerisma, _r


def _met(ap: metopa.Apotelesma, n: str) -> list[dict[str, Any]]:
    return [m for m in ap.metopes if m["n"] == n]


def test_aftomati_protasi() -> None:
    d = _plires()
    elegxoi.efarmose(d)
    prin = len(d["evrimata"])
    prosoxi = d["summary"]["PROSOXH"]
    ap = metopa.efarmose(d)
    kan = kn.diavase()
    # κάθε έπιπλο με κανόνα έχει μέτωπα, με την ένδειξη της αυτόματης πρότασης
    for n in ("ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60", "ΨΥΓΕΙΟ", "ΚΟΜΟΔΙΝΟ_1", "ΝΙΠΤΗΡΑΣ_50x40", "ΝΤΟΥΛΑΠΑ_ΕΙΣΟΔΟΥ"):
        assert _met(ap, n), n
    assert all(m["protasi"] == kn.timi(kan, "genika", "endeixi") for m in ap.metopes)
    # ο νεροχύτης: 2 φύλλα με μεντεσέδες στις άκρες, ανοίγουν προς το δωμάτιο
    ner = _met(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60")
    assert [m["h"] for m in ner] == [[210.0, 340.0], [270.0, 340.0]]
    assert all(m["o"][1] < m["h"][1] and m["l"] == "fylla_ntoul" for m in ner)
    # το ψυγείο: ένα φύλλο, μεντεσές από τον κανόνα
    (psy,) = _met(ap, "ΨΥΓΕΙΟ")
    assert psy["h"] == [510.0, 335.0] and psy["l"] == "fylla_sysk" and (psy["y0"], psy["y1"]) == (2, 198)
    # ο πάγκος εργασίας: 3 συρτάρια, παράλληλα στον άξονα z, προς τα έξω
    syrt = _met(ap, "ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60")
    assert len(syrt) == 3 and all(m["ax"] == "z" and m["out"] == -1 and m["l"] == "syrtaria" for m in syrt)
    assert all(Polygon(m["zwnh"]).area == 60 * 50 for m in syrt)
    # η ντουλάπα: συρόμενα φύλλα με ύψος από το πάνω μέρος, χωρίς ζώνη
    nt = [m for m in ap.metopes if m["n"].startswith("ΝΤΟΥΛΑΠΑ_ΣΥΡΟΜΕΝΗ")]
    assert len(nt) == 2 and all(m["t"] == "slide" and "zwnh" not in m and m["y1"] == 267 for m in nt)
    # χωρίς συγκρούσεις μετώπων στην αυτόματη πρόταση
    assert ap.metopes_elegxos == []
    # κρίσιμες αποστάσεις: με τιμή, ελάχιστο, βάση και γραμμή, και σύμβολο crit
    lab = {k[0].split(" (")[0]: k for k in ap.krisimes}
    for kl in ("διάδρομος κουζίνας", "τραπέζι – τοίχος", "πόδια κρεβατιού – τοίχος", "πλάι κρεβατιού – τοίχος"):
        assert any(x.startswith(kl) for x in lab), kl
    assert lab["διάδρομος κουζίνας"][1:4] == [125, 90.0, "NKBA / DIN 18011"]
    assert len([k for k in ap.krisimes if k[0].startswith("πλάι")]) == 2  # διπλό κρεβάτι: και οι δύο πλευρές
    assert len([s for s in d["symvola"] if s["t"] == "crit"]) == len(ap.krisimes)
    # ο τοποθετητής κρατά την κρίσιμη απόσταση κρεβάτι – ντουλάπα (90): κανένα εύρημα
    (kn_,) = [k for k in ap.krisimes if k[0].startswith("κρεβάτι – μέτωπο ντουλάπας")]
    assert kn_[1] >= kn_[2] - 0.5
    assert [e for e in ap.evrimata if e.elegxos == "krisimi"] == []
    assert len(d["evrimata"]) == prin + len(ap.evrimata)
    assert d["summary"]["PROSOXH"] == prosoxi + len(ap.evrimata)
    assert d["paragogi"]["metopa"]["metopa"] == len(ap.metopes)
    assert any(r[0] == "INFO" and r[1].startswith("μέτωπα") for r in d["res"])
    # δεύτερη εφαρμογή: τα crit δεν διπλασιάζονται
    metopa.efarmose(d)
    assert len([s for s in d["symvola"] if s["t"] == "crit"]) == len(ap.krisimes)


def test_krevati_ntoulapa_xwris_xwro() -> None:
    """Αν καμία θέση δεν κρατά την απόσταση, η ντουλάπα μπαίνει στην καλύτερη και γράφεται εύρημα (όχι απόκρυψη)."""
    kan = copy.deepcopy(dict(kn.diavase()))
    kan["krisimes_apostaseis"]["krevati_ntoulapa"]["timi"] = 400
    d = _diamerisma()
    topothetisi.efarmose(d, kan)
    assert any(e["n"].startswith("ΝΤΟΥΛΑΠΑ") for e in d["epipla"])
    symvola.efarmose(d, kan)
    ap = metopa.efarmose(d, kan)
    (ev,) = [e for e in ap.evrimata if e.elegxos == "krisimi" and "ντουλάπας" in e.t]
    assert ev.k == elegxoi.PROSOXI and len(ev.bbox) == 4


def test_metopo_se_allo_epiplo() -> None:
    rooms = [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 400, 300)]
    epipla = [
        _kouti("ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60", "Κ", 100, 240, 160, 300),
        _kouti("ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ_60", "Κ", 160, 240, 220, 300),
        _kouti("ΚΑΡΕΚΛΑ_1", "Κ", 110, 200, 150, 235),  # μπροστά στα συρτάρια
        _kouti("ΧΑΛΙ", "Κ", 160, 200, 220, 235, h=(0, 1)),  # κάτω από την πόρτα του πλυντηρίου: άλλο ύψος
    ]
    d = _d(rooms, epipla)
    ap = metopa.efarmose(d)
    assert {q["b"].strip() for q in ap.metopes_elegxos} == {"ΚΑΡΕΚΛΑ_1"}
    assert all(q["emb"] == 40 * 35 for q in ap.metopes_elegxos)
    ev = [e for e in ap.evrimata if e.elegxos == "metopo"]
    assert len(ev) == 3 and all(e.refs == ["ΚΟΥΖ_ΠΑΓΚΟΣ_ΕΡΓΑΣΙΑΣ_60", "ΚΑΡΕΚΛΑ_1"] for e in ev)
    assert d["summary"]["PROSOXH"] == len(ap.evrimata)


def test_xwnemenos_niptiras_xwris_diko_tou_syrtari() -> None:
    nip = _kouti("ΝΙΠΤΗΡΑΣ_50", "Λ", 110, 0, 160, 40, h=(0, 85))
    rooms = [_r("Λ", "ΛΟΥΤΡΟ/WC", 0, 0, 400, 300)]
    assert _met(metopa.efarmose(_d(rooms, [nip])), "ΝΙΠΤΗΡΑΣ_50")
    epiplo = _kouti("ΕΠΙΠΛΟ_ΝΙΠΤΗΡΑ", "Λ", 100, 0, 180, 45, h=(0, 82))
    assert _met(metopa.efarmose(_d(rooms, [nip, epiplo])), "ΝΙΠΤΗΡΑΣ_50") == []


def test_lokso_toixo_kai_klimaka() -> None:
    """Λοξός τοίχος (45°) και σελίδα σε άλλη κλίμακα: φύλλο με h / c / o, χωρίς άξονα."""
    k = 2.0
    s = math.sqrt(0.5)
    tetr = Polygon([(0, 0), (400, 0), (400, 400), (0, 400)])
    q = [[x * k, y * k] for x, y in tetr.exterior.coords[:-1]]
    q = [[(x - y) * s + 800, (x + y) * s] for x, y in q]
    kout = [[(x * k - y * k) * s + 800, (x * k + y * k) * s] for x, y in [(0, 340), (60, 340), (60, 400), (0, 400)]]
    d = _d(
        [{"name": "Κ", "p": q}],
        [{"n": "ΚΟΥΖ_ΓΩΝΙΑ", "xwros": "Κ", "p": kout, "y0": 0, "y1": 90}],
    )
    ap = metopa.efarmose(d, ana_metro=200)
    (m,) = ap.metopes
    assert "ax" not in m and abs(math.dist(m["h"], m["c"]) - math.dist(m["h"], m["o"])) < 0.5
    assert round(math.dist(m["h"], m["c"])) == 60 * k


def test_xwris_kanona_kai_xwris_xwro() -> None:
    d = _d(
        [_r("Κ", "ΚΟΥΖΙΝΑ", 0, 0, 300, 300)],
        [_kouti("ΑΓΝΩΣΤΟ", "Κ", 0, 0, 50, 50), _kouti("ΨΥΓΕΙΟ", "Χ", 0, 0, 60, 60)],
    )
    ap = metopa.efarmose(d)
    assert ap.metopes == [] and ap.krisimes == [] and ap.res == []
    assert "summary" in d and d["summary"]["PROSOXH"] == 0


def test_parametroi() -> None:
    """ΠΑΡ-01: οι κανόνες μετώπων έχουν πηγή· οι τιμές έρχονται από το αρχείο."""
    kan = copy.deepcopy(kn.diavase())
    kn.elegxe(kan)  # σηκώνει σφάλμα αν λείπει πηγή
    kan["krisimes_apostaseis"]["diadromos_kouzinas"]["timi"] = 130
    d = _plires()
    ap = metopa.efarmose(d, kan)
    assert any(e.elegxos == "krisimi" and "διάδρομος κουζίνας" in e.t for e in ap.evrimata)
    kan["metopa"]["ana_epiplo"]["timi"]["ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ"][0]["kommatia"] = 1
    ap = metopa.efarmose(_plires(), kan)
    assert len(_met(ap, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60")) == 1
