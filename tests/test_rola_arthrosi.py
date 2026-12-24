"""ΚΙΝ-02-Α (#406): PAGONIS_Arthrosi ROLL στην κουρτίνα των ρολών — συνθετικό IFC (κουτί, οδηγοί, φυλλαράκια)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.project
import ifcopenshell.util.element as uel
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.glb_arthroseis import arthroseis_ifc
from pagonis_bim.rola_arthrosi import Rythmiseis, arxeio_anaforas, efarmose, fortose_rythmiseis


def _ifc(
    p: Path, *, peristrofi: bool = False, klasi_meron: str = "IfcShadingDevice", synolo: bool = False
) -> dict[str, str]:
    """Αρχείο σε mm. Ρολό πλάτους 1 m: κουτί 2,20–2,40, οδηγοί 0–2,20, 3 φυλλαράκια 1,00–2,20, ένα ρολό ενός
    σώματος και μία τέντα (δεν είναι ρολό). Με `peristrofi` το ρολό είναι στραμμένο 90° γύρω από το Z. Με
    `klasi_meron` τα μέρη είναι άλλης κλάσης (NOTDEFINED)· με `synolo` το ρολό είναι μέρος IfcElementAssembly."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="Δ")
    ifcopenshell.api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.run("context.add_context", f, context_type="Model")
    ctx = ifcopenshell.api.run(
        "context.add_context",
        f,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model,
    )
    orofos = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[orofos], relating_object=ergo)
    R = np.eye(4)
    if peristrofi:
        R[:3, :3] = [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
    vasi = np.array([5.0, 3.0, 10.0])  # θέση του ρολού στον κόσμο (μ.)

    def stoixeio(
        onoma: str, x: float, z: float, dx: float, dz: float, pd: str = "SHUTTER", klasi: str = "IfcShadingDevice"
    ) -> Any:
        e = ifcopenshell.api.run("root.create_entity", f, ifc_class=klasi, name=onoma)
        e.PredefinedType = pd if klasi == "IfcShadingDevice" else "NOTDEFINED"
        rep = ifcopenshell.api.run(
            "geometry.add_wall_representation", f, context=ctx, length=dx, height=dz, thickness=0.02
        )
        ifcopenshell.api.run("geometry.assign_representation", f, product=e, representation=rep)
        m = R.copy()
        m[:3, 3] = vasi + R[:3, :3] @ np.array([x, 0.0, z])
        ifcopenshell.api.run("geometry.edit_object_placement", f, product=e, matrix=m)
        return e

    gon = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcShadingDevice", name="Ρολό Α")
    gon.PredefinedType = "SHUTTER"
    if synolo:
        ss = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcElementAssembly", name="Κούφωμα με ρολό")
        ifcopenshell.api.run("spatial.assign_container", f, products=[ss], relating_structure=orofos)
        ifcopenshell.api.run("aggregate.assign_object", f, products=[gon], relating_object=ss)
    else:
        ifcopenshell.api.run("spatial.assign_container", f, products=[gon], relating_structure=orofos)
    kl = klasi_meron
    meri = [
        stoixeio("ΚΟΥΤΙ_ΡΟΛΟΥ", 0.0, 2.2, 1.0, 0.2, klasi=kl),
        stoixeio("ΟΔΗΓΟΣ_1", 0.0, 0.0, 0.03, 2.2, klasi=kl),
        stoixeio("ΟΔΗΓΟΣ_2", 0.97, 0.0, 0.03, 2.2, klasi=kl),
        stoixeio("ΦΥΛΛΑΡΑΚΙ_1", 0.03, 1.4, 0.94, 0.8, klasi=kl),
        stoixeio("ΦΥΛΛΑΡΑΚΙ_2", 0.03, 1.2, 0.94, 0.2, klasi=kl),
        stoixeio("ΤΕΛΕΥΤΑΙΟ_ΦΥΛΛΑΡΑΚΙ", 0.03, 1.0, 0.94, 0.2, klasi=kl),
    ]
    ifcopenshell.api.run("aggregate.assign_object", f, products=meri, relating_object=gon)
    monoblok = stoixeio("Ρολό ενός σώματος", 3.0, 0.0, 1.0, 2.4)
    tenta = stoixeio("Τέντα", 6.0, 2.5, 2.0, 0.1, pd="AWNING")
    f.write(str(p))
    ids = {m.Name: m.GlobalId for m in meri}
    ids.update({"gonas": gon.GlobalId, "monoblok": monoblok.GlobalId, "tenta": tenta.GlobalId})
    return ids


def _pset(p: Path, gid: str) -> dict[str, Any]:
    f = ifcopenshell.open(str(p))  # κρατιέται ζωντανό όσο διαβάζεται το στοιχείο
    return dict(uel.get_psets(f.by_guid(gid)).get("PAGONIS_Arthrosi") or {})


def test_kourtina_pairnei_roll_ta_ypoloipa_tipota(tmp_path: Path) -> None:
    ids = _ifc(tmp_path / "a.ifc")
    ap = efarmose(tmp_path / "a.ifc", tmp_path / "out" / "b.ifc")
    s = ap.anafora["synopsi"]
    assert s == {"rola": 2, "me_arthrosi": 1, "meri_kourtinas": 3, "paraleipsi": 1, "mi_efarmosimo": 0}
    assert ap.anafora["paraleipseis"] == [
        {"gid": ids["monoblok"], "onoma": "Ρολό ενός σώματος", "logos": "ρολό ενός σώματος, χωρίς χωριστή κουρτίνα"}
    ]
    rolo = ap.anafora["rola"][0]
    assert rolo["kouti"] == ids["ΚΟΥΤΙ_ΡΟΛΟΥ"]
    assert sorted(x["gid"] for x in rolo["akinita"]) == sorted([ids["ΟΔΗΓΟΣ_1"], ids["ΟΔΗΓΟΣ_2"]])
    assert all(x["logos"].startswith("χωρίς πηγή") for x in rolo["akinita"])
    assert rolo["diadromi_m"] == pytest.approx(1.2)
    b = tmp_path / "out" / "b.ifc"
    p = _pset(b, ids["ΦΥΛΛΑΡΑΚΙ_2"])
    assert p["JointType"] == "ROLL" and p["Mode"] == "TYLIGMA" and p["ParentGlobalId"] == ids["ΚΟΥΤΙ_ΡΟΛΟΥ"]
    assert (p["LowerLimit"], p["UpperLimit"], p["DefaultValue"]) == (0.0, pytest.approx(1200.0), 0.0)  # mm
    # γραμμή τυλίγματος στο τοπικό του φυλλαρακιού (mm): κέντρο της κάτω έδρας του κουτιού = κόσμος (5,5 · 3,01 · 12,2)
    assert p["AxisLocation"] == pytest.approx([470.0, 10.0, 1000.0], abs=1e-3)
    assert p["AxisDirection"] == pytest.approx([0.0, 0.0, 1.0])
    for onoma in ("ΚΟΥΤΙ_ΡΟΛΟΥ", "ΟΔΗΓΟΣ_1", "ΟΔΗΓΟΣ_2"):
        assert _pset(b, ids[onoma]) == {}
    assert _pset(b, ids["monoblok"]) == {} and _pset(b, ids["tenta"]) == {}
    # η είσοδος δεν άλλαξε
    assert all(not _pset(tmp_path / "a.ifc", g) for g in ids.values())


def test_glb_arthroseis_diavazei_kosmo_y_pano_metra(tmp_path: Path) -> None:
    """Η εξαγωγή στο 3D: όλη η κουρτίνα δείχνει την ίδια γραμμή τυλίγματος (κόσμος Y πάνω, μέτρα), και με στροφή."""
    for peristrofi in (False, True):
        d = tmp_path / str(peristrofi)
        d.mkdir()
        ids = _ifc(d / "a.ifc", peristrofi=peristrofi)
        efarmose(d / "a.ifc", d / "b.ifc")
        fb = ifcopenshell.open(str(d / "b.ifc"))
        apo = arthroseis_ifc(fb)
        grammes = []
        for onoma in ("ΦΥΛΛΑΡΑΚΙ_1", "ΦΥΛΛΑΡΑΚΙ_2", "ΤΕΛΕΥΤΑΙΟ_ΦΥΛΛΑΡΑΚΙ"):
            (a,) = apo[ids[onoma]]["arth"]
            assert a["AxisDirection"] == pytest.approx([0.0, 1.0, 0.0], abs=1e-9)
            assert (a["LowerLimit"], a["UpperLimit"]) == (0.0, pytest.approx(1.2))
            grammes.append(a["AxisLocation"])
        assert all(g[1] == pytest.approx(12.2) for g in grammes)
        assert all(g == pytest.approx(grammes[0]) for g in grammes)
        assert "arth" not in apo.get(ids["ΚΟΥΤΙ_ΡΟΛΟΥ"], {}) and "arth" not in apo.get(ids["ΟΔΗΓΟΣ_1"], {})


def test_paraleipseis_me_logo(tmp_path: Path) -> None:
    _ifc(tmp_path / "a.ifc")
    ap = efarmose(tmp_path / "a.ifc", tmp_path / "b.ifc", Rythmiseis(kouti="^ΤΙΠΟΤΑ"))
    assert ap.anafora["synopsi"]["me_arthrosi"] == 0
    assert any("0 κουτιά" in x["logos"] for x in ap.anafora["paraleipseis"])
    ap = efarmose(tmp_path / "a.ifc", tmp_path / "c.ifc", Rythmiseis(kourtina="^ΤΙΠΟΤΑ"))
    assert any("χωρίς μέρη κουρτίνας" in x["logos"] for x in ap.anafora["paraleipseis"])
    # δεύτερη εκτέλεση πάνω στην έξοδο: τα μέρη έχουν ήδη άρθρωση, δεν αντικαθίστανται
    efarmose(tmp_path / "a.ifc", tmp_path / "d.ifc")
    ap = efarmose(tmp_path / "d.ifc", tmp_path / "e.ifc")
    assert ap.anafora["synopsi"]["me_arthrosi"] == 0
    assert any("ήδη" in x["logos"] for x in ap.anafora["paraleipseis"])


@pytest.mark.parametrize("klasi", ["IfcBuildingElementProxy", "IfcShadingDevice"])
def test_meri_allis_klasis_den_xanontai(tmp_path: Path, klasi: str) -> None:
    """#409 ΑΛΛΑΓΕΣ: ρολό SHUTTER με μέρη άλλης κλάσης ή NOTDEFINED μετριέται και επεξεργάζεται κανονικά·
    όταν τα ονόματα δεν ταιριάζουν, βγαίνει παράλειψη με την κλάση/τύπο των μερών (ποτέ σιωπηλή απώλεια)."""
    ids = _ifc(tmp_path / "a.ifc", klasi_meron=klasi)
    ap = efarmose(tmp_path / "a.ifc", tmp_path / "b.ifc")
    s = ap.anafora["synopsi"]
    assert (s["rola"], s["me_arthrosi"], s["meri_kourtinas"]) == (2, 1, 3)
    assert _pset(tmp_path / "b.ifc", ids["ΦΥΛΛΑΡΑΚΙ_1"])["ParentGlobalId"] == ids["ΚΟΥΤΙ_ΡΟΛΟΥ"]
    ap = efarmose(tmp_path / "a.ifc", tmp_path / "c.ifc", Rythmiseis(kouti="^ΤΙΠΟΤΑ"))
    (x,) = [x for x in ap.anafora["paraleipseis"] if x["gid"] == ids["gonas"]]
    eidos = "IfcBuildingElementProxy/NOTDEFINED ×6" if klasi != "IfcShadingDevice" else "IfcShadingDevice/SHUTTER ×6"
    assert "0 κουτιά" in x["logos"] and eidos in x["logos"]


def test_rolo_mesa_se_synolo_metraei_mia_fora(tmp_path: Path) -> None:
    """#409 ΑΛΛΑΓΕΣ: ρολό μέσα σε IfcElementAssembly δεν γίνεται «μέρος» του συνόλου ούτε βγάζει ψεύτικη παράλειψη."""
    ids = _ifc(tmp_path / "a.ifc", synolo=True)
    ap = efarmose(tmp_path / "a.ifc", tmp_path / "b.ifc")
    assert ap.anafora["synopsi"] == {
        "rola": 2,
        "me_arthrosi": 1,
        "meri_kourtinas": 3,
        "paraleipsi": 1,
        "mi_efarmosimo": 0,
    }
    assert [x["gid"] for x in ap.anafora["paraleipseis"]] == [ids["monoblok"]]
    assert ap.anafora["rola"][0]["gid"] == ids["gonas"]


def test_exodos_kai_rythmiseis(tmp_path: Path) -> None:
    _ifc(tmp_path / "a.ifc")
    with pytest.raises(ValueError, match="νέο αρχείο"):
        efarmose(tmp_path / "a.ifc", tmp_path / "a.ifc")
    with pytest.raises(ValueError, match="public"):
        efarmose(tmp_path / "a.ifc", tmp_path / "public" / "b.ifc")
    efarmose(tmp_path / "a.ifc", tmp_path / "b.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        efarmose(tmp_path / "a.ifc", tmp_path / "b.ifc")
    with pytest.raises(ValueError, match="proepilogi"):
        fortose_rythmiseis(None, proepilogi=1.5)
    js = tmp_path / "r.json"
    js.write_text(json.dumps({"proepilogi": 0.5, "predefined": ["SHUTTER", "USERDEFINED"]}), encoding="utf-8")
    r = fortose_rythmiseis(js, leitourgia="ANOIGMA")
    assert (r.proepilogi, r.predefined, r.leitourgia, r.pigi) == (
        0.5,
        ("SHUTTER", "USERDEFINED"),
        "ANOIGMA",
        "χωρίς πηγή",
    )
    js.write_text(json.dumps({"lathos": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="άγνωστα"):
        fortose_rythmiseis(js)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ids = _ifc(tmp_path / "a.ifc")
    assert main(["rola-arthrosi", str(tmp_path / "a.ifc"), str(tmp_path / "b.ifc"), "--proepilogi", "0.5"]) == 0
    assert "με άρθρωση 1" in capsys.readouterr().out
    an = json.loads(arxeio_anaforas(tmp_path / "b.ifc").read_text(encoding="utf-8"))
    assert an["rythmiseis"]["proepilogi"] == 0.5 and an["eisodos"]["arxeio"] == "a.ifc"
    assert _pset(tmp_path / "b.ifc", ids["ΦΥΛΛΑΡΑΚΙ_1"])["DefaultValue"] == 0.5
    assert main(["rola-arthrosi", str(tmp_path / "a.ifc"), str(tmp_path / "b.ifc")]) == 2
    assert "υπάρχει ήδη" in capsys.readouterr().err


def test_korifes_stoixeiou_xwris_representation() -> None:
    """#461: στοιχείο χωρίς Representation → None (ούτε προσπάθεια γεωμετρίας)· το ίδιο όταν η γεωμετρία αποτυγχάνει."""
    from types import SimpleNamespace

    from pagonis_bim.rola_arthrosi import rola

    assert rola.korifes_stoixeiou(None, SimpleNamespace(Representation=None)) is None
    assert rola.korifes_stoixeiou(None, SimpleNamespace()) is None
