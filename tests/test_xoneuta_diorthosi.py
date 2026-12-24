"""ΦΩΤ-ΧΩΝ-01 (#106) βήμα 4: διόρθωση σε ΝΕΟ IFC — οπή, θήκη σκυροδέτησης, μικρότερος όγκος πλάκας."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.shape as ush
import numpy as np
import pytest

from pagonis_bim.fotistika.xoneuta import exagogi
from pagonis_bim.fotistika.xoneuta_diorthosi import PSET, arxeio_anaforas, diorthosi
from test_xoneuta import IP_IK, PLAKA, REC, SPOT, Ifc


def _ogkos(ifc: Path, onoma: str) -> float:
    f = ifcopenshell.open(str(ifc))
    plaka = next(p for p in f.by_type("IfcSlab") if p.Name == onoma)
    rythmiseis = ifcopenshell.geom.settings()
    return float(ush.get_volume(ifcopenshell.geom.create_shape(rythmiseis, plaka).geometry))


def _guids(ifc: Path) -> list[str]:
    f = ifcopenshell.open(str(ifc))
    return sorted(str(e.GlobalId) for e in f.by_type("IfcRoot"))


def _montelo(tmp_path: Path) -> tuple[Path, Any]:
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    fot = m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1_11_1", SPOT, **IP_IK, **REC)
    plaka2 = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2", (3000, 0, 2800, 5000, 2000, 3000))
    m.opi(plaka2, (3900, 900, 2800, 4100, 1100, 2900))  # ήδη με οπή, χωρίς θήκη
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_2", (3900, 900, 2760, 4100, 1100, 2800), **IP_IK, **REC)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΕΠΙΦΑΝΕΙΑΣ", (1500, 1500, 2760, 1600, 1600, 2800), **IP_IK)
    (tmp_path / "in").mkdir()
    return m.grapse(tmp_path / "in"), fot


def test_diorthosi_opi_thiki_kai_ogkos(tmp_path: Path) -> None:
    eisodos, fot = _montelo(tmp_path)
    prin = [e["kodikos"] for e in exagogi(eisodos).dedomena["evrimata"]]
    assert prin.count("XWNEYTO_XWRIS_THIKI") == 2 and prin.count("XWNEYTO_XWRIS_ESOXH") == 1
    ogkos_prin = _ogkos(eisodos, "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1")
    sha_prin = eisodos.read_bytes()
    exodos = tmp_path / "out" / "neo.ifc"
    ap = diorthosi(eisodos, exodos, vathos_m=0.10, perithorio_m=0.0)
    assert eisodos.read_bytes() == sha_prin  # η πηγή δεν αλλάζει
    s = ap.anafora["synopsi"]
    assert (s["opes"], s["thikes"], s["paraleipsi"]) == (1, 2, {})
    # 0,2 × 0,2 × 0,1 = 0,004 m³ λιγότερος όγκος στην πλάκα που δεν είχε οπή
    assert ogkos_prin - _ogkos(exodos, "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1") == pytest.approx(0.004, abs=1e-6)
    meta = exagogi(exodos).dedomena
    assert [e["kodikos"] for e in meta["evrimata"] if e["varytita"] == "sfalma"] == []
    f = ifcopenshell.open(str(exodos))
    thiki = next(
        t
        for t in f.by_type("IfcJunctionBox")
        if any(r.RelatingOpeningElement.VoidsElements[0].RelatingBuildingElement.Name == "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1"
               for r in t.FillsVoids)
    )  # fmt: skip
    assert thiki.PredefinedType == "POWER"
    assert uel.get_psets(thiki)[PSET]["VathosM"] == pytest.approx(0.10)
    g = next(x for x in ap.anafora["fotistika"] if x["global_id"] == fot.GlobalId)
    assert g["thiki"] == thiki.GlobalId and g["energeia"] == "opi_kai_thiki"
    d = json.loads(ap.periexomeno)
    assert d["eisodos"]["sha256"] != d["exodos"]["sha256"] and len(d["exodos"]["sha256"]) == 64


def test_diorthosi_idempotent_kai_ntetermistiki(tmp_path: Path) -> None:
    eisodos, _ = _montelo(tmp_path)
    a, b, c = (tmp_path / "out" / n for n in ("a.ifc", "b.ifc", "c.ifc"))
    diorthosi(eisodos, a)
    diorthosi(eisodos, b)
    assert _guids(a) == _guids(b)  # GlobalId ντετερμινιστικά (uuid5)
    ap = diorthosi(a, c)  # δεύτερη εκτέλεση πάνω στο αποτέλεσμα: τίποτα νέο
    assert (ap.anafora["synopsi"]["opes"], ap.anafora["synopsi"]["thikes"]) == (0, 0)
    assert _guids(c) == _guids(a)
    assert _ogkos(c, "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1") == pytest.approx(_ogkos(a, "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1"))


def test_diorthosi_den_xwraei_kai_asfaleia_exodou(tmp_path: Path) -> None:
    eisodos, _ = _montelo(tmp_path)
    ap = diorthosi(eisodos, tmp_path / "out" / "x.ifc", vathos_m=0.18)  # 0,2 − 0,04 = 0,16 < 0,18
    assert ap.anafora["synopsi"]["paraleipsi"] == {"den_xwraei": 1}
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(eisodos, eisodos, antikatastasi=True)
    with pytest.raises(ValueError, match="public"):
        diorthosi(eisodos, tmp_path / "public" / "x.ifc")
    with pytest.raises(ValueError, match="υπάρχει ήδη"):
        diorthosi(eisodos, tmp_path / "out" / "x.ifc")
    arxeio_anaforas(tmp_path / "out" / "x.ifc").write_text("{}", encoding="utf-8")
    diorthosi(eisodos, tmp_path / "out" / "x.ifc", antikatastasi=True)
    with pytest.raises(ValueError, match="βάθος"):
        diorthosi(eisodos, tmp_path / "out" / "y.ifc", vathos_m=0.0)


def test_entoli_xoneuta_diorthosi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import main

    eisodos, _ = _montelo(tmp_path)
    exodos = tmp_path / "out" / "neo.ifc"
    assert main(["xoneuta-diorthosi", str(eisodos), str(exodos)]) == 0
    assert "νέες οπές 1 · νέες θήκες 2" in capsys.readouterr().out
    assert json.loads(arxeio_anaforas(exodos).read_text(encoding="utf-8"))["synopsi"]["opes"] == 1
    assert main(["xoneuta-diorthosi", str(eisodos), str(exodos)]) == 2
    assert "υπάρχει ήδη" in capsys.readouterr().err


def test_diorthosi_elegxoi_prin_ti_thiki(tmp_path: Path) -> None:
    """Έλεγχος του #381: το den_xwraei και η σύγκρουση με δοκάρι ελέγχονται πριν φτιαχτεί η θήκη, και όταν η θέση
    έρχεται από υπάρχουσα εσοχή."""
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.opi(plaka, (900, 900, 2800, 1100, 1100, 2990))  # βαθιά εσοχή: 0,19 > 0,2 − 0,04
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΒΑΘΙΑ", SPOT, **IP_IK, **REC)
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2", (3000, 0, 2800, 5000, 2000, 3000))
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΔΟΚΑΡΙ", (3900, 900, 2760, 4100, 1100, 2800), **IP_IK, **REC)
    dokari = m.stoixeio("IfcBeam", "Δ_ΜΕΣΑ", (4000, 0, 2500, 4250, 2000, 3000))
    (tmp_path / "in").mkdir()
    eisodos = m.grapse(tmp_path / "in")
    ap = diorthosi(eisodos, tmp_path / "out" / "x.ifc")
    s = ap.anafora["synopsi"]
    assert (s["opes"], s["thikes"]) == (0, 0)
    assert s["paraleipsi"] == {"den_xwraei": 1, "sygkrousi_dokari": 1}
    g = next(x for x in ap.anafora["fotistika"] if x["onoma"] == "ΣΠΟΤ_ΔΟΚΑΡΙ")
    assert g["dokaria"] == [dokari.GlobalId]
    assert ifcopenshell.open(str(tmp_path / "out" / "x.ifc")).by_type("IfcJunctionBox") == ()


def test_diorthosi_pset_mikos_kai_topothetisi_opis(tmp_path: Path) -> None:
    """Έλεγχος του #381: τιμές Pset ως IfcLengthMeasure· η οπή τοποθετείται σχετικά με την πλάκα που τρυπά."""
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", (0, 0, 0, 2000, 2000, 200))
    ifcopenshell.api.geometry.edit_object_placement(
        m.f, product=plaka, matrix=np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 2.8], [0, 0, 0, 1]], dtype=float)
    )
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1", SPOT, **IP_IK, **REC)
    (tmp_path / "in").mkdir()
    eisodos = m.grapse(tmp_path / "in")
    ogkos_prin = _ogkos(eisodos, "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1")
    exodos = tmp_path / "out" / "x.ifc"
    diorthosi(eisodos, exodos, vathos_m=0.10, perithorio_m=0.0)
    assert ogkos_prin - _ogkos(exodos, "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1") == pytest.approx(0.004, abs=1e-6)
    f = ifcopenshell.open(str(exodos))
    opi = f.by_type("IfcOpeningElement")[0]
    assert opi.ObjectPlacement.PlacementRelTo == f.by_type("IfcSlab")[0].ObjectPlacement
    thiki = f.by_type("IfcJunctionBox")[0]
    ps = next(r.RelatingPropertyDefinition for r in thiki.IsDefinedBy if r.is_a("IfcRelDefinesByProperties"))
    assert {p.NominalValue.is_a() for p in ps.HasProperties} == {"IfcLengthMeasure"}
    assert [e["kodikos"] for e in exagogi(exodos).dedomena["evrimata"] if e["varytita"] == "sfalma"] == []
