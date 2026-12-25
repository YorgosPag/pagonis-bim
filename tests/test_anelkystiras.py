"""ΑΝΕΛ-01 (#348): κατάλογος KLEEMANN, μέτρηση φρεατίου σε συνθετικό IFC, επιλογή τύπου (χωρίς αρχείο μοντέλου)."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.element
import ifcopenshell.util.placement
import numpy as np
import pytest

from pagonis_bim.anelkystiras.epilogi import epilogi, prosoxi
from pagonis_bim.anelkystiras.freatio import Freatio, Stasi, metrisi
from pagonis_bim.anelkystiras.katalogos import en81_70_typos, epikyrosi, fortose, parametroi, typoi
from pagonis_bim.entoles import anelkystiras_freatio

ANAFORA = "kleemann.city300.450.1000x1300.d800.f1450x1650"


def _kouti(f: Any, ctx: Any, cls: str, onoma: str, b: tuple[float, ...], orofos: Any = None) -> Any:
    x0, y0, z0, x1, y1, z1 = b
    e = ifcopenshell.api.root.create_entity(f, ifc_class=cls, name=onoma)
    rep = ifcopenshell.api.geometry.add_wall_representation(
        f, context=ctx, length=x1 - x0, height=z1 - z0, thickness=y1 - y0
    )
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    m = np.eye(4)
    m[0, 3], m[1, 3], m[2, 3] = x0, y0, z0
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
    if orofos is not None:
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
    return e


def _fyllo(f: Any, ctx: Any, porta: Any, metatopisi_y: float) -> None:
    """Δεύτερο φύλλο: αντίγραφο της στερεάς του πρώτου, μετατοπισμένο κατά `metatopisi_y` (m) στο Y."""
    stereo = porta.Representation.Representations[0].Items[0]
    deftero = ifcopenshell.util.element.copy_deep(f, stereo)
    deftero.Position = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, metatopisi_y * 1000.0, 0.0)))
    porta.Representation.Representations[0].Items = (*porta.Representation.Representations[0].Items, deftero)


def ftiaxe(
    diadromi: Path,
    vathos: float = 1.6,
    esoxi: float = 0.0,
    pit_z: float = -1.0,
    plaka: bool = True,
    anoixti_02: bool = False,
) -> Path:
    """Φρεάτιο καθαρό 1,5 (Y) × `vathos` (X), τοίχοι 0,2· θύρες στη δυτική πλευρά (−X), πλάτος 1,0, ύψος 2,15·
    στάσεις 0,1 / 3,1 / 6,1 (όροφοι 0 / 3 / 6, RF 9) με πλάκα πλατύσκαλου· τοιχείο πλατύσκαλου με το πρόθεμα του
    φρεατίου (το κέντρο του κουτιού πέφτει στον τοίχο της θύρας)· δάπεδο pit στο `pit_z` (−1,0)· πλάκα φρεατίου 9,7–10,0
    (`plaka=False`: χωρίς πλάκα ⇒ δεν μετριέται headroom)· `anoixti_02`: ο απέναντι τοίχος λείπει στη στάση 02."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="AN")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofoi = []
    for onoma, z in (("00", 0.0), ("01", 3.0), ("02", 6.0), ("RF", 9.0)):
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.Elevation = z * 1000.0  # η μονάδα του αρχείου είναι mm
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi.append(o)
    X = vathos
    pano = 10.0
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΟΣ_Α", (X, -0.2, -1.0, X + 0.2, 1.7, 6.0 if anoixti_02 else pano))
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΟΣ_Β", (-0.2, 1.5, -1.0, X, 1.7, pano))
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΟΣ_Ν", (-0.2, -0.2, -1.0, X, 0.0, pano))
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΟΣ_Δ1", (-0.2, 0.0, -1.0, 0.0, 0.25, pano))
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΟΣ_Δ2", (-0.2, 1.25, -1.0, 0.0, 1.5, pano))
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΟΣ_Δ0", (-0.2, 0.25, -1.0, 0.0, 1.25, 0.1))
    # τοιχείο του πλατύσκαλου με το ίδιο πρόθεμα: το κέντρο του κουτιού πέφτει πάνω στον τοίχο της θύρας (όπως στο έργο)
    _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΤΟΙΧΕΙΟ_Π", (-2.0 - X, -0.2, -1.0, -0.2, 0.0, pano))
    for i, (o, s) in enumerate(zip(orofoi[:3], (0.1, 3.1, 6.1), strict=True)):
        # θύρα 2 φύλλων με αρμό 2 mm στη μέση (όπως στο έργο): η ακτίνα στον άξονά της περνά από το άνοιγμα
        porta = _kouti(f, ctx, "IfcDoor", f"ΑΝΕΛΚΥΣΤΗΡΑΣ_ΠΟΡΤΑ_{i}", (-0.15, 0.25, s, -0.05, 0.749, s + 2.15), o)
        _fyllo(f, ctx, porta, 0.501)
        # η τελευταία χωρίς OverallWidth (όπως στο έργο): πλάτος από τη γεωμετρία
        porta.OverallWidth, porta.OverallHeight = (1000.0, 2150.0) if i < 2 else (None, None)
        _kouti(f, ctx, "IfcWall", f"ΑΝΕΛΚΥΣΤΗΡΑΣ_ΠΡΕΚΙ_{i}", (-0.2, 0.25, s + 2.15, 0.0, 1.25, s + 3.0))
        _kouti(f, ctx, "IfcSlab", f"ΠΛΑΚΑ_ΠΛΑΤΥΣΚΑΛΟΥ_{i}", (-2.0 - X, -0.2, s - 0.3, -0.2, 1.7, s))
    if esoxi:  # εσοχή `esoxi` (m) στον απέναντι τοίχο μόνο στο ύψος της στάσης 01: το D αλλάζει ανά στάση (#440)
        _kouti(f, ctx, "IfcWall", "ΑΝΕΛΚΥΣΤΗΡΑΣ_ΕΣΟΧΗ", (X - esoxi, 0.0, 3.5, X, 1.5, 6.0))
    _kouti(f, ctx, "IfcSlab", "ΠΙΤ", (-0.2, -0.2, pit_z - 0.3, X + 0.2, 1.7, pit_z))
    if plaka:
        _kouti(f, ctx, "IfcSlab", "ΠΛΑΚΑ_ΦΡΕΑΤΙΟΥ", (-0.2, -0.2, 9.7, X + 0.2, 1.7, pano))
    f.write(str(diadromi))
    return diadromi


@pytest.fixture(scope="module")
def ifc_16(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe(tmp_path_factory.mktemp("an") / "f16.ifc", 1.6)


@pytest.fixture(scope="module")
def ifc_165(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return ftiaxe(tmp_path_factory.mktemp("an") / "f165.ifc", 1.65)


def _metrisi(p: Path) -> Freatio:
    pa = parametroi()
    return metrisi(ifcopenshell.open(str(p)), pa["prothemata_freatiou"], pa["prothema_portas"], 150.0)


# --- κατάλογος -----------------------------------------------------------------------------------------------------


def test_katalogos_kleemann_egkyros() -> None:
    d = fortose()
    assert d["kataskevastis"] == "KLEEMANN"
    assert {t["oikogeneia"] for t in d["typoi"]} == {"city300", "city100"}
    assert any(t["id"] == ANAFORA for t in d["typoi"])


def test_typos_xoris_pigi_aporriptetai() -> None:
    d = copy.deepcopy(fortose())
    del d["typoi"][0]["pigi"]
    assert any("pigi" in e for e in epikyrosi(d))


def test_agnosti_pigi_diplo_id_kai_porta() -> None:
    d = copy.deepcopy(fortose())
    d["typoi"][0]["pigi"] = "den_yparxei"
    d["typoi"][1]["id"] = d["typoi"][2]["id"]
    d["typoi"][3]["porta"]["typos"] = "4P-Central"
    d["oikogeneies"]["city100"]["pigi"] = "oute_auti"
    d["typoi"][4]["oikogeneia"] = "agnosti"
    lathi = "\n".join(epikyrosi(d))
    for k in ("den_yparxei", "διπλό id", "4P-Central", "oute_auti", "agnosti"):
        assert k in lathi


def test_fortose_akyro_arxeio(tmp_path: Path) -> None:
    p = tmp_path / "k.json"
    p.write_text(json.dumps({"schema": "anelkystiras-katalogos/1"}), encoding="utf-8")
    with pytest.raises(ValueError, match="άκυρος κατάλογος"):
        fortose(p)


@pytest.mark.parametrize(
    ("w", "d", "porta", "anamenomeno"),
    [(1000, 1250, 800, None), (1000, 1300, 800, 1), (1100, 1400, 850, 1), (1100, 1400, 900, 2), (1400, 1600, 1000, 4)],
)
def test_en81_70(w: int, d: int, porta: int, anamenomeno: int | None) -> None:
    assert en81_70_typos(w, d, porta) == anamenomeno


def test_typoi_ana_taxytita() -> None:
    d = fortose()
    assert all(t.pit_min == 1030 for t in typoi(d, 1.6, 2100))
    assert {t.oikogeneia for t in typoi(d, 1.6, 2100)} == {"City 300"}
    assert typoi(d, 1.0, 2300) and all(t.oikogeneia == "City 300" for t in typoi(d, 1.0, 2300))


# --- μέτρηση και επιλογή --------------------------------------------------------------------------------------------


def test_metrisi_synthetikou(ifc_16: Path) -> None:
    fr = _metrisi(ifc_16)
    assert fr.pleura_portas == "-X"
    assert fr.W_mm == pytest.approx(1500, abs=1)
    assert fr.D_mm == pytest.approx(1600, abs=1)
    assert [s.stathmi_mm for s in fr.staseis] == pytest.approx([100, 3100, 6100], abs=1)
    assert [s.orofos for s in fr.staseis] == ["00", "01", "02"]
    assert [s.platos_portas_mm for s in fr.staseis] == pytest.approx([1000, 1000, 1000])
    assert fr.diadromi_mm == pytest.approx(6000, abs=1)
    assert fr.pit_mm == pytest.approx(1100, abs=1)
    assert fr.headroom_mm == pytest.approx(3600, abs=1)
    assert fr.headroom_stoixeio == "ΠΛΑΚΑ_ΦΡΕΑΤΙΟΥ"
    assert fr.apolixi_mm == pytest.approx(1000, abs=1)
    assert fr.orofos_apolixis == "RF"


def test_epilogi_kanenas_en81_xora(ifc_16: Path) -> None:
    """1500×1600: χωρούν μικροί τύποι, κανένας EN 81-70 ⇒ καμία προεπιλογή· στον τύπο αναφοράς λείπουν 50 mm D."""
    ap = epilogi(_metrisi(ifc_16), typoi(fortose(), 1.0, 2100), ANAFORA, 3800)
    assert ap.xorane and ap.proepilogi is None
    assert ap.anafora["leipoun_mm"] == {"D": pytest.approx(50, abs=1)}
    assert any("χωρίς EN 81-70" in e for e in ap.evrimata)


@pytest.mark.parametrize(("esoxi", "evrima"), [(0.0, False), (0.04, False), (0.06, True)])
def test_anoxi_D_ana_stasi(tmp_path: Path, esoxi: float, evrima: bool) -> None:
    """#440 (β): το D μετριέται ανά στάση· διαφορά πάνω από `anoxi_D_mm` (50) ⇒ εύρημα προσοχής, που δεν αλλάζει
    την επιλογή (ίδιοι τύποι χωρούν με και χωρίς τον έλεγχο)."""
    fr = _metrisi(ftiaxe(tmp_path / "e.ifc", 1.65, esoxi))
    assert fr.D_ana_stasi_mm == pytest.approx([1650, 1650 - esoxi * 1000, 1650], abs=1)
    pa = parametroi()
    assert pa["anoxi_D_mm"] == 50
    ts = typoi(fortose(), 1.0, 2100)
    me = epilogi(fr, ts, ANAFORA, 3800, None, pa["anoxi_D_mm"])
    xoris = epilogi(fr, ts, ANAFORA, 3800)
    assert any("ανοχή" in e for e in me.evrimata) is evrima
    assert (me.xorane, me.proepilogi) == (xoris.xorane, xoris.proepilogi)


@pytest.mark.parametrize(("pit", "evrima"), [(None, False), (899.0, True), (900.0, False), (1100.0, False)])
def test_pit_min_prosoxi(pit: float | None, evrima: bool) -> None:
    """#440 (α): pit κάτω από `pit_min_mm` (900, χωρίς πηγή) ⇒ εύρημα προσοχής, όχι σφάλμα· χωρίς pit το εύρημα
    είναι ήδη το «λείπουν mm (pit)» ανά τύπο."""
    pa = parametroi()
    assert pa["pit_min_mm"] == 900
    ev = prosoxi(_freatio(pit_mm=pit), pa["pit_min_mm"], pa["anoxi_D_mm"])
    assert any("pit_min_mm" in e for e in ev) is evrima
    assert prosoxi(_freatio(pit_mm=pit), None, None) == []


def _staseis(*orofoi: str) -> list[Stasi]:
    return [Stasi(o, 0.0, "Π", 1000.0) for o in orofoi]


@pytest.mark.parametrize(("d", "evrima"), [(1600.0, False), (1599.9, True)])
def test_anoxi_D_orio(d: float, evrima: bool) -> None:
    """Ακριβώς 50 mm είναι μέσα στην ανοχή· ένα δέκατο παραπάνω βγάζει εύρημα, με το δέκατο στο μήνυμα."""
    ev = prosoxi(_freatio(staseis=_staseis("00", "01"), D_ana_stasi_mm=[1650.0, d]), None, 50.0)
    assert len(ev) == int(evrima)
    assert not evrima or "50.1 mm" in ev[0]


def test_anoxi_D_orio_xoris_sfalma_dekadikon() -> None:
    """Διαφορά ίση με την ανοχή στο δέκατο: η αφαίρεση δίνει 50,1000…01 και δεν πρέπει να βγάλει εύρημα."""
    assert 1600.2 - 1550.1 > 50.1
    fr = _freatio(staseis=_staseis("00", "01"), D_ana_stasi_mm=[1600.2, 1550.1])
    assert prosoxi(fr, None, 50.1) == []


def test_D_kai_staseis_idio_plithos() -> None:
    """Λίστα D που δεν αντιστοιχεί στις στάσεις είναι σφάλμα, όχι στάση που χάνεται σιωπηλά."""
    with pytest.raises(ValueError, match="zip"):
        prosoxi(_freatio(staseis=_staseis("00", "01"), D_ana_stasi_mm=[1600.0]), None, 50.0)


def test_ametrito_D_se_stasi_grafetai(tmp_path: Path) -> None:
    """Ανοιχτό φρεάτιο σε μία στάση: κρατά τη θέση της στη λίστα (None) και βγαίνει εύρημα που τη λέει."""
    fr = _metrisi(ftiaxe(tmp_path / "a.ifc", 1.65, anoixti_02=True))
    assert fr.D_ana_stasi_mm == [pytest.approx(1650, abs=1), pytest.approx(1650, abs=1), None]
    (ev,) = prosoxi(fr, None, 50.0)
    assert "δεν μετρήθηκε στη στάση 02" in ev
    assert prosoxi(fr, None, None) == []
    # οι μετρημένες στάσεις συγκρίνονται κανονικά· καμία μετρημένη ⇒ μόνο το «δεν μετρήθηκε»
    tris = _staseis("00", "01", "02")
    ev = prosoxi(_freatio(staseis=tris, D_ana_stasi_mm=[1650.0, None, 1500.0]), None, 50.0)
    assert len(ev) == 2 and "στάση 01" in ev[0] and "150.0 mm" in ev[1]
    ev = prosoxi(_freatio(staseis=tris, D_ana_stasi_mm=[None] * 3), None, 50.0)
    assert len(ev) == 1 and "00, 01, 02" in ev[0]


def test_pit_xoris_parametro_idia_eksodos() -> None:
    """Χωρίς `pit_min_mm` η έξοδος είναι ίδια με το ρητό None, και η παράμετρος προσθέτει μόνο το δικό της εύρημα."""
    ts = typoi(fortose(), 1.0, 2100)
    fr = _freatio(pit_mm=500.0)
    xoris = epilogi(fr, ts, ANAFORA, 3800)
    assert xoris == epilogi(fr, ts, ANAFORA, 3800, None, None)
    assert not any("pit_min_mm" in e for e in xoris.evrimata)
    me = epilogi(fr, ts, ANAFORA, 3800, 900.0)
    assert me.evrimata[:-1] == xoris.evrimata and "pit_min_mm" in me.evrimata[-1]
    me.evrimata.pop()
    assert me == xoris


def test_epilogi_proepilogi_megalyteros_en81(ifc_165: Path) -> None:
    ap = epilogi(_metrisi(ifc_165), typoi(fortose(), 1.0, 2100), ANAFORA, 3800)
    assert ap.proepilogi == ANAFORA
    assert ap.anafora["xora"] is True


def _freatio(**kw: Any) -> Freatio:
    b: dict[str, Any] = dict(
        kentro_mm=(0.0, 0.0),
        pleura_portas="-X",
        W_mm=1500.0,
        D_mm=1600.0,
        staseis=[Stasi("00", 100.0, "Π", 1000.0)],
        diadromi_mm=18000.0,
        pit_mm=100.0,
        pit_stoixeio="Π",
        headroom_mm=3600.0,
        headroom_stoixeio="Π",
        apolixi_mm=3800.0,
        orofos_apolixis="RF",
        D_ana_stasi_mm=[1600.0],
    )
    b.update(kw)
    return Freatio(**b)


def test_epilogi_kanenas_xora_pit_kai_apolixi() -> None:
    """Συνθετικό ρηχό pit 100 ⇒ κανένας τύπος· χωρίς pit (όπως στο IFC του έργου) λείπει όλο το pit· στον 1,6 m/s το
    headroom ανεβάζει την απόληξη πάνω από 3,80."""
    ap = epilogi(_freatio(), typoi(fortose(), 1.0, 2100), ANAFORA, 3800)
    assert ap.xorane == [] and ap.proepilogi is None
    assert ap.anafora["leipoun_mm"] == {"D": 50.0, "pit": 800.0}
    assert "δεν τοποθετείται" in ap.evrimata[0]
    ap16 = epilogi(_freatio(pit_mm=None), typoi(fortose(), 1.6, 2100), "δεν.υπαρχει", 3800)
    assert any("δεν υπάρχει" in e for e in ap16.evrimata)
    e = next(x for x in ap16.elegxoi if x["typos"]["id"] == ANAFORA)["leipoun_mm"]
    assert e == {"D": 50.0, "pit": 1030.0}
    ap_h = epilogi(_freatio(headroom_mm=3400.0), typoi(fortose(), 1.6, 2100), ANAFORA, 3800)
    assert ap_h.anafora["leipoun_mm"] == {"D": 50.0, "pit": 930.0, "headroom": 100.0, "apolixi_pano_apo_orio": 100.0}


# --- εντολή ----------------------------------------------------------------------------------------------------------


def _orismata(ifc: Path, json_: Path | None) -> argparse.Namespace:
    import argparse as ap

    sub = ap.ArgumentParser().add_subparsers()
    anelkystiras_freatio.parser(sub)
    p = sub.choices[anelkystiras_freatio.ONOMA]
    return p.parse_args([str(ifc)] + (["--json", str(json_)] if json_ else []))


def test_entoli(ifc_165: Path, ifc_16: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "a.json"
    assert anelkystiras_freatio.trexe(_orismata(ifc_165, out)) == 0
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["epilogi"]["proepilogi"] == ANAFORA and len(d["ifc_sha256"]) == 64
    assert (d["pit_min_mm"], d["anoxi_D_mm"]) == (900, 50)
    assert d["freatio"]["D_ana_stasi_mm"] == pytest.approx([1650] * 3, abs=1)
    out2 = tmp_path / "b.json"
    anelkystiras_freatio.trexe(_orismata(ifc_165, out2))
    assert out.read_bytes() == out2.read_bytes()
    assert anelkystiras_freatio.trexe(_orismata(ifc_16, None)) == 1
    assert "προεπιλογή: —" in capsys.readouterr().out
    assert anelkystiras_freatio.trexe(_orismata(tmp_path / "den.ifc", None)) == 2


# --- γεννήτορας (ΑΝΕΛ-01 φάση 2) -------------------------------------------------------------------------------------
def _orismata_thalamou(ifc: Path, exodos: Path, *extra: str) -> argparse.Namespace:
    import argparse as ap

    from pagonis_bim.entoles import anelkystiras_thalamos

    sub = ap.ArgumentParser().add_subparsers()
    anelkystiras_thalamos.parser(sub)
    return sub.choices[anelkystiras_thalamos.ONOMA].parse_args([str(ifc), str(exodos), *extra])


def test_thalamos_ifc(ifc_165: Path, tmp_path: Path) -> None:
    from pagonis_bim.entoles import anelkystiras_thalamos

    sha0 = ifc_165.read_bytes()
    out, js = tmp_path / "a.ifc", tmp_path / "a.json"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_165, out, "--json", str(js))) == 0
    assert ifc_165.read_bytes() == sha0  # το IFC του έργου δεν αλλάζει
    f: Any = ifcopenshell.open(str(out))
    (lift,) = f.by_type("IfcTransportElement")
    assert lift.PredefinedType == "ELEVATOR"
    typ = ifcopenshell.util.element.get_type(lift)
    assert typ is not None and typ.Name == ANAFORA
    ps = ifcopenshell.util.element.get_psets(lift)["PAG_Anelkystiras"]
    assert ps["TyposId"] == ANAFORA and ps["Thalamos_W_mm"] == 1000 and ps["EN81_70_Typos"] == 1
    assert ps["PleuraPortas"] == "-X" and ps["Staseis"] == 3
    meri: list[Any] = ifcopenshell.util.element.get_parts(lift)
    onomata = {m.Name for m in meri}
    assert {
        "Θάλαμος · πόρτα",
        "Θάλαμος · μπουτονιέρα",
        "Θάλαμος · καθρέφτης",
    } <= onomata
    # οι ράγες είναι nested, όχι μέρη: δεν κινούνται με τον θάλαμο (ΚΙΝ-06)
    assert {m.Name for m in ifcopenshell.util.element.get_components(lift)} == {"Ράγα οδηγός 1", "Ράγα οδηγός 2"}
    assert not any("Ράγα" in str(m.Name) for m in meri)
    assert [m.is_a() for m in meri if "πόρτα" in str(m.Name)] == ["IfcDoor"]
    assert (
        sum(1 for m in meri if ifcopenshell.util.element.get_psets(m)["PAG_Anelkystiras"]["Meros"] == "THALAMOS") >= 8
    )
    assert {o.Name for o in f.by_type("IfcBuildingStorey")} == {"00", "01", "02"}
    d = json.loads(js.read_text(encoding="utf-8"))
    assert d["typos"] == ANAFORA and d["evrimata"] == []
    # ο θάλαμος μένει μέσα στο φρεάτιο (τοίχος θύρας X = 0, ελεύθερο βάθος 1,65): μπροστά 30 mm, βάθος 1300
    assert d["thesi"]["front_mm"] == 30.0 and d["thesi"]["back_mm"] == 1330.0
    # ίδια είσοδος ⇒ ίδια bytes
    out2 = tmp_path / "b.ifc"
    anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_165, out2))
    assert out.read_bytes() == out2.read_bytes()


def test_thalamos_xorou_kai_sfalmata(ifc_16: Path, ifc_165: Path, tmp_path: Path) -> None:
    from pagonis_bim.entoles import anelkystiras_thalamos

    out = tmp_path / "x.ifc"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_16, out)) == 1  # δεν χωρά κανένας EN 81-70
    assert not out.exists()
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_165, out, "--typos", "den.yparxei")) == 2
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_165, ifc_165)) == 2  # ποτέ πάνω στο IFC του έργου
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(tmp_path / "den.ifc", out)) == 2


def test_thalamos_monades_kai_pset_ifc4x3(ifc_165: Path, tmp_path: Path) -> None:
    import ifcopenshell.util.pset

    from pagonis_bim.entoles import anelkystiras_thalamos

    out = tmp_path / "a.ifc"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_165, out)) == 0
    f: Any = ifcopenshell.open(str(out))
    (lift,) = f.by_type("IfcTransportElement")
    (porta,) = [m for m in ifcopenshell.util.element.get_parts(lift) if m.is_a("IfcDoor")]
    assert porta.OverallWidth == pytest.approx(0.8) and porta.OverallHeight == pytest.approx(2.0)  # m, όχι mm
    assert porta.PredefinedType == "DOOR"
    ps = ifcopenshell.util.element.get_psets(lift)
    assert set(ps["Pset_TransportElementElevator"]) - {"id"} == {"ClearWidth", "ClearDepth", "ClearHeight"}
    assert {"CapacityPeople", "CapacityWeight"} <= set(ps["Pset_TransportElementCommon"])
    tmpl = ifcopenshell.util.pset.PsetQto("IFC4X3")
    for onoma in ("Pset_TransportElementCommon", "Pset_TransportElementElevator"):
        pt = tmpl.get_by_name(onoma)
        ord_ = {q.Name: q.PrimaryMeasureType for q in pt.HasPropertyTemplates}
        pset = next(
            r.RelatingPropertyDefinition
            for r in lift.IsDefinedBy
            if r.is_a("IfcRelDefinesByProperties") and r.RelatingPropertyDefinition.Name == onoma
        )
        for pr in pset.HasProperties:
            assert pr.NominalValue.is_a() == ord_[pr.Name]
    assert f.by_type("IfcSite")
    ragez = [m for m in ifcopenshell.util.element.get_components(lift) if m.is_a("IfcMember")]
    assert ragez and all(m.PredefinedType == "USERDEFINED" and m.ObjectType == "GUIDERAIL" for m in ragez)


def test_thalamos_xoris_metrisi_den_grafei_miden_kai_evrimata_xoritikotitas() -> None:
    from pagonis_bim.anelkystiras.thalamos import ftiaxe as ftiaxe_thalamo

    t = typoi(fortose(), 1.0, 2300)[0]
    par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
    par["ypsos_thalamou_mm"] = 2300
    fr = _freatio(
        W_mm=float(t.freatio_w),
        D_mm=float(t.freatio_d),
        pit_mm=None,
        headroom_mm=None,
        staseis=[Stasi("00", 0.0, "Π", 1000.0), Stasi("01", 3000.0, "Π", 1000.0)],
    )
    r = ftiaxe_thalamo(fr, t, par)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    ps = ifcopenshell.util.element.get_psets(lift)["PAG_Anelkystiras"]
    assert "Pit_mm" not in ps and "Headroom_mm" not in ps
    # στενό μέτωπο: η πόρτα δεν χωρά ⇒ εύρημα· στενό πλάγιο κενό ⇒ εύρημα για τη ράγα
    par2 = dict(par, reil_vathos_mm=500)
    r2 = ftiaxe_thalamo(fr, t, par2)
    assert any("ράγα" in e for e in r2.evrimata)


def test_thalamos_porta_den_xorei_kai_anafores_orofon() -> None:
    from pagonis_bim.anelkystiras.thalamos import ftiaxe as ftiaxe_thalamo

    t = typoi(fortose(), 1.0, 2300)[0]
    par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
    par["ypsos_thalamou_mm"] = 2300
    par["thalamos_pachos_toichou_mm"] = 300  # τα πλάγια τοιχώματα τρώνε το μέτωπο
    fr = _freatio(
        W_mm=float(t.freatio_w),
        D_mm=float(t.freatio_d),
        staseis=[Stasi("00", 0.0, "Π", 1000.0), Stasi("01", 3000.0, "Π", 1000.0), Stasi("02", 6000.0, "Π", 1000.0)],
    )
    r = ftiaxe_thalamo(fr, t, par)
    assert any("πόρτα" in e and "δεν χωρά" in e for e in r.evrimata)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    refs = [x for x in r.ifc.by_type("IfcRelReferencedInSpatialStructure") if lift in x.RelatedElements]
    assert {x.RelatingStructure.Name for x in refs} == {"01", "02"}


# --- ΚΙΝ-06 (#435): άρθρωση PRISMATIC με Stops ------------------------------------------------------------------------


def _thalamos_me_staseis(*stathmes_mm: float) -> Any:
    from pagonis_bim.anelkystiras.thalamos import ftiaxe as ftiaxe_thalamo

    t = typoi(fortose(), 1.0, 2300)[0]
    par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
    par["ypsos_thalamou_mm"] = 2300
    fr = _freatio(
        W_mm=float(t.freatio_w),
        D_mm=float(t.freatio_d),
        staseis=[Stasi(f"0{i}", z, "Π", 1000.0) for i, z in enumerate(stathmes_mm)],
    )
    return ftiaxe_thalamo(fr, t, par)


def test_arthrosi_prismatic_me_stops() -> None:
    r = _thalamos_me_staseis(-1500.0, 1500.0, 4500.0)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    # θέση = κέντρο του δαπέδου στην κατώτερη στάση· σώμα = το δάπεδο του θαλάμου (τρίγωνα, ώστε να φτάσει στο 3D)
    m = ifcopenshell.util.placement.get_local_placement(lift.ObjectPlacement)
    assert m[2, 3] == pytest.approx(-1.5)
    (rep_,) = lift.Representation.Representations
    assert rep_.RepresentationType == "Tessellation" and rep_.Items[0].is_a("IfcTriangulatedFaceSet")
    assert min(z for _, _, z in rep_.Items[0].Coordinates.CoordList) == pytest.approx(0.0)
    ps = ifcopenshell.util.element.get_psets(lift)["PAGONIS_Arthrosi"]
    assert ps["JointType"] == "PRISMATIC" and ps["Mode"] == parametroi()["arthrosi_leitourgia"]
    assert ps["DefaultValue"] == 0.0  # ο θάλαμος χτίζεται στην κατώτερη στάση (#440)
    assert ps["AxisDirection"] == [0.0, 0.0, 1.0]
    assert ps["LowerLimit"] == 0.0 and ps["UpperLimit"] == pytest.approx(6.0)
    assert ps["Stops"] == pytest.approx([-1.5, 1.5, 4.5])
    assert ps["AxisLocation"] == [0.0, 0.0, 0.0]  # τοπικό: η αρχή του ανελκυστήρα
    pset = next(
        x.RelatingPropertyDefinition
        for x in lift.IsDefinedBy
        if x.is_a("IfcRelDefinesByProperties") and x.RelatingPropertyDefinition.Name == "PAGONIS_Arthrosi"
    )
    stops = next(p for p in pset.HasProperties if p.Name == "Stops")
    assert stops.is_a("IfcPropertyListValue") and {v.is_a() for v in stops.ListValues} == {"IfcLengthMeasure"}
    # η συνθετική μέτρηση έχει μικρό pit / headroom: μόνο ευρήματα ορίων, κανένα άλλο
    assert all(e.startswith(("pit:", "headroom:")) for e in r.evrimata)


def test_arthrosi_mia_stathmi_xoris_arthrosi_me_logo() -> None:
    r = _thalamos_me_staseis(0.0)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    assert "PAGONIS_Arthrosi" not in ifcopenshell.util.element.get_psets(lift)
    assert any("μία μόνο στάθμη" in e for e in r.evrimata)
    # δύο στάσεις στην ίδια στάθμη = μία
    r2 = _thalamos_me_staseis(0.0, 0.0)
    (lift2,) = r2.ifc.by_type("IfcTransportElement")
    assert "PAGONIS_Arthrosi" not in ifcopenshell.util.element.get_psets(lift2)


def test_glb_arth_stops_se_kosmo_3d() -> None:
    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc
    from pagonis_bim.glb_klasi.emploutismos import pliroforia

    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    provlimata: list[dict[str, Any]] = []
    (ar,) = arthroseis_ifc(r.ifc, provlimata)[lift.GlobalId]["arth"]
    assert provlimata == []
    assert ar["JointType"] == "PRISMATIC" and ar["AxisDirection"] == [0.0, 1.0, 0.0]  # +Z του IFC = +Y του 3D
    assert ar["Stops"] == [0.0, 3.0, 6.0] and ar["UpperLimit"] == pytest.approx(6.0)
    assert ar["AxisLocation"][1] == pytest.approx(0.0)  # κόσμος: η στάθμη της κατώτερης στάσης
    # γονέας στο GLB: τα μέρη του θαλάμου κινούνται (goneas = ανελκυστήρας), οι ράγες όχι
    kl = pliroforia(r.ifc)
    for m in r.ifc.by_type("IfcProduct"):
        if m.is_a("IfcMember"):
            assert kl[m.GlobalId][2] is None
        elif str(m.Name).startswith("Θάλαμος"):
            assert kl[m.GlobalId][2] == lift.GlobalId


def _apotyxies_ids(ifc: Any, tmp_path: Path) -> dict[str, int]:
    from pagonis_bim.ids import elegxos

    ifc.write(str(tmp_path / "anel.ifc"))
    r = elegxos(tmp_path / "anel.ifc", Path(__file__).resolve().parents[1] / "ids" / "ARTHROSEIS.ids")
    # όλο το ARTHROSEIS.ids: και η πόρτα του θαλάμου (A01), όχι μόνο ο ανελκυστήρας (A07) (#440)
    return {p["onoma"][:3]: p["apotyxies"] for p in r.dedomena["prodiagrafes"] if p["apotyxies"]}


def test_ids_anelkystiras_perna(tmp_path: Path) -> None:
    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    assert _apotyxies_ids(r.ifc, tmp_path) == {}
    (porta,) = r.ifc.by_type("IfcDoor")
    assert porta.OperationType == parametroi()["porta_leitourgia"] == "DOUBLE_DOOR_SLIDING"


@pytest.mark.parametrize("tropos", ["NOTDEFINED", None])
def test_porta_xoris_tropo_kokkinizei_a01(tropos: str | None, tmp_path: Path) -> None:
    """Μετάλλαξη: πόρτα θαλάμου χωρίς τυποποιημένο τρόπο λειτουργίας ⇒ κοκκινίζει το A01 (#440)."""
    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    (porta,) = r.ifc.by_type("IfcDoor")
    porta.OperationType = tropos
    assert _apotyxies_ids(r.ifc, tmp_path) == {"A01": 1}


@pytest.mark.parametrize("tropos", ["USERDEFINED", "NOTDEFINED", "SLIDING"])
def test_porta_leitourgia_akyri_parametros(tropos: str) -> None:
    from pagonis_bim.anelkystiras.thalamos import ftiaxe as ftiaxe_thalamo

    t = typoi(fortose(), 1.0, 2300)[0]
    par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
    par["porta_leitourgia"] = tropos
    fr = _freatio(W_mm=float(t.freatio_w), D_mm=float(t.freatio_d))
    with pytest.raises(ValueError, match="porta_leitourgia"):
        ftiaxe_thalamo(fr, t, par)


def test_porta_leitourgia_parametros_allazei() -> None:
    """ΠΑΡ-01: άλλη τιμή της παραμέτρου ⇒ άλλος τρόπος στο IFC (όχι σταθερά στον κώδικα)."""
    from pagonis_bim.anelkystiras.thalamos import ftiaxe as ftiaxe_thalamo

    t = typoi(fortose(), 1.0, 2300)[0]
    par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
    par["porta_leitourgia"] = "SLIDING_TO_LEFT"
    fr = _freatio(W_mm=float(t.freatio_w), D_mm=float(t.freatio_d))
    (porta,) = ftiaxe_thalamo(fr, t, par).ifc.by_type("IfcDoor")
    assert porta.OperationType == "SLIDING_TO_LEFT"


@pytest.mark.parametrize("pedio", ["Stops", "JointType", "AxisDirection"])
def test_metallaxeis_kokkinizoun(pedio: str, tmp_path: Path) -> None:
    """Μεταλλάξεις: χωρίς Stops ⇒ το 3D πέφτει στους ορόφους· χωρίς άξονα ή με άλλη άρθρωση ⇒ δεν είναι ανελκυστήρας για
    το `anelkystiras.js`. Τις πιάνει το IDS (A07) στο ίδιο το αρχείο, όχι το τεστ."""
    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    pset = next(
        x.RelatingPropertyDefinition
        for x in lift.IsDefinedBy
        if x.is_a("IfcRelDefinesByProperties") and x.RelatingPropertyDefinition.Name == "PAGONIS_Arthrosi"
    )
    if pedio == "JointType":
        next(p for p in pset.HasProperties if p.Name == pedio).NominalValue = r.ifc.create_entity(
            "IfcLabel", "REVOLUTE"
        )
    else:
        pset.HasProperties = [p for p in pset.HasProperties if p.Name != pedio]
    assert _apotyxies_ids(r.ifc, tmp_path) == {"A07": 1}


def _pset_arthrosis(lift: Any) -> Any:
    return next(
        x.RelatingPropertyDefinition
        for x in lift.IsDefinedBy
        if x.is_a("IfcRelDefinesByProperties") and x.RelatingPropertyDefinition.Name == "PAGONIS_Arthrosi"
    )


@pytest.mark.parametrize(
    ("pedio", "timi", "minima"),
    [
        ("AxisDirection", [0.0, 1.0, 0.0], "κατακόρυφο"),
        ("AxisDirection", [0.0, 0.0, -1.0], "κατακόρυφο"),
        ("DefaultValue", 0.5, "DefaultValue"),
        ("LowerLimit", 1.0, "LowerLimit"),
        ("UpperLimit", 5.0, "UpperLimit"),
        ("Stops", [0.0, 6.0, 3.0], "αύξουσα"),
        ("JointType", "REVOLUTE", "PRISMATIC"),
    ],
)
def test_elegxos_arthrosis_metallaxeis(pedio: str, timi: Any, minima: str, tmp_path: Path) -> None:
    """Μεταλλάξεις τιμών που το IDS (A07) **δεν** βλέπει, γιατί το IDS 1.0 δεν ελέγχει τιμές λίστας (π.χ. άξονας
    (0, 1, 0) = οριζόντια ολίσθηση): τις πιάνει ο `elegxos_arthrosis` (#440)."""
    from pagonis_bim.anelkystiras.thalamos import elegxos_arthrosis

    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    assert elegxos_arthrosis(lift) == []
    p = next(x for x in _pset_arthrosis(lift).HasProperties if x.Name == pedio)
    if p.is_a("IfcPropertyListValue"):
        tp = p.ListValues[0].is_a()
        p.ListValues = [r.ifc.create_entity(tp, float(v)) for v in timi]
    else:
        p.NominalValue = r.ifc.create_entity(p.NominalValue.is_a(), timi)
    lathi = elegxos_arthrosis(lift)
    assert len(lathi) == 1 and minima in lathi[0]
    if pedio == "AxisDirection":  # το όριο του IDS, γραμμένο στην περιγραφή του A07
        assert _apotyxies_ids(r.ifc, tmp_path) == {}


def test_elegxos_arthrosis_xoris_pset() -> None:
    from pagonis_bim.anelkystiras.thalamos import elegxos_arthrosis

    r = _thalamos_me_staseis(0.0)  # κρατάμε το αρχείο ζωντανό όσο ζει το στοιχείο
    (lift,) = r.ifc.by_type("IfcTransportElement")
    assert elegxos_arthrosis(lift) == ["χωρίς PAGONIS_Arthrosi"]


@pytest.mark.parametrize("keni", [True, False])
def test_upper_limit_leipei_katharo_minima(keni: bool) -> None:
    """Ιδιότητα χωρίς τιμή ή χωρίς ιδιότητα: ένα καθαρό μήνυμα, όχι TypeError."""
    from pagonis_bim.anelkystiras.thalamos import elegxos_arthrosis

    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    pset = _pset_arthrosis(lift)
    if keni:
        next(x for x in pset.HasProperties if x.Name == "UpperLimit").NominalValue = None
    else:
        pset.HasProperties = [x for x in pset.HasProperties if x.Name != "UpperLimit"]
    (lathos,) = elegxos_arthrosis(lift)
    assert "λείπει το UpperLimit" in lathos and "6.0" in lathos


def test_lathos_arthrosi_ftanei_sta_evrimata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Λάθος άρθρωση θαλάμου στο IFC που βγήκε ⇒ εύρημα του αποτελέσματος, όχι μόνο της συνάρτησης ελέγχου."""
    from pagonis_bim.anelkystiras import thalamos

    assert not any("PAGONIS_Arthrosi" in e for e in _thalamos_me_staseis(0.0, 3000.0).evrimata)
    sosti = thalamos._arthrosi

    def lathos(f: Any, lift: Any, staseis_m: list[float], leitourgia: str) -> None:
        sosti(f, lift, staseis_m, leitourgia)
        p = next(x for x in _pset_arthrosis(lift).HasProperties if x.Name == "DefaultValue")
        p.NominalValue = f.create_entity(p.NominalValue.is_a(), 0.5)

    monkeypatch.setattr(thalamos, "_arthrosi", lathos)
    assert any("DefaultValue 0.5" in e for e in _thalamos_me_staseis(0.0, 3000.0).evrimata)


def test_lathos_porta_thalamou_ftanei_sta_evrimata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Η πόρτα του θαλάμου ελέγχεται όπως γράφτηκε στο IFC· λάθος τρόπος λειτουργίας ⇒ εύρημα του αποτελέσματος."""
    from pagonis_bim.anelkystiras import thalamos

    assert not any("πόρτα θαλάμου" in e for e in _thalamos_me_staseis(0.0, 3000.0).evrimata)
    sosti = thalamos.elegxos_portas

    def lathos(porta: Any, tropoi: set[str]) -> list[str]:
        assert porta.OperationType == "DOUBLE_DOOR_SLIDING"
        porta.OperationType = "NOTDEFINED"
        return sosti(porta, tropoi)

    monkeypatch.setattr(thalamos, "elegxos_portas", lathos)
    assert any("πόρτα θαλάμου: OperationType 'NOTDEFINED'" in e for e in _thalamos_me_staseis(0.0, 3000.0).evrimata)


def test_staseis_xoris_seira_idio_apotelesma() -> None:
    import ifcopenshell.util.placement

    a = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    b = _thalamos_me_staseis(6000.0, 0.0, 3000.0)
    for r in (a, b):
        (lift,) = r.ifc.by_type("IfcTransportElement")
        assert ifcopenshell.util.element.get_psets(lift)["PAGONIS_Arthrosi"]["Stops"] == pytest.approx([0.0, 3.0, 6.0])
        assert ifcopenshell.util.placement.get_local_placement(lift.ObjectPlacement)[2, 3] == pytest.approx(0.0)
        refs = [x for x in r.ifc.by_type("IfcRelContainedInSpatialStructure") if lift in x.RelatedElements]
        assert [x.RelatingStructure.Elevation for x in refs] == [0.0]
    assert sorted(o.Elevation for o in a.ifc.by_type("IfcBuildingStorey")) == sorted(
        o.Elevation for o in b.ifc.by_type("IfcBuildingStorey")
    )


def test_freatio_xoris_staseis() -> None:
    from pagonis_bim.anelkystiras.thalamos import ftiaxe as ftiaxe_thalamo

    t = typoi(fortose(), 1.0, 2300)[0]
    par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
    with pytest.raises(ValueError, match="στάσεις"):
        ftiaxe_thalamo(_freatio(staseis=[]), t, par)


def test_arxeio_se_mm_stops_se_metra() -> None:
    """Ίδιος ανελκυστήρας σε αρχείο mm: τα Stops (IfcLengthMeasure) γίνονται 3000 / 6000 στο αρχείο, μέτρα στο 3D."""
    import ifcopenshell.util.unit

    from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc

    r = _thalamos_me_staseis(0.0, 3000.0, 6000.0)
    mm = ifcopenshell.util.unit.convert_file_length_units(r.ifc, "MILLIMETER")
    (lift,) = mm.by_type("IfcTransportElement")
    assert ifcopenshell.util.element.get_psets(lift)["PAGONIS_Arthrosi"]["Stops"] == pytest.approx(
        [0.0, 3000.0, 6000.0]
    )
    (ar,) = arthroseis_ifc(mm)[lift.GlobalId]["arth"]
    assert ar["Stops"] == pytest.approx([0.0, 3.0, 6.0]) and ar["UpperLimit"] == pytest.approx(6.0)


@pytest.mark.parametrize("stathmes", [(0.0, 3000.0, 6000.0), (-1500.0, 1500.0, 4500.0)])
def test_apo_akri_se_akri_ifc_glb_feature(
    stathmes: tuple[float, ...], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Συνθετικό IFC → vendor ifc_se_montelo3d → GLB ορόφων → κλάση / γονέας → άρθρωση: ο ανελκυστήρας είναι feature
    με `arth.Stops` και `bb` (ό,τι ζητά το `anelkystiras.js`), και τα μέρη του θαλάμου έχουν goneas = ανελκυστήρας.
    Και με κατώτερη στάση κάτω από το 0 (υπόγειο, #440): `bb[1]` = `Stops[0]` = −1,5."""
    import importlib.util
    import sys
    import types

    pytest.importorskip("ifcopenshell.geom")
    from pagonis_bim.glb_arthroseis import efarmose
    from pagonis_bim.glb_klasi import emploutise
    from pagonis_bim.glb_orofon import orofoi as pg

    r = _thalamos_me_staseis(*stathmes)
    (lift,) = r.ifc.by_type("IfcTransportElement")
    ifc = tmp_path / "anel.ifc"
    r.ifc.write(str(ifc))

    vendor = Path(__file__).resolve().parents[1] / "vendor" / "claude_bim" / "ifc_se_montelo3d.py"
    spec = importlib.util.spec_from_file_location("ifc_se_montelo3d", vendor)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(sys, "argv", ["ifc_se_montelo3d.py", str(ifc), str(tmp_path / "montelo")])
    mod.main()
    if importlib.util.find_spec("meshoptimizer") is None:
        monkeypatch.setitem(sys.modules, "meshoptimizer", types.ModuleType("meshoptimizer"))
    pg.paragogi(tmp_path / "montelo", tmp_path / "glb", paragogos=pg.fortose_paragogo())
    emploutise(tmp_path / "glb", ifc, tmp_path / "klasi")
    efarmose(tmp_path / "klasi", ifc, tmp_path / "arth")

    (glb,) = sorted((tmp_path / "arth").glob("montelo_3d_*.glb"))
    fts = pg.features(glb.read_bytes())
    (ft,) = [x for x in fts if x["gid"] == lift.GlobalId]
    (ar,) = ft["arth"]
    assert ar["JointType"] == "PRISMATIC" and ar["AxisDirection"] == [0.0, 1.0, 0.0]
    assert ar["Stops"] == pytest.approx([z / 1000.0 for z in stathmes])
    assert ar["LowerLimit"] == 0.0 and ar["UpperLimit"] == pytest.approx(6.0)
    bb = ft["bb"]
    assert len(bb) == 6 and bb[3] > bb[0] and bb[5] > bb[2]
    assert bb[1] == pytest.approx(stathmes[0] / 1000.0, abs=1e-3)  # vasi του anelkystiras.js = κατώτερη στάση
    meri = [x for x in fts if x.get("goneas") == lift.GlobalId]
    assert len(meri) >= 5
    ragez = {m.GlobalId for m in r.ifc.by_type("IfcMember")}
    assert ragez and not any(x.get("goneas") for x in fts if x["gid"] in ragez)


def test_thalamos_orio_pit_headroom_sto_pset(ifc_165: Path, tmp_path: Path) -> None:
    from pagonis_bim.entoles import anelkystiras_thalamos

    out = tmp_path / "a.ifc"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc_165, out)) == 0
    f: Any = ifcopenshell.open(str(out))
    (lift,) = f.by_type("IfcTransportElement")
    ps = ifcopenshell.util.element.get_psets(lift)["PAG_Anelkystiras"]
    assert ps["Pit_Min_mm"] > 0 and ps["Headroom_Min_mm"] > 0 and "EN 81-20/50" in ps["PigiOrion"]


def test_elegxoi_orion_eurimata() -> None:
    from pagonis_bim.anelkystiras.thalamos import PIGI_ORION, elegxoi_orion

    ts = typoi(fortose(), 1.0, 2300)
    t = ts[0]
    ok = elegxoi_orion(_freatio(pit_mm=float(t.pit_min), headroom_mm=float(t.headroom_min)), t)
    assert all(o["ok"] for o in ok) and ok[0]["pigi"] == PIGI_ORION
    kako = elegxoi_orion(_freatio(pit_mm=float(t.pit_min) - 1, headroom_mm=None), t)
    assert [o["ok"] for o in kako] == [False, False] and kako[1]["timi_mm"] is None


def test_thalamos_den_xorai_eurima_pit_pigi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Pit κάτω από το όριο του τύπου ⇒ εύρημα με πηγή, JSON με `orion`, έξοδος 1, κανένα IFC (#462)."""
    from pagonis_bim.anelkystiras.thalamos import PIGI_ORION
    from pagonis_bim.entoles import anelkystiras_thalamos

    ifc = ftiaxe(tmp_path / "pit.ifc", 1.65, pit_z=-0.5)  # pit ≈ 600 mm
    out, js = tmp_path / "x.ifc", tmp_path / "x.json"
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc, out, "--typos", ANAFORA, "--json", str(js))) == 1
    assert not out.exists()
    kimeno = capsys.readouterr().out
    assert "εύρημα: pit: μέτρηση" in kimeno and PIGI_ORION in kimeno
    d = json.loads(js.read_text(encoding="utf-8"))
    assert d["typos"] == ANAFORA and d["exodos_sha256"] is None
    pit = next(o for o in d["orion"] if o["kritirio"] == "pit")
    assert pit["ok"] is False and pit["timi_mm"] < pit["orio_mm"] and pit["pigi"] == PIGI_ORION
    assert any(e.startswith("pit: μέτρηση") and PIGI_ORION in e for e in d["evrimata"])


def test_thalamos_den_xorai_headroom_xoris_metrisi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Χωρίς μέτρηση headroom (καμία πλάκα) ⇒ το μήνυμα λέει ότι λείπει η μέτρηση, όχι «None mm»."""
    from pagonis_bim.anelkystiras.thalamos import PIGI_ORION
    from pagonis_bim.entoles import anelkystiras_thalamos

    ifc = ftiaxe(tmp_path / "xoris_plaka.ifc", 1.65, plaka=False)
    out, js = tmp_path / "x.ifc", tmp_path / "x.json"
    # χωρίς --typos: καμία προεπιλογή ⇒ ο έλεγχος γίνεται για τον τύπο αναφοράς
    assert anelkystiras_thalamos.trexe(_orismata_thalamou(ifc, out, "--json", str(js))) == 1
    assert not out.exists()
    kimeno = capsys.readouterr().out
    assert "headroom: η μέτρηση λείπει" in kimeno and PIGI_ORION in kimeno and "None" not in kimeno
    d = json.loads(js.read_text(encoding="utf-8"))
    assert d["typos"] == ANAFORA
    hr = next(o for o in d["orion"] if o["kritirio"] == "headroom")
    assert hr["ok"] is False and hr["timi_mm"] is None
