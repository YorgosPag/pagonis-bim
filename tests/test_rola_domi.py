"""ΚΙΝ-02-Γ (#415): ρολά ως IfcShadingDevice SHUTTER με IfcRelAggregates· μόνο συνθετικά IFC."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import pytest

from pagonis_bim.cli import main
from pagonis_bim.rola_arthrosi import Rythmiseis
from pagonis_bim.rola_arthrosi import efarmose as arthrosi
from pagonis_bim.rola_domi import arxeio_anaforas, efarmose
from test_rola_goneas import _Ktirio


def _dyo_rola(tmp_path: Path, *, ot: bool = False) -> tuple[Path, Any, list[Any], list[Any]]:
    k = _Ktirio()
    a, b = k.rolo(0.0, ot=ot), k.rolo(1.5, ot=ot)
    plaisio = k.stoixeio("IfcMember", "ΤΕΛΑΡΟ", -0.1, 0.0, 2.7, 0.05)
    g = k.koufoma("IfcWindow", "Π1", [*a, *b, plaisio])
    return k.grapse(tmp_path / "a.ifc"), g, a, b


def test_dyo_rola_dyo_skiastra_me_aggregates(tmp_path: Path) -> None:
    eis, g, a, b = _dyo_rola(tmp_path)
    ap = efarmose(eis, tmp_path / "b.ifc")
    assert ap.anafora["synopsi"] == {
        "nea_rola": 2,
        "meri": 14,
        "idi_domimena": 0,
        "evrimata": 22,  # 14 rolos_apo_name, 6 xoris_objecttype, 2 omada_apo_thesi
    }
    assert Counter(e["eidos"] for e in ap.anafora["evrimata"]) == {
        "rolos_apo_name": 14,
        "xoris_objecttype": 6,
        "omada_apo_thesi": 2,
    }
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    pg = f.by_guid(g.GlobalId)
    rola = [x for x in uel.get_parts(pg) if x.is_a("IfcShadingDevice")]
    assert len(rola) == 2 and all(r.PredefinedType == "SHUTTER" for r in rola)
    assert {x.is_a() for x in uel.get_parts(pg)} == {"IfcShadingDevice", "IfcMember"}  # το τελάρο μένει στο κούφωμα
    meri = {r.Name: {m.GlobalId for m in uel.get_parts(r)} for r in rola}
    assert meri == {"Ρολό Π1 1": {m.GlobalId for m in a}, "Ρολό Π1 2": {m.GlobalId for m in b}}
    kouti = f.by_guid(a[-1].GlobalId)
    assert (kouti.PredefinedType, kouti.ObjectType) == ("USERDEFINED", "ΚΟΥΤΙ")
    assert {f.by_guid(m.GlobalId).ObjectType for m in a} == {"ΚΟΥΤΙ", "ΟΔΗΓΟΣ", "ΑΞΟΝΑΣ"} | {None}
    # το αρχικό δεν άλλαξε
    assert ifcopenshell.open(str(eis)).by_guid(a[-1].GlobalId).PredefinedType == "SHUTTER"


def test_efedriki_anagnorisi_grafei_evrimata(tmp_path: Path) -> None:
    eis, _, a, _ = _dyo_rola(tmp_path)
    ev = efarmose(eis, tmp_path / "b.ifc").anafora["evrimata"]
    eidi = {e["eidos"] for e in ev}
    assert {"omada_apo_thesi", "rolos_apo_name", "xoris_objecttype"} <= eidi
    # τα φυλλαράκια: ρόλος κουρτίνα από Name, χωρίς ΚΟΥΡΤΙΝΑ στην αρχή του ονόματος → ObjectType δεν γράφεται
    fyllo = a[3].GlobalId
    assert {e["eidos"] for e in ev if e["gid"] == fyllo} == {"rolos_apo_name", "xoris_objecttype"}


def test_me_objecttype_xoris_evrimata_rolon(tmp_path: Path) -> None:
    k = _Ktirio()
    a = k.rolo(0.0, ot=True)
    k.koufoma("IfcDoor", "Π2", a)
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["nea_rola"] == 1 and ap.anafora["evrimata"] == []
    (r,) = ap.anafora["rola"]
    assert r["pigi_rolon"] == [
        "ObjectType «ΑΞΟΝΑΣ»",
        "ObjectType «ΚΟΥΡΤΙΝΑ»",
        "ObjectType «ΚΟΥΤΙ»",
        "ObjectType «ΟΔΗΓΟΣ»",
    ]


def test_rola_arthrosi_diavazei_ti_domi(tmp_path: Path) -> None:
    k = _Ktirio()
    k.koufoma("IfcWindow", "Π3", k.rolo(0.0, ot=True))
    efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    ap = arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc")
    assert ap.anafora["synopsi"]["me_arthrosi"] == 1
    (r,) = ap.anafora["rola"]
    assert "goneas" not in r and r["predefined"] == "SHUTTER"  # ρολό με μέρη, όχι ομάδα από χύμα μέρη


def test_xoris_objecttype_rola_domi_kai_meta_rola_arthrosi(tmp_path: Path) -> None:
    eis, _, _, _ = _dyo_rola(tmp_path)  # ot=False: ρόλοι μόνο από το Name
    efarmose(eis, tmp_path / "b.ifc")
    ap = arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc")
    s = ap.anafora["synopsi"]
    assert (s["rola"], s["me_arthrosi"], s["meri_kourtinas"], s["paraleipsi"]) == (2, 2, 6, 0)
    assert all("goneas" not in r and r["predefined"] == "SHUTTER" for r in ap.anafora["rola"])


def test_ntetermenistika_kai_idi_domimena(tmp_path: Path) -> None:
    eis, _, _, _ = _dyo_rola(tmp_path)
    efarmose(eis, tmp_path / "b.ifc")
    efarmose(eis, tmp_path / "c.ifc")
    gid = lambda p: sorted(e.GlobalId for e in ifcopenshell.open(str(p)).by_type("IfcRoot"))  # noqa: E731
    assert gid(tmp_path / "b.ifc") == gid(tmp_path / "c.ifc")
    # δεύτερο πέρασμα στο αποτέλεσμα: τίποτα νέο
    s = efarmose(tmp_path / "b.ifc", tmp_path / "d.ifc").anafora["synopsi"]
    assert (s["nea_rola"], s["idi_domimena"]) == (0, 2)


def test_xoris_geometria_menei_xyma(tmp_path: Path) -> None:
    k = _Ktirio()
    meri = k.rolo(0.0)
    meri[0].Representation = None
    g = k.koufoma("IfcWindow", "Π4", meri)
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert [e["gid"] for e in ap.anafora["evrimata"] if e["eidos"] == "xoris_geometria"] == [meri[0].GlobalId]
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    assert uel.get_aggregate(f.by_guid(meri[0].GlobalId)).GlobalId == g.GlobalId


@pytest.mark.parametrize(
    ("kl", "match"),
    [
        ({"typos": "USERDEFINED"}, "IfcShadingDeviceTypeEnum"),
        ({"typos": "AWNING"}, "predefined"),
        ({"onoma": "{x}"}, "onoma"),
    ],
)
def test_elegxoi_parametron(tmp_path: Path, kl: dict[str, str], match: str) -> None:
    eis, _, _, _ = _dyo_rola(tmp_path)
    with pytest.raises(ValueError, match=match):
        efarmose(eis, tmp_path / "b.ifc", Rythmiseis(), **kl)


def test_exodos(tmp_path: Path) -> None:
    eis, _, _, _ = _dyo_rola(tmp_path)
    with pytest.raises(ValueError, match="νέο αρχείο"):
        efarmose(eis, eis, antikatastasi=True)
    with pytest.raises(ValueError, match="public"):
        efarmose(eis, tmp_path / "public" / "b.ifc")
    (tmp_path / "b.ifc").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        efarmose(eis, tmp_path / "b.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis, _, _, _ = _dyo_rola(tmp_path)
    assert main(["rola-domi", str(eis), str(tmp_path / "b.ifc")]) == 0
    assert "νέα ρολά 2" in capsys.readouterr().out and arxeio_anaforas(tmp_path / "b.ifc").exists()
    assert main(["rola-domi", str(eis), str(tmp_path / "b.ifc")]) == 2
