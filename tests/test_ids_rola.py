"""ΚΙΝ-05 (#428): το IDS `ids/ROLA.ids` (ρολά κατά IFC4) με το IfcTester, πριν και μετά τα rola-domi / rola-arthrosi.

Συνθετικό IFC (τα ρολά του `test_rola_goneas`). Κανένα αρχείο μοντέλου στο git.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.util.element as uel
import pytest

from pagonis_bim.cli import main
from pagonis_bim.ids import elegxos
from pagonis_bim.rola_arthrosi import efarmose as arthrosi
from pagonis_bim.rola_domi import efarmose as domi
from pagonis_bim.rola_domi.domi import PSET_KOINO
from test_rola_goneas import _Ktirio

IDS = Path(__file__).resolve().parents[1] / "ids" / "ROLA.ids"


def _montelo(tmp_path: Path) -> Path:
    k = _Ktirio()
    k.koufoma("IfcWindow", "Π1", [*k.rolo(0.0, ot=True), *k.rolo(1.5, ot=True)])
    return k.grapse(tmp_path / "a.ifc")


def _apot(ifc: Path) -> dict[str, tuple[int, int]]:
    """Ανά προδιαγραφή (R01…): (στοιχεία που ελέγχθηκαν, αποτυχίες)."""
    r = elegxos(ifc, IDS)
    return {p["onoma"][:3]: (p["efarmosima"], p["apotyxies"]) for p in r.dedomena["prodiagrafes"]}


def test_to_ids_anoigei_kai_exei_pente_prodiagrafes(tmp_path: Path) -> None:
    r = elegxos(_montelo(tmp_path), IDS)
    assert r.dedomena["synopsi"]["prodiagrafes"] == 5
    assert r.dedomena["pigi_ids"]["ekdosi"] == "1.0"


def test_prin_kai_meta(tmp_path: Path) -> None:
    a = _montelo(tmp_path)
    # πριν: τα 14 χύμα μέρη είναι το καθένα «SHUTTER» χωρίς Pset_ShadingDeviceCommon· κανένα ρολό ως σύνολο
    assert _apot(a) == {"R01": (14, 14), "R02": (0, 0), "R03": (0, 0), "R04": (0, 0), "R05": (14, 14)}
    b, c = tmp_path / "b.ifc", tmp_path / "c.ifc"
    domi(a, b)
    # μετά το rola-domi: 2 ρολά με το τυπικό Pset· οι κουρτίνες χωρίς άρθρωση ακόμη
    # 2 κόμβοι κουρτίνας (R02) με 3 φυλλαράκια ο καθένας (R04)
    pr = _apot(b)
    assert pr["R01"] == (2, 0) and pr["R03"][1] == 0 and pr["R04"] == (6, 0)
    assert pr["R02"] == (2, 2)
    arthrosi(b, c)
    meta = _apot(c)
    # R05: ο παραμετρικός τύπος λείπει ως το rola-parametriko (#505· το δοκιμάζει το test_rola_parametriko)
    assert meta == {"R01": (2, 0), "R02": (2, 0), "R03": (pr["R03"][0], 0), "R04": (6, 0), "R05": (2, 2)}


def test_arthrosi_se_fyllaraki_kokkinizei_R04(tmp_path: Path) -> None:
    b, c = tmp_path / "b.ifc", tmp_path / "c.ifc"
    domi(_montelo(tmp_path), b)
    arthrosi(b, c)
    f = ifcopenshell.open(str(c))
    fyllo: Any = next(x for x in f.by_type("IfcShadingDevice") if x.ObjectType == "ΦΥΛΛΑΡΑΚΙ")
    ps = ifcopenshell.api.pset.add_pset(f, product=fyllo, name="PAGONIS_Arthrosi")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"JointType": "ROLL"})
    d = tmp_path / "d.ifc"
    f.write(str(d))
    assert _apot(d)["R04"] == (6, 1)


def test_pset_koino_sto_rolo(tmp_path: Path) -> None:
    b = tmp_path / "b.ifc"
    domi(_montelo(tmp_path), b, mixaniko=False)
    f = ifcopenshell.open(str(b))
    (rolo, *_) = [x for x in f.by_type("IfcShadingDevice") if x.PredefinedType == "SHUTTER"]
    assert uel.get_psets(rolo)[PSET_KOINO] == {
        "id": uel.get_psets(rolo)[PSET_KOINO]["id"],
        "ShadingDeviceType": "MOVABLE",
        "MechanicalOperated": False,
    }
    # ντετερμινιστικά: ίδια είσοδος ⇒ ίδιο GlobalId του Pset
    b2 = tmp_path / "b2.ifc"
    domi(tmp_path / "a.ifc", b2, mixaniko=False)
    f2 = ifcopenshell.open(str(b2))
    gid = [g.by_id(uel.get_psets(g.by_guid(rolo.GlobalId))[PSET_KOINO]["id"]).GlobalId for g in (f, f2)]
    assert gid[0] == gid[1]


def test_xoris_mixaniko_den_grafetai(tmp_path: Path) -> None:
    b = tmp_path / "b.ifc"
    domi(_montelo(tmp_path), b)
    f = ifcopenshell.open(str(b))
    ps = [uel.get_psets(x).get(PSET_KOINO) for x in f.by_type("IfcShadingDevice") if x.PredefinedType == "SHUTTER"]
    assert ps and all(p is not None and "MechanicalOperated" not in p for p in ps)


def test_arthrosi_sto_kouti_kokkinizei_R03(tmp_path: Path) -> None:
    b, c = tmp_path / "b.ifc", tmp_path / "c.ifc"
    domi(_montelo(tmp_path), b)
    arthrosi(b, c)
    f = ifcopenshell.open(str(c))
    kouti: Any = next(x for x in f.by_type("IfcShadingDevice") if x.ObjectType == "ΚΟΥΤΙ")
    ps = ifcopenshell.api.pset.add_pset(f, product=kouti, name="PAGONIS_Arthrosi")
    ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"JointType": "ROLL"})
    d = tmp_path / "d.ifc"
    f.write(str(d))
    assert _apot(d)["R03"][1] == 1


def test_lathos_typos_skiasis(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="ShadingDeviceType"):
        domi(_montelo(tmp_path), tmp_path / "b.ifc", typos_skiasis="ROLO")


def test_cli_mixaniko(tmp_path: Path) -> None:
    a = _montelo(tmp_path)
    assert main(["rola-domi", str(a), str(tmp_path / "b.ifc"), "--mixaniko", "nai"]) == 0
    f = ifcopenshell.open(str(tmp_path / "b.ifc"))
    rolo = next(x for x in f.by_type("IfcShadingDevice") if x.PredefinedType == "SHUTTER")
    assert uel.get_psets(rolo)[PSET_KOINO]["MechanicalOperated"] is True
