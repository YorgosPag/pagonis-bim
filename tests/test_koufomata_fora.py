"""ΚΙΝ-03 (#413) `koufomata-fora`: φορά (+Y) και τρόπος λειτουργίας κουφωμάτων (μόνο συνθετικά IFC στο tmp_path)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.element as uel
import ifcopenshell.util.placement as upl
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.ids import elegxos
from pagonis_bim.koufomata_fora import Rythmiseis, arxeio_anaforas, efarmose, fortose_rythmiseis
from pagonis_bim.koufomata_fora.fora import _stripse
from test_koufomata_apografi import Kouti, Mont

IDS = Path(__file__).resolve().parents[1] / "ids" / "ARTHROSEIS.ids"


def _k(sk: float, *koutia: Kouti) -> list[Kouti]:
    return [tuple(x * sk for x in k) for k in koutia]  # type: ignore[misc]


def _ergo(
    tmp_path: Path,
    *,
    mesa_pros: int = 1,
    xeroulia: int = 1,
    sk: float = 1.0,
    xoroi: bool = True,
    onoma: str = "m.ifc",
    plagio: bool = False,
) -> Path:
    """Τοίχος κατά x, δίφυλλη μπαλκονόπορτα με χερούλια / μεντεσέδες προς `xeroulia`·y, ανακλινόμενο παράθυρο,
    εσωτερική πόρτα (χερούλι προς +y) σε δεύτερο τοίχο. Το σαλόνι είναι προς `mesa_pros`·y. `sk` = μονάδα (1000: mm)."""
    m = Mont()
    if sk != 1.0:
        mon = m.f.by_type("IfcSIUnit")
        for u in mon:
            if u.UnitType == "LENGTHUNIT":
                u.Prefix = "MILLI"
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ", _k(sk, (0, 0, 0, 10, 0.2, 3)))
    if xoroi:
        sal, mpal = (0, 0.2, 0, 10, 5, 0.01), (0, -2, 0, 10, 0, 0.01)
        if mesa_pros < 0:
            sal, mpal = (0, -2, 0, 10, 0, 0.01), (0, 0.2, 0, 10, 5, 0.01)
        m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", _k(sk, sal))
        m.stoixeio("IfcSpace", "ΜΠΑΛΚΟΝΙ", _k(sk, mpal))
        m.stoixeio("IfcSpace", "ΥΠΝΟΔΩΜΑΤΙΟ", _k(sk, (0, 5.2, 0, 10, 9, 0.01)))
    y0, y1 = (0.15, 0.2) if xeroulia > 0 else (0.0, 0.05)
    d = m.stoixeio("IfcDoor", "ΜΠΑΛΚΟΝΟΠΟΡΤΑ", _k(sk, (3.96, 0, 0, 4.0, 0.2, 2.2), (5.5, 0, 0, 5.54, 0.2, 2.2)))
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", _k(sk, (4.0, 0.05, 0, 4.75, 0.15, 2.2)), gonios=d)
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_2", _k(sk, (4.75, 0.05, 0, 5.5, 0.15, 2.2)), gonios=d)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_1", _k(sk, (4.0, y0, 1.8, 4.03, y1, 1.9)), gonios=d)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_2", _k(sk, (5.47, y0, 0.3, 5.5, y1, 0.4)), gonios=d)
    m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ", _k(sk, (4.65, y0, 1.0, 4.7, y1, 1.1)), gonios=d)
    m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ.1", _k(sk, (4.8, y0, 1.0, 4.85, y1, 1.1)), gonios=d)
    m.stoixeio("IfcPlate", "ΤΖΑΜΙ_1", _k(sk, (4.1, 0.09, 0.2, 4.65, 0.11, 2.0)), gonios=d)
    m.stoixeio("IfcPlate", "ΤΖΑΜΙ_2", _k(sk, (4.85, 0.09, 0.2, 5.4, 0.11, 2.0)), gonios=d)
    w = m.stoixeio("IfcWindow", "ΠΑΡΑΘΥΡΟ", _k(sk, (6.96, 0, 1.0, 7.0, 0.2, 2.2), (8.0, 0, 1.0, 8.04, 0.2, 2.2)))
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", _k(sk, (7.0, 0.05, 1.0, 8.0, 0.15, 2.2)), gonios=w)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_Α", _k(sk, (7.1, 0.15, 1.0, 7.15, 0.18, 1.05)), gonios=w)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_Β", _k(sk, (7.85, 0.15, 1.0, 7.9, 0.18, 1.05)), gonios=w)
    if plagio:  # ανοιγόμενο παράθυρο με μεντεσέδες στο άκρο x = 1.0 και χερούλι στο x = 1.9
        w = m.stoixeio("IfcWindow", "ΠΑΡΑΘΥΡΟ_Π", _k(sk, (0.96, 0, 1.0, 1.0, 0.2, 2.2), (2.0, 0, 1.0, 2.04, 0.2, 2.2)))
        m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", _k(sk, (1.0, 0.05, 1.0, 2.0, 0.15, 2.2)), gonios=w)
        m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_Π1", _k(sk, (1.0, y0, 1.2, 1.03, y1, 1.3)), gonios=w)
        m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ_Π2", _k(sk, (1.0, y0, 1.9, 1.03, y1, 2.0)), gonios=w)
        m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ_ΠΑΡ", _k(sk, (1.9, y0, 1.5, 1.95, y1, 1.6)), gonios=w)
    # δεύτερος τοίχος (εσωτερικός, σαλόνι ↔ υπνοδωμάτιο): πόρτα με χερούλι προς +y
    m.stoixeio("IfcWall", "ΤΟΙΧΟΣ_ΕΣΩ", _k(sk, (0, 5.0, 0, 10, 5.2, 3)))
    p = m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΕΣΩ", _k(sk, (1.96, 5.0, 0, 2.0, 5.2, 2.1), (2.84, 5.0, 0, 2.88, 5.2, 2.1)))
    m.stoixeio("IfcMember", "ΦΥΛΛΟ", _k(sk, (2.0, 5.05, 0, 2.84, 5.15, 2.1)), gonios=p)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ", _k(sk, (2.0, 5.15, 1.8, 2.03, 5.18, 1.9)), gonios=p)
    m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ_Π", _k(sk, (2.7, 5.15, 1.0, 2.75, 5.2, 1.1)), gonios=p)
    return m.grapse(tmp_path / onoma)


def _ana_onoma(ap: Any) -> dict[str, dict[str, Any]]:
    return {g["onoma"]: g for g in ap.anafora["koufomata"]}


def _simeia(p: Path) -> dict[str, np.ndarray[Any, Any]]:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    f = ifcopenshell.open(str(p))
    res = {}
    for e in f.by_type("IfcProduct"):
        if e.Representation is not None:
            v = np.array(ifcopenshell.geom.create_shape(s, e).geometry.verts).reshape(-1, 3)
            res[e.GlobalId] = v[np.lexsort(v.T[::-1])]
    return res


def _idio_ston_kosmo(a: Path, b: Path) -> None:
    pa, pb = _simeia(a), _simeia(b)
    assert pa.keys() == pb.keys()
    for k in pa:
        assert np.abs(pa[k] - pb[k]).max() < 1e-6, k


def _y(p: Path, onoma: str) -> np.ndarray[Any, Any]:
    f = ifcopenshell.open(str(p))
    e = next(x for x in f.by_type("IfcProduct") if x.Name == onoma)
    return np.array(upl.get_local_placement(e.ObjectPlacement))[:3, 1]


def test_mpalkonoporta_hdh_mesa(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path)
    ap = efarmose(ifc, tmp_path / "n.ifc")
    g = _ana_onoma(ap)["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]
    assert g["katastasi"] == "grafike" and g["strofi"] is False
    assert g["fora"] == [0.0, 1.0, 0.0]
    assert g["pigi_foras"] == "εξωτερικό (IfcSpace)"
    assert "diafonia" not in g
    assert g["leitourgia"] == "DOUBLE_DOOR_SINGLE_SWING"
    assert [x["thesi"] for x in g["fylla"]] == ["LEFT", "RIGHT"]  # κοιτώντας +y, το αριστερά είναι το −x
    f = ifcopenshell.open(str(tmp_path / "n.ifc"))
    tz = {e.Name: e for e in f.by_type("IfcPlate")}
    ps = uel.get_psets(tz["ΤΖΑΜΙ_1"])["Pset_DoorPanelProperties"]
    assert ps["PanelOperation"] == ["SWINGING"] and ps["PanelPosition"] == ["LEFT"]  # απαρίθμηση ⇒ λίστα
    assert 0.4 < ps["PanelWidth"] < 0.6
    # P_ENUMERATEDVALUE στο πρότυπο IFC 4.3 ⇒ IfcPropertyEnumeratedValue (PSE001), GlobalId σταθερό (uuid5)
    pset = f.by_id(ps["id"])
    tropos = {x.Name: x for x in pset.HasProperties}
    assert tropos["PanelOperation"].is_a("IfcPropertyEnumeratedValue")
    assert tropos["PanelPosition"].is_a("IfcPropertyEnumeratedValue")
    assert tropos["PanelWidth"].is_a("IfcPropertySingleValue")
    efarmose(ifc, tmp_path / "n2.ifc")
    f2 = ifcopenshell.open(str(tmp_path / "n2.ifc"))
    assert f2.by_guid(pset.GlobalId).Name == "Pset_DoorPanelProperties"
    _idio_ston_kosmo(ifc, tmp_path / "n.ifc")


def test_mpalkonoporta_stripsimo(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=-1)
    ap = efarmose(ifc, tmp_path / "n.ifc")
    g = _ana_onoma(ap)["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]
    assert g["strofi"] is True and g["fora"] == [0.0, -1.0, 0.0]
    assert "diafonia" not in g
    assert np.allclose(_y(tmp_path / "n.ifc", "ΜΠΑΛΚΟΝΟΠΟΡΤΑ"), [0, -1, 0])
    assert [x["thesi"] for x in g["fylla"]] == ["RIGHT", "LEFT"]
    _idio_ston_kosmo(ifc, tmp_path / "n.ifc")
    # δεύτερη εκτέλεση: τίποτα να στρίψει, ο τρόπος λειτουργίας υπάρχει ήδη
    ap2 = efarmose(tmp_path / "n.ifc", tmp_path / "n2.ifc")
    g2 = _ana_onoma(ap2)["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]
    assert g2["katastasi"] == "yparxei" and g2["leitourgia"] == "DOUBLE_DOOR_SINGLE_SWING"
    assert ap2.anafora["synopsi"]["strofi"] == 0
    _idio_ston_kosmo(ifc, tmp_path / "n2.ifc")


def test_diafonia_xeroulion(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=1)
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc"))["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]
    assert g["strofi"] is True and "αντίθετη" in g["diafonia"]
    _idio_ston_kosmo(ifc, tmp_path / "n.ifc")


def test_exo_kai_exairesi(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path)
    gid = _ana_onoma(efarmose(ifc, tmp_path / "a.ifc"))["ΠΑΡΑΘΥΡΟ"]["gid"]
    r = Rythmiseis(fora_exoterikon="exo", exaireseis=((gid, "+y"),))
    g = _ana_onoma(efarmose(ifc, tmp_path / "b.ifc", r))
    assert g["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]["fora"] == [0.0, -1.0, 0.0] and g["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]["strofi"] is True
    assert g["ΠΑΡΑΘΥΡΟ"]["pigi_foras"] == "εξαίρεση (+y)" and g["ΠΑΡΑΘΥΡΟ"]["strofi"] is False
    _idio_ston_kosmo(ifc, tmp_path / "b.ifc")


def test_esoteriki_porta_kai_parathyro(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path)
    ap = efarmose(ifc, tmp_path / "n.ifc")
    g = _ana_onoma(ap)
    p = g["ΠΟΡΤΑ_ΕΣΩ"]
    assert p["pigi_foras"] == "εσωτερικό (γεωμετρία)" and p["fora"] == [0.0, 1.0, 0.0]
    assert p["leitourgia"] in ("SINGLE_SWING_LEFT", "SINGLE_SWING_RIGHT")
    w = g["ΠΑΡΑΘΥΡΟ"]
    assert w["leitourgia"] == "SINGLE_PANEL"
    f = ifcopenshell.open(str(tmp_path / "n.ifc"))
    par = f.by_type("IfcWindow")[0]
    assert par.PartitioningType == "SINGLE_PANEL"
    ps = uel.get_psets(par)["Pset_WindowPanelProperties"]
    assert ps == {**ps, "OperationType": ["BOTTOMHUNG"], "PanelPosition": ["MIDDLE"]}
    # το IDS ARTHROSEIS: A01 (OperationType πόρτας) και A02 (PartitioningType παραθύρου) περνούν
    r = elegxos(tmp_path / "n.ifc", IDS)
    apot = {x["onoma"][:3]: x["apotyxies"] for x in r.dedomena["prodiagrafes"]}
    assert apot.get("A01", 0) == 0 and apot.get("A02", 0) == 0
    r0 = elegxos(ifc, IDS)
    assert {x["onoma"][:3]: x["apotyxies"] for x in r0.dedomena["prodiagrafes"]}["A01"] > 0


def test_xoris_endeixi(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path, xoroi=False)
    ap = efarmose(ifc, tmp_path / "n.ifc")
    g = _ana_onoma(ap)
    assert g["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]["katastasi"] == "paraleipsi"
    assert "δεν είναι γνωστό" in g["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]["logos"]
    assert ap.anafora["synopsi"]["grafike"] == 0
    f = ifcopenshell.open(str(tmp_path / "n.ifc"))
    assert all(d.OperationType is None for d in f.by_type("IfcDoor"))


def test_yparxei_leitourgia(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=-1)
    f = ifcopenshell.open(str(ifc))
    next(d for d in f.by_type("IfcDoor") if d.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ").OperationType = "DOUBLE_DOOR_SINGLE_SWING"
    f.write(str(ifc))
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc"))["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]
    assert g["katastasi"] == "yparxei"
    assert np.allclose(_y(tmp_path / "n.ifc", "ΜΠΑΛΚΟΝΟΠΟΡΤΑ"), [0, 1, 0])


def test_monada_mm(tmp_path: Path) -> None:
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=-1, sk=1000.0)
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc"))
    assert g["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]["strofi"] is True
    _idio_ston_kosmo(ifc, tmp_path / "n.ifc")
    f = ifcopenshell.open(str(tmp_path / "n.ifc"))
    d = next(x for x in f.by_type("IfcDoor") if x.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ")
    assert np.allclose(np.array(upl.get_local_placement(d.ObjectPlacement))[:2, 3], [9500.0, 200.0])


def _toixos_y(tmp_path: Path, mesa: int, sk: float = 1.0) -> Path:
    """Τοίχος κατά y, πόρτα και μέρη με πλαίσια παράλληλα στους άξονες (+Y κατά μήκος του τοίχου), σαλόνι προς
    `mesa`·x, μεντεσέδες στο y = 2.0 και χερούλι από τη μέσα πλευρά."""
    m = Mont()
    if sk != 1.0:
        for u in m.f.by_type("IfcSIUnit"):
            if u.UnitType == "LENGTHUNIT":
                u.Prefix = "MILLI"
    m.stoixeio("IfcWall", "Τ", _k(sk, (0, 0, 0, 0.2, 10, 3)))
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", _k(sk, (0.2, 0, 0, 5, 10, 0.01) if mesa > 0 else (-5, 0, 0, 0, 10, 0.01)))
    x0, x1 = (0.15, 0.18) if mesa > 0 else (0.02, 0.05)
    d = m.stoixeio("IfcDoor", "ΠΟΡΤΑ", _k(sk, (0, 1.96, 0, 0.2, 2.0, 2.1), (0, 2.84, 0, 0.2, 2.88, 2.1)))
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", _k(sk, (0.05, 2.0, 0, 0.15, 2.84, 2.1)), gonios=d)
    m.stoixeio("IfcDiscreteAccessory", "ΜΕΝΤΕΣΕΣ", _k(sk, (x0, 2.0, 1.8, x1, 2.03, 1.9)), gonios=d)
    m.stoixeio("IfcDiscreteAccessory", "ΧΕΡΟΥΛΙ", _k(sk, (x0, 2.7, 1.0, x1, 2.75, 1.1)), gonios=d)
    return m.grapse(tmp_path / "m.ifc")


@pytest.mark.parametrize("sk", [1.0, 1000.0])
@pytest.mark.parametrize(
    ("mesa", "moires", "leitourgia"), [(1, 270, "SINGLE_SWING_RIGHT"), (-1, 90, "SINGLE_SWING_LEFT")]
)
def test_toixos_90_moires(tmp_path: Path, mesa: int, moires: int, leitourgia: str, sk: float) -> None:
    """+Y παράλληλο στον τοίχο: στροφή 90° / 270° ως τη φορά, χωρίς να κινηθεί τίποτα στον κόσμο. Κοιτώντας προς +x
    οι μεντεσέδες (μικρό y) είναι δεξιά, προς −x αριστερά."""
    ifc = _toixos_y(tmp_path, mesa, sk)
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc"))["ΠΟΡΤΑ"]
    assert g["katastasi"] == "grafike" and g["strofi"] is True and g["strofi_moires"] == moires
    assert g["fora"] == [float(mesa), 0.0, 0.0] and "diafonia" not in g
    assert g["leitourgia"] == leitourgia
    assert np.allclose(_y(tmp_path / "n.ifc", "ΠΟΡΤΑ"), [mesa, 0, 0])
    _idio_ston_kosmo(ifc, tmp_path / "n.ifc")
    # το πλάτος του κουφώματος είναι πια κατά το τοπικό X, και η ελάχιστη τοπική γωνία έμεινε η ίδια
    f = ifcopenshell.open(str(tmp_path / "n.ifc"))
    v = np.array(ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), f.by_type("IfcDoor")[0]).geometry.verts)
    v = v.reshape(-1, 3)
    assert np.allclose(np.ptp(v, axis=0), [0.92, 0.2, 2.1]) and np.allclose(v.min(axis=0), [0, 1.96, 0])


def test_toixos_90_exairesi_y(tmp_path: Path) -> None:
    """Εξαίρεση +y όταν το +Y είναι παράλληλο στον τοίχο: δεν ορίζει φορά, παράλειψη με λόγο."""
    ifc = _toixos_y(tmp_path, 1)
    gid = ifcopenshell.open(str(ifc)).by_type("IfcDoor")[0].GlobalId
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc", Rythmiseis(exaireseis=((gid, "+y"),))))["ΠΟΡΤΑ"]
    assert g["katastasi"] == "paraleipsi" and "mesa / exo" in g["logos"]
    g = _ana_onoma(efarmose(ifc, tmp_path / "n2.ifc", Rythmiseis(exaireseis=((gid, "exo"),))))["ΠΟΡΤΑ"]
    assert g["fora"] == [-1.0, 0.0, 0.0]


def test_xoris_fyllo_paraleipetai(tmp_path: Path) -> None:
    """Πόρτα ανελκυστήρα (συρόμενη, χωρίς φύλλα στη γεωμετρία): δεν στρέφεται και δεν παίρνει τρόπο."""
    m = Mont()
    m.stoixeio("IfcWall", "Τ", [(0, 0, 0, 0.2, 10, 3)])
    m.stoixeio("IfcSpace", "ΣΑΛΟΝΙ", [(0.2, 0, 0, 5, 10, 0.01)])
    m.stoixeio("IfcDoor", "ΠΟΡΤΑ_ΑΝΕΛΚΥΣΤΗΡΑ", [(0, 1.96, 0, 0.2, 2.0, 2.1), (0, 2.84, 0, 0.2, 2.88, 2.1)])
    ifc = m.grapse(tmp_path / "m.ifc")
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc"))["ΠΟΡΤΑ_ΑΝΕΛΚΥΣΤΗΡΑ"]
    assert g["katastasi"] == "paraleipsi" and "κανένα φύλλο" in g["logos"]
    assert np.allclose(_y(tmp_path / "n.ifc", "ΠΟΡΤΑ_ΑΝΕΛΚΥΣΤΗΡΑ"), _y(ifc, "ΠΟΡΤΑ_ΑΝΕΛΚΥΣΤΗΡΑ"))
    assert ifcopenshell.open(str(tmp_path / "n.ifc")).by_type("IfcDoor")[0].OperationType is None


def test_loxo_plaisio_paraleipetai(tmp_path: Path) -> None:
    """Πλαίσιο στραμμένο 30° ως προς τον τοίχο (γεωμετρία ακίνητη): ούτε κάθετο ούτε παράλληλο."""
    ifc = _toixos_y(tmp_path, 1)
    f = ifcopenshell.open(str(ifc))
    d = f.by_type("IfcDoor")[0]
    c, s = np.cos(np.pi / 6), np.sin(np.pi / 6)
    t = np.eye(4)
    t[:2, :2] = [[c, -s], [s, c]]
    _stripse(f, d, t)
    f.write(str(tmp_path / "l.ifc"))
    _idio_ston_kosmo(ifc, tmp_path / "l.ifc")
    g = _ana_onoma(efarmose(tmp_path / "l.ifc", tmp_path / "n.ifc"))["ΠΟΡΤΑ"]
    assert g["katastasi"] == "paraleipsi" and "ούτε κάθετο ούτε παράλληλο" in g["logos"]


def test_rythmiseis_kai_exodos(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="fora_exoterikon"):
        Rythmiseis(fora_exoterikon="pantou").elegxos()
    with pytest.raises(ValueError, match="exaireseis"):
        Rythmiseis(exaireseis=(("X", "πλάγια"),)).elegxos()
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"fora_exoterikon": "exo", "exaireseis": {"A": "mesa"}}), encoding="utf-8")
    r = fortose_rythmiseis(p, anoxi_gonias=5.0)
    assert (r.fora_exoterikon, r.exaireseis, r.anoxi_gonias) == ("exo", (("A", "mesa"),), 5.0)
    p.write_text(json.dumps({"agnosto": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="άγνωστα"):
        fortose_rythmiseis(p)
    ifc = _ergo(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        efarmose(ifc, ifc)
    with pytest.raises(ValueError, match="public"):
        efarmose(ifc, tmp_path / "public" / "n.ifc")
    efarmose(ifc, tmp_path / "n.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        efarmose(ifc, tmp_path / "n.ifc")


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=-1)
    exodos = tmp_path / "n.ifc"
    assert main(["koufomata-fora", str(ifc), str(exodos), "--exairesi", "X=exo"]) == 0
    out = capsys.readouterr().out
    assert "στροφή 2" in out  # μπαλκονόπορτα + παράθυρο
    an = json.loads(arxeio_anaforas(exodos).read_text(encoding="utf-8"))
    assert an["rythmiseis"]["exaireseis"] == {"X": "exo"}
    assert main(["koufomata-fora", str(ifc), str(exodos)]) == 2
    assert "υπάρχει ήδη" in capsys.readouterr().err


def test_stripsimo_2d_anaparastasi(tmp_path: Path) -> None:
    """Κάτοψη (Plan / Curve2D): τελεστής 2D στο IfcMappedItem, όχι 3D."""
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=-1)
    f = ifcopenshell.open(str(ifc))
    e = next(x for x in f.by_type("IfcDoor") if x.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ")
    plan = next((c for c in f.by_type("IfcGeometricRepresentationContext") if c.ContextType == "Plan"), None)
    if plan is None:
        plan = f.create_entity(
            "IfcGeometricRepresentationContext",
            ContextType="Plan",
            CoordinateSpaceDimension=2,
            Precision=1e-5,
            WorldCoordinateSystem=f.create_entity(
                "IfcAxis2Placement2D", Location=f.create_entity("IfcCartesianPoint", (0.0, 0.0))
            ),
        )
    grammi = f.create_entity(
        "IfcPolyline",
        Points=[f.create_entity("IfcCartesianPoint", (0.0, 0.0)), f.create_entity("IfcCartesianPoint", (1.0, 0.0))],
    )
    rep2d = f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=plan,
        RepresentationIdentifier="FootPrint",
        RepresentationType="Curve2D",
        Items=[grammi],
    )
    e.Representation.Representations = [*e.Representation.Representations, rep2d]
    f.write(str(ifc))
    ap = efarmose(ifc, tmp_path / "n.ifc")
    assert _ana_onoma(ap)["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]["strofi"] is True
    n = ifcopenshell.open(str(tmp_path / "n.ifc"))
    d = next(x for x in n.by_type("IfcDoor") if x.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ")
    telestes = {r.RepresentationIdentifier: r.Items[0].MappingTarget for r in d.Representation.Representations}
    assert telestes["FootPrint"].is_a("IfcCartesianTransformationOperator2D")
    assert len(telestes["FootPrint"].LocalOrigin.Coordinates) == 2
    assert telestes["Body"].is_a("IfcCartesianTransformationOperator3D")


@pytest.mark.parametrize(("mesa_pros", "xeri"), [(1, "SIDEHUNGRIGHTHAND"), (-1, "SIDEHUNGLEFTHAND")])
def test_xeri_parathyrou_apo_mesa(tmp_path: Path, mesa_pros: int, xeri: str) -> None:
    """Το χέρι του IfcWindowPanelOperationEnum φαίνεται από μέσα: ίδιο είτε το φύλλο ανοίγει μέσα είτε έξω
    (DIN «links» προς τα έξω = SIDEHUNGRIGHTHAND)."""
    ifc = _ergo(tmp_path, plagio=True, mesa_pros=mesa_pros)
    for fe in ("mesa", "exo"):
        g = _ana_onoma(efarmose(ifc, tmp_path / f"{fe}.ifc", Rythmiseis(fora_exoterikon=fe)))["ΠΑΡΑΘΥΡΟ_Π"]
        assert g["fora"] == [0.0, mesa_pros * (1.0 if fe == "mesa" else -1.0), 0.0]
        assert [x["leitourgia"] for x in g["fylla"]] == [xeri]
        f = ifcopenshell.open(str(tmp_path / f"{fe}.ifc"))
        w = next(x for x in f.by_type("IfcWindow") if x.Name == "ΠΑΡΑΘΥΡΟ_Π")
        assert uel.get_psets(w)["Pset_WindowPanelProperties"]["OperationType"] == [xeri]


def test_paidi_xoris_localplacement(tmp_path: Path) -> None:
    """Παιδί του κουφώματος με άλλο IfcObjectPlacement (εδώ IfcGridPlacement, IFC4X3): δεν στρέφεται, γράφεται."""
    ifc = _ergo(tmp_path, mesa_pros=-1, xeroulia=-1)
    f = ifcopenshell.open(str(ifc))
    d = next(x for x in f.by_type("IfcDoor") if x.Name == "ΜΠΑΛΚΟΝΟΠΟΡΤΑ")
    gp = f.create_entity("IfcGridPlacement", PlacementRelTo=d.ObjectPlacement)
    paidi = f.create_entity(
        "IfcDiscreteAccessory", GlobalId=ifcopenshell.guid.new(), Name="ΠΑΙΔΙ_GRID", ObjectPlacement=gp
    )
    f.write(str(ifc))
    g = _ana_onoma(efarmose(ifc, tmp_path / "n.ifc"))["ΜΠΑΛΚΟΝΟΠΟΡΤΑ"]
    assert g["strofi"] is True
    assert g["paraleipseis"] == [
        {"gid": paidi.GlobalId, "logos": "παιδί με IfcGridPlacement αντί για IfcLocalPlacement: δεν στράφηκε"}
    ]
