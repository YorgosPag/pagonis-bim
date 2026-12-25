"""ΚΙΝ-01-Β (#427) `fylla-arthrosi`: άξονας άρθρωσης κάθε ανοιγόμενου φύλλου (μόνο συνθετικά IFC στο tmp_path)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.unit
import ifcopenshell.util.element as uel
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.fylla_arthrosi import PINAKAS, Rythmiseis, arxeio_anaforas, efarmose, fortose_rythmiseis
from pagonis_bim.fylla_arthrosi.arthrosi import _arthroseis_fyllou, _Fyllo
from pagonis_bim.glb_arthroseis.arthroseis import arthroseis_ifc
from test_koufomata_apografi import Mont


def _pset(m: Mont, e: Any, onoma: str, idiotites: dict[str, Any]) -> None:
    ps = ifcopenshell.api.pset.add_pset(m.f, product=e, name=onoma)
    ifcopenshell.api.pset.edit_pset(m.f, pset=ps, properties=idiotites)


def _ergo(tmp_path: Path, *, peristrofi: bool = False, onoma: str = "m.ifc") -> Path:
    """Δίφυλλη πόρτα (DOUBLE_DOOR_SINGLE_SWING), μονόφυλλη πόρτα (SINGLE_SWING_LEFT, πλαίσιο στραμμένο 180° αν
    `peristrofi`), ανοιγόμενο-ανακλινόμενο παράθυρο (Pset στο φύλλο), δίφυλλο παράθυρο (Pset στα τζάμια), συρόμενη
    πόρτα, πόρτα χωρίς OperationType και φύλλο που έχει ήδη PAGONIS_Arthrosi."""
    m = Mont()
    d = m.stoixeio("IfcDoor", "ΔΙΦΥΛΛΗ", [(3.96, 0, 0, 5.54, 0.2, 2.2)])
    d.OperationType = "DOUBLE_DOOR_SINGLE_SWING"
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_2", [(4.75, 0.05, 0, 5.5, 0.15, 2.2)], gonios=d)
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1", [(4.0, 0.05, 0, 4.75, 0.15, 2.2)], gonios=d)

    p = m.stoixeio("IfcDoor", "ΜΟΝΟΦΥΛΛΗ", [(0.96, 0, 0, 2.04, 0.2, 2.1)])
    p.OperationType = "SINGLE_SWING_LEFT"
    if peristrofi:  # +Y του πλαισίου = −y του κόσμου, x του πλαισίου = −x του κόσμου
        mat = np.diag([-1.0, -1.0, 1.0, 1.0])
        mat[:3, 3] = [3.0, 0.2, 0.0]
        ifcopenshell.api.geometry.edit_object_placement(m.f, product=p, matrix=mat, is_si=True)
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ", [(1.0, 0.05, 0, 2.0, 0.15, 2.1)], gonios=p)

    w = m.stoixeio("IfcWindow", "ΠΑΡΑΘΥΡΟ", [(6.96, 0, 1.0, 8.04, 0.2, 2.2)])
    f1 = m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Π", [(7.0, 0.05, 1.0, 8.0, 0.15, 2.2)], gonios=w)
    _pset(m, f1, "Pset_WindowPanelProperties", {"OperationType": "TILTANDTURNRIGHTHAND"})

    w2 = m.stoixeio("IfcWindow", "ΔΙΦΥΛΛΟ_ΠΑΡ", [(10.0, 0, 1.0, 12.0, 0.2, 2.2)])
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Α", [(10.0, 0.05, 1.0, 11.0, 0.15, 2.2)], gonios=w2)
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Β", [(11.0, 0.05, 1.0, 12.0, 0.15, 2.2)], gonios=w2)
    t1 = m.stoixeio("IfcPlate", "ΤΖΑΜΙ_Α", [(10.1, 0.09, 1.1, 10.9, 0.11, 2.1)], gonios=w2)
    t2 = m.stoixeio("IfcPlate", "ΤΖΑΜΙ_Β", [(11.1, 0.09, 1.1, 11.9, 0.11, 2.1)], gonios=w2)
    _pset(m, t1, "Pset_WindowPanelProperties", {"OperationType": "SIDEHUNGLEFTHAND"})
    _pset(m, t2, "Pset_WindowPanelProperties", {"OperationType": "SIDEHUNGRIGHTHAND"})

    s = m.stoixeio("IfcDoor", "ΣΥΡΟΜΕΝΗ", [(14.0, 0, 0, 16.0, 0.2, 2.2)])
    s.OperationType = "SLIDING_TO_LEFT"
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Σ", [(14.0, 0.05, 0, 15.0, 0.15, 2.2)], gonios=s)

    x = m.stoixeio("IfcDoor", "ΧΩΡΙΣ_ΤΡΟΠΟ", [(18.0, 0, 0, 19.0, 0.2, 2.2)])
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Χ", [(18.0, 0.05, 0, 19.0, 0.15, 2.2)], gonios=x)

    e = m.stoixeio("IfcDoor", "ΕΧΕΙ_ΗΔΗ", [(20.0, 0, 0, 21.0, 0.2, 2.2)])
    e.OperationType = "SINGLE_SWING_RIGHT"
    fe = m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Η", [(20.0, 0.05, 0, 21.0, 0.15, 2.2)], gonios=e)
    _pset(m, fe, "PAGONIS_Arthrosi", {"JointType": "REVOLUTE", "Mode": "ΧΕΙΡΟΚΙΝΗΤΟ"})
    return m.grapse(tmp_path / onoma)


def _fylla(ap: Any) -> dict[str, dict[str, Any]]:
    return {x["onoma"]: x for gr in ap.anafora["koufomata"] for x in gr["fylla"]}


def test_difylli_porta_x0_x1(tmp_path: Path) -> None:
    ap = efarmose(_ergo(tmp_path), tmp_path / "e.ifc")
    fy = _fylla(ap)
    a1 = fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1"]["arthroseis"]
    a2 = fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_2"]["arthroseis"]
    assert a1 == [{"simeio": [4.0, 0.1, 0.0], "kat": [0.0, 0.0, 1.0], "moires": [0.0, 90.0], "mode": "ANOIGMA"}]
    assert a2 == [{"simeio": [5.5, 0.1, 0.0], "kat": [0.0, 0.0, 1.0], "moires": [-90.0, 0.0], "mode": "ANOIGMA"}]


def test_plaisio_strammeno(tmp_path: Path) -> None:
    """Το «αριστερό» είναι στο πλαίσιο του κουφώματος, όχι στον κόσμο: στραμμένο 180°, το x0 πέφτει στο x = 2.0."""
    ap = efarmose(_ergo(tmp_path, peristrofi=True), tmp_path / "e.ifc")
    (a,) = _fylla(ap)["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ"]["arthroseis"]
    assert a["simeio"] == pytest.approx([2.0, 0.1, 0.0])
    assert a["moires"] == [0.0, 90.0]
    # χωρίς στροφή: x0 = x 1.0
    ap0 = efarmose(_ergo(tmp_path, onoma="b.ifc"), tmp_path / "e0.ifc")
    assert _fylla(ap0)["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ"]["arthroseis"][0]["simeio"] == pytest.approx([1.0, 0.1, 0.0])
    # στο 3D: θετική γωνία γύρω από τον άξονα πάει το φύλλο προς +Y του πλαισίου (−y του κόσμου)
    d = arthroseis_ifc(ifcopenshell.open(str(tmp_path / "e.ifc")))
    (fyllo,) = [v for v in d.values() if v.get("arth") and v["fora"][2] > 0.5]
    assert fyllo["arth"][0]["AxisLocation"] == pytest.approx([2.0, 0.0, -0.1])  # Y πάνω: (x, z, −y)


def test_parathyro_anoigomeno_anaklinomeno(tmp_path: Path) -> None:
    ap = efarmose(_ergo(tmp_path), tmp_path / "e.ifc")
    f = _fylla(ap)["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Π"]
    assert f["leitourgia"] == "TILTANDTURNRIGHTHAND"
    assert f["arthroseis"] == [
        {"simeio": [8.0, 0.1, 1.0], "kat": [0.0, 0.0, 1.0], "moires": [-90.0, 0.0], "mode": "ANOIGMA"},
        {"simeio": [7.0, 0.1, 1.0], "kat": [1.0, 0.0, 0.0], "moires": [-12.0, 0.0], "mode": "ANAKLISI"},
    ]


def test_parathyro_pset_sta_tzamia(tmp_path: Path) -> None:
    fy = _fylla(efarmose(_ergo(tmp_path), tmp_path / "e.ifc"))
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Α"]["leitourgia"] == "SIDEHUNGLEFTHAND"
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Α"]["arthroseis"][0]["simeio"] == [10.0, 0.1, 1.0]
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Β"]["arthroseis"][0]["simeio"] == [12.0, 0.1, 1.0]
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Β"]["arthroseis"][0]["moires"] == [-90.0, 0.0]


def test_paraleipseis(tmp_path: Path) -> None:
    ap = efarmose(_ergo(tmp_path), tmp_path / "e.ifc")
    fy = _fylla(ap)
    assert "ολίσθηση" in fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Σ"]["logos"]
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Χ"]["logos"] == "πόρτα χωρίς OperationType"
    assert "έχει ήδη" in fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Η"]["logos"]
    s = ap.anafora["synopsi"]
    assert s == {"koufomata": 7, "fylla": 9, "me_arthrosi": 6, "paraleipsi": 3}
    # το φύλλο που είχε ήδη Pset μένει όπως ήταν
    f = ifcopenshell.open(str(tmp_path / "e.ifc"))
    h: Any = next(m for m in f.by_type("IfcMember") if m.Name == "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Η")
    assert uel.get_psets(h)["PAGONIS_Arthrosi"]["Mode"] == "ΧΕΙΡΟΚΙΝΗΤΟ"


def test_glb_arthroseis_vgazei_arth(tmp_path: Path) -> None:
    efarmose(_ergo(tmp_path), tmp_path / "e.ifc")
    f = ifcopenshell.open(str(tmp_path / "e.ifc"))
    (fp,) = [m for m in f.by_type("IfcMember") if m.Name == "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Π"]
    d = arthroseis_ifc(f)[fp.GlobalId]
    assert [a["Mode"] for a in d["arth"]] == ["ANOIGMA", "ANAKLISI"]
    assert [a["JointType"] for a in d["arth"]] == ["REVOLUTE", "REVOLUTE"]
    assert d["arth"][0]["AxisDirection"] == pytest.approx([0.0, 1.0, 0.0])  # z → Y πάνω
    assert (d["arth"][1]["LowerLimit"], d["arth"][1]["UpperLimit"]) == (-12.0, 0.0)
    assert d["arth"][0]["ParentGlobalId"] == next(w for w in f.by_type("IfcWindow") if w.Name == "ΠΑΡΑΘΥΡΟ").GlobalId


def test_ntetermistiko_kai_eisodos_amethakti(tmp_path: Path) -> None:
    src = _ergo(tmp_path)
    prin = hashlib.sha256(src.read_bytes()).hexdigest()
    a = efarmose(src, tmp_path / "a.ifc")
    b = efarmose(src, tmp_path / "b.ifc")
    assert hashlib.sha256(src.read_bytes()).hexdigest() == prin
    assert a.anafora["exodos"]["sha256"] == b.anafora["exodos"]["sha256"]


def test_parametroi(tmp_path: Path) -> None:
    r = Rythmiseis(moires_portas=110.0, moires_anaklisis=15.0)
    fy = _fylla(efarmose(_ergo(tmp_path), tmp_path / "e.ifc", r))
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_1"]["arthroseis"][0]["moires"] == [0.0, 110.0]
    assert fy["ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ_Π"]["arthroseis"][1]["moires"] == [-15.0, 0.0]
    with pytest.raises(ValueError, match="moires_portas"):
        Rythmiseis(moires_portas=0).elegxos()
    with pytest.raises(ValueError, match="fyllo"):
        Rythmiseis(fyllo="(").elegxos()
    js = tmp_path / "r.json"
    js.write_text(json.dumps({"moires_pivot": 45}), encoding="utf-8")
    assert fortose_rythmiseis(js, proepilogi=0.5) == Rythmiseis(moires_pivot=45, proepilogi=0.5)
    js.write_text(json.dumps({"agnosto": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="άγνωστα"):
        fortose_rythmiseis(js)


def test_exodos(tmp_path: Path) -> None:
    src = _ergo(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        efarmose(src, src)
    with pytest.raises(ValueError, match="public"):
        efarmose(src, tmp_path / "public" / "e.ifc")
    efarmose(src, tmp_path / "e.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        efarmose(src, tmp_path / "e.ifc")
    efarmose(src, tmp_path / "e.ifc", antikatastasi=True)


def test_pinakas_idios_me_arthroseis_js() -> None:
    """Κάθε τρόπος έχει θέσεις από το σύνολο του arthroseis.js· ολίσθηση / ρολό δεν είναι στον πίνακα."""
    assert {t for v in PINAKAS.values() for t, *_ in v} <= {"x0", "x1", "xm", "z0", "z1", "zm"}
    assert not any(k.startswith(("SLIDING", "ROLLING", "FOLDING")) for k in PINAKAS)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = _ergo(tmp_path)
    assert main(["fylla-arthrosi", str(src), str(tmp_path / "e.ifc"), "--moires-portas", "100"]) == 0
    out = capsys.readouterr().out
    assert "με άρθρωση 6" in out
    an = json.loads(arxeio_anaforas(tmp_path / "e.ifc").read_text(encoding="utf-8"))
    assert an["rythmiseis"]["moires_portas"] == 100.0
    assert main(["fylla-arthrosi", str(src), str(tmp_path / "e.ifc")]) == 2


def _monofylli(
    tmp_path: Path, tropos: str, *, onoma: str = "d.ifc", radian: bool = False, xiliosta: bool = False
) -> Path:
    """Μία μονόφυλλη πόρτα με `OperationType` = `tropos`· αν `radian`, PLANEANGLEUNIT RADIAN στο έργο· αν
    `xiliosta`, μονάδα μήκους χιλιοστά (ίδια γεωμετρία, συντεταγμένες × 1000)."""
    m = Mont()
    if radian:
        rad = ifcopenshell.api.unit.add_si_unit(m.f, unit_type="PLANEANGLEUNIT")
        ifcopenshell.api.unit.assign_unit(m.f, units=[rad])
    k = 1.0
    if xiliosta:
        ifcopenshell.api.unit.assign_unit(m.f, length={"is_metric": True, "raw": "MILLIMETERS"})
        k = 1000.0
    p = m.stoixeio("IfcDoor", "ΠΟΡΤΑ", [(0.96 * k, 0, 0, 2.04 * k, 0.2 * k, 2.1 * k)])
    p.OperationType = tropos
    m.stoixeio("IfcMember", "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ", [(1.0 * k, 0.05 * k, 0, 2.0 * k, 0.15 * k, 2.1 * k)], gonios=p)
    return m.grapse(tmp_path / onoma)


@pytest.mark.parametrize(
    ("tropos", "x"),
    [("DOUBLE_SWING_LEFT", 1.0), ("DOUBLE_SWING_RIGHT", 2.0)],
)
def test_double_swing_dyo_arthroseis(tmp_path: Path, tropos: str, x: float) -> None:
    """Διπλής κατεύθυνσης: δύο αρθρώσεις στον ίδιο άξονα, μία προς +Y [0, 90] και μία προς −Y [−90, 0] (#431)·
    μία με [−90, 90] θα έδειχνε το φύλλο ανοιχτό και θα σκέπαζε μετάλλαξη «ίδιο πρόσημο και στις δύο»."""
    (fy,) = _fylla(efarmose(_monofylli(tmp_path, tropos), tmp_path / "e.ifc")).values()
    a = fy["arthroseis"]
    assert len(a) == 2
    assert {tuple(x_["simeio"]) for x_ in a} == {(x, 0.1, 0.0)}
    assert sorted(x_["moires"] for x_ in a) == [[-90.0, 0.0], [0.0, 90.0]]
    # στο 3D: δύο REVOLUTE στο ίδιο κομμάτι, με αντίθετα όρια
    d = arthroseis_ifc(ifcopenshell.open(str(tmp_path / "e.ifc")))
    (arth,) = [v["arth"] for v in d.values() if v.get("arth")]
    assert [j["JointType"] for j in arth] == ["REVOLUTE", "REVOLUTE"]
    assert sorted((j["LowerLimit"], j["UpperLimit"]) for j in arth) == [(-90.0, 0.0), (0.0, 90.0)]


def test_monada_gonias_radian(tmp_path: Path) -> None:
    """PLANEANGLEUNIT RADIAN: στο Pset γράφεται π/2 και το `glb-arthroseis` το διαβάζει ξανά ως 90°."""
    efarmose(_monofylli(tmp_path, "SINGLE_SWING_LEFT", radian=True), tmp_path / "e.ifc")
    f = ifcopenshell.open(str(tmp_path / "e.ifc"))
    fyllo: Any = next(m for m in f.by_type("IfcMember") if m.Name == "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ")
    ps = uel.get_psets(fyllo)["PAGONIS_Arthrosi"]
    pano = ps["UpperLimit"][0] if isinstance(ps["UpperLimit"], (list, tuple)) else ps["UpperLimit"]
    assert pano == pytest.approx(np.pi / 2)
    (arth,) = [v["arth"] for v in arthroseis_ifc(f).values() if v.get("arth")]
    assert (arth[0]["LowerLimit"], arth[0]["UpperLimit"]) == pytest.approx((0.0, 90.0))


def test_idempotes_dyo_ektelesis(tmp_path: Path) -> None:
    """Δεύτερη εκτέλεση στην έξοδο της πρώτης: κανένα νέο Pset, ένα μόνο PAGONIS_Arthrosi ανά φύλλο."""
    efarmose(_ergo(tmp_path), tmp_path / "a.ifc")
    b = efarmose(tmp_path / "a.ifc", tmp_path / "b.ifc")
    assert b.anafora["synopsi"]["me_arthrosi"] == 0
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    for m in f.by_type("IfcMember"):
        plithos = sum(
            1
            for r in m.IsDefinedBy
            if r.is_a("IfcRelDefinesByProperties") and r.RelatingPropertyDefinition.Name == "PAGONIS_Arthrosi"
        )
        assert plithos <= 1, m.Name


def test_ifc4(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Αρχείο IFC4 (όχι 4.3): οι κοινοί τρόποι δουλεύουν ίδια· τα DOUBLE_PANEL_* υπάρχουν μόνο στο 4.3."""
    arxiki = ifcopenshell.api.project.create_file
    monkeypatch.setattr(ifcopenshell.api.project, "create_file", lambda version="IFC4": arxiki(version="IFC4"))
    src = _monofylli(tmp_path, "SINGLE_SWING_LEFT")
    assert ifcopenshell.open(str(src)).schema == "IFC4"
    (fy,) = _fylla(efarmose(src, tmp_path / "e.ifc")).values()
    assert fy["arthroseis"][0]["moires"] == [0.0, 90.0]


def _pset_fyllou(f: Any) -> dict[str, Any]:
    fyllo: Any = next(m for m in f.by_type("IfcMember") if m.Name == "ΑΝΟΙΓΟΜΕΝΟ_ΦΥΛΛΟ")
    return dict(uel.get_psets(fyllo)["PAGONIS_Arthrosi"])


def _ena(v: Any) -> Any:
    return v[0] if isinstance(v, list | tuple) else v


def test_monada_gonias_radian_dexia(tmp_path: Path) -> None:
    """#436 (1): SINGLE_SWING_RIGHT σε RADIAN: κάτω όριο −π/2 στο Pset, −90° στο `glb-arthroseis` (μη μηδενικό κάτω
    όριο: πιάνει τη μετάλλαξη «kato / g → kato * g», που το SINGLE_SWING_LEFT με κάτω όριο 0 δεν βλέπει)."""
    efarmose(_monofylli(tmp_path, "SINGLE_SWING_RIGHT", radian=True), tmp_path / "e.ifc")
    f = ifcopenshell.open(str(tmp_path / "e.ifc"))
    ps = _pset_fyllou(f)
    assert (_ena(ps["LowerLimit"]), _ena(ps["UpperLimit"])) == pytest.approx((-np.pi / 2, 0.0))
    (arth,) = [v["arth"] for v in arthroseis_ifc(f).values() if v.get("arth")]
    assert (arth[0]["LowerLimit"], arth[0]["UpperLimit"]) == pytest.approx((-90.0, 0.0))


def test_dexia_monofylli_axonas_sto_dexi_akro(tmp_path: Path) -> None:
    """#436 (2): SINGLE_SWING_RIGHT: ο άξονας στο δεξί άκρο του φύλλου (x = 2,0), όχι στο αριστερό (x = 1,0)."""
    (fy,) = _fylla(efarmose(_monofylli(tmp_path, "SINGLE_SWING_RIGHT"), tmp_path / "e.ifc")).values()
    ((a,),) = [fy["arthroseis"]]
    assert a["simeio"] == pytest.approx([2.0, 0.1, 0.0])
    assert a["kat"] == pytest.approx([0.0, 0.0, 1.0])
    assert a["moires"] == [-90.0, 0.0]


def test_xiliosta_axonas_se_monada_arxeiou(tmp_path: Path) -> None:
    """#436 (3): IFC σε χιλιοστά: `AxisLocation` στο Pset σε χιλιοστά (2000), στο `glb-arthroseis` σε μέτρα (2,0)."""
    efarmose(_monofylli(tmp_path, "SINGLE_SWING_RIGHT", xiliosta=True), tmp_path / "e.ifc")
    f = ifcopenshell.open(str(tmp_path / "e.ifc"))
    ps = _pset_fyllou(f)
    assert list(ps["AxisLocation"]) == pytest.approx([2000.0, 100.0, 0.0])
    (arth,) = [v["arth"] for v in arthroseis_ifc(f).values() if v.get("arth")]
    # κόσμος του 3D: Y πάνω· x του IFC = x του 3D
    assert arth[0]["AxisLocation"][0] == pytest.approx(2.0)
    assert arth[0]["AxisLocation"][1] == pytest.approx(0.0)


_EGGRAFES = [(op, i) for op, eg in PINAKAS.items() for i in range(len(eg))]


@pytest.mark.parametrize(("tropos", "i"), _EGGRAFES, ids=[f"{op}-{i}" for op, i in _EGGRAFES])
def test_prosimo_ana_eggrafi(tropos: str, i: int) -> None:
    """#436 (4): για κάθε εγγραφή του `PINAKAS`, θετική φορά της άρθρωσης × (άξονας × μοχλός) · Y = πρόσημο της
    εγγραφής: το φύλλο πάει προς +Y (πρόσημο 1) ή −Y (−1). Μοχλός = από τον άξονα προς το φύλλο· για άξονα στη μέση
    (`xm` / `zm`) προς το μισό με +x / +z. Πιάνει λάθος στο `_PROSIMO` (π.χ. `z1` / `zm`)."""
    mesa, eidos, pros, _ = PINAKAS[tropos][i]
    fy = _Fyllo(None, 1.0, 2.0, 0.1, 0.0, 2.1)
    ((simeio, kat, kato, pano, _),) = _arthroseis_fyllou(fy, [PINAKAS[tropos][i]], Rythmiseis())
    gonia = pano if pano else kato
    assert gonia != 0.0
    akro = np.array(
        [
            {"x0": fy.xmax, "x1": fy.xmin}.get(mesa, fy.xmax),
            fy.ymesi,
            {"z0": fy.zmax, "z1": fy.zmin}.get(mesa, fy.zmax),
        ]
    )
    moxlos = akro - simeio
    moxlos -= kat * float(moxlos @ kat)  # κάθετο στον άξονα
    y = float(np.cross(kat, moxlos)[1])
    assert y != 0.0
    assert int(np.sign(gonia) * np.sign(y)) == pros, (tropos, i, mesa, eidos)
