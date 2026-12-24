"""ΚΟΥΦ-ΟΠΗ-01 (#357): κούφωμα ↔ οπή ↔ φορέας σε συνθετικό IFC (σωστό, χωρίς fills, χωρίς voids, εκτός ορίων)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest
from ifctester import ids as ifcopenshell_ids

from pagonis_bim.entoles import koufomata_opes as entoli
from pagonis_bim.ids.elegxos import elegxos as ids_elegxos
from pagonis_bim.koufomata.opes import ARXEIO, elegxos, syndesi, yperbasi_xil

RIZA = Path(__file__).resolve().parents[1]
IDS = RIZA / "ids" / "KOUFOMATA_OPES.ids"


def ftiaxe(diadromi: Path) -> dict[str, str]:
    """Τοίχος 6 × 0.2 × 3 μ. με έξι οπές:
    Π1 σωστή πόρτα· Π2 πόρτα 3 εκ. φαρδύτερη από την οπή (εκτός ορίων)· Π3 πόρτα χωρίς οπή·
    οπή Ο4 χωρίς κούφωμα· οπή Ο5 με παράθυρο-σύνολο (χωρίς δική του γεωμετρία, μέρη μέσα στην οπή) χωρίς φορέα·
    Π6 πόρτα που βγαίνει 2 εκ. στον άξονα βάθους (πάχος τοίχου, #364) — εντός ορίων από προεπιλογή, εκτός μόνο
    με `elegxos_vathous=True`.
    """
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="ΚΟΥΦ-ΟΠΗ")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    ctx = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ergo)

    def stoixeio(klasi: str, onoma: str, kouti: tuple[float, ...] | None) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma)
        if klasi != "IfcOpeningElement":
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        if kouti is not None:
            x, y, z, dx, dy, dz = kouti
            rep = ifcopenshell.api.geometry.add_wall_representation(f, context=ctx, length=dx, height=dz, thickness=dy)
            ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
            m = np.eye(4)
            m[:3, 3] = (x, y, z)
            ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
        return e

    toixos = stoixeio("IfcWall", "Τ1", (0.0, 0.0, 0.0, 6.0, 0.2, 3.0))
    g: dict[str, str] = {"toixos": toixos.GlobalId}
    for k, (ox, kx, kdx) in {"1": (0.5, 0.5, 0.9), "2": (2.0, 1.985, 0.93)}.items():
        o = stoixeio("IfcOpeningElement", f"Ο{k}", (ox, 0.0, 0.0, 0.9, 0.2, 2.1))
        ifcopenshell.api.feature.add_feature(f, feature=o, element=toixos)
        p = stoixeio("IfcDoor", f"Π{k}", (kx, 0.05, 0.0, kdx, 0.1, 2.1))
        ifcopenshell.api.feature.add_filling(f, opening=o, element=p)
        g[f"opi{k}"], g[f"porta{k}"] = o.GlobalId, p.GlobalId
    g["porta3"] = stoixeio("IfcDoor", "Π3", (3.5, 0.05, 0.0, 0.9, 0.1, 2.1)).GlobalId
    o4 = stoixeio("IfcOpeningElement", "Ο4", (4.6, 0.0, 1.0, 0.5, 0.2, 0.5))
    ifcopenshell.api.feature.add_feature(f, feature=o4, element=toixos)
    g["opi4"] = o4.GlobalId
    o5 = stoixeio("IfcOpeningElement", "Ο5", (5.2, 0.0, 1.0, 0.6, 0.2, 1.0))
    par = stoixeio("IfcWindow", "ΚΟΥΦΩΜΑ_5", None)
    meri = [
        stoixeio("IfcMember", "ΚΑΣΑ_5", (5.2, 0.05, 1.0, 0.6, 0.1, 1.0)),
        stoixeio("IfcPlate", "ΤΖΑΜΙ_5", (5.25, 0.09, 1.05, 0.5, 0.02, 0.9)),
    ]
    ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=par)
    ifcopenshell.api.feature.add_filling(f, opening=o5, element=par)
    g["opi5"], g["parathyro"], g["meros"] = o5.GlobalId, par.GlobalId, meri[0].GlobalId
    o6 = stoixeio("IfcOpeningElement", "Ο6", (1.45, 0.0, 0.0, 0.5, 0.2, 2.1))
    ifcopenshell.api.feature.add_feature(f, feature=o6, element=toixos)
    p6 = stoixeio("IfcDoor", "Π6", (1.45, -0.02, 0.0, 0.5, 0.14, 2.1))
    ifcopenshell.api.feature.add_filling(f, opening=o6, element=p6)
    g["opi6"], g["porta6"] = o6.GlobalId, p6.GlobalId
    f.write(str(diadromi))
    return g


@pytest.fixture(scope="module")
def periptosi(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, str], dict[str, Any]]:
    ifc = tmp_path_factory.mktemp("opes") / "k.ifc"
    g = ftiaxe(ifc)
    return ifc, g, elegxos(ifc)


def _kata_gid(lista: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {x["gid"]: x for x in lista}


def test_sosto_koufoma(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    _, g, a = periptosi
    k = _kata_gid(a["koufomata"])[g["porta1"]]
    assert (k["opi"], k["foreas"], k["provlimata"]) == (g["opi1"], g["toixos"], [])
    assert k["yperbasi_xil"] == 0.0


def test_ektos_orion(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    _, g, a = periptosi
    k = _kata_gid(a["koufomata"])[g["porta2"]]
    assert k["provlimata"] == ["ektos_orion"]
    assert k["yperbasi_xil"] == pytest.approx(15.0, abs=0.2)


def test_xoris_fills_kai_opi_xoris_koufoma(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    _, g, a = periptosi
    k = _kata_gid(a["koufomata"])[g["porta3"]]
    assert (k["opi"], k["foreas"], k["provlimata"]) == (None, None, ["koufoma_xoris_opi"])
    o = _kata_gid(a["opes"])[g["opi4"]]
    assert (o["foreas"], o["gemizei"], o["provlimata"]) == (g["toixos"], [], ["opi_xoris_koufoma"])


def test_xoris_voids_kai_synolo(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    """Παράθυρο-σύνολο: ελέγχεται ως ένα, με τη γεωμετρία των μερών· τα μέρη δεν μετρούν χωριστά."""
    _, g, a = periptosi
    kf = _kata_gid(a["koufomata"])
    assert g["meros"] not in kf
    k = kf[g["parathyro"]]
    assert (k["opi"], k["foreas"], k["provlimata"]) == (g["opi5"], None, ["opi_xoris_forea"])
    assert k["yperbasi_xil"] == 0.0
    assert _kata_gid(a["opes"])[g["opi5"]]["provlimata"] == ["opi_xoris_forea"]
    assert a["synolo"] == {
        "koufomata": 5,
        "me_opi": 4,
        "koufoma_xoris_opi": 1,
        "ektos_orion": 1,
        "opes": 5,
        "opi_xoris_forea": 1,
        "opi_xoris_koufoma": 1,
        "lathi": 3,
    }


def test_elegxos_vathous(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    """Π6 βγαίνει 2 εκ. μόνο στον άξονα βάθους (πάχος τοίχου): εντός ορίων από προεπιλογή, εκτός με elegxos_vathous."""
    ifc, g, a = periptosi
    k = _kata_gid(a["koufomata"])[g["porta6"]]
    assert (k["provlimata"], k["yperbasi_xil"]) == ([], 0.0)
    b = elegxos(ifc, elegxos_vathous=True)
    kb = _kata_gid(b["koufomata"])[g["porta6"]]
    assert kb["provlimata"] == ["ektos_orion"]
    assert kb["yperbasi_xil"] == pytest.approx(20.0, abs=0.2)
    assert b["parametroi"]["elegxos_vathous"] is True


def test_anoxi_parametros_kai_sha(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    ifc, g, a = periptosi
    assert a["pigi_ifc"]["sha256"] == __import__("hashlib").sha256(ifc.read_bytes()).hexdigest()
    assert a["parametroi"]["anoxi_xil"] == 5.0
    b = elegxos(ifc, anoxi_xil=20.0)
    assert _kata_gid(b["koufomata"])[g["porta2"]]["provlimata"] == []
    with pytest.raises(ValueError):
        elegxos(ifc, anoxi_xil=-1)


def test_yperbasi_kai_syndesi() -> None:
    assert yperbasi_xil(((0, 0, 0), (1, 1, 1)), ((0, 0, 0), (1, 1, 1))) == 0.0
    assert yperbasi_xil(((-0.002, 0, 0), (1, 1, 1.01)), ((0, 0, 0), (1, 1, 1))) == 10.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    p = ifcopenshell.api.root.create_entity(f, ifc_class="IfcDoor")
    assert syndesi(p) == (None, None)


def test_ids_kanonas(periptosi: tuple[Path, dict[str, str], dict[str, Any]]) -> None:
    """O01 πιάνει την πόρτα χωρίς οπή· O02 το παράθυρο σε οπή χωρίς τοίχο. Τα σωστά περνούν."""
    ifcopenshell_ids.open(str(IDS), validate=True)  # έγκυρο κατά το XSD του IDS 1.0
    ifc, _, _ = periptosi
    apo = ids_elegxos(ifc, IDS)
    ap = {s["onoma"]: s["apotyxies"] for s in apo.dedomena["prodiagrafes"]}
    assert ap == {"O01 Πόρτες σε οπή φορέα": 1, "O02 Παράθυρα σε οπή φορέα": 1}


def test_cli(periptosi: tuple[Path, dict[str, str], dict[str, Any]], tmp_path: Path) -> None:
    ifc, _, a = periptosi
    sub = argparse.ArgumentParser().add_subparsers()
    p = entoli.parser(sub)
    exo = tmp_path / "exo"
    assert entoli.trexe(p.parse_args([str(ifc), str(exo)])) == 0
    assert json.loads((exo / ARXEIO).read_text(encoding="utf-8")) == a
    assert entoli.trexe(p.parse_args([str(ifc), str(exo)])) == 2  # υπάρχει ήδη
    assert entoli.trexe(p.parse_args([str(ifc), str(exo), "--force", "--afstiro"])) == 1
    assert entoli.trexe(p.parse_args([str(ifc), str(ifc.parent)])) == 2
    assert entoli.trexe(p.parse_args([str(tmp_path / "den.ifc"), str(exo), "--force"])) == 2
