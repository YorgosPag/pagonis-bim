"""ΣΤΑΘ-01: στάθμες FFL / SSL ανά όροφο, μία πηγή για dedomena3d και tomi."""

from __future__ import annotations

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
import numpy as np
import pytest

from pagonis_bim.dedomena3d import epikyrosi, exagogi
from pagonis_bim.dedomena3d import stathmes as st
from pagonis_bim.tomi import apo_parametrous, tome


def ftiaxe(diadromi: Path, *, z_ktiriou: float = 0.0, plakes: bool = True, pachos_plakas: float = 0.2) -> Path:
    """Δύο όροφοι (FFL 0 και 3 μ.· Elevation σε mm). Η πλάκα κάθε ορόφου έχει άνω παρειά στο FFL (SSL = FFL − 0)."""
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="STATH")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    oikopedo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="O")
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[oikopedo], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=oikopedo)
    if z_ktiriou:
        m = np.eye(4)
        m[2, 3] = z_ktiriou
        ifcopenshell.api.geometry.edit_object_placement(f, product=ktirio, matrix=m)
    for onoma, ypsos_mm in (("01", 0.0), ("02", 3000.0)):
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
        o.Elevation = ypsos_mm
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        if plakes:
            p = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSlab", predefined_type="FLOOR", name=f"P{onoma}")
            ifcopenshell.api.spatial.assign_container(f, products=[p], relating_structure=o)
            rep = ifcopenshell.api.geometry.add_wall_representation(
                f, context=ctx, length=4.0, height=pachos_plakas, thickness=3.0
            )
            ifcopenshell.api.geometry.assign_representation(f, product=p, representation=rep)
            m = np.eye(4)
            m[:3, 3] = (0.0, 0.0, z_ktiriou + ypsos_mm / 1000.0 - pachos_plakas)
            ifcopenshell.api.geometry.edit_object_placement(f, product=p, matrix=m)
    f.write(str(diadromi))
    return Path(diadromi)


def _timi(lista: list[dict[str, Any]], onoma: str, kleidi: str) -> Any:
    return next(s for s in lista if s["onoma"] == onoma)[kleidi]


def test_ffl_kai_ssl_dyo_orofon(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "a.ifc")))
    s = st.stathmes(f)
    assert [x["onoma"] for x in s] == ["01", "02"]
    assert [x["ffl_m"] for x in s] == [0.0, 3.0]
    assert [x["ssl_m"] for x in s] == pytest.approx([0.0, 3.0])
    assert [x["ffl_sxetiko_m"] for x in s] == [0.0, 3.0]
    assert [x["diafora_ffl_ssl_m"] for x in s] == pytest.approx([0.0, 0.0], abs=1e-6)
    assert all(x["pigi_ssl"] for x in s) and st.anafores(s) == []


def test_ssl_pio_kato_apo_ffl_kai_diafora_ektos_oriwn(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "b.ifc")))
    # μετακινούμε την πλάκα του 02 κατά −0,4 μ.: FFL − SSL = 0,4 > 0,25 ⇒ γραμμή αναφοράς (όχι σφάλμα)
    for p in f.by_type("IfcSlab"):
        if p.Name == "P02":
            m = np.eye(4)
            m[:3, 3] = (0.0, 0.0, 3.0 - 0.2 - 0.4)
            ifcopenshell.api.geometry.edit_object_placement(f, product=p, matrix=m)
    s = st.stathmes(f)
    assert _timi(s, "02", "diafora_ffl_ssl_m") == pytest.approx(0.4, abs=1e-6)
    an = st.anafores(s)
    assert [(a["kodikos"], a["orofos"]) for a in an] == [("STATHMI-DIAFORA", "02")]


def test_orofos_xoris_plaka_dinei_none_kai_anafora(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "c.ifc", plakes=False)))
    s = st.stathmes(f)
    assert all(x["ssl_m"] is None and x["pigi_ssl"] is None for x in s)
    assert {a["kodikos"] for a in st.anafores(s)} == {"STATHMI-XORIS-PLAKA"}


def test_ktirio_metatopismeno_kata_z(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path / "d.ifc", z_ktiriou=1.5)))
    s = st.stathmes(f)
    assert [x["ffl_m"] for x in s] == [1.5, 4.5]
    assert [x["ffl_sxetiko_m"] for x in s] == [0.0, 3.0]
    assert [x["ssl_m"] for x in s] == pytest.approx([1.5, 4.5])


def test_idia_stathmi_se_dedomena3d_kai_tomi(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path / "e.ifc", z_ktiriou=1.5)
    ap3d = exagogi(ifc)
    assert epikyrosi("index", ap3d.index) == []
    ffl3d = [(s["onoma"], s["ffl_m"]) for s in ap3d.index["stathmes"]]
    assert ffl3d == [("01", 1.5), ("02", 4.5)]
    # στο tomi δεν υπάρχουν στοιχεία ⇒ δεν υπάρχουν στάθμες· ο ίδιος κώδικας δίνει τις τιμές του A-ANNO-ELEV
    f = ifcopenshell.open(str(ifc))
    assert [(o.Name, y) for o, y in st.orofoi_kosmou(f)] == ffl3d
    ap = tome(ifc, apo_parametrous("x", 2.0, "+", 5.0, "A-A"))
    assert [(s["onoma"], s["ypsometro_m"]) for s in ap.dedomena["staxmes"]] == ffl3d


def test_ntetermınismos_kai_metallaxi_stathmis(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path / "g.ifc")
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.arxeia == b.arxeia
    allagmeni = [dict(s, ffl_m=s["ffl_m"] + 0.01) for s in a.index["stathmes"]]
    assert allagmeni != a.index["stathmes"]  # η σύγκριση στο τεστ παραπάνω θα έβγαινε κόκκινη
