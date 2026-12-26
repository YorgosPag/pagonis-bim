"""ΑΝΕΛ-ΠΟΡΤΑ-01 (#508): παραμετρική πόρτα ορόφου ανελκυστήρα σε συνθετικό IFC (χωρίς αρχείο μοντέλου)."""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element
import numpy as np
import pytest
from shapely.geometry import Polygon

from pagonis_bim.anelkystiras import porta as P
from pagonis_bim.anelkystiras.katalogos import parametroi
from pagonis_bim.entoles import anelkystiras_porta
from test_anelkystiras import ftiaxe

D = P.Diastaseis()
A = 900.0
TOIXOS = 200.0


@pytest.fixture(scope="module")
def ifc_16(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe(tmp_path_factory.mktemp("porta") / "f16.ifc", 1.6)


def _poly(fy: P.Fyllo, r: float) -> Polygon:
    return Polygon(fy.gonies(r))


@pytest.mark.parametrize("ep", P.oles_oi_epiloges(), ids=lambda e: e.keimeno())
@pytest.mark.parametrize("r", [0.0, 0.5, 1.0])
def test_kanena_fyllo_mesa_se_allo_i_ston_toixo(ep: P.Epilogi, r: float) -> None:
    fy = P.fylla(A, ep, D, TOIXOS)
    assert len(fy) == ep.fylla
    toixos = Polygon([(-5000, -TOIXOS), (-A / 2, -TOIXOS), (-A / 2, 0), (-5000, 0)]).union(
        Polygon([(A / 2, -TOIXOS), (5000, -TOIXOS), (5000, 0), (A / 2, 0)])
    )
    for x, y in itertools.combinations(fy, 2):
        assert _poly(x, r).intersection(_poly(y, r)).area < 1e-6
    for x in fy:
        assert _poly(x, r).intersection(toixos).area < 1e-6
        assert x.platos > 0


@pytest.mark.parametrize("ep", [e for e in P.oles_oi_epiloges() if e.typos != "anoigomeni"], ids=lambda e: e.keimeno())
def test_syrousa_kleisti_kalyptei_anoixti_eleftheronei(ep: P.Epilogi) -> None:
    fy = P.fylla(A, ep, D)
    # κλειστή: κάθε σημείο του ανοίγματος καλύπτεται
    for u in np.linspace(-A / 2, A / 2, 37):
        assert any(min(p[0] for p in x.gonies(0)) - 1e-6 <= u <= max(p[0] for p in x.gonies(0)) + 1e-6 for x in fy)
    # ανοιχτή: το καθαρό άνοιγμα μένει ελεύθερο και κάθε φύλλο μπαίνει τουλάχιστον e πίσω από την παρειά
    for x in fy:
        us = [p[0] for p in x.gonies(1)]
        assert min(us) >= A / 2 - 1e-6 or max(us) <= -A / 2 + 1e-6
        assert max(us) - min(us) == pytest.approx(x.platos)


@pytest.mark.parametrize("n,logoi", [(2, [2, 1]), (3, [3, 2, 1])])
def test_tileskopiki_diadromes_kai_vathi(n: int, logoi: list[int]) -> None:
    fy = P.fylla(A, P.Epilogi("tileskopiki", n, "dexia"), D)
    assert [x.diadromi_mm / (A / n) for x in fy] == pytest.approx(logoi)  # 1:2 και 1:2:3 (το γρήγορο πρώτο)
    assert len({x.v0 for x in fy}) == n  # κάθε φύλλο σε δικό του επίπεδο
    assert all(x.v0 >= D.keno_epipedon_mm for x in fy)  # μέσα στο φρεάτιο, όχι στον τοίχο
    assert len({round(x.gonies(1)[0][0], 6) for x in fy}) == 1  # φτάνουν μαζί στη στοίβα
    assert fy[0].platos == pytest.approx(A / n + D.epikalypsi_mm)


def test_fora_aristera_dexia() -> None:
    ar = P.fylla(A, P.Epilogi("tileskopiki", 2, "aristera"), D)
    de = P.fylla(A, P.Epilogi("tileskopiki", 2, "dexia"), D)
    assert all(max(p[0] for p in x.gonies(1)) <= -A / 2 + 1e-6 for x in ar)  # μαζεύονται αριστερά (−u)
    assert all(min(p[0] for p in x.gonies(1)) >= A / 2 - 1e-6 for x in de)
    assert P.tropos_ifc(P.Epilogi("tileskopiki", 2, "aristera")) == "SLIDING_TO_RIGHT"  # το IFC κοιτά από το φρεάτιο
    assert P.tropos_ifc(P.Epilogi("tileskopiki", 3, "dexia")) == "SLIDING_TO_LEFT"
    assert P.tropos_ifc(P.Epilogi("kentriki", 4, None)) == "DOUBLE_DOOR_SLIDING"
    assert P.tropos_ifc(P.Epilogi("anoigomeni", 1, "aristera")) == "SINGLE_SWING_RIGHT"
    # ανοιγόμενη: μεντεσέδες στην πλευρά της φοράς, το φύλλο πάει προς το πλατύσκαλο (−v)
    for fora, s in (("aristera", -1), ("dexia", 1)):
        (x,) = P.fylla(A, P.Epilogi("anoigomeni", 1, fora), D, TOIXOS)
        g = x.gonies(1)
        assert max(p[1] for p in g) <= x.v1 + 1e-6
        assert min(p[1] for p in g) == pytest.approx(x.v0 - x.platos, abs=1e-6)
        assert np.mean([p[0] for p in g]) * s > 0
    k = P.fylla(A, P.Epilogi("kentriki", 2, None), D)
    assert {x.pleura for x in k} == {-1, 1}


def test_lathi_epilogis() -> None:
    assert P.Epilogi("tileskopiki", 4, "aristera").lathi()
    assert P.Epilogi("kentriki", 2, "aristera").lathi()
    assert P.Epilogi("anoigomeni", 1, None).lathi()
    assert P.Epilogi("rolo", 1, None).lathi()
    with pytest.raises(ValueError):
        P.fylla(A, P.Epilogi("kentriki", 3, None), D)
    assert P.anagnosi_eksairesis("02=kentriki", P.Epilogi()) == ("02", P.Epilogi("kentriki", 2, None))
    assert P.anagnosi_eksairesis("01=tileskopiki:3", P.Epilogi())[1] == P.Epilogi("tileskopiki", 3, "aristera")
    for lathos in ("02", "02=rolo", "02=kentriki:3", "02=anoigomeni:1:pano"):
        with pytest.raises(ValueError):
            P.anagnosi_eksairesis(lathos, P.Epilogi())


def test_xoros_kai_megisto_anoigma() -> None:
    x = P.Xoros(300.0, 300.0, 1400.0)
    el = P.elleimmata(A, P.Epilogi("tileskopiki", 2, "aristera"), D, x)
    assert el == {"aristera": pytest.approx(A / 2 + 25 + 10 - 300)}
    assert P.elleimmata(A, P.Epilogi("kentriki", 4, None), D, x) == {}
    # ανοιγόμενη: θέλει πλατύσκαλο g + t + A + 2e + c
    assert P.elleimmata(A, P.Epilogi("anoigomeni", 1, "dexia"), D, P.Xoros(0, 0, 900.0)) == {
        "platyskalo": pytest.approx(10 + 30 + A + 50 + 10 - 900)
    }
    # αμέτρητη πλευρά: κανένα έλλειμμα
    assert P.elleimmata(A, P.Epilogi("tileskopiki", 2, "dexia"), D, P.Xoros(0, None, None)) == {}
    F = 1500.0
    for ep in P.oles_oi_epiloges():
        for met in (False, True):
            Am = P.megisto_anoigma(F, ep, D, met)
            if ep.typos == "anoigomeni":
                assert Am == F - 2 * D.elaxisti_pareia_mm
                continue
            if met and ep.typos == "tileskopiki":
                pl = F - Am - D.elaxisti_pareia_mm
                xoros = P.Xoros(pl, D.elaxisti_pareia_mm, None)
                if ep.fora == "dexia":
                    xoros = P.Xoros(D.elaxisti_pareia_mm, pl, None)
            else:
                xoros = P.Xoros((F - Am) / 2, (F - Am) / 2, None)
            assert P.elleimmata(Am, ep, D, xoros) == {}  # στο όριο χωρά
            assert P.elleimmata(Am + 2, ep, D, xoros) or P.elleimmata(Am + 2, ep, D, _stenos(xoros)) != {}
    assert P.megisto_anoigma(F, P.Epilogi("tileskopiki", 3, "aristera"), D, True) > P.megisto_anoigma(
        F, P.Epilogi("tileskopiki", 3, "aristera"), D, False
    )


def _stenos(x: P.Xoros) -> P.Xoros:
    return P.Xoros(None if x.aristera is None else x.aristera - 1, None if x.dexia is None else x.dexia - 1, None)


def test_pinakas() -> None:
    rows = P.pinakas(A, P.Xoros(300.0, 300.0, 1400.0), D)
    assert {r["epilogi"] for r in rows} == {e.keimeno() for e in P.oles_oi_epiloges()}
    assert all(r["megisto_kentro_mm"] is not None for r in rows)
    assert all(r["megisto_kentro_mm"] is None for r in P.pinakas(A, P.Xoros(300.0, None, None), D))


def _ns(ifc: Path, exodos: Path | None, **kw: Any) -> argparse.Namespace:
    a: dict[str, Any] = {
        "ifc": ifc,
        "exodos": exodos,
        "typos": None,
        "fylla": None,
        "fora": None,
        "eksairesi": [],
        "anoigma": None,
        "ypsos": None,
        "pachos_fyllou": None,
        "keno_epipedon": None,
        "epikalypsi": None,
        "keno_plagio": None,
        "elaxisti_pareia": None,
        "gonia": None,
        "prothema_portas": None,
        "json": None,
        "force": False,
    }
    a.update(kw)
    return argparse.Namespace(**a)


def _bbox(e: Any) -> tuple[Any, Any]:
    st = ifcopenshell.geom.settings()
    st.set("use-world-coords", True)
    v = np.array(ifcopenshell.geom.create_shape(st, e).geometry.verts).reshape(-1, 3)
    return v.min(0), v.max(0)


def test_entoli_se_synthetiko(ifc_16: Path, tmp_path: Path) -> None:
    proin = ifc_16.read_bytes()
    f0 = ifcopenshell.open(str(ifc_16))
    gids = sorted(d.GlobalId for d in f0.by_type("IfcDoor"))
    exodos = tmp_path / "porta.ifc"
    rc = anelkystiras_porta.trexe(_ns(ifc_16, exodos, eksairesi=["02=kentriki:4"]))
    assert rc == 1  # η τηλεσκοπική 2 δεν χωρά στα 250 mm δίπλα στο άνοιγμα 1000: εύρημα
    assert ifc_16.read_bytes() == proin  # το IFC εισόδου μόνο διαβάζεται
    an = json.loads((tmp_path / "porta.ifc.porta.json").read_text(encoding="utf-8"))
    st = {s["orofos"]: s for s in an["staseis"]}
    assert st["00"]["anoigma_mm"] == 1000.0 and st["00"]["xoros"]["aristera"] == 250.0
    assert st["00"]["leipoun_mm"] == {"aristera": 285.0}  # 1000/2 + 25 + 10 − 250
    assert st["02"]["eksairesi"] and st["02"]["OperationType"] == "DOUBLE_DOOR_SLIDING"
    assert any("λείπουν 285 mm" in e for e in an["evrimata"])
    assert any("θαλάμου DOUBLE_DOOR_SLIDING" in e for e in an["evrimata"])  # 00 / 01 διαφωνούν με τον θάλαμο
    f = ifcopenshell.open(str(exodos))
    assert sorted(d.GlobalId for d in f.by_type("IfcDoor")) == gids  # το GlobalId της πόρτας μένει
    for d in f.by_type("IfcDoor"):
        fylla = ifcopenshell.util.element.get_parts(d)
        ps = ifcopenshell.util.element.get_psets(d)[P.PSET]
        n = 4 if d.Name.endswith("_2") else 2
        assert len(fylla) == ps["Fylla"] == n
        assert ps["Typos"] == ("ΚΕΝΤΡΙΚΟΥ ΑΝΟΙΓΜΑΤΟΣ" if n == 4 else "ΤΗΛΕΣΚΟΠΙΚΗ")
        assert d.OverallWidth == 1000.0 and d.Representation is None
        for x in fylla:
            ar = ifcopenshell.util.element.get_psets(x)["PAGONIS_Arthrosi"]
            assert ar["JointType"] == "PRISMATIC" and ar["ParentGlobalId"] == d.GlobalId
            assert ar["Mode"] == parametroi()["porta_arthrosi_leitourgia"]
            dp = ifcopenshell.util.element.get_psets(x)[P.PSET_FYLLOU]
            assert dp["PanelOperation"] == ["SLIDING"] and dp["PanelPosition"][0] in {"LEFT", "MIDDLE", "RIGHT"}
            lo, hi = _bbox(x)
            assert lo[0] > 0  # μέσα στο φρεάτιο (x > 0), όχι στον τοίχο της θύρας (−0,2…0)
            assert lo[1] > 0.0 and hi[1] < 1.5  # ανάμεσα στους πλάγιους τοίχους του φρεατίου
    # ξανά με --force στην ίδια έξοδο: ίδιο αποτέλεσμα (σταθερά GlobalId)
    assert anelkystiras_porta.trexe(_ns(ifc_16, exodos, eksairesi=["02=kentriki:4"], force=True)) == 1
    assert anelkystiras_porta.trexe(_ns(ifc_16, exodos)) == 2  # υπάρχει ήδη, χωρίς --force
    # δεύτερη έξοδος από την ίδια είσοδο: όλα τα GlobalId ίδια, και της IfcRelAggregates πόρτας → φύλλων
    allo = tmp_path / "porta2.ifc"
    assert anelkystiras_porta.trexe(_ns(ifc_16, allo, eksairesi=["02=kentriki:4"])) == 1
    gid = [sorted(x.GlobalId for x in ifcopenshell.open(str(p)).by_type("IfcRoot")) for p in (exodos, allo)]
    assert gid[0] == gid[1] and len(set(gid[0])) == len(gid[0])


def test_entoli_anoigomeni_kai_lathi(ifc_16: Path, tmp_path: Path) -> None:
    exodos = tmp_path / "a.ifc"
    assert anelkystiras_porta.trexe(_ns(ifc_16, exodos, typos="anoigomeni", fora="dexia")) == 0
    f = ifcopenshell.open(str(exodos))
    for d in f.by_type("IfcDoor"):
        assert d.OperationType == "SINGLE_SWING_LEFT"
        (x,) = ifcopenshell.util.element.get_parts(d)
        ar = ifcopenshell.util.element.get_psets(x)["PAGONIS_Arthrosi"]
        assert ar["JointType"] == "REVOLUTE" and ar["UpperLimit"] == pytest.approx(90.0)
        _lo, hi = _bbox(x)
        assert hi[0] < -0.2  # στην πλευρά του ορόφου, μπροστά από τον τοίχο (−0,2…0)
    assert anelkystiras_porta.trexe(_ns(ifc_16, ifc_16)) == 2  # ποτέ το ίδιο αρχείο
    assert anelkystiras_porta.trexe(_ns(ifc_16, None, eksairesi=["09=kentriki"])) == 2
    assert anelkystiras_porta.trexe(_ns(ifc_16, None, typos="kentriki", fylla=3)) == 2
    assert anelkystiras_porta.trexe(_ns(ifc_16, None, prothema_portas="ΚΑΜΙΑ")) == 2
    # μόνο μέτρηση: καμία έξοδος, αναφορά μόνο με --json
    js = tmp_path / "m.json"
    assert anelkystiras_porta.trexe(_ns(ifc_16, None, typos="kentriki", fylla=4, json=js)) == 1
    assert json.loads(js.read_text(encoding="utf-8"))["exodos_sha256"] is None


def test_parametroi_porta() -> None:
    pa = parametroi()
    assert P.Epilogi(pa["porta_typos"], pa["porta_fylla"], pa["porta_fora"]).lathi() == []
    assert P.Diastaseis.apo(pa) == P.Diastaseis()


# --- ΑΝΕΛ-ΠΟΡΤΑ-02 (#515): πόρτα που ξαναλλάζει τύπο ------------------------------------------------------------------


def _freatio(p: Path) -> dict[str, Any]:
    from pagonis_bim.anelkystiras.freatio import metrisi

    pa = parametroi()
    return metrisi(ifcopenshell.open(str(p)), pa["prothemata_freatiou"], pa["prothema_portas"], 150.0).se_dict()


def _porta_json(p: Path) -> dict[str, Any]:
    d: dict[str, Any] = json.loads(Path(f"{p}.porta.json").read_text(encoding="utf-8"))
    return d


def test_alysida_typon_pano_stin_exodo(ifc_16: Path, tmp_path: Path) -> None:
    """Τηλεσκοπική → κεντρική → ανοιγόμενη → τηλεσκοπική, κάθε φορά πάνω στην προηγούμενη έξοδο: ίδιο GlobalId, ίδια
    μέτρηση, κανένα φύλλο από την προηγούμενη εκτέλεση· η μέτρηση φρεατίου μένει ίδια με το αρχικό."""
    gids = sorted(d.GlobalId for d in ifcopenshell.open(str(ifc_16)).by_type("IfcDoor"))
    alysida = [
        {"typos": "tileskopiki", "fylla": 2, "fora": "aristera"},
        {"typos": "kentriki", "fylla": 4},
        {"typos": "anoigomeni", "fora": "dexia"},
        {"typos": "tileskopiki", "fylla": 3, "fora": "dexia"},
    ]
    eisodos, metriseis = ifc_16, []
    for i, kw in enumerate(alysida):
        exodos = tmp_path / f"b{i}.ifc"
        assert anelkystiras_porta.trexe(_ns(eisodos, exodos, **kw)) in (0, 1)  # 1 = εύρημα χώρου, όχι σφάλμα
        an = _porta_json(exodos)
        assert not any("χωρίς γεωμετρία" in e for e in an["evrimata"])
        metriseis.append({s["globalid"]: (s["anoigma_mm"], s["ypsos_mm"], s["xoros"]) for s in an["staseis"]})
        f = ifcopenshell.open(str(exodos))
        portes = f.by_type("IfcDoor")
        assert sorted(d.GlobalId for d in portes) == gids
        fylla = {x.GlobalId for d in portes for x in ifcopenshell.util.element.get_parts(d)}
        assert {x.GlobalId for x in f.by_type("IfcMember")} == fylla  # κανένα ορφανό φύλλο
        for d in portes:
            ps = ifcopenshell.util.element.get_psets(d)[P.PSET]
            assert len(ifcopenshell.util.element.get_parts(d)) == ps["Fylla"]
            assert ps["Typos"] == P.ONOMATA_TYPON[kw["typos"]] and ps["PachosToixou_mm"] == TOIXOS
            assert len(d.IsDecomposedBy) == 1  # μία σχέση πόρτα → φύλλα
        eisodos = exodos
    assert all(m == metriseis[0] for m in metriseis[1:])
    assert len(metriseis[0]) == 3
    assert _freatio(eisodos) == _freatio(ifc_16)


def test_thalamos_sto_apotelesma_kai_vathos(tmp_path: Path) -> None:
    """Η anelkystiras-thalamos πάνω στην έξοδο της πόρτας μετρά το ίδιο φρεάτιο· με θάλαμο στο IFC το βάθος των
    φύλλων ελέγχεται ως τον θάλαμο (μπροστά 30 mm), χωρίς θάλαμο σημείωση «δεν ελέγχθηκε»."""
    from pagonis_bim.entoles import anelkystiras_thalamos
    from test_anelkystiras import _orismata_thalamou

    arxiko = ftiaxe(tmp_path / "f165.ifc", 1.65)
    porta = tmp_path / "porta.ifc"
    anelkystiras_porta.trexe(_ns(arxiko, porta, typos="kentriki", fylla=2))
    assert any("δεν ελέγχθηκε" in s for s in _porta_json(porta)["simeioseis"])
    j0, j1 = tmp_path / "t0.json", tmp_path / "t1.json"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(arxiko, tmp_path / "t0.ifc", "--json", str(j0))) == 0
    thalamos = tmp_path / "t1.ifc"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(porta, thalamos, "--json", str(j1))) == 0
    t0, t1 = (json.loads(j.read_text(encoding="utf-8")) for j in (j0, j1))
    assert _freatio(porta) == _freatio(arxiko)
    assert (t1["typos"], t1["thesi"], t1["evrimata"]) == (t0["typos"], t0["thesi"], t0["evrimata"])
    # θάλαμος μέσα στο φρεάτιο, 30 mm από την παρειά του τοίχου της θύρας (όπως η anelkystiras-thalamos)
    from test_anelkystiras import _kouti

    f = ifcopenshell.open(str(porta))
    ctx = next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body")
    _kouti(f, ctx, "IfcBuildingElementProxy", "Θάλαμος · τοίχωμα", (0.03, 0.25, -0.9, 1.33, 1.25, 9.0))
    me_thalamo = tmp_path / "me_thalamo.ifc"
    f.write(str(me_thalamo))
    # κεντρική 2: θέλει 30 + 10 = 40 mm, ο θάλαμος απέχει 30 mm ⇒ εύρημα βάθους σε κάθε στάση
    exodos = tmp_path / "p2.ifc"
    assert anelkystiras_porta.trexe(_ns(me_thalamo, exodos, typos="kentriki", fylla=2)) == 1
    an = _porta_json(exodos)
    assert an["simeioseis"] == []
    assert {s["orofos"]: s["vathos_mm"] for s in an["staseis"]}["01"] == {"thelei": 40.0, "ews_thalamo": 30.0}
    assert sum("βάθος 40 mm, ως τον θάλαμο υπάρχουν 30 mm" in e for e in an["evrimata"]) == 3
    # η ανοιγόμενη δεν θέλει βάθος μέσα στο φρεάτιο
    anelkystiras_porta.trexe(_ns(exodos, tmp_path / "p3.ifc", typos="anoigomeni", fora="dexia"))
    assert not any("βάθος" in e for e in _porta_json(tmp_path / "p3.ifc")["evrimata"])


def test_thyra_xoris_geometria_evrima(ifc_16: Path, tmp_path: Path) -> None:
    """Θύρα χωρίς σώμα, θέση πόρτας ή μέρη ανάμεσα σε άλλες: εύρημα με όροφο και όνομα, όχι σιωπηλή παράλειψη."""
    f = ifcopenshell.open(str(ifc_16))
    (d,) = [x for x in f.by_type("IfcDoor") if x.Name.endswith("_1")]
    for rep in list(d.Representation.Representations):
        ifcopenshell.api.geometry.unassign_representation(f, product=d, representation=rep)
    eisodos = tmp_path / "xoris.ifc"
    f.write(str(eisodos))
    exodos = tmp_path / "x.ifc"
    assert anelkystiras_porta.trexe(_ns(eisodos, exodos, typos="kentriki", fylla=4)) == 1
    an = _porta_json(exodos)
    assert [s["orofos"] for s in an["staseis"]] == ["00", "02"]
    assert an["evrimata"][0].startswith("01 (ΑΝΕΛΚΥΣΤΗΡΑΣ_ΠΟΡΤΑ_1): θύρα χωρίς γεωμετρία")
    pa = parametroi()
    from pagonis_bim.anelkystiras.freatio import metrisi

    fr = metrisi(ifcopenshell.open(str(eisodos)), pa["prothemata_freatiou"], pa["prothema_portas"], 150.0)
    assert len(fr.staseis) == 2 and any("ΑΝΕΛΚΥΣΤΗΡΑΣ_ΠΟΡΤΑ_1): θύρα χωρίς γεωμετρία" in s for s in fr.simeioseis)


def test_idia_eisodos_idia_globalid_meta_tin_alysida(ifc_16: Path, tmp_path: Path) -> None:
    """Δεύτερη εκτέλεση πάνω σε έξοδο: ίδια είσοδος δύο φορές ⇒ ίδια GlobalId (και της IfcRelAggregates)."""
    proti = tmp_path / "a.ifc"
    anelkystiras_porta.trexe(_ns(ifc_16, proti))
    gid = []
    for onoma in ("b.ifc", "c.ifc"):
        anelkystiras_porta.trexe(_ns(proti, tmp_path / onoma, typos="kentriki", fylla=4))
        gid.append(sorted(x.GlobalId for x in ifcopenshell.open(str(tmp_path / onoma)).by_type("IfcRoot")))
    assert gid[0] == gid[1] and len(set(gid[0])) == len(gid[0])
