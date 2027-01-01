"""ADR-0016: είδη, κουτιά στηλών και παροχές από τα μοντέλα Η/Μ, πάγκος γύρω από τον νεροχύτη, και ό,τι χάνει η τομή.

Μόνο συνθετικό IFC στο tmp_path· κανένα δεδομένο έργου.
"""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path
from typing import Any

import ifcopenshell
import pytest
from shapely.geometry import Point, Polygon, box

from pagonis_bim.meleti import diktya as di
from pagonis_bim.meleti import kanones as kn
from pagonis_bim.meleti import kouzina as kz
from pagonis_bim.meleti import symvola as sm
from pagonis_bim.meleti.diktya import diavase_diktya, paroxi_apo_onoma
from pagonis_bim.meleti.paragogi import _monadikoi_kodikoi, diavase, ektelese, meleti_akinitou, parametroi
from pagonis_bim.meleti.topothetisi import xoris_koutia
from test_meleti_akiniton import AK, ALLAGES, OROFOI, Z, _montelo, _pset
from test_symfiliosi import Mont

Kouti = tuple[float, float, float, float]
DP = parametroi()["diktya"]
# κουζίνα του _montelo: (0, 0, 5, 6), λουτρό: (5.1, 4.1, 8, 6)
NEROXYTIS: Kouti = (0.08, 2.0, 0.48, 2.44)
STILI: Kouti = (0.005, 3.5, 0.205, 3.7)  # μισό εκατοστό από τον τοίχο: το κενό μετρά με το κουτί


def _eidos(m: Mont, klasi: str, typos: str, onoma: str, k: Kouti, z0: float = 0.0, z1: float = 0.4) -> Any:
    e = m.stoixeio(klasi, onoma, "02", [(k[0], k[1], Z + z0, k[2], k[3], Z + z1)])
    if typos:
        e.PredefinedType = typos
    return e


def _priza(m: Mont, onoma: str, x: float, y: float) -> None:
    m.stoixeio("IfcOutlet", onoma, "02", [(x - 0.04, y - 0.04, Z + 0.4, x + 0.04, y + 0.04, Z + 0.48)])


def _diktya(plyntirio: bool = True) -> Mont:
    m = Mont(OROFOI)
    _eidos(m, "IfcSanitaryTerminal", "SINK", "ΝΕΡΟΧΥΤΗΣ", NEROXYTIS, 0.7, 0.9)
    _eidos(m, "IfcSanitaryTerminal", "TOILETPAN", "ΛΕΚΑΝΗ", (6.0, 5.45, 6.36, 6.0))
    _eidos(m, "IfcSanitaryTerminal", "WASHHANDBASIN", "ΝΙΠΤΗΡΑΣ", (6.6, 5.6, 7.1, 6.0), 0.7, 0.85)
    _eidos(m, "IfcSanitaryTerminal", "SHOWER", "ΝΤΟΥΖΙΕΡΑ", (7.2, 4.1, 8.0, 4.9), 0.0, 0.02)
    _eidos(m, "IfcCovering", "CLADDING", "ΚΟΥΤΙ", STILI, 0.0, 2.8)
    _eidos(m, "IfcCovering", "CLADDING", "ΠΛΑΤΗ", (5.9, 6.0, 6.5, 6.12), 0.0, 1.1)
    _priza(m, "Σύνδεση εστιών κουζίνας · 1", 0.0, 4.3)
    _priza(m, "Πρίζα ψυγείου · 1", 0.0, 1.0)
    if plyntirio:
        _priza(m, "Πρίζα πλυντηρίου ρούχων · 1", 0.0, 5.2)
    return m


def _selida(
    tmp_path: Path, m: Mont, d: Mont | list[Mont] | None, kanones: bool = True
) -> tuple[dict[str, Any], dict[str, Any]]:
    ifc = m.grapse(tmp_path / "arch.ifc")
    ap = ektelese(
        ifc,
        tmp_path / "ex",
        par=parametroi(ALLAGES),
        akinita=[AK],
        hmeromhnia="01/01/2026",
        nimata=1,
        kanones=kn.diavase() if kanones else None,
        diktya=[
            x.grapse(tmp_path / f"hm{i or ''}.ifc")
            for i, x in enumerate(d if isinstance(d, list) else [d] if d is not None else [])
        ],
    )
    return ap.meletes[0].dedomena, ap.anafora


def _pol(d: dict[str, Any], arxi: str) -> list[Polygon]:
    return [Polygon(e["p"]) for e in d["epipla"] if str(e["n"]).startswith(arxi)]


# ------------------------------------------------------------------ ανάγνωση


def test_paroxi_apo_lexeis_tou_onomatos() -> None:
    assert paroxi_apo_onoma("Πρίζα πλυντηρίου πιάτων · 1", DP["paroxes"]) == "ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ"
    assert paroxi_apo_onoma("Πρίζα πλυντηρίου ρούχων", DP["paroxes"]) == "ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ"
    assert paroxi_apo_onoma("Διπλή πρίζα σαλονιού", DP["paroxes"]) is None


def test_diavase_diktya(tmp_path: Path) -> None:
    m = _diktya()
    _eidos(m, "IfcSanitaryTerminal", "WCSEAT", "ΚΑΘΙΣΜΑ", (6, 5, 6.3, 5.3))
    p = m.grapse(tmp_path / "hm.ifc")
    d = diavase_diktya([p], DP, nimata=1)
    assert sorted(e.n for e in d.eidi) == ["ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", "ΝΕΡΟΧΥΤΗΣ", "ΝΙΠΤΗΡΑΣ", "ΝΤΟΥΖΙΕΡΑ"]
    assert sorted(e.n for e in d.kalymmata) == ["ΚΟΥΤΙ_ΣΤΗΛΗΣ", "ΠΡΟΤΟΙΧΙΟ"]  # από το ύψος τους
    assert {x.n for x in d.paroxes} == {"ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ", "ΨΥΓΕΙΟ", "ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ"}
    assert len(d.prosoxi) == 1 and "WCSEAT" in d.prosoxi[0]
    assert d.piges == [{"arxeio": "hm.ifc", "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}]


def test_to_keno_piso_apo_to_kouti_metra_me_to_kouti() -> None:
    q = box(0, 0, 400, 300)
    for apostasi, mhkos in ((0.5, 20.5), (9.0, 29.0), (30.0, 20.0)):  # στενή λωρίδα πίσω του ή ελεύθερο κουτί
        k = box(100, apostasi, 120, apostasi + 20)
        menei, koutia = xoris_koutia(q, [{"n": "ΚΟΥΤΙ_ΣΤΗΛΗΣ", "p": list(k.exterior.coords)}], kn.diavase())
        assert sum(g.area for g in koutia) == pytest.approx(20 * mhkos, abs=0.2)
        assert menei.area == pytest.approx(q.area - 20 * mhkos, abs=0.2)
        assert len(menei.interiors) == (0 if apostasi < 15 else 1)
    assert xoris_koutia(q, [], kn.diavase()) == (q, [])


# ------------------------------------------------------------------ η σελίδα


def test_eidi_apo_ta_diktya_kai_pagkos_gyro_tous(tmp_path: Path) -> None:
    d, anafora = _selida(tmp_path, _montelo(), _diktya())
    for n in ("ΛΕΚΑΝΗ", "ΝΙΠΤΗΡΑΣ", "ΝΤΟΥΖΙΕΡΑ", "ΝΕΡΟΧΥΤΗΣ", "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ", "ΨΥΓΕΙΟ", "ΚΟΥΖ_ΕΣΤΙΕΣ", "ΠΛΥΝΤΗΡΙΟ"):
        assert len(_pol(d, n)) == 1, n  # ένα από το καθένα: ό,τι έχει το μοντέλο δεν προτείνεται δεύτερο
    ner = _pol(d, "ΝΕΡΟΧΥΤΗΣ")[0]
    assert ner.bounds == pytest.approx((8, 200, 48, 244), abs=0.2)
    assert _pol(d, "ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ")[0].buffer(0.1).contains(ner)
    # συσκευή μπροστά στην παροχή της, και τίποτε πάνω στο κουτί της στήλης
    assert _pol(d, "ΚΟΥΖ_ΕΣΤΙΕΣ")[0].distance(Point(0, 430)) <= 30
    assert _pol(d, "ΨΥΓΕΙΟ")[0].distance(Point(0, 100)) <= 30
    stili = box(0, 350, 20, 370)
    alla = [Polygon(e["p"]) for e in d["epipla"] if not str(e["n"]).startswith("ΚΟΥΤΙ") and e["y0"] < 100]
    assert all(g.intersection(stili).area < 1 for g in alla)
    # το πλυντήριο ρούχων πάει όπου είναι η παροχή του, όχι στο λουτρό
    assert _pol(d, "ΠΛΥΝΤΗΡΙΟ")[0].within(box(-1, -1, 501, 601))
    # το συνθετικό κτίριο δεν έχει εσωτερικές πόρτες: οι διαδρομές δεν ελέγχονται εδώ
    assert not [r for r in d["res"] if r[0] == "ΣΥΓΚΡΟΥΣΗ" and "διαδρομή" not in r[1]]
    assert d["paragogi"]["diktya"] == anafora["diktya"]["piges"] and len(d["paragogi"]["diktya"]) == 1
    prin = {r["id"]: r["area"] for r in d["rooms"]}
    xoris, _ = _selida(tmp_path / "xoris", _montelo(), None)
    assert prin == {r["id"]: r["area"] for r in xoris["rooms"]}  # το εμβαδόν δεν αλλάζει από τα κουτιά
    assert "diktya" not in xoris["paragogi"]


def test_idio_eidos_sto_arxitektoniko_menei_ekeino(tmp_path: Path) -> None:
    m = _montelo()
    _eidos(m, "IfcSanitaryTerminal", "TOILETPAN", "ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (5.4, 5.45, 5.76, 6.0))
    d, _ = _selida(tmp_path, m, _diktya(), kanones=False)
    assert [g.bounds[0] for g in _pol(d, "ΛΕΚΑΝΗ")] == [540.0]
    assert [x for x in d["paragogi"]["elleipsi"] if "60 εκ. πιο πέρα" in x]


def test_kommatia_xoris_rolo_apo_neroxyti_kai_paroxes(tmp_path: Path) -> None:
    m = _montelo()
    for i in range(6):  # έξι ίδια κουτιά στον τοίχο x = 0, από y 1.4 ως 5.0
        y = 1.4 + 0.6 * i
        e = _eidos(m, "IfcFurniture", "", f"ΚΟΥΖ_ΑΓΝΩΣΤΟ_60 {i}", (0, y, 0.6, y + 0.6), 0, 0.9)
        _pset(m, e, "Pagonis_Epiplo", {"Kwdikos": "ΚΟΥΖ_ΑΓΝΩΣΤΟ_60", "Anoigma": "ΧΩΡΙΣ"})
    d, _ = _selida(tmp_path, m, _diktya(plyntirio=False), kanones=False)
    roloi = {str(e["n"]): round(Polygon(e["p"]).bounds[1]) for e in d["epipla"] if "60" in str(e["n"])}
    assert roloi["ΚΟΥΖ_ΝΕΡΟΧΥΤΗΣ_60"] == 200 and roloi["ΨΥΓΕΙΟ_60"] == 440 and roloi["ΚΟΥΖ_ΕΣΤΙΕΣ_ΦΟΥΡΝΟΣ_60"] == 380
    # η παροχή του ψυγείου απέχει 40 εκ. από το κοντινότερο κομμάτι: δεν δίνει ρόλο, το ψυγείο πάει στην άκρη
    assert not [e for e in d["epipla"] if "ΑΓΝΩΣΤΟ" in e["n"]]
    assert [x for x in d["paragogi"]["elleipsi"] if x.startswith("ψυγείο") and "90" in x]


def test_keimeno_parallaghs_mono_me_tin_epiplosi_tou_montelou(tmp_path: Path) -> None:
    m = _montelo()
    ak = next(s for s in m.f.by_type("IfcSpace") if s.Name == AK)
    _pset(m, ak, "Pagonis_MeletiAkinitou", {"Parallagh": "άλλη επίπλωση"})
    assert _selida(tmp_path / "a", m, None, kanones=False)[0]["parallagh"] == "άλλη επίπλωση"
    d, _ = _selida(tmp_path / "b", m, None)
    assert d["parallagh"] == "" and [r for r in d["res"] if "παραλλαγής" in r[1]]


def _ellipseis(d: dict[str, Any]) -> str:
    return "\n".join(d["paragogi"]["elleipsi"])


# ------------------------------------------------------------------ τίποτα δεν χάνεται σιωπηλά (#603)


def test_montelo_xoris_kanena_tairiasma_stamata_tin_paragogi(tmp_path: Path) -> None:
    allou = Mont(OROFOI)
    _eidos(allou, "IfcSanitaryTerminal", "SINK", "ΝΕΡΟΧΥΤΗΣ", (500, 500, 500.4, 500.4))
    with pytest.raises(ValueError, match=r"χωρίς κανένα είδος, κουτί ή παροχή σε δωμάτιο.*hm1\.ifc"):
        _selida(tmp_path, _montelo(), [_diktya(), allou])


def test_oti_den_mpainei_se_domatio_grafetai_sti_selida_kai_stin_anafora(tmp_path: Path) -> None:
    m = _diktya()
    _eidos(m, "IfcSanitaryTerminal", "WCSEAT", "ΑΓΝΩΣΤΟ_ΜΕΣΑ", (7.0, 5.1, 7.2, 5.3))
    _eidos(m, "IfcSanitaryTerminal", "WASHHANDBASIN", "ΜΕΣΑ_ΣΤΟΝ_ΤΟΙΧΟ", (7.95, 5.2, 8.25, 5.5), 0.7, 0.9)
    _eidos(m, "IfcSanitaryTerminal", "BIDET", "ΑΛΛΗ_ΣΤΑΘΜΗ", (6, 5, 6.3, 5.3), 40, 41)
    _eidos(m, "IfcCovering", "CLADDING", "ΚΟΥΤΙ_ΕΞΩ", (30, 30, 31, 31), 0, 2.8)
    _priza(m, "Πρίζα ψυγείου · μακριά", 40.0, 40.0)
    d, anafora = _selida(tmp_path, _montelo(), m)
    assert "άγνωστο είδος ΑΓΝΩΣΤΟ_ΜΕΣΑ" in _ellipseis(d) and "WCSEAT" in _ellipseis(d)
    assert "ΜΕΣΑ_ΣΤΟΝ_ΤΟΙΧΟ" in _ellipseis(d)  # δίπλα στο λουτρό: γράφεται στη σελίδα του
    dk = anafora["diktya"]
    ektos = "\n".join(dk["ektos"])
    for n in ("ΜΕΣΑ_ΣΤΟΝ_ΤΟΙΧΟ", "ΑΛΛΗ_ΣΤΑΘΜΗ", "ΚΟΥΤΙ_ΕΞΩ", "Πρίζα ψυγείου · μακριά"):
        assert n in ektos, n
    assert dk["logariasmos"] == [{"arxeio": "hm.ifc", "eidi": [5, 7], "kalymmata": [1, 3], "paroxes": [3, 4]}]
    md = (tmp_path / "ex" / "ANAFORA.md").read_text(encoding="utf-8")
    assert "## Μοντέλα Η/Μ" in md and "ΑΛΛΗ_ΣΤΑΘΜΗ" in md and "είδη 5 από 7" in md


def test_stoixeio_xoris_apotypoma_den_rixnei_tin_paragogi(tmp_path: Path) -> None:
    m = _diktya()
    xoris = m.stoixeio("IfcCovering", "ΧΩΡΙΣ_ΣΩΜΑ", "02", [(1, 1, Z, 2, 2, Z + 1)], predefined_type="CLADDING")
    xoris.Representation = None
    m.stoixeio("IfcSanitaryTerminal", "ΟΡΘΙΑ_ΕΠΙΦΑΝΕΙΑ", "02", [(6, 5, Z, 6, 5.4, Z + 1)], predefined_type="BIDET")
    d = diavase_diktya([m.grapse(tmp_path / "hm.ifc")], DP, nimata=1)
    assert len(d.eidi) == 4 and len(d.kalymmata) == 2
    assert sorted(("ΧΩΡΙΣ_ΣΩΜΑ" in x, "ΟΡΘΙΑ_ΕΠΙΦΑΝΕΙΑ" in x) for x in d.prosoxi) == [(False, True), (True, False)]


def test_kalymma_me_dyo_somata_dinei_dyo_koutia(tmp_path: Path) -> None:
    m = Mont(OROFOI)
    koutia = [(0, 0, Z, 0.2, 0.2, Z + 2.8), (3, 0, Z, 3.5, 0.1, Z + 1.1)]
    m.stoixeio("IfcCovering", "ΚΟΥΤΙΑ", "02", koutia, predefined_type="CLADDING")
    d = diavase_diktya([m.grapse(tmp_path / "hm.ifc")], DP, nimata=1)
    assert sorted((e.n, round(e.zmax - Z, 1)) for e in d.kalymmata) == [("ΚΟΥΤΙ_ΣΤΗΛΗΣ", 2.8), ("ΠΡΟΤΟΙΧΙΟ", 1.1)]


# ------------------------------------------------------------------ ταίριασμα με τον χώρο και το πιο κοντινό είδος


def _dyo_omonyma_loutra() -> Mont:
    from test_meleti_akiniton import _domatio

    m = _montelo()
    _domatio(m, "ΛΟΥΤΡΟ", "ΛΟΥΤΡΟ/WC", AK, (5.1, 0.1, 8, 2.0))
    return m


def test_dyo_loutra_me_idio_onoma_to_kathena_me_ta_eidi_tou(tmp_path: Path) -> None:
    m = _dyo_omonyma_loutra()  # λεκάνη στο αρχιτεκτονικό μόνο στο νέο λουτρό· στα Η/Μ και στα δύο
    _eidos(m, "IfcSanitaryTerminal", "TOILETPAN", "ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (6.0, 0.1, 6.36, 0.65))
    hm = _diktya()
    _eidos(hm, "IfcSanitaryTerminal", "TOILETPAN", "ΛΕΚΑΝΗ_ΚΑΤΩ", (6.0, 0.1, 6.36, 0.65))
    d, _ = _selida(tmp_path, m, hm, kanones=False)
    assert sorted(round(g.bounds[1]) for g in _pol(d, "ΛΕΚΑΝΗ")) == [10, 545]
    assert "πιο πέρα" not in _ellipseis(d)


def test_diplos_niptiras_tairiazei_ena_pros_ena(tmp_path: Path) -> None:
    m, hm = _montelo(), Mont(OROFOI)
    for i, x in enumerate((5.4, 6.2)):
        _eidos(m, "IfcSanitaryTerminal", "WASHHANDBASIN", f"ΝΙΠΤΗΡΑΣ_{i}", (x, 5.6, x + 0.5, 6.0), 0.7, 0.85)
    for i, x in enumerate((6.2, 5.4, 7.2)):  # ανάποδη σειρά, και ένας που δεν τον έχει το αρχιτεκτονικό
        _eidos(hm, "IfcSanitaryTerminal", "WASHHANDBASIN", f"ΝΙΠ_{i}", (x, 5.6, x + 0.5, 6.0), 0.7, 0.85)
    d, _ = _selida(tmp_path, m, hm, kanones=False)
    assert sorted(round(g.bounds[0]) for g in _pol(d, "ΝΙΠΤΗΡΑΣ")) == [540, 620, 720]
    assert "πιο πέρα" not in _ellipseis(d) and "μόνο στο hm.ifc" in _ellipseis(d)


def test_idio_eidos_se_dyo_montela_mpainei_mia_fora(tmp_path: Path) -> None:
    deytero = _diktya()
    _eidos(deytero, "IfcSanitaryTerminal", "BIDET", "ΜΠΙΝΤΕ", (5.2, 5.45, 5.56, 6.0))
    d, anafora = _selida(tmp_path, _montelo(), [_diktya(), deytero], kanones=False)
    for n in ("ΛΕΚΑΝΗ", "ΝΙΠΤΗΡΑΣ", "ΝΤΟΥΖΙΕΡΑ", "ΝΕΡΟΧΥΤΗΣ", "ΚΟΥΤΙ_ΣΤΗΛΗΣ", "ΠΡΟΤΟΙΧΙΟ", "ΜΠΙΝΤΕ"):
        assert len(_pol(d, n)) <= 1, n
    assert len(_pol(d, "ΛΕΚΑΝΗ")) == len(_pol(d, "ΜΠΙΝΤΕ")) == 1
    assert [x["arxeio"] for x in anafora["diktya"]["logariasmos"]] == ["hm.ifc", "hm1.ifc"]
    apo = [e["protasi"] for e in d["epipla"] if str(e["n"]).startswith(("ΛΕΚΑΝΗ", "ΜΠΙΝΤΕ"))]
    assert sorted(apo) == ["από το μοντέλο Η/Μ (hm.ifc)", "από το μοντέλο Η/Μ (hm1.ifc)"]


def test_eidos_tou_arxitektonikou_xoris_predefinedtype_den_diplasiazetai(tmp_path: Path) -> None:
    m = _montelo()
    _eidos(m, "IfcSanitaryTerminal", "", "ΛΕΚΑΝΗ_ΚΡΕΜΑΣΤΗ", (6.0, 5.45, 6.36, 6.0))
    niptiras = _eidos(m, "IfcFurniture", "", "ΝΙΠΤΗΡΑΣ_50", (6.6, 5.6, 7.1, 6.0), 0.7, 0.85)
    _pset(m, niptiras, "Pagonis_Epiplo", {"Kwdikos": "ΝΙΠΤΗΡΑΣ_50", "Anoigma": "ΧΩΡΙΣ"})
    d, _ = _selida(tmp_path, m, _diktya(), kanones=False)
    assert len(_pol(d, "ΛΕΚΑΝΗ")) == 1 and len(_pol(d, "ΝΙΠΤΗΡΑΣ")) == 1


def test_deyteri_paroxi_kai_kodikoi_ton_eidon(tmp_path: Path) -> None:
    hm = _diktya()
    _priza(hm, "Σύνδεση εστιών κουζίνας · 2", 5.0, 1.0)
    d, _ = _selida(tmp_path, _montelo(), hm, kanones=False)
    assert "δύο ή περισσότερες παροχές" in _ellipseis(d)
    kwd = [e["kwd"] for e in d["epipla"]]
    assert all(kwd) and len(set(kwd)) == len(kwd)
    kouti = next(e for e in d["epipla"] if e["n"] == "ΚΟΥΤΙ_ΣΤΗΛΗΣ")
    assert kouti["perigrafh"] == "Κουτι στηλης 20×20" or "20×20" in kouti["perigrafh"]


def _kodikoi_koution(d: dict[str, Any]) -> dict[str, tuple[int, int]]:
    """Κωδικός → κάτω αριστερή γωνία (εκ.) κάθε κουτιού και προτοιχίου."""
    k = [(e["kwd"], Polygon(e["p"]).bounds) for e in d["epipla"] if e["n"] in ("ΚΟΥΤΙ_ΣΤΗΛΗΣ", "ΠΡΟΤΟΙΧΙΟ")]
    assert len({x for x, _ in k}) == len(k), k
    return {x: (round(b[0]), round(b[1])) for x, b in k}


@pytest.mark.parametrize("anapoda", [False, True])
def test_kalymma_dyo_somaton_me_tag_dinei_dyo_kodikous(tmp_path: Path, anapoda: bool) -> None:
    hm = _diktya()
    koutia = [(1.0, 0, Z, 1.2, 0.2, Z + 2.8), (3.0, 0, Z, 3.5, 0.1, Z + 1.1)]
    e = hm.stoixeio("IfcCovering", "Κ", "02", koutia[::-1] if anapoda else koutia, predefined_type="CLADDING")
    e.Tag = "ΣΤ-1"
    d, _ = _selida(tmp_path, _montelo(), hm, kanones=False)
    k = _kodikoi_koution(d)
    # η σειρά των σωμάτων στο αρχείο δεν αλλάζει ποιο κρατά το Tag
    assert (k["ΣΤ-1"], k["ΣΤ-1.2"]) == ((100, 0), (300, 0))


def test_kouti_anamesa_se_dyo_domatia_dinei_dyo_kodikous(tmp_path: Path) -> None:
    hm = _diktya()
    _eidos(hm, "IfcCovering", "CLADDING", "ΚΟΙΝΟ", (4.8, 4.6, 5.4, 5.0), 0.0, 2.8).Tag = "ΣΤ-1"
    d, _ = _selida(tmp_path, _montelo(), hm, kanones=False)
    k = _kodikoi_koution(d)
    assert k["ΣΤ-1"][0] == 480 and k["ΣΤ-1.2"][0] == 510


def test_idio_tag_se_arxitektoniko_kai_dyo_montela(tmp_path: Path) -> None:
    m, a, b = _montelo(), _diktya(), Mont(OROFOI)
    _eidos(m, "IfcSanitaryTerminal", "BIDET", "ΜΠΙΝΤΕ", (5.2, 5.45, 5.56, 6.0)).Tag = "ΣΤ-1"
    _eidos(a, "IfcCovering", "CLADDING", "Κ1", (1.0, 0, 1.2, 0.2), 0.0, 2.8).Tag = "ΣΤ-1"
    _eidos(b, "IfcCovering", "CLADDING", "Κ2", (3.0, 0, 3.2, 0.2), 0.0, 2.8).Tag = "ΣΤ-1"
    d, _ = _selida(tmp_path, m, [a, b], kanones=False)
    assert [e["n"] for e in d["epipla"] if e["kwd"] == "ΣΤ-1"] == ["ΜΠΙΝΤΕ"]  # μένει στο αρχιτεκτονικό
    assert {"ΣΤ-1.2", "ΣΤ-1.3"} <= set(_kodikoi_koution(d))
    (tmp_path / "xana").mkdir()
    d2, _ = _selida(tmp_path / "xana", m, [a, b], kanones=False)
    assert d2["epipla"] == d["epipla"]


def test_kataliksi_den_pairnei_tag_allou_eidous() -> None:
    eidi: list[dict[str, Any]] = [{"kwd": k} for k in ("ΣΤ-1", "ΣΤ-1", "", "ΣΤ-1.2", "ΗΜ01", "ΗΜ01")]
    _monadikoi_kodikoi(eidi, {"Ε01"})
    assert [e["kwd"] for e in eidi] == ["ΣΤ-1", "ΣΤ-1.3", "ΗΜ02", "ΣΤ-1.2", "ΗΜ01", "ΗΜ01.2"]


def test_paroxi_me_onoma_sti_genikh_i_stin_onomastiki() -> None:
    assert paroxi_apo_onoma("ΠΡΙΖΑ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ", DP["paroxes"]) == "ΚΟΥΖ_ΠΛΥΝΤΗΡΙΟ_ΠΙΑΤΩΝ"
    assert paroxi_apo_onoma("ΠΛΥΝΤΗΡΙΟ ΡΟΥΧΩΝ", DP["paroxes"]) == "ΠΛΥΝΤΗΡΙΟ_ΡΟΥΧΩΝ"


def test_kouti_olou_tou_ypsous_metra_se_kathe_orofo() -> None:
    piges = [{"arxeio": "a.ifc", "sha256": ""}]
    kouti = di.Eidos("ΚΟΥΤΙ_ΣΤΗΛΗΣ", "", "g", "a.ifc", box(0, 0, 0.2, 0.2), 0.0, 9.0)
    theseis = [di.Thesi(f"X{i}", box(0, 0, 4, 4), 3.0 * i, 3.0 * i + 3) for i in range(4)]
    kt = di.katataxe(di.Diktya(kalymmata=[kouti], piges=piges), theseis, DP, 0.001)
    assert sorted(kt.kalymmata) == ["X0", "X1", "X2"] and not kt.ektos


def test_pinakas_se_koino_toixo_menei_sto_akinito_tou() -> None:
    piges = [{"arxeio": "a.ifc", "sha256": ""}]
    theseis = [
        di.Thesi("GEITONAS", box(0, 0, 4, 4), 0.0, 3.0, akinito="A-01"),
        di.Thesi("DIKO", box(4.25, 0, 8, 4), 0.0, 3.0, akinito="A-02"),
    ]
    for tag, pou in (("HP-A-02", "DIKO"), ("", "GEITONAS")):
        pinakas = di.Eidos("ΗΠ", "", "g", "a.ifc", box(4.0, 1, 4.1, 1.4), 1.5, 2.0, kwd=tag)
        kt = di.katataxe(di.Diktya(syllektes=[pinakas], piges=piges), theseis, DP, 0.001)
        assert list(kt.syllektes) == [pou]


# ------------------------------------------------------------------ ο πάγκος μόνος του

PR = kz.Protimiseis(
    [("ΠΛΥΝΤΗΡΙΟ", "ΝΤΟΥΛΑΠΙ")], [("ΨΥΓΕΙΟ", "ΕΣΤΙΕΣ")], ["ΨΥΓΕΙΟ"], [60, 30], ["ΠΑΓΚΟΣ"], anoxi_paroxis=30
)
KOM = [kz.Kommati(n, 60, 60) for n in ("ΠΛΥΝΤΗΡΙΟ", "ΕΣΤΙΕΣ", "ΠΑΓΚΟΣ", "ΨΥΓΕΙΟ")]


def _kalyteri(
    toixoi: list[kz.Skelos], paroxes: dict[str, Any], empodia: list[Polygon], pr: kz.Protimiseis = PR
) -> kz.Diataxi | None:
    ntoul = kz.Kommati("ΝΤΟΥΛΑΠΙ", 60, 60)
    return next(kz.diataxeis(toixoi, box(108, 8, 152, 48), ntoul, KOM, paroxes, empodia, pr, "ΠΑΓΚΟΣ"), None)


def _toixos(mhkos: float) -> kz.Skelos:
    return kz.Skelos((0, 0), (1, 0), (0, 1), mhkos)


def test_pagkos_isios_me_seira() -> None:
    dt = _kalyteri([_toixos(400)], {}, [])
    assert dt is not None and dt.leipoun == () and dt.vathmos[2] == 0
    seira = [t.n for t in sorted(dt.theseis, key=lambda t: t.g.bounds[0]) if t.n]
    assert abs(seira.index("ΠΛΥΝΤΗΡΙΟ") - seira.index("ΝΤΟΥΛΑΠΙ")) == 1 and "ΨΥΓΕΙΟ" in (seira[0], seira[-1])


def test_pagkos_strivei_sti_gonia() -> None:
    dt = _kalyteri([_toixos(240), kz.Skelos((240, 0), (0, 1), (-1, 0), 300)], {"ΕΣΤΙΕΣ": [(240, 150)]}, [])
    assert dt is not None and dt.leipoun == ()
    assert sum(t.gonia for t in dt.theseis) == 1
    esties = next(t.g for t in dt.theseis if t.n == "ΕΣΤΙΕΣ")
    assert esties.bounds[0] == pytest.approx(180) and esties.distance(Point(240, 150)) <= 30
    g = [t.g for t in dt.theseis]
    assert all(a.intersection(b).area < 1e-6 for i, a in enumerate(g) for b in g[i + 1 :])


def test_pagkos_den_patai_kouti_kai_afinei_to_ligotero_anagkaio() -> None:
    stili = box(170, 0, 190, 20)
    dt = _kalyteri([_toixos(400)], {}, [stili])
    assert dt is not None and all(t.g.intersection(stili).area < 1e-6 for t in dt.theseis if t.n)
    assert any(not t.n and t.g.intersects(stili) for t in dt.theseis)  # μπροστά του περνά ο πάγκος
    steno = _kalyteri([_toixos(280)], {}, [], replace(PR, platos_pagkou=[60]))
    assert steno is not None and steno.leipoun == ("ΠΑΓΚΟΣ",)
    assert _kalyteri([_toixos(200)], {}, []) is None


# ------------------------------------------------------------------ τομή, όριο, εξώστης


def _dedomena(tmp_path: Path, m: Mont, **par: Any) -> dict[str, Any]:
    p = parametroi(ALLAGES | par)
    f = ifcopenshell.open(str(m.grapse(tmp_path / "s.ifc")))
    return meleti_akinitou(diavase(f, p, nimata=1), AK, p).dedomena


def _exei_toixo(d: dict[str, Any], x: float, y: float) -> bool:
    return any(Polygon(w["p"]).contains(Point(x, y)) for w in d["walls"])


def test_toixos_me_orizontio_keno_stin_tomi_sxediazetai(tmp_path: Path) -> None:
    m = _montelo()
    m.stoixeio("IfcWall", "ΚΑΤΩ", "02", [(2, 4, Z, 2.2, 5, Z + 1.0)])
    m.stoixeio("IfcWall", "ΠΑΝΩ", "02", [(2, 4, Z + 1.2, 2.2, 5, Z + 3)])
    m.stoixeio("IfcWall", "ΣΤΗΘΑΙΟ", "02", [(3, 4, Z, 3.2, 5, Z + 1.1)])
    m.stoixeio("IfcWall", "ΧΑΜΗΛΟ", "02", [(4, 4, Z, 4.2, 5, Z + 1.0)])
    # ποδιά παραθύρου: κάτω από την τομή τοίχος, πάνω της παράθυρο
    m.stoixeio("IfcWall", "ΠΟΔΙΑ", "02", [(1, 4, Z, 1.2, 5, Z + 1.0)])
    m.stoixeio("IfcWall", "ΥΠΕΡΘΥΡΟ", "02", [(1, 4, Z + 1.3, 1.2, 5, Z + 3)])
    m.stoixeio("IfcWindow", "ΠΑΡΑΘΥΡΟ_X", "02", [(1.08, 4, Z + 1.0, 1.12, 5, Z + 1.3)])
    d = _dedomena(tmp_path, m)
    assert _exei_toixo(d, 210, 450) and _exei_toixo(d, 310, 450)
    assert not _exei_toixo(d, 410, 450) and not _exei_toixo(d, 115, 450)


@pytest.mark.parametrize(
    ("onoma", "lathos", "sosto"),
    [
        ("Διάδρομος", "ΛΟΥΤΡΟ/WC", "ΚΥΚΛΟΦΟΡΙΑ"),
        ("ΚΟΥΖΙΝΑ – ΣΑΛΟΝΙ", "ΚΥΚΛΟΦΟΡΙΑ", "ΚΟΥΖΙΝΑ"),
        ("ΥΠΝΟΔΩΜΑΤΙΟ ΜΕ WC", "ΛΟΥΤΡΟ/WC", "ΥΠΝΟΔΩΜΑΤΙΟ"),
    ],
)
def test_to_onoma_tou_domatiou_nikaei_antifatiki_katigoria(tmp_path: Path, onoma: str, lathos: str, sosto: str) -> None:
    from test_meleti_akiniton import _domatio

    m = _montelo()
    _domatio(m, onoma, lathos, AK, (5.1, 2.1, 8, 4.0))
    d = _dedomena(tmp_path, m)
    assert next(r for r in d["rooms"] if r["name"] == onoma)["katigoria"] == sosto
    assert len([x for x in d["paragogi"]["elleipsi"] if "ισχύει το όνομα" in x]) == 1


@pytest.mark.parametrize("katig", ["ΔΙΑΜΟΝΗ", "ΥΠΝΟΔΩΜΑΤΙΟ", "ΚΟΥΖΙΝΑ"])
def test_sketo_saloni_kratei_tin_katigoria_tou(tmp_path: Path, katig: str) -> None:
    """Ξεχωριστό σαλόνι δεν γίνεται δεύτερη κουζίνα επειδή το λέει το όνομά του."""
    from test_meleti_akiniton import _domatio

    m = _montelo()
    _domatio(m, "ΣΑΛΟΝΙ", katig, AK, (5.1, 2.1, 8, 4.0))
    d = _dedomena(tmp_path, m)
    assert next(r for r in d["rooms"] if r["name"] == "ΣΑΛΟΝΙ")["katigoria"] == katig
    assert "ισχύει το όνομα" not in _ellipseis(d)


def test_orio_einai_i_enosi_akinitou_kai_domation(tmp_path: Path) -> None:
    """Έρκερ: δωμάτιο που εξέχει από τον χώρο του ακινήτου· ο τοίχος του μένει στην κάτοψη, το εμβαδόν δεν αλλάζει."""
    from test_meleti_akiniton import _domatio

    m = _montelo()
    _domatio(m, "ΕΡΚΕΡ", "ΛΟΙΠΑ", AK, (5.5, -1.2, 7.5, -0.3))
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_ΕΡΚΕΡ", "02", [(5.5, -1.45, Z, 7.5, -1.2, Z + 3)])
    assert _exei_toixo(_dedomena(tmp_path, m), 650, -130)


def test_exostis_einai_aytos_pou_anoigoun_oi_portes(tmp_path: Path) -> None:
    m = _montelo()  # μπαλκονόπορτα στο x 2–3, πλάκα (0, -1.5, 4, -0.25)
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2_09", "02", [(4.5, -3, Z - 0.2, 8, -0.25, Z)])  # μεγαλύτερη, χωρίς πόρτα
    d = _dedomena(tmp_path, m)
    assert Polygon(d["balc_p"]).bounds == pytest.approx((0, -150, 400, -25))
    assert d["balc"] == pytest.approx([0, -150, 400, -25])
    # χωρίς καμία πόρτα προς τα έξω μένει ο κανόνας της μεγαλύτερης πλάκας
    d = _dedomena(tmp_path, m, apostasi_portas_exosti_m=0.01)
    assert Polygon(d["balc_p"]).bounds == pytest.approx((450, -300, 800, -25))


# ------------------------------------------------------------------ διακόπτες


def _r(idd: str, kat: str, *b: float) -> dict[str, Any]:
    return {"id": idd, "name": idd, "katigoria": kat, "p": list(box(*b).exterior.coords)[:-1], "hk": "2,70"}


def _diakoptes(**epiplo: Any) -> tuple[sm.Symvola, list[dict[str, Any]]]:
    """Πόρτα ανάμεσα σε χολ και υπνοδωμάτιο, μεντεσές στο x 100· δίπλα στην κάσα, δεύτερο υπνοδωμάτιο από x 195."""
    d: dict[str, Any] = {
        "rooms": [
            _r("ΧΟΛ", "ΚΥΚΛΟΦΟΡΙΑ", 0, 0, 400, 120),
            _r("Υ1", "ΥΠΝΟΔΩΜΑΤΙΟ", 0, 130, 185, 500),
            _r("Υ2", "ΥΠΝΟΔΩΜΑΤΙΟ", 195, 130, 500, 500),
        ],
        "anoigmata": [
            {
                "n": "Π1",
                "typos": "ΑΝΟΙΓΟΜΕΝΗ",
                "line": [90, 125, 170, 125],
                "h": [90, 130],
                "c": [170, 130],
                "o": [90, 210],
            }
        ],
        "epipla": [{"n": "ΝΤΟΥΛΑΠΑ", "xwros": "Υ1", "y0": 0, "y1": 240, "protasi": "", **epiplo}] if epiplo else [],
    }
    ap = sm.symvola(d)
    return ap, [s for s in ap.symvola if s["t"] == "switch"]


def test_diakoptis_sto_domatio_pou_anoigei_i_porta_stin_pleyra_tis_xeirolavis() -> None:
    _, diak = _diakoptes()
    assert sorted(s["xwros"] for s in diak) == ["Υ1", "ΧΟΛ"]  # το Υ2 είναι μόνο κοντά στην κάσα
    assert all(s["x"] > 170 for s in diak)


def test_diakoptis_oxi_piso_apo_epiplo_oute_apo_fyllo() -> None:
    p = [[150, 130], [185, 130], [185, 190], [150, 190]]  # ντουλάπα στην πλευρά της χειρολαβής, ως τη γωνία
    ap, diak = _diakoptes(p=p)
    y1 = [s for s in diak if s["xwros"] == "Υ1"]
    assert not any(box(150, 130, 185, 190).buffer(1).contains(Point(s["x"], s["z"])) for s in y1)
    assert not any(s["x"] < 100 for s in y1)  # ούτε πίσω από το ανοιχτό φύλλο
    assert y1 or any("ελεύθερο τοίχο" in r[1] for r in ap.res)


def test_diakoptis_oxi_piso_apo_to_deytero_fyllo() -> None:
    """Δίφυλλη πόρτα: το δεύτερο φύλλο είναι εγγραφή χωρίς ``line`` με το ίδιο ``global_id``."""
    proto = {"global_id": "Π", "line": [90, 125, 250, 125], "h": [90, 130], "c": [170, 130], "o": [90, 210]}
    deytero = {"global_id": "Π", "line": None, "h": [250, 130], "c": [170, 130], "o": [250, 210]}
    (g,) = sm.piso_apo_fyllo(proto, [proto, deytero], 15.0)
    assert g.contains(Point(300, 132)) and not g.contains(Point(240, 132)) and not g.contains(Point(335, 132))
    assert sm.piso_apo_fyllo(proto, [proto, {**deytero, "global_id": "ΑΛΛΗ"}], 15.0) == []
