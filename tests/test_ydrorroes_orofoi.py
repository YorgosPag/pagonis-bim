"""ΥΔΡ-ΟΡΟΦ-01 (#519): σωλήνες στον όροφο όπου βρίσκονται (συνθετικό μοντέλο, κανένα δεδομένο έργου)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.system
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.util.element as ue
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.plegma import plegmata
from pagonis_bim.ydrorroes.orofoi import ARXEIO, epilogi, orofoi_solinon, tmimata, zones
from test_ydrorroes import _TRIGONA, Kouti, _korifes

OROFOI = {"-1": -3.0, "00": 0.0, "01": 3.0, "02": 6.0}


def _k(z0: float, z1: float, x: float = 0.0) -> Kouti:
    return (x, -0.05, z0, x + 0.1, 0.05, z1)


# όνομα → (κλάση, κουτί ή None χωρίς γεωμετρία)· όλα ξεκινούν (λάθος) στο ισόγειο, όπως στο #519
STOIXEIA: dict[str, tuple[str, Kouti | None]] = {
    "S_ypogeio": ("IfcPipeSegment", _k(-2.5, -0.5)),
    "S_isogeio": ("IfcPipeSegment", _k(0.5, 2.5)),
    "S_diasxizei": ("IfcPipeSegment", _k(2.0, 5.0)),
    "S_isopalia": ("IfcPipeSegment", _k(5.0, 7.0)),
    "M_plaka": ("IfcPipeFitting", _k(2.94, 3.04)),
    "S_psila": ("IfcPipeSegment", _k(7.0, 9.0)),
    "S_xoris": ("IfcPipeSegment", None),
}


def ftiaxe(
    diadromi: Path, *, mm: bool = False, onoma: str = "orofoi.ifc", xoris_orofous: bool = False, toixos: bool = False
) -> Path:
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="ORF")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS" if mm else "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofoi: dict[str, Any] = {}
    for n, h in ({} if xoris_orofous else OROFOI).items():
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=n)
        o.Elevation = h * kl
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        m = np.eye(4)
        m[2, 3] = h * kl
        ifcopenshell.api.geometry.edit_object_placement(f, product=o, matrix=m, is_si=False)
        orofoi[n] = o
    for i, e in enumerate(f.by_type("IfcRoot")):
        e.GlobalId = ifcopenshell.guid.compress(f"{i:032x}")
    isogeio = orofoi.get("00", ktirio)
    systima = ifcopenshell.api.system.add_system(f, ifc_class="IfcDistributionSystem")
    systima.Name = "Όμβρια"
    systima.GlobalId = ifcopenshell.guid.compress(hashlib.md5(b"systima").hexdigest())

    def stoixeio(klasi: str, onoma_: str, k: Kouti | None, xoros: Any = isogeio) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        if xoros is not None:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=xoros)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        if k is not None:
            v = [tuple(c * kl for c in p) for p in _korifes(k)]
            fs = f.create_entity(
                "IfcTriangulatedFaceSet",
                Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
                Closed=True,
                CoordIndex=[(x + 1, y + 1, z + 1) for x, y, z in _TRIGONA],
            )
            rep = f.create_entity(
                "IfcShapeRepresentation",
                ContextOfItems=soma,
                RepresentationIdentifier="Body",
                RepresentationType="Tessellation",
                Items=[fs],
            )
            ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    for onoma_, (klasi, k) in STOIXEIA.items():
        e = stoixeio(klasi, onoma_, k)
        if e.is_a("IfcPipeSegment"):
            ifcopenshell.api.group.assign_group(f, products=[e], group=systima)
    # σύνθετο εξάρτημα χωρίς δική του γεωμετρία: κρίνεται από το μέρος του, το μέρος ακολουθεί
    goneas = stoixeio("IfcPipeFitting", "G_syntheto", None)
    meros = stoixeio("IfcPipeSegment", "G_meros", _k(6.5, 8.0), xoros=None)
    ifcopenshell.api.aggregate.assign_object(f, products=[meros], relating_object=goneas)
    if toixos:
        stoixeio("IfcWall", "T_psila", _k(7.0, 9.0, x=2.0))
    f.header.file_name.time_stamp = "2026-12-25T00:00:00"
    p = diadromi / onoma
    f.write(str(p))
    return p


def _xoros(f: Any, onoma: str) -> str | None:
    (e,) = [x for x in f.by_type("IfcElement") if x.Name == onoma]
    c = ue.get_container(e)
    return None if c is None else str(c.Name)


def _anafores(f: Any, onoma: str) -> list[str]:
    (e,) = [x for x in f.by_type("IfcElement") if x.Name == onoma]
    return sorted(str(r.RelatingStructure.Name) for r in e.ReferencedInStructures)


def test_zones_kai_tmimata(tmp_path: Path) -> None:
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    zz = zones(f)
    assert [z.onoma for z in zz] == ["-1", "00", "01", "02"]
    assert zz[0].kato == float("-inf") and zz[-1].pano == float("inf") and zz[1].ffl == 0.0
    assert tmimata(zz, 2.0, 5.0, 0.1) == [(1, pytest.approx(1.0)), (2, pytest.approx(2.0))]
    assert tmimata(zz, 2.94, 3.04, 0.1) == [(1, pytest.approx(0.1))]  # μέσο 2,99 → ισόγειο
    assert epilogi([(2, 1.0), (3, 1.0)], "megalytero_mikos", "xamiloteros") == 2
    assert epilogi([(2, 1.0), (3, 1.0)], "megalytero_mikos", "psiloteros") == 3
    with pytest.raises(ValueError, match="κριτήριο"):
        epilogi([(0, 1.0)], "kati", "xamiloteros")
    with pytest.raises(ValueError, match="ισοπαλία"):
        epilogi([(0, 1.0)], "megalytero_mikos", "kati")


@pytest.mark.parametrize("mm", [False, True])
def test_anathesi(tmp_path: Path, mm: bool) -> None:
    eis = ftiaxe(tmp_path, mm=mm)
    prin = ifcopenshell.open(str(eis))
    ap = orofoi_solinon(eis, tmp_path / "ek" / "nea.ifc")
    f = ifcopenshell.open(str(tmp_path / "ek" / "nea.ifc"))
    anamenomena = {
        "S_ypogeio": ("-1", []),
        "S_isogeio": ("00", []),
        "S_diasxizei": ("01", ["00"]),
        "S_isopalia": ("01", ["02"]),
        "M_plaka": ("00", []),
        "S_psila": ("02", []),
        "S_xoris": ("00", []),  # δεν κρίθηκε: μένει όπως ήταν
        "G_syntheto": ("02", []),
    }
    for n, (o, an) in anamenomena.items():
        assert (_xoros(f, n), _anafores(f, n)) == (o, an), n
    (meros,) = [x for x in f.by_type("IfcPipeSegment") if x.Name == "G_meros"]
    assert ue.get_aggregate(meros).Name == "G_syntheto"
    s = ap["synolo"]
    assert s["ana_orofo"] == {"-1": 1, "01": 2, "02": 2}
    assert s["allages"] == 5 and s["den_krithike"] == 1 and s["meri_akolouthoun_gonea"] == 1
    assert ap["den_krithike"][0]["onoma"] == "S_xoris" and ap["den_krithike"][0]["aitia"] == "χωρίς γεωμετρία"
    assert [o["ffl_m"] for o in ap["orofoi"]] == [-3.0, 0.0, 3.0, 6.0]
    assert ap["parametroi"]["anoxi_stathmis_m"]["timi"] == 0.1
    assert "χωρίς πηγή" in ap["parametroi"]["kritirio"]["pigi"]
    # ίδια GlobalId, ίδια γεωμετρία στον κόσμο, ίδια στήλη (σύστημα)
    klaseis = ("IfcPipeSegment", "IfcPipeFitting")
    gid = sorted(str(e.GlobalId) for k in klaseis for e in prin.by_type(k))
    assert gid == sorted(str(e.GlobalId) for k in klaseis for e in f.by_type(k))
    p0 = {
        prin.by_id(i).GlobalId: v for i, (v, _) in plegmata(prin, [e for k in klaseis for e in prin.by_type(k)]).items()
    }
    p1 = {f.by_id(i).GlobalId: v for i, (v, _) in plegmata(f, [e for k in klaseis for e in f.by_type(k)]).items()}
    assert p0.keys() == p1.keys()
    for g, v in p0.items():
        assert np.allclose(np.sort(v, axis=0), np.sort(p1[g], axis=0), atol=1e-6), g
    (sys0,) = prin.by_type("IfcDistributionSystem")
    (sys1,) = f.by_type("IfcDistributionSystem")
    assert sorted(x.GlobalId for x in ue.get_grouped_by(sys0)) == sorted(x.GlobalId for x in ue.get_grouped_by(sys1))
    # κάθε στοιχείο σε έναν ακριβώς όροφο (το GLB ορόφων χωρίζει κατά χωρική ένταξη)
    for k in klaseis:
        for e in f.by_type(k):
            assert len(e.ContainedInStructure) <= 1
            assert bool(e.ContainedInStructure) != (e.Name == "G_meros")


def test_epanaliptiko(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path)
    a, b, c = tmp_path / "a" / "x.ifc", tmp_path / "b" / "x.ifc", tmp_path / "c" / "x.ifc"
    orofoi_solinon(eis, a)
    orofoi_solinon(eis, b)
    assert a.read_bytes() == b.read_bytes()
    ap = orofoi_solinon(a, c)
    assert ap["synolo"]["allages"] == 0 and ap["allages"] == []
    assert c.read_bytes() == a.read_bytes()


def test_palia_anafora_fevgei(tmp_path: Path) -> None:
    """Παλιά αναφορά σε όροφο που το στοιχείο δεν διασχίζει πια φεύγει (#531)· αναφορά σε μη όροφο μένει· η επανεκτέλεση
    δεν αλλάζει τίποτα."""
    f = ifcopenshell.open(str(ftiaxe(tmp_path)))
    orofoi = {o.Name: o for o in f.by_type("IfcBuildingStorey")}
    (ktirio,) = f.by_type("IfcBuilding")
    (s_isogeio,) = [x for x in f.by_type("IfcElement") if x.Name == "S_isogeio"]
    (s_diasxizei,) = [x for x in f.by_type("IfcElement") if x.Name == "S_diasxizei"]
    ifcopenshell.api.spatial.reference_structure(f, products=[s_isogeio], relating_structure=orofoi["02"])
    ifcopenshell.api.spatial.reference_structure(f, products=[s_isogeio], relating_structure=ktirio)
    ifcopenshell.api.spatial.reference_structure(f, products=[s_diasxizei], relating_structure=orofoi["-1"])
    for i, r in enumerate(f.by_type("IfcRelReferencedInSpatialStructure")):
        r.GlobalId = ifcopenshell.guid.compress(hashlib.md5(f"anafora{i}".encode()).hexdigest())
    eis = tmp_path / "palia.ifc"
    f.write(str(eis))
    a, b = tmp_path / "a" / "x.ifc", tmp_path / "b" / "x.ifc"
    ap = orofoi_solinon(eis, a)
    g = ifcopenshell.open(str(a))
    assert (_xoros(g, "S_isogeio"), _anafores(g, "S_isogeio")) == ("00", ["K"])
    assert (_xoros(g, "S_diasxizei"), _anafores(g, "S_diasxizei")) == ("01", ["00"])
    afair = {x["onoma"]: x["afairethikan"] for x in ap["allages"]}
    assert afair["S_isogeio"] == ["02"] and afair["S_diasxizei"] == ["-1"]
    assert all(v == [] for k, v in afair.items() if k not in {"S_isogeio", "S_diasxizei"})
    ap2 = orofoi_solinon(a, b)
    assert ap2["allages"] == [] and a.read_bytes() == b.read_bytes()


def test_ektos_orofou(tmp_path: Path) -> None:
    ap = orofoi_solinon(ftiaxe(tmp_path, toixos=True), tmp_path / "ek" / "nea.ifc")
    s = ap["synolo"]
    # πριν: υπόγειο, ισοπαλία, ψηλά, σύνθετο + μέρος του και ο τοίχος· μετά μένει μόνο ο τοίχος (κάθε κλάση)
    assert s["orof_ektos_prin"] == 6 and s["orof_ektos_meta"] == 1
    (x,) = ap["proeidopoiiseis"]
    assert (x["kodikos"], x["varytita"], x["klasi"], x["orofos"]) == ("OROF-EKTOS", "proeidopoiisi", "IfcWall", "00")


def test_isopalia_parametros(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path)
    orofoi_solinon(eis, tmp_path / "ek" / "nea.ifc", {"isopalia": "psiloteros", "anoxi_stathmis_m": 0.0})
    f = ifcopenshell.open(str(tmp_path / "ek" / "nea.ifc"))
    assert (_xoros(f, "S_isopalia"), _anafores(f, "S_isopalia")) == ("02", ["01"])
    # χωρίς ανοχή η μούφα στο ύψος της πλάκας μετρά ως διέλευση (0,06 κάτω, 0,04 πάνω)
    assert (_xoros(f, "M_plaka"), _anafores(f, "M_plaka")) == ("00", ["01"])


def test_xoris_orofous(tmp_path: Path) -> None:
    ap = orofoi_solinon(ftiaxe(tmp_path, xoris_orofous=True), tmp_path / "ek" / "nea.ifc")
    assert ap["synolo"]["allages"] == 0
    assert ap["synolo"]["den_krithike"] == len(STOIXEIA) + 1
    assert {x["aitia"] for x in ap["den_krithike"]} == {"κανένας όροφος με στάθμη"}


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path)
    ek = tmp_path / "ek" / "nea.ifc"
    assert main(["ydrorroes-orofoi", str(eis), str(ek)]) == 0
    assert "αλλαγές 5" in capsys.readouterr().out
    anafora = json.loads((ek.parent / ARXEIO).read_text(encoding="utf-8"))
    assert anafora["eisodos"]["sha256"] == hashlib.sha256(eis.read_bytes()).hexdigest()
    assert main(["ydrorroes-orofoi", str(eis), str(ek)]) == 2
    assert "--force" in capsys.readouterr().err
    assert main(["ydrorroes-orofoi", str(eis), str(ek), "--force", "--isopalia", "psiloteros"]) == 0
    assert main(["ydrorroes-orofoi", str(eis), str(eis)]) == 2
    assert main(["ydrorroes-orofoi", str(eis), str(tmp_path / "public" / "x.ifc")]) == 2
    assert main(["ydrorroes-orofoi", str(eis), str(tmp_path / "x.txt")]) == 2
    assert main(["ydrorroes-orofoi", str(eis), str(tmp_path / "y.ifc"), "--anoxi-stathmis", "-1"]) == 2
