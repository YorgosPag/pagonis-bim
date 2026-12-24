"""ΚΙΝ-02-Γ (#415): ρολά ως IfcShadingDevice SHUTTER με IfcRelAggregates· μόνο συνθετικά IFC."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element as uel
import pytest

from pagonis_bim.cli import main
from pagonis_bim.glb_arthroseis import arthroseis_ifc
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
        "kombi_kourtinas": 2,
        "evrimata": 16,  # 14 rolos_apo_name, 2 omada_apo_thesi (τα φυλλαράκια παίρνουν ObjectType από τον κόμβο, #428)
    }
    assert Counter(e["eidos"] for e in ap.anafora["evrimata"]) == {
        "rolos_apo_name": 14,
        "omada_apo_thesi": 2,
    }
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    pg = f.by_guid(g.GlobalId)
    rola = [x for x in uel.get_parts(pg) if x.is_a("IfcShadingDevice")]
    assert len(rola) == 2 and all(r.PredefinedType == "SHUTTER" for r in rola)
    assert {x.is_a() for x in uel.get_parts(pg)} == {"IfcShadingDevice", "IfcMember"}  # το τελάρο μένει στο κούφωμα
    # γονέας → ρολό → κουρτίνα → φυλλαράκια (#428): τα φυλλαράκια (a[3:6]) κάτω από τον κόμβο κουρτίνας
    meri = {r.Name: {m.GlobalId for m in uel.get_parts(r) if m.ObjectType != "ΚΟΥΡΤΙΝΑ"} for r in rola}
    assert meri == {"Ρολό Π1 1": {m.GlobalId for m in a[:3] + a[6:]}, "Ρολό Π1 2": {m.GlobalId for m in b[:3] + b[6:]}}
    kouti = f.by_guid(a[-1].GlobalId)
    assert (kouti.PredefinedType, kouti.ObjectType) == ("USERDEFINED", "ΚΟΥΤΙ")
    assert {f.by_guid(m.GlobalId).ObjectType for m in a} == {"ΚΟΥΤΙ", "ΟΔΗΓΟΣ", "ΑΞΟΝΑΣ", "ΦΥΛΛΑΡΑΚΙ"}
    # το αρχικό δεν άλλαξε
    assert ifcopenshell.open(str(eis)).by_guid(a[-1].GlobalId).PredefinedType == "SHUTTER"


def test_efedriki_anagnorisi_grafei_evrimata(tmp_path: Path) -> None:
    eis, _, a, _ = _dyo_rola(tmp_path)
    ev = efarmose(eis, tmp_path / "b.ifc").anafora["evrimata"]
    eidi = {e["eidos"] for e in ev}
    assert {"omada_apo_thesi", "rolos_apo_name"} <= eidi and "xoris_objecttype" not in eidi
    # τα φυλλαράκια: ρόλος κουρτίνα από Name· ObjectType ΦΥΛΛΑΡΑΚΙ κάτω από τον κόμβο κουρτίνας (#428)
    fyllo = a[3].GlobalId
    assert {e["eidos"] for e in ev if e["gid"] == fyllo} == {"rolos_apo_name"}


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
    assert (s["rola"], s["me_arthrosi"], s["meri_kourtinas"], s["paraleipsi"]) == (2, 2, 2, 0)  # ανά κόμβο (#428)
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
        ({"onoma_kourtinas": "{x}"}, "onoma_kourtinas"),
        ({"fyllo_objecttype": "ΚΟΥΡΤΙΝΑ"}, "fyllo_objecttype"),
        ({"fyllo_objecttype": " "}, "fyllo_objecttype"),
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


# --- #428: κόμβος κουρτίνας ---------------------------------------------------------------------------------------


def _komvos(f: Any) -> list[Any]:
    return sorted((x for x in f.by_type("IfcShadingDevice") if x.ObjectType == "ΚΟΥΡΤΙΝΑ"), key=lambda x: str(x.Name))


def test_komvos_kourtinas(tmp_path: Path) -> None:
    eis, _, a, _ = _dyo_rola(tmp_path)
    ap = efarmose(eis, tmp_path / "b.ifc")
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    k1, k2 = _komvos(f)
    assert (k1.Name, k1.PredefinedType, k1.Representation) == ("Κουρτίνα Ρολό Π1 1", "USERDEFINED", None)
    rolo = uel.get_aggregate(k1)
    assert rolo.PredefinedType == "SHUTTER" and k1.ObjectPlacement.PlacementRelTo == rolo.ObjectPlacement
    assert {m.GlobalId for m in uel.get_parts(k1)} == {m.GlobalId for m in a[3:6]}
    fyllo = f.by_guid(a[3].GlobalId)
    assert (fyllo.PredefinedType, fyllo.ObjectType) == ("USERDEFINED", "ΦΥΛΛΑΡΑΚΙ")
    (r1, _) = ap.anafora["rola"]
    assert r1["kourtina"] == {"gid": k1.GlobalId, "fylla": 3} and len(r1["meri"]) == 7
    # ντετερμινιστικά και χωρίς νέο κόμβο σε δεύτερη εκτέλεση
    efarmose(eis, tmp_path / "c.ifc")
    assert [x.GlobalId for x in _komvos(ifcopenshell.open(str(tmp_path / "c.ifc")))] == [k1.GlobalId, k2.GlobalId]
    efarmose(tmp_path / "b.ifc", tmp_path / "d.ifc")
    assert len(_komvos(ifcopenshell.open(str(tmp_path / "d.ifc")))) == 2


def test_kourtina_ena_stoixeio_xoris_komvo(tmp_path: Path) -> None:
    k = _Ktirio()
    meri = k.rolo(0.0, ot=True)
    del meri[4:6]  # μένει ένα φυλλαράκι
    k.koufoma("IfcWindow", "Π5", meri)
    ap = efarmose(k.grapse(tmp_path / "a.ifc"), tmp_path / "b.ifc")
    assert ap.anafora["synopsi"]["kombi_kourtinas"] == 0 and ap.anafora["rola"][0]["kourtina"] is None
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    assert f.by_guid(meri[3].GlobalId).ObjectType == "ΚΟΥΡΤΙΝΑ"
    c = arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc").anafora
    assert c["synopsi"]["me_arthrosi"] == 1 and "fyllarakia" not in c["rola"][0]


def test_arthrosi_mia_fora_ston_komvo(tmp_path: Path) -> None:
    eis, _, a, _ = _dyo_rola(tmp_path)
    efarmose(eis, tmp_path / "b.ifc")
    ap = arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc").anafora
    assert ap["synopsi"]["me_arthrosi"] == 2 and ap["paraleipseis"] == []
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    k1, _ = _komvos(f)
    r1 = next(r for r in ap["rola"] if r["kourtina"] == [k1.GlobalId])
    assert r1["fyllarakia"] == {k1.GlobalId: sorted((m.GlobalId for m in a[3:6]), key=lambda g: f.by_guid(g).Name)}
    me = [x for x in f.by_type("IfcShadingDevice") if "PAGONIS_Arthrosi" in uel.get_psets(x)]
    assert sorted(x.ObjectType for x in me) == ["ΚΟΥΡΤΙΝΑ", "ΚΟΥΡΤΙΝΑ"]  # μία φορά ανά ρολό, όχι στα φυλλαράκια
    ps = uel.get_psets(k1)["PAGONIS_Arthrosi"]
    assert ps["JointType"] == "ROLL" and ps["UpperLimit"] == pytest.approx(1200.0)  # 2,20 − 1,00 μ. σε mm
    # δεύτερο πέρασμα: ο κόμβος έχει ήδη άρθρωση ⇒ παράλειψη, τίποτα νέο
    p2 = arthrosi(tmp_path / "c.ifc", tmp_path / "d.ifc").anafora
    assert p2["synopsi"]["me_arthrosi"] == 0 and len(p2["paraleipseis"]) == 2


def test_glb_fyllarakia_klironomoun_arth(tmp_path: Path) -> None:
    eis, _, a, _ = _dyo_rola(tmp_path)
    efarmose(eis, tmp_path / "b.ifc")
    arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc")
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    k1, _ = _komvos(f)
    apo = arthroseis_ifc(f)
    arth = apo[k1.GlobalId]["arth"]
    assert arth[0]["JointType"] == "ROLL"
    assert all(apo[m.GlobalId]["arth"] == arth for m in a[3:6])
    assert all("arth" not in apo.get(m.GlobalId, {}) for m in a[:3] + a[6:])  # οδηγοί, άξονας, κουτί: ακίνητα
    xoris = arthroseis_ifc(f, klironomia=())
    assert all("arth" not in xoris.get(m.GlobalId, {}) for m in a[3:6])


def test_glb_den_klironomei_apo_alli_klasi(tmp_path: Path) -> None:
    """Τα μέρη ενός θαλάμου ανελκυστήρα (άλλη κλάση με άρθρωση) δεν γίνονται χωριστοί θάλαμοι."""
    eis, _, a, _ = _dyo_rola(tmp_path)
    efarmose(eis, tmp_path / "b.ifc")
    arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc")
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    apo = arthroseis_ifc(f, klironomia=("IfcTransportElement",))
    assert all("arth" not in apo.get(m.GlobalId, {}) for m in a[3:6])


def test_glb_klironomei_mono_apo_komvo_kourtinas(tmp_path: Path) -> None:
    """#439: άρθρωση γραμμένη στο ίδιο το ρολό (SHUTTER) δεν περνά στο κουτί / στους οδηγούς· μόνο ο κόμβος
    κουρτίνας (USERDEFINED, ObjectType στο `rolos_komvou`) κληροδοτεί."""
    eis, _, a, _ = _dyo_rola(tmp_path)
    efarmose(eis, tmp_path / "b.ifc")
    arthrosi(tmp_path / "b.ifc", tmp_path / "c.ifc")
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    k1, _ = _komvos(f)
    rolo = uel.get_aggregate(k1)
    apo = arthroseis_ifc(f)
    apo[rolo.GlobalId]["arth"] = apo[k1.GlobalId]["arth"]  # λάθος σύνολο στο ρολό: δεν πρέπει να κληρονομηθεί
    del apo[k1.GlobalId]["arth"]
    from pagonis_bim.glb_arthroseis.arthroseis import _klironomia

    for m in a:
        apo.get(m.GlobalId, {}).pop("arth", None)
    _klironomia(f, apo, ("IfcShadingDevice",))
    assert all("arth" not in apo.get(m.GlobalId, {}) for m in a)
    # ίδιος κόμβος, άλλος ρόλος στην παράμετρο ⇒ καμία κληρονομιά
    allo = arthroseis_ifc(f, rolos_komvou=("ΑΛΛΟ",))
    assert all("arth" not in allo.get(m.GlobalId, {}) for m in a[3:6])
    assert all(arthroseis_ifc(f)[m.GlobalId]["arth"] for m in a[3:6])
