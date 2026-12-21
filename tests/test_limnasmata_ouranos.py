"""ΛΙΜ-01 (#88): «εκτεθειμένο» χωρίς IsExternal = πάνω τρίγωνα που βλέπουν τον ουρανό."""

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

from pagonis_bim.limnasmata import epikyrosi, exagogi
from pagonis_bim.limnasmata.ouranos import ektethimena_trigona

Kouti = tuple[float, float, float, float, float, float]
_OPSEIS = [(3, 2, 1, 0), (5, 6, 7, 4), (1, 5, 4, 0), (2, 6, 5, 1), (3, 7, 6, 2), (0, 4, 7, 3)]


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _trigona(k: Kouti) -> Any:
    v = np.asarray(_korifes(k))
    return np.asarray([v[[q[0], q[1], q[2]]] for q in _OPSEIS] + [v[[q[0], q[2], q[3]]] for q in _OPSEIS])


def test_skia_apo_allo_stoixeio() -> None:
    kato = _trigona((0, 0, 0, 4, 2, 0.2))  # πλάκα 4 × 2
    pano = _trigona((0, 0, 3, 2, 2, 3.2))  # στέγαστρο πάνω από το μισό
    idio = _trigona((5, 0, 0, 6, 1, 0.2))  # μακριά
    tri = {1: kato, 2: pano, 3: idio}
    ypo = {k: np.flatnonzero(_kath(t)[:, 2] > 0.7) for k, t in tri.items()}
    m = ektethimena_trigona(tri, ypo)
    kentra_x = kato[ypo[1]].mean(axis=1)[:, 0]
    assert list(m[1]) == list(kentra_x > 2)  # η κάτω πλάκα βρέχεται μόνο έξω από το στέγαστρο
    assert m[2].all() and m[3].all()
    assert ektethimena_trigona({}, {}) == {}


def _kath(t: Any) -> Any:
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return n / np.linalg.norm(n, axis=1)[:, None]


def _ifc(diadromi: Path) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="LIM")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)

    def stoixeio(klasi: str, onoma: str, k: Kouti) -> None:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e)
        fa: list[Any] = [list(q) for q in _OPSEIS]
        rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=[_korifes(k)], faces=[fa])
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)

    stoixeio("IfcSlab", "ΔΑΠΕΔΟ_ΜΕΣΑ", (0, 0, 0, 4, 4, 0.2))  # κάτω από τη στέγη: δεν ελέγχεται
    stoixeio("IfcSlab", "ΕΞΩΣΤΗΣ", (0, 4, 0, 4, 6, 0.2))  # επίπεδος, βρέχεται ⇒ klisi
    stoixeio("IfcSlab", "ΣΤΕΓΗ", (0, 0, 3, 4, 4, 3.2))  # επίπεδη, βρέχεται ⇒ klisi
    p = diadromi / "ouranos.ifc"
    f.write(str(p))
    return p


def test_ifc_xoris_isexternal(tmp_path: Path) -> None:
    d = exagogi(_ifc(tmp_path), "P04").dedomena
    assert d["parametroi"]["ektethimena"] == "ouranos" and epikyrosi(d) == []
    onomata = sorted({e["onoma"] for e in d["evrimata"]})
    assert onomata == ["ΕΞΩΣΤΗΣ", "ΣΤΕΓΗ"] and d["elegxthikan"] == 2
    exostis = next(e for e in d["evrimata"] if e["onoma"] == "ΕΞΩΣΤΗΣ" and e["eidos"] == "klisi")
    assert abs(exostis["emvado_m2"] - 8.0) < 1e-6
    assert any(a.startswith("LIM-OURANOS") and "2 στοιχεία" in a for a in d["anafores"])
    p = _ifc(tmp_path)
    assert exagogi(p).periexomeno == exagogi(p).periexomeno


def test_cli_ektethimena(tmp_path: Path) -> None:
    import json

    from pagonis_bim.cli import main

    p = _ifc(tmp_path)
    assert main(["limnasmata", str(p), str(tmp_path / "a"), "--ektethimena", "isexternal"]) == 0
    d = json.loads((tmp_path / "a" / "limnasmata.json").read_text(encoding="utf-8"))
    assert d["parametroi"]["ektethimena"] == "isexternal" and d["elegxthikan"] == 0
    assert main(["limnasmata", str(p), str(tmp_path / "b")]) == 0
    d = json.loads((tmp_path / "b" / "limnasmata.json").read_text(encoding="utf-8"))
    assert d["parametroi"]["ektethimena"] == "ouranos" and d["elegxthikan"] == 2


def test_kagkela_kai_diktya_den_elegxontai(tmp_path: Path) -> None:
    import ifcopenshell.api.aggregate as agg

    p = _ifc(tmp_path)
    f = ifcopenshell.open(str(p))
    orofos: Any = f.by_type("IfcBuildingStorey")[0]
    soma: Any = next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body")

    def stoixeio(klasi: str, onoma: str, k: Kouti) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e)
        fa: list[Any] = [list(q) for q in _OPSEIS]
        rep = ifcopenshell.api.geometry.add_mesh_representation(f, context=soma, vertices=[_korifes(k)], faces=[fa])
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    kagkelo = stoixeio("IfcRailing", "ΚΑΓΚΕΛΟ", (6, 0, 0, 6.1, 2, 1.0))
    rabdos = stoixeio("IfcMember", "ΡΑΒΔΟΣ", (6.2, 0, 0, 6.3, 2, 1.0))
    agg.assign_object(f, products=[rabdos], relating_object=kagkelo)
    stoixeio("IfcPipeSegment", "ΥΔΡΟΡΡΟΗ", (7, 0, 0, 7.2, 2, 0.1))
    stoixeio("IfcCovering", "ΣΤΡΩΣΗ_ΠΑΝΩ", (0, 0, 3.2, 4, 4, 3.205))  # 5 χιλ. πάνω από τη ΣΤΕΓΗ: τη σκεπάζει
    f.write(str(p))
    d = exagogi(p).dedomena
    assert sorted({e["onoma"] for e in d["evrimata"]}) == ["ΕΞΩΣΤΗΣ", "ΣΤΡΩΣΗ_ΠΑΝΩ"]
