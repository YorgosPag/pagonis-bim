"""ΣΥΜΦ-02 (#256): ο αλγόριθμος ΝΟΚ του γραφείου στη συμφιλίωση (`symfiliosi/nok_grafeiou.py`).

Μόνο συνθετικές κατόψεις DXF (περίγραμμα `A-WALL`, εξώστες `A-FLOR-BALC`)· κανένα αρχείο του έργου."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.geometry import box

from pagonis_bim.symfiliosi import nok, nok_grafeiou, sygkrisi

Simeia = list[tuple[float, float]]


def _katopsi(p: Path, x1: float, y1: float, exostes: tuple[Simeia, ...] = (), x0: float = 0.0) -> Path:
    """Κάτοψη (x0, 0)–(x1, y1) με έρκερ Π (3..6 × 0,80) στον νότιο τοίχο και εξώστες."""
    d = neo_dxf("R2018")
    m = d.modelspace()
    a, b, bathos = x0 + 3.0, x0 + 6.0, 0.8
    exo: Simeia = [(x0, 0), (a, 0), (a, -bathos), (b, -bathos), (b, 0), (x1, 0), (x1, y1), (x0, y1)]
    m.add_lwpolyline(exo, close=True, dxfattribs={"layer": "A-WALL"})
    for e in exostes:
        m.add_lwpolyline(e, dxfattribs={"layer": "A-FLOR-BALC"})
    d.saveas(p)
    return p


@pytest.fixture(scope="module")
def katopseis(tmp_path_factory: pytest.TempPathFactory) -> dict[int, Path]:
    """1ος: 10 × 8 με προεξοχή πλάκας 4 × 2 στη ΒΔ (κάτω από τον 2ο = ημιυπαίθριος). 2ος (τελευταίος): 10 × 10 με
    εξώστη 3 × 1,5 στον βορρά. Και οι δύο με έρκερ 3 × 0,80."""
    t = tmp_path_factory.mktemp("nokg")
    return {
        1: _katopsi(t / "A-FP01.dxf", 10, 8, ([(0, 8), (0, 10), (4, 10), (4, 8)],)),
        2: _katopsi(t / "A-FP02.dxf", 10, 10, ([(6, 10), (6, 11.5), (9, 11.5), (9, 10)],)),
    }


def test_analyse_oikogeneies(katopseis: dict[int, Path]) -> None:
    dwg, mont = nok_grafeiou.ypologise(katopseis)
    assert mont == {}  # χωρίς IFC δεν υπάρχει εκδοχή μοντέλου
    d1, d2 = dwg[1], dwg[2]
    assert [round(g.area, 2) for g in d1["G"]] == [82.4]  # 10 × 8 + έρκερ 3 × 0,80
    assert [round(a["q"].area, 2) for a in d1["AHX"]] == [8.0]  # στεγάζεται από τον 2ο
    assert round(d1["AHX"][0]["ratio"], 3) == 0.667  # ανοιχτά 2 + 4 από 2 + 4 + 2 + 4 = 12
    assert d1["BALC"] == []
    assert [round(g.area, 2) for g in d2["BALC"]] == [4.5]  # τελευταίος όροφος: ακάλυπτο = εξώστης
    assert d2["AHX"] == []
    assert [round(e[0].area, 2) for e in d1["E"]] == [round(e[0].area, 2) for e in d2["E"]] == [2.4]


def test_nok_orofon(katopseis: dict[int, Path]) -> None:
    r = nok_grafeiou.nok_orofon(katopseis, None)
    assert set(r) == {1, 2}
    n1, m1 = r[1]
    assert m1 == nok.Nok()  # χωρίς IFC η πλευρά του μοντέλου μένει κενή
    assert [round(s.q.area, 2) for s in n1.imiypaithrioi] == [8.0]
    assert [round(s.pososto, 3) for s in n1.imiypaithrioi] == [0.667] and n1.imiypaithrioi[0].pernaei
    assert [round(e.area, 2) for e in n1.erker] == [2.4]
    assert n1.exostes.is_empty and n1.klimakostasio.is_empty
    assert round(sum(g.area for g in n1.mikto), 2) == 82.4
    n2, _ = r[2]
    assert round(n2.exostes.area, 2) == 4.5 and n2.imiypaithrioi == []


def test_nok_orofon_orio(katopseis: dict[int, Path]) -> None:
    """Το πλαίσιο αποκοπής κόβει μικτό και εξώστες· ημιυπαίθριοι και έρκερ μένουν (ακέραιοι) μόνο αν είναι κυρίως
    μέσα."""
    r = nok_grafeiou.nok_orofon(katopseis, None, orio=box(5, -1, 20, 20))
    n1, _ = r[1]
    assert n1.imiypaithrioi == []  # ο ημιυπαίθριος (0..4) είναι έξω
    assert n1.erker == []  # το έρκερ (3..6) είναι κατά 2/3 έξω
    kata_2_3_mesa, _ = nok_grafeiou.nok_orofon(katopseis, None, orio=box(4, -1, 20, 20))[1]
    assert [round(e.area, 2) for e in kata_2_3_mesa.erker] == [2.4]  # μένει ακέραιο
    assert round(sum(g.area for g in n1.mikto), 2) == round(5 * 8 + 0.8, 2)
    n2, _ = r[2]
    assert round(n2.exostes.area, 2) == 4.5


def test_ktiria_kai_parametroi(katopseis: dict[int, Path], tmp_path: Path) -> None:
    """Δύο κτίρια με αρμό: με IFC συγκρίνεται μόνο το `MODEL_BLD`. Οι παράμετροι δεν μένουν μετά το τρέξιμο."""
    params: dict[str, Any] = {"ARMOS_X": 5.0, "KTIRIA": ["Α", "Β"], "MODEL_BLD": "Β"}
    dwg, _ = nok_grafeiou.ypologise(katopseis, None, params)
    assert nok_grafeiou.S == nok_grafeiou.PROEPILOGES
    with nok_grafeiou.parametroi(params):
        D = dwg[1]
        assert nok_grafeiou.S["ARMOS_X"] == 5.0
        assert [nok_grafeiou.bld(a["q"]) for a in D["AHX"]] == ["Α"]
        assert nok_grafeiou._se_nok(D, None, "Β").imiypaithrioi == []
        assert len(nok_grafeiou._se_nok(D, None, "Α").imiypaithrioi) == 1
        assert round(nok_grafeiou._se_nok(D, None, "Β").exostes.area, 2) == 0
    assert nok_grafeiou.S == nok_grafeiou.PROEPILOGES
    assert nok_grafeiou._se_nok(None, None, None) == nok.Nok()
    sthq = {"AHX_STHQAIA": {"1": [[[0, 10], [4, 10]]]}}
    with nok_grafeiou.parametroi(sthq):
        assert nok_grafeiou.S["AHX_STHQAIA"] == {1: [((0, 10), (4, 10))]}


def test_diafores_apo_nok_grafeiou(katopseis: dict[int, Path]) -> None:
    """Οι κανόνες σύγκρισης δουλεύουν πάνω στα αποτελέσματα του γραφείου: ημιυπαίθριος και έρκερ μόνο στο DWG."""
    nd, _ = nok_grafeiou.nok_orofon(katopseis, None)[1]
    nm = nok.Nok(mikto=nd.mikto)
    imi = sygkrisi._imiypaithrioi(1, nd, nm)
    assert [(d.dwg, d.montelo) for d in imi] == [(sygkrisi._imiyp_keimeno(nd.imiypaithrioi[0]), "δεν υπάρχει")]
    assert len(sygkrisi._erker(1, nd, nm)) == 1
    assert sygkrisi._imiypaithrioi(1, nd, nd) == [] and sygkrisi._erker(1, nd, nd) == []


def _montelo(katopseis: dict[int, Path], params: dict[str, Any]) -> dict[int, list[float]]:
    """Η εκδοχή «μοντέλο» με κενό αποτύπωμα μοντέλου στον 1ο: εμβαδά μικτού ανά όροφο."""
    from shapely.geometry import Polygon

    with nok_grafeiou.parametroi(params):
        dxf = {f: nok_grafeiou.load_dwg(p) for f, p in katopseis.items()}
        mp = {1: {"G": [], "O": [], "COL": [], "SOLID": Polygon()}}
        F = nok_grafeiou.analyse(dxf, {"Α": "model", "Β": "none"}, mp, {})
    return {f: sorted(round(g.area, 2) for g in D["G"]) for f, D in F.items()}


def test_onoma_ktiriou_einai_parametros(katopseis: dict[int, Path]) -> None:
    """#366 εύρημα 8: το κτίριο του μοντέλου είναι το `MODEL_BLD`, όχι το γράμμα «Α» μέσα στον κώδικα· η μετονομασία
    των κτιρίων δεν αλλάζει το αποτέλεσμα."""
    proepilogi = _montelo(katopseis, {})
    assert proepilogi == {1: [], 2: [102.4]}  # 1ος από το (κενό) μοντέλο, 2ος από το DXF
    assert _montelo(katopseis, {"KTIRIA": ["Χ"], "MODEL_BLD": "Χ"}) == proepilogi
    dyo = {"ARMOS_X": 100.0, "KTIRIA": ["Χ", "Ψ"], "MODEL_BLD": "Χ"}
    assert _montelo(katopseis, dyo) == proepilogi  # όλα αριστερά του αρμού = κτίριο Χ


def test_model_bld_ektos_ktirion(katopseis: dict[int, Path]) -> None:
    with pytest.raises(ValueError, match="MODEL_BLD"):
        _montelo(katopseis, {"KTIRIA": ["Χ"], "MODEL_BLD": "Α"})


def test_sfalmata_den_kryvontai() -> None:
    """#366 εύρημα 8: μόνο το αναμενόμενο σφάλμα επιστρέφει την είσοδο αμετάβλητη· κάθε άλλο δεν κρύβεται."""
    from shapely.errors import GEOSException

    assert nok_grafeiou.fixt("Ά") == "Ά"  # δεν κωδικοποιείται σε latin-1 ⇒ μένει ως έχει
    assert nok_grafeiou.fixt("Ά".encode("cp1253").decode("latin-1")) == "Ά"  # cp1253 ως latin-1 ⇒ διορθώνεται
    with pytest.raises(AttributeError):
        nok_grafeiou.fixt(None)

    class Geom:
        is_empty = False

        def __init__(self, sfalma: Exception) -> None:
            self.sfalma = sfalma

        def buffer(self, *a: Any, **k: Any) -> Any:
            raise self.sfalma

    g = Geom(GEOSException("x"))
    assert nok_grafeiou.xwris_kerajes(g) is g
    with pytest.raises(TypeError):
        nok_grafeiou.xwris_kerajes(Geom(TypeError("x")))
