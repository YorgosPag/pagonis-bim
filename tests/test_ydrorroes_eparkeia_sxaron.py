"""ΜΟΥΦ-05: επάρκεια σχαρών με τον πίνακα 19 ΤΟΤΕΕ 2412/86 (συνθετικό μοντέλο, μόνο ανάγνωση)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import pytest
from _pytest.monkeypatch import MonkeyPatch

from pagonis_bim.cli import main
from pagonis_bim.ydrorroes import diorthosi, elegxos
from pagonis_bim.ydrorroes.eparkeia_sxaron import PSET, _diametros_mm, eparkeia, grapse, md_bytes
from test_ydrorroes import _klasiko


def _syndedemeno(tmp_path: Path, *, pset: dict[str, Any] | None) -> Path:
    """Σχάρα συνδεδεμένη με κατακόρυφη υδρορροή· προαιρετικά με Pset."""
    neo = tmp_path / "neo.ifc"
    diorthosi(_klasiko(tmp_path), neo)
    d = elegxos(neo).dedomena["sxares"][0]
    assert d["syndedemeni"]
    f = ifcopenshell.open(str(neo))
    if pset is not None:
        s = f.by_type("IfcWasteTerminal")[0]
        ifcopenshell.api.pset.edit_pset(
            f, pset=ifcopenshell.api.pset.add_pset(f, product=s, name=PSET), properties=pset
        )
    p = tmp_path / "me_pset.ifc"
    f.write(str(p))
    return p


def _ed(mp: MonkeyPatch, mm: float | None) -> None:
    mp.setattr("pagonis_bim.ydrorroes.eparkeia_sxaron._diametros_mm", lambda _f, _e: mm)


def _mia(a: Any) -> dict[str, Any]:
    (g,) = a.dedomena["sxares"]
    return dict(g)


def test_entaxei_kai_aneparkis(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    _ed(monkeypatch, 100.0)
    # ΕΔ 100, 1:100 ⇒ επιτρεπόμενη Qr 4,5 l/s· Qr = ψ·F·300/10000
    p = _syndedemeno(tmp_path, pset={"F_m2": 100.0, "Psi": 1.0, "Klisi": "1:100"})
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    g = _mia(eparkeia(p))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == sha  # η είσοδος δεν αλλάζει
    assert g["katastasi"] == "ΕΝΤΑΞΕΙ" and g["qr_l_s"] == pytest.approx(3.0) and g["epitrepti_qr_l_s"] == 4.5
    p2 = _syndedemeno(tmp_path / "b", pset={"F_m2": 200.0, "Psi": 1.0, "Klisi": "1:100"})
    g2 = _mia(eparkeia(p2))
    assert g2["katastasi"] == "ΑΝΕΠΑΡΚΗΣ" and g2["qr_l_s"] == pytest.approx(6.0)
    assert "6 l/s > 4.5 l/s" in g2["aitia"]


def test_klisi_me_komma_kai_psi(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    _ed(monkeypatch, 100.0)
    p = _syndedemeno(tmp_path, pset={"F_m2": 100.0, "Psi": 0.8, "Klisi": "1:66,7"})
    g = _mia(eparkeia(p))
    assert g["klisi"] == "1:66.7" and g["epitrepti_qr_l_s"] == 5.5 and g["qr_l_s"] == pytest.approx(2.4)


def test_xoris_dedomena_onoma_kai_guid(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    _ed(monkeypatch, 100.0)
    for pset in (None, {"Psi": 1.0, "Klisi": "1:100"}, {"F_m2": 50.0, "Psi": 1.5, "Klisi": "1:100"}):
        p = _syndedemeno(tmp_path / str(id(pset)), pset=pset)
        a = eparkeia(p)
        g = _mia(a)
        assert g["katastasi"] == "ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ" and g["qr_l_s"] is None and g["global_id"] and g["onoma"]
        assert "ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ" in md_bytes(a).decode()
    g = _mia(eparkeia(_syndedemeno(tmp_path / "k", pset={"F_m2": 50.0, "Psi": 1.0, "Klisi": "1:80"})))
    assert g["katastasi"] == "ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ" and "Klisi" in g["aitia"]


def test_orthogoniki_ektos_pinaka(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    _ed(monkeypatch, None)
    # τα κουτιά του συνθετικού μοντέλου δεν έχουν κυκλικό προφίλ: καμία μετατροπή σε «ισοδύναμη ΕΔ»
    p = _syndedemeno(tmp_path, pset={"F_m2": 10.0, "Psi": 1.0, "Klisi": "1:100"})
    g = _mia(eparkeia(p))
    assert g["katastasi"] == "ΕΚΤΟΣ ΠΙΝΑΚΑ 19" and g["ed_mm"] is None and g["epitrepti_qr_l_s"] is None


def test_ed_mikroteri_apo_50_kai_endiamesi(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    pset = {"F_m2": 1.0, "Psi": 1.0, "Klisi": "1:50"}
    p = _syndedemeno(tmp_path, pset=pset)
    _ed(monkeypatch, 40.0)
    assert _mia(eparkeia(p))["katastasi"] == "ΕΚΤΟΣ ΠΙΝΑΚΑ 19"
    # ΕΔ 110 ⇒ ο πίνακας δίνει την αμέσως μικρότερη ΕΔ (100, συντηρητικά)
    _ed(monkeypatch, 110.0)
    g = _mia(eparkeia(p))
    assert g["ed_pinaka_mm"] == 100 and g["epitrepti_qr_l_s"] == 6.4 and g["katastasi"] == "ΕΝΤΑΞΕΙ"


@pytest.mark.parametrize(("raw", "dim", "mm"), [("METERS", 0.1, 100.0), ("MILLIMETERS", 100.0, 100.0)])
def test_diametros_mm_kykliko_profil(raw: str, dim: float, mm: float) -> None:
    import ifcopenshell.api.project
    import ifcopenshell.api.root
    import ifcopenshell.api.unit

    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="X")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": raw})
    y = ifcopenshell.api.root.create_entity(f, ifc_class="IfcPipeSegment", name="Y")
    assert _diametros_mm(f, y) is None  # χωρίς παράσταση
    pt = f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0))
    for profil in (
        f.create_entity("IfcCircleProfileDef", ProfileType="AREA", Radius=dim / 2),
        f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=dim, YDim=dim),
    ):
        stereo = f.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=profil,
            Position=f.create_entity("IfcAxis2Placement3D", Location=pt),
            ExtrudedDirection=f.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)),
            Depth=1.0,
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=f.create_entity("IfcGeometricRepresentationContext", ContextType="Model"),
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[stereo],
        )
        y.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[rep])
        assert _diametros_mm(f, y) == (mm if profil.is_a("IfcCircleProfileDef") else None)


def test_asyndeti_sxara(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    f = ifcopenshell.open(str(eis))
    s = f.by_type("IfcWasteTerminal")[0]
    ifcopenshell.api.pset.edit_pset(
        f,
        pset=ifcopenshell.api.pset.add_pset(f, product=s, name=PSET),
        properties={"F_m2": 5.0, "Psi": 1.0, "Klisi": "1:50"},
    )
    p = tmp_path / "asyndeti.ifc"
    f.write(str(p))
    g = _mia(eparkeia(p))
    assert g["katastasi"] == "ΧΩΡΙΣ ΔΕΔΟΜΕΝΑ" and "υδρορροή" in g["aitia"]


def test_grapse_kai_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: MonkeyPatch) -> None:
    _ed(monkeypatch, 100.0)
    p = _syndedemeno(tmp_path, pset={"F_m2": 200.0, "Psi": 1.0, "Klisi": "1:100"})
    exodos = tmp_path / "out"
    assert main(["sxares-eparkeia", str(p), str(exodos), "--anatheorisi", "P10"]) == 1  # ανεπαρκής
    d = json.loads((exodos / "sxares_eparkeia.json").read_text(encoding="utf-8"))
    assert d["synolo"]["aneparkeis"] == 1 and d["pigi_ifc"]["anatheorisi"] == "P10"
    sha = (exodos / "sxares_eparkeia.json.sha256").read_text(encoding="utf-8").split()[0]
    assert sha == hashlib.sha256((exodos / "sxares_eparkeia.json").read_bytes()).hexdigest()
    assert main(["sxares-eparkeia", str(p), str(exodos)]) == 2  # υπάρχει ήδη αναφορά
    assert main(["sxares-eparkeia", str(p), str(exodos), "--force"]) == 1
    with pytest.raises(ValueError, match="public"):
        grapse(eparkeia(p), tmp_path / "public" / "x")
    capsys.readouterr()


def _kykliki_ydrorroi(p: Path) -> Path:
    """Όλα τα τμήματα υδρορροής (τετράγωνα 0,12 m) γίνονται κυκλικά ίδιας διαμέτρου: ίδια θέση, ΕΔ 120 mm."""
    f = ifcopenshell.open(str(p))
    for y in f.by_type("IfcPipeSegment"):
        for r in y.Representation.Representations:
            for it in r.Items:
                if it.is_a("IfcExtrudedAreaSolid") and it.SweptArea.is_a("IfcRectangleProfileDef"):
                    it.SweptArea = f.create_entity(
                        "IfcCircleProfileDef", ProfileType="AREA", Radius=float(it.SweptArea.XDim) / 2
                    )
    q = p.with_name("kykliki.ifc")
    f.write(str(q))
    return q


def test_qr_pano_apo_olo_ton_pinaka_einai_aneparkis(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    """#366 εύρημα 7: Qr πάνω από τη μεγαλύτερη τιμή του πίνακα ⇒ ΑΝΕΠΑΡΚΗΣ (σφάλμα), όχι «ΕΚΤΟΣ ΠΙΝΑΚΑ 19»."""
    _ed(monkeypatch, 300.0)
    g = _mia(eparkeia(_syndedemeno(tmp_path, pset={"F_m2": 10000.0, "Psi": 1.0, "Klisi": "1:100"})))
    assert g["qr_l_s"] == pytest.approx(300.0) and g["epitrepti_qr_l_s"] == 83.5 and g["katastasi"] == "ΑΝΕΠΑΡΚΗΣ"


@pytest.mark.xfail(
    strict=True,
    reason="#366 εύρημα 7: το ydrorroes.elegxos δέχεται μόνο τμήματα-κουτιά (OXI-KOUTI για κύλινδρο), άρα η ΕΔ "
    "από IfcCircleProfileDef δεν φτάνει ποτέ στον έλεγχο· κυκλικές διατομές με το #379 (ΥΔΡ-ΚΥΚΛ-01)",
)
def test_apo_akri_se_akri_kykliki_ydrorroi(tmp_path: Path) -> None:
    """Χωρίς monkeypatch: κυκλική υδρορροή ΕΔ 120 ⇒ πίνακας 118 mm, 7,0 l/s στο 1:100, Qr 3 l/s ⇒ ΕΝΤΑΞΕΙ."""
    g = _mia(eparkeia(_kykliki_ydrorroi(_syndedemeno(tmp_path, pset={"F_m2": 100.0, "Psi": 1.0, "Klisi": "1:100"}))))
    assert g["ed_mm"] == pytest.approx(120.0) and g["ed_pinaka_mm"] == 118 and g["katastasi"] == "ΕΝΤΑΞΕΙ"
