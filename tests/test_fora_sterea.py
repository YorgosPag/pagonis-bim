"""ΦΟΡΑ-01, πύλη έκδοσης: ανοιχτό, αναποδογυρισμένο ή στερεό πάνω σε κούφωμα σταματά, το σωστό περνά (συνθετικό IFC)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.fora import elegxos_stereon, metra
from test_fora import _TRI, kouti

T = np.array(_TRI, dtype=np.int64)
TOIXOS = (0, 0, 0, 3000, 250, 2700)
KOUFOMA = (1000, 100, 900, 2000, 170, 2300)
ANOIGMA = (1000, -50, 900, 2000, 300, 2300)


def ftiaxe(p: Path, stoixeia: list[tuple[str, str, tuple[float, ...], Any]], anoigma_ston: str | None = None) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(f)  # mm
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )

    def vale(klasi: str, onoma: str, k: tuple[float, ...], tri: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=[tuple(map(float, q)) for q in kouti(*k)])
        fs = f.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=cl, CoordIndex=[tuple(int(i) + 1 for i in r) for r in tri]
        )
        sr = f.create_entity("IfcShapeRepresentation", soma, "Body", "Tessellation", [fs])
        e.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        return e

    for klasi, onoma, k, tri in stoixeia:
        e = vale(klasi, onoma, k, tri)
        if onoma == anoigma_ston:
            a = vale("IfcOpeningElement", "ΑΝΟΙΓΜΑ", ANOIGMA, T)
            ifcopenshell.api.feature.add_feature(f, feature=a, element=e)
    f.write(str(p))
    return p


def test_metra() -> None:
    s = kouti(0, 0, 0, 2, 1, 0.2)
    m = metra(s[T])
    assert m.eidos is None and m.ogkos == pytest.approx(0.4) and m.epifaneia == pytest.approx(5.2)
    assert metra(s[T[:, [0, 2, 1]]]).eidos == "anapodo"
    leipei = metra(s[T[2:]])
    assert leipei.eidos == "anoixto" and leipei.anoixti_opsi == pytest.approx(2.0)


def test_metra_den_eksartontai_apo_ti_thesi() -> None:
    """Κλειστό στερεό μακριά από την αρχή των αξόνων: ίδιος όγκος, κανένα ψεύτικο εύρημα."""
    s = kouti(0, 0, 0, 2, 1, 0.2) + np.array([4e5, 4.5e6, 100.0])
    assert metra(s[T]).ogkos == pytest.approx(0.4, abs=1e-5)
    assert metra(s[T]).eidos is None


def test_ta_lathos_stamatoun_kai_ta_sosta_pernoun(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lathos = ftiaxe(
        tmp_path / "l.ifc",
        [
            ("IfcSlab", "ΣΩΣΤΗ", TOIXOS, T),
            ("IfcSlab", "ΑΝΑΠΟΔΗ", TOIXOS, T[:, [0, 2, 1]]),
            ("IfcCovering", "ΧΩΡΙΣ_ΟΨΗ", TOIXOS, T[2:]),
        ],
    )
    a = elegxos_stereon(lathos)
    assert {e["onoma"]: e["eidos"] for e in a.anafora["stoixeia"]} == {"ΑΝΑΠΟΔΗ": "anapodo", "ΧΩΡΙΣ_ΟΨΗ": "anoixto"}
    assert a.lathos and a.arxeio is None
    anafora = tmp_path / "a.json"
    assert main(["fora", str(lathos), "--sterea", "--anafora", str(anafora)]) == 1
    assert "ανοιχτά 1 · αναποδογυρισμένα 1" in capsys.readouterr().out
    assert anafora.read_bytes() == a.periexomeno
    sosto = ftiaxe(tmp_path / "s.ifc", [("IfcSlab", "ΣΩΣΤΗ", TOIXOS, T)])
    assert main(["fora", str(sosto), "--sterea"]) == 0
    assert main(["fora", str(sosto), "--sterea", "--diorthosi", str(tmp_path / "n.ifc")]) == 2


def test_skepasmeno_koufoma(tmp_path: Path) -> None:
    """Τοίχος που περνά πάνω από παράθυρο σταματά· με άνοιγμα στη θέση του περνά· δίπλα του δεν μετρά."""
    k = ("IfcWindow", "ΠΑΡΑΘΥΡΟ", KOUFOMA, T)
    a = elegxos_stereon(ftiaxe(tmp_path / "a.ifc", [("IfcWall", "ΤΟΙΧΟΣ", TOIXOS, T), k]))
    assert [(e["onoma"], e["eidos"], e["koufoma_onoma"]) for e in a.anafora["stoixeia"]] == [
        ("ΤΟΙΧΟΣ", "skepazei", "ΠΑΡΑΘΥΡΟ")
    ]
    assert a.anafora["stoixeia"][0]["m2"] == pytest.approx(0.76 * 0.70)
    b = elegxos_stereon(ftiaxe(tmp_path / "b.ifc", [("IfcWall", "ΤΟΙΧΟΣ", TOIXOS, T), k], anoigma_ston="ΤΟΙΧΟΣ"))
    assert not b.lathos
    dipla = ("IfcWall", "ΤΟΙΧΟΣ", (2000, 0, 0, 3000, 250, 2700), T)
    assert not elegxos_stereon(ftiaxe(tmp_path / "c.ifc", [dipla, k])).lathos
