"""ΣΥΜΦ-01 `symfiliosi`: κατόψεις DXF ↔ IFC και μητρώο διαφορών (μόνο συνθετικά DXF / IFC, φτιαγμένα στο tmp_path)."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import struct
import zlib
from collections.abc import Iterator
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
import ifcopenshell.guid
import numpy as np
import pytest
from ezdxf.filemanagement import new as neo_dxf
from shapely.geometry import LineString, Polygon, box

from pagonis_bim.cli import main
from pagonis_bim.symfiliosi import (
    ARXEIO_ANAFORAS,
    ARXEIO_MD,
    ARXEIO_MITROOU,
    eikona,
    elegxe_mitroo,
    geometria,
    mitroo,
    nok,
    nok_grafeiou,
    symfiliose,
    vres_dxf,
)
from pagonis_bim.symfiliosi import dxf as dxfmod

Kouti = tuple[float, float, float, float, float, float]
_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _plegma(koutia: list[Kouti]) -> tuple[Any, Any]:
    v: list[tuple[float, float, float]] = []
    f: list[tuple[int, int, int]] = []
    for k in koutia:
        b = len(v)
        v.extend(_korifes(k))
        f.extend((b + x, b + y, b + z) for x, y, z in _TRIGONA)
    return np.array(v, dtype=float), np.array(f, dtype=np.int64)


class Mont:
    """Συνθετικό IFC 4.3 σε μέτρα: όροφοι με όνομα αριθμό, στοιχεία = τριγωνικά κουτιά."""

    def __init__(self, orofoi: list[tuple[str, float]]) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="SYMF")
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        kt = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        ifcopenshell.api.aggregate.assign_object(f, products=[kt], relating_object=ergo)
        self.orofoi: dict[str, Any] = {}
        for onoma, z in orofoi:
            o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma)
            ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=kt)
            m = np.eye(4)
            m[2, 3] = z
            ifcopenshell.api.geometry.edit_object_placement(f, product=o, matrix=m, is_si=True)
            self.orofoi[onoma] = o
        self.f = f

    def stoixeio(self, klasi: str, onoma: str, orofos: str, koutia: list[Kouti], **kw: Any) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **kw)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma.encode()).hexdigest())
        if klasi == "IfcSpace":  # ο χώρος είναι μέρος του ορόφου, δεν περιέχεται σε αυτόν
            ifcopenshell.api.aggregate.assign_object(f, products=[e], relating_object=self.orofoi[orofos])
        else:
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=self.orofoi[orofos])
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        v: list[tuple[float, float, float]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(_korifes(k))
            tri.extend((b + x + 1, b + y + 1, b + z + 1) for x, y, z in _TRIGONA)
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=tri,
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=self.soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
        return e

    def grapse(self, p: Path) -> Path:
        self.f.header.file_name.time_stamp = "2026-12-21T00:00:00"
        self.f.write(str(p))
        return p


Orth = tuple[float, float, float, float]


def _perimetros(x0: float, y0: float, x1: float, y1: float, t: float = 0.2) -> list[Orth]:
    return [(x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0, x0 + t, y1), (x1 - t, y0, x1, y1)]


ESOTERIKOS: Orth = (4.9, 0.2, 5.1, 7.8)


Simeia = list[tuple[float, float]]


def _dxf(
    p: Path,
    toixoi: list[Orth],
    grammes: tuple[tuple[str, tuple[float, float], tuple[float, float]], ...] = (),
    perigramma: Simeia | None = None,
    exostis: Simeia | None = None,
) -> Path:
    d = neo_dxf("R2018")
    msp = d.modelspace()
    if perigramma:  # γραμμές περιγράμματος (A-WALL) και εξώστη (A-FLOR-BALC): είσοδοι του ΝΟΚ του γραφείου
        msp.add_lwpolyline(perigramma, close=True, dxfattribs={"layer": "A-WALL"})
    if exostis:
        msp.add_lwpolyline(exostis, dxfattribs={"layer": "A-FLOR-BALC"})
    for x0, y0, x1, y1 in toixoi:
        h = msp.add_hatch(dxfattribs={"layer": "A-WALL-PATT"})
        h.paths.add_polyline_path([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], is_closed=True)
    # γραμμοσκίαση «-50»: αγνοείται
    h = msp.add_hatch(dxfattribs={"layer": "A-WALL-PATT-50"})
    h.paths.add_polyline_path([(20, 20), (21, 20), (21, 21), (20, 21)], is_closed=True)
    for layer, a, b in grammes:
        msp.add_line(a, b, dxfattribs={"layer": layer})
    msp.add_lwpolyline([(0, 0), (1, 0), (1, 1)], dxfattribs={"layer": "A-DOOR"})
    msp.add_arc((2, 2), 0.5, 0, 90, dxfattribs={"layer": "A-DOOR"})
    msp.add_circle((3, 3), 0.1, dxfattribs={"layer": "A-FLOR-STRS"})
    d.saveas(p)
    return p


def _senario(tmp: Path, diorthomeno: bool = False) -> tuple[Path, Path]:
    """Δύο όροφοι (00, 01) κουτί 10 × 8 μ. Στο 01 το μοντέλο δεν έχει τον ανατολικό τοίχο και το DWG έχει έναν
    εσωτερικό που λείπει από το μοντέλο· επίσης το DWG έχει στη ΒΔ γωνία εσοχή 4 × 2 μ. με γραμμή εξώστη
    (ημιυπαίθριος στον ΝΟΚ) που το μοντέλο δεν έχει. `diorthomeno`: το μοντέλο έχει όλους τους τοίχους και η κάτοψη
    δεν έχει την εσοχή."""
    tmp.mkdir(parents=True, exist_ok=True)
    m = Mont([("00", 0.0), ("01", 3.0)])
    for o, z in (("00", 0.0), ("01", 3.0)):
        tx = _perimetros(0, 0, 10, 8)
        if o == "01":
            tx = [*tx, ESOTERIKOS] if diorthomeno else tx[:3]
        for i, t in enumerate(tx):
            m.stoixeio("IfcWall", f"W{o}{i}", o, [(t[0], t[1], z, t[2], t[3], z + 2.8)])
        m.stoixeio("IfcSlab", f"S{o}", o, [(0, 0, z + 2.8, 10, 8, z + 3.0)], predefined_type="FLOOR")
    ifc = m.grapse(tmp / "m.ifc")
    dx = tmp / "dxf"
    dx.mkdir(exist_ok=True)
    kouti: Simeia = [(0, 0), (10, 0), (10, 8), (0, 8)]
    esoxi: Simeia = [(0, 0), (10, 0), (10, 8), (4, 8), (4, 6), (0, 6)]
    _dxf(dx / "A-FP00_X.dxf", _perimetros(0, 0, 10, 8), perigramma=kouti)
    if diorthomeno:
        _dxf(dx / "A-FP01_X.dxf", [*_perimetros(0, 0, 10, 8), ESOTERIKOS], perigramma=kouti)
    else:
        exostis: Simeia = [(0, 6), (0, 8), (4, 8)]
        _dxf(dx / "A-FP01_X.dxf", [*_perimetros(0, 0, 10, 8), ESOTERIKOS], perigramma=esoxi, exostis=exostis)
    (dx / "B-FP01_X.dxf").write_text("δεν διαβάζεται", encoding="utf-8")  # άλλο πρότυπο ονόματος
    return dx, ifc


def _mitroo(p: Path, diafores: list[dict[str, Any]] | None = None, **kw: Any) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"diafores": diafores or [], **kw}, ensure_ascii=False), encoding="utf-8")
    return p


@pytest.fixture(scope="module", autouse=True)
def _montelo_xoris_exostes() -> Iterator[None]:
    """Η συνθετική IFC δεν δίνει κάτοψη μοντέλου στη μορφή του vendor, άρα η εκδοχή «μοντέλο» του ΝΟΚ του γραφείου
    παίρνει το DXF (όπως στο γραφείο) και οι δύο πλευρές βγαίνουν ίδιες. Για να υπάρχει διαφορά ΝΟΚ, εδώ η πλευρά
    του μοντέλου χάνει τους εξώστες: η εσοχή 4 × 2 του 1ου ορόφου (μη διορθωμένο σενάριο) γίνεται εύρημα «Εξώστης»."""
    pragmatiko = nok_grafeiou.nok_orofon

    def xoris_exostes(*a: Any, **k: Any) -> dict[int, tuple[nok.Nok, nok.Nok]]:
        return {f: (d, dataclasses.replace(m, exostes=Polygon())) for f, (d, m) in pragmatiko(*a, **k).items()}

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(nok_grafeiou, "nok_orofon", xoris_exostes)
        yield


@pytest.fixture(scope="module")
def proto(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, Path, Any]:
    """Πρώτο τρέξιμο με κενό μητρώο (κοινό για τα τεστ που μόνο διαβάζουν)."""
    t = tmp_path_factory.mktemp("symf")
    dx, ifc = _senario(t / "a")
    mit = _mitroo(t / "mitroo.json")
    a = symfiliose(dx, ifc, mit, t / "exodos1", tre3imo_id="Τ1", imerominia="2026-12-21", nok=True)
    return dx, ifc, t / "exodos1", a


# ---------------------------------------------------------------- ροή από άκρη σε άκρη


def test_proto_trexsimo_evrimata(proto: tuple[Path, Path, Path, Any]) -> None:
    _, _, ex, a = proto
    kat = {e["katigoria"]: e for e in a.anafora["evrimata"]}
    assert "Τοίχος — εσωτερικός" in kat
    assert kat["Τοίχος — εσωτερικός"]["dwg"] == "υπάρχει"
    assert kat["Τοίχος — εσωτερικός"]["montelo"] == "λείπει"
    assert kat["Τοίχος — εσωτερικός"]["orofoi"] == ["1ος"]
    assert "Τοίχος — εξωτερικός (όψη Α)" in kat
    s = a.anafora["tre3imo"]["synola"]
    assert s["nea"] == s["evrimata"] == len(a.mitroo["diafores"])
    assert [th["id"] for th in a.mitroo["diafores"]] == [f"ΔΙΑΦ-{i:03d}" for i in range(1, s["nea"] + 1)]
    assert all(th["katastasi"] == mitroo.EKKREMEI for th in a.mitroo["diafores"])
    for f in (ARXEIO_MITROOU, ARXEIO_ANAFORAS, ARXEIO_MD, "epikalypsi_00.png", "epikalypsi_01.png"):
        assert (ex / f).is_file()
    assert (ex / "epikalypsi_01.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    elegxe_mitroo(json.loads((ex / ARXEIO_MITROOU).read_text(encoding="utf-8")))
    md = (ex / ARXEIO_MD).read_text(encoding="utf-8")
    assert "Τρέξιμο **Τ1**" in md and "Πριν / μετά" in md
    assert "Κατηγορίες ΝΟΚ: **συγκρίθηκαν**" in md and "πειραματικ" not in md
    assert all("peiramatiko" not in e for e in a.anafora["evrimata"])
    assert all("peiramatiko" not in th for th in a.mitroo["diafores"])
    assert a.anafora["tre3imo"]["nok"] is True
    # η εσοχή 4 × 2 του 1ου (τελευταίος όροφος, χωρίς στέγαση) = εξώστης στον ΝΟΚ του γραφείου
    n1 = next(o for o in a.anafora["orofoi"] if o["orofos"] == "1ος")
    assert (n1["nok_dwg"]["exostes"], n1["nok_montelo"]["exostes"]) == (8.0, 0.0)
    exo = [e for k, e in kat.items() if k.startswith("Εξώστης")]
    assert len(exo) == 1 and exo[0]["orofoi"] == ["1ος"]
    assert a.mitroo["tre3imata"][0]["piges"]["dwg"]["1ος"]["arxeio"] == "A-FP01_X.dxf"


def test_metavaseis_katastaseon(tmp_path: Path, proto: tuple[Path, Path, Path, Any]) -> None:
    dx, ifc, ex, _ = proto
    themata = json.loads((ex / ARXEIO_MITROOU).read_text(encoding="utf-8"))["diafores"]
    by = {th["katigoria"]: th for th in themata}
    eso = by["Τοίχος — εσωτερικός"]
    exo = by["Τοίχος — εξωτερικός (όψη Α)"]
    imi = next(th for th in themata if th["katigoria"].startswith("Εξώστης"))
    eso["katastasi"] = mitroo.DIORTHOTHIKE
    eso["simeioseis"] = ["μπήκε ο τοίχος"]
    exo["katastasi"] = mitroo.APOFASISTIKE
    exo["apofasi"] = "μπαίνει ο τοίχος"
    imi["katastasi"] = mitroo.EPALITHEFTIKE
    ektos = {"id": "ΔΙΑΦ-050", "katigoria": "Φρεάτιο σκάλας", "katastasi": mitroo.EKKREMEI, "simeioseis": []}
    themata.append(ektos)
    eisodos = _mitroo(tmp_path / "m2.json", themata)
    prin = eisodos.read_bytes()

    # 2ο τρέξιμο, ίδιο μοντέλο: ο «διορθωμένος» βρίσκεται ξανά, ο επαληθευμένος ξαναεμφανίζεται
    b = symfiliose(dx, ifc, eisodos, tmp_path / "ex2", tre3imo_id="Τ2", imerominia="2026-12-21", nok=True)
    assert eisodos.read_bytes() == prin  # το μητρώο εισόδου δεν αλλάζει
    nb = {th["id"]: th for th in b.mitroo["diafores"]}
    assert nb[eso["id"]]["simaia"] == mitroo.SIMAIA_DIORTHOSI_VRETHIKE
    assert nb[imi["id"]]["simaia"] == mitroo.SIMAIA_EPANEMFANISTIKE
    assert nb[exo["id"]]["apofasi"] == "μπαίνει ο τοίχος"
    assert b.anafora["tre3imo"]["synola"]["nea"] == 0
    assert b.anafora["ektos_elegxou"] == ["ΔΙΑΦ-050"]
    assert len(b.mitroo["tre3imata"]) == 1

    # 3ο τρέξιμο, διορθωμένο μοντέλο: ΔΙΟΡΘΩΘΗΚΕ → ΕΠΑΛΗΘΕΥΤΗΚΕ, τα άλλα μόνο σημαία
    dx3, ifc3 = _senario(tmp_path / "c", diorthomeno=True)
    c = symfiliose(dx3, ifc3, eisodos, tmp_path / "ex3", tre3imo_id="Τ3", imerominia="2026-12-22", nok=True)
    nc = {th["id"]: th for th in c.mitroo["diafores"]}
    assert nc[eso["id"]]["katastasi"] == mitroo.EPALITHEFTIKE
    assert nc[eso["id"]]["epalitheftike_tre3imo"] == "Τ3"
    assert nc[eso["id"]]["simeioseis"] == ["μπήκε ο τοίχος"]
    assert nc[exo["id"]]["katastasi"] == mitroo.APOFASISTIKE
    assert nc[exo["id"]]["simaia"] == mitroo.SIMAIA_EXAFANISTIKE
    assert nc[imi["id"]]["katastasi"] == mitroo.EPALITHEFTIKE and "simaia" not in nc[imi["id"]]
    assert nc["ΔΙΑΦ-050"] == ektos
    assert c.anafora["epalitheftikan"] == [eso["id"]]
    assert exo["id"] in c.anafora["exafanistikan_xoris_apofasi"]
    md = (tmp_path / "ex3" / ARXEIO_MD).read_text(encoding="utf-8")
    assert "## Σημαίες" in md and "## Επαληθεύτηκαν" in md


def test_xoris_nok_ta_themata_nok_menoun_os_exoun(tmp_path: Path, proto: tuple[Path, Path, Path, Any]) -> None:
    """`--xoris-nok`: καμία σύγκριση ΝΟΚ· τα θέματά τους περνούν αυτούσια, χωρίς σημαία ή νέο κωδικό."""
    ex = proto[2]
    themata = json.loads((ex / ARXEIO_MITROOU).read_text(encoding="utf-8"))["diafores"]
    nok_ids = [th["id"] for th in themata if mitroo.oikogeneia(th["katigoria"]) in mitroo.OIKOGENEIES_NOK]
    assert nok_ids
    themata[[th["id"] for th in themata].index(nok_ids[0])].update(
        katastasi=mitroo.APOFASISTIKE, apofasi="μένει ως έχει", simaia="παλιά σημαία", simeioseis=["σημείωση"]
    )
    themata.append({"id": "ΔΙΑΦ-090", "katigoria": "Έρκερ", "katastasi": mitroo.EKKREMEI, "simeioseis": []})
    nok_ids.append("ΔΙΑΦ-090")
    eisodos = _mitroo(tmp_path / "m.json", themata)
    prin = {th["id"]: th for th in themata}

    # διορθωμένο: με ΝΟΚ τα θέματά του θα «εξαφανίζονταν»· χωρίς αυτόν μένουν ίδια
    dx2, ifc2 = _senario(tmp_path / "d", diorthomeno=True)
    b = symfiliose(dx2, ifc2, eisodos, tmp_path / "ex", tre3imo_id="Τ4", imerominia="2026-12-22", nok=False)
    meta = {th["id"]: th for th in b.mitroo["diafores"]}
    for i in nok_ids:
        assert meta[i] == prin[i]
    s = b.anafora["tre3imo"]["synola"]
    assert s["nok_amethikta"] == len(nok_ids) and b.anafora["nok_amethikta"] == nok_ids
    assert b.anafora["tre3imo"]["nok"] is False
    assert not set(nok_ids) & set(b.anafora["exafanistikan_xoris_apofasi"])
    assert all(mitroo.oikogeneia(e["katigoria"]) == "tomi" for e in b.anafora["evrimata"])
    assert all(mitroo.oikogeneia(meta[i]["katigoria"]) == "tomi" for i in b.anafora["nea"])
    assert "δεν συγκρίθηκαν" in (tmp_path / "ex" / ARXEIO_MD).read_text(encoding="utf-8")


# ---------------------------------------------------------------- εντολή


def test_entoli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dx, ifc = _senario(tmp_path / "s")
    mit = _mitroo(tmp_path / "m" / "mitroo.json")
    ex = tmp_path / "ex"
    args = ["symfiliosi", str(dx), str(ifc), str(mit), str(ex), "--orio=-1,-1,11,9", "--tre3imo", "Τ9"]
    assert main(args) == 0
    assert "νέα" in capsys.readouterr().out
    assert main(args) == 2  # υπάρχει ήδη
    assert "--force" in capsys.readouterr().err
    assert main([*args, "--force", "--xoris-nok"]) == 0
    assert "ΝΟΚ αμετάβλητα" in capsys.readouterr().out
    params = tmp_path / "m" / "nok_params.json"
    params.write_text(json.dumps({"KTIRIA": ["Α"], "MODEL_BLD": "Α"}), encoding="utf-8")
    assert main([*args, "--force", "--nok", "--nok-parametroi", str(params)]) == 0
    assert "ΝΟΚ συγκρίθηκαν" in capsys.readouterr().out
    pg = json.loads((ex / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))["tre3imo"]["piges"]["nok_parametroi"]
    assert pg == {"arxeio": "nok_params.json", "sha256": hashlib.sha256(params.read_bytes()).hexdigest()}
    params.write_text("[1, 2]", encoding="utf-8")
    assert main([*args, "--force", "--nok-parametroi", str(params)]) == 2
    assert "αντικείμενο JSON" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main([*args, "--force", "--nok", "--xoris-nok"])
    # άρνηση: φάκελος public, φάκελος του μητρώου / των DXF, μητρώο που λείπει
    assert main(["symfiliosi", str(dx), str(ifc), str(mit), str(tmp_path / "public" / "x")]) == 2
    assert main(["symfiliosi", str(dx), str(ifc), str(mit), str(mit.parent)]) == 2
    assert main(["symfiliosi", str(dx), str(ifc), str(mit), str(dx)]) == 2
    assert main(["symfiliosi", str(dx), str(ifc), str(tmp_path / "den.json"), str(tmp_path / "e2")]) == 2
    err = capsys.readouterr().err
    assert "public" in err and "✗ symfiliosi" in err
    with pytest.raises(SystemExit):
        main(["symfiliosi", str(dx), str(ifc), str(mit), str(tmp_path / "e3"), "--orio", "1,2,3"])
    with pytest.raises(SystemExit):
        main(["symfiliosi", str(dx), str(ifc), str(mit), str(tmp_path / "e3"), "--orio", "α,β,γ,δ"])


def test_entoli_mi_egkyro_mitroo(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dx, ifc = _senario(tmp_path / "s")
    mit = _mitroo(tmp_path / "m.json", [{"id": "Χ-1", "katigoria": "Τοίχος", "katastasi": "?", "simeioseis": []}])
    assert main(["symfiliosi", str(dx), str(ifc), str(mit), str(tmp_path / "ex")]) == 2
    assert "μητρώο" in capsys.readouterr().err


def test_vres_dxf(tmp_path: Path) -> None:
    for n in ("A-FP00_a.dxf", "A-FP01_b.dxf", "G-FP01_c.dxf"):
        (tmp_path / n).write_text("", encoding="utf-8")
    assert sorted(vres_dxf(tmp_path)) == [0, 1]
    with pytest.raises(ValueError, match="δύο DXF"):
        vres_dxf(tmp_path, r"FP(\d\d)")
    with pytest.raises(ValueError, match="μία ομάδα"):
        vres_dxf(tmp_path, r"FP\d\d")
    with pytest.raises(ValueError, match="κανένα DXF"):
        vres_dxf(tmp_path, r"^Z(\d)")


def test_orofos_xoris_ifc(tmp_path: Path) -> None:
    dx, ifc = _senario(tmp_path / "s")
    _dxf(dx / "A-FP05_X.dxf", _perimetros(0, 0, 10, 8))
    with pytest.raises(ValueError, match="όροφος IFC"):
        symfiliose(dx, ifc, _mitroo(tmp_path / "m.json"), tmp_path / "ex")


# ---------------------------------------------------------------- DXF


def test_diavasi_dxf(tmp_path: Path) -> None:
    p = _dxf(tmp_path / "A-FP00.dxf", [(0, 0, 4, 0.2)], (("A-FLOR-BALC", (0, 0), (4, 0)),))
    k = dxfmod.diavase(p)
    assert len(k.gemismata["A-WALL-PATT"]) == 1
    assert k.gemismata["A-WALL-PATT"][0].area == pytest.approx(0.8)
    assert "A-WALL-PATT-50" not in k.gemismata
    assert len(k.grammes["A-FLOR-BALC"]) == 1
    assert len(k.grammes["A-DOOR"]) > 3  # πολυγραμμή + τόξο
    assert len(k.sha256) == 64


# ---------------------------------------------------------------- γεωμετρία


def test_tomi_kai_apotyposa() -> None:
    pl = _plegma([(0, 0, 0, 2, 1, 3), (5, 0, 0, 6, 1, 1)])
    t = geometria.tomi(pl, 1.5)
    assert t.area == pytest.approx(2.0, abs=1e-3)  # μόνο το ψηλό κουτί
    assert geometria.tomi(pl, 5.0).is_empty
    assert geometria.apotyposa(pl).area == pytest.approx(3.0, abs=0.02)


def test_voithitika_geometrias() -> None:
    assert geometria.enosi([]).is_empty
    g = geometria.enosi([box(0, 0, 1, 1), box(3, 0, 4, 1)])
    assert len(geometria.kommatia(g)) == 2
    assert geometria.kommatia(Polygon()) == []
    assert geometria.anoigma(box(0, 0, 1, 0.01), 0.01).is_empty
    mikos, platos, _ = geometria.orthogonio(box(0, 0, 3, 0.2))
    assert (round(mikos, 3), round(platos, 3)) == (3.0, 0.2)
    assert geometria.plaisio(None) is None
    assert geometria.apokopi(box(0, 0, 4, 4), geometria.plaisio((0, 0, 2, 2))).area == pytest.approx(4)
    assert geometria.apokopi(box(0, 0, 4, 4), None).area == pytest.approx(16)
    daktylios = box(0, 0, 6, 6).difference(box(1, 1, 5, 5))
    assert geometria.gemisma(daktylios, 0.0).area == pytest.approx(36, abs=0.1)
    assert geometria.zoni(box(0.001, 0, 1.006, 1)) == [0.0, 0.0, 1.01, 1.0]


# ---------------------------------------------------------------- ΝΟΚ


def test_mikto_kai_xoroi() -> None:
    stereo = geometria.enosi(box(*t) for t in _perimetros(0, 0, 10, 8))
    G, xoroi = nok.mikto(stereo)
    assert len(G) == 1 and G[0].area == pytest.approx(80, abs=0.01)
    assert len(xoroi) == 1 and xoroi[0].area == pytest.approx(9.6 * 7.6, abs=0.1)


def test_anoixto_mikos() -> None:
    q = box(0, 0, 4, 2)
    kleisto = geometria.enosi([box(-0.2, -0.2, 4.2, 0), box(-0.2, 0, 0, 2)])  # νότια + δυτική πλευρά κλειστές
    per, anoixto = nok.anoixto_mikos(q, kleisto)
    assert per == pytest.approx(12)
    assert anoixto == pytest.approx(6, abs=0.05)
    s = nok.Imiypaithrios(q, per, anoixto)
    assert s.pernaei and s.pososto == pytest.approx(0.5, abs=0.01)
    assert nok.Imiypaithrios(q, 0, 0).pososto == 0


def test_erker() -> None:
    g = geometria.enosi([box(0, 0, 10, 8), box(3, 8, 6, 8.8)])  # προεξοχή 3 × 0,8 μ.
    e = nok.erker(g)
    assert len(e) == 1 and e[0].area == pytest.approx(2.4, abs=0.01)
    assert nok.erker(geometria.enosi([box(0, 0, 10, 8), box(3, 8, 6, 10)])) == []  # πολύ βαθιά
    assert nok.erker(box(0, 0, 10, 8)) == []


def test_ypologise_nok() -> None:
    stereo = geometria.enosi(box(*t) for t in _perimetros(0, 0, 10, 8)[:3])  # ανοιχτό ανατολικά
    plaka = box(0, 0, 12, 8)
    n = nok.ypologise(stereo, Polygon(), plaka, box(0, 0, 10, 8), box(1, 1, 2, 2))
    assert n.exostes.area > 0
    n0 = nok.ypologise(stereo, Polygon(), plaka, Polygon(), Polygon(), me_ypaithria=False)
    assert n0.imiypaithrioi == [] and n0.exostes.is_empty


# ---------------------------------------------------------------- μητρώο


def test_oikogeneia_kai_thesi(tmp_path: Path) -> None:
    assert mitroo.oikogeneia("Άνοιγμα — εξωτερικός") == "tomi"
    assert mitroo.oikogeneia("Ημιυπαίθριος (ΝΟΚ 35%)") == "imiypaithrios"
    assert mitroo.oikogeneia("Έρκερ") == "erker"
    assert mitroo.oikogeneia("Εξώστης / περίγραμμα πλάκας") == "exostis"
    assert mitroo.oikogeneia("Κλιμακοστάσιο") == "klimakostasio"
    assert mitroo.oikogeneia("Φρεάτιο") is None
    (tmp_path / "arx").mkdir()
    (tmp_path / "arx" / "d.json").write_text(
        json.dumps({"diafores": [{"id": "ΔΙΑΦ-001", "orofoi_n": [2], "zoni": [0, 0, 1, 1], "gid": [{"gid": "G"}]}]}),
        encoding="utf-8",
    )
    m = {"arxiki_sygkrisi": {"arxeio": "arx/d.json"}, "diafores": []}
    arx = mitroo.diavase_arxiki(m, tmp_path)
    t = mitroo.thesi_thematos({"id": "ΔΙΑΦ-001", "orofoi": ["Ισόγειο"]}, arx)
    assert t.orofoi_n == {2}
    assert t.zoni == (0.0, 0.0, 1.0, 1.0)
    assert t.gid == {"G"}
    t2 = mitroo.thesi_thematos({"id": "ΔΙΑΦ-009", "orofoi": ["Ισόγειο", "3ος", "?"]}, arx)
    assert t2.orofoi_n == {0, 3} and t2.zoni is None
    assert mitroo.diavase_arxiki({"diafores": []}, tmp_path) == {}
    assert mitroo.diavase_arxiki({"arxiki_sygkrisi": {"arxeio": "den.json"}}, tmp_path) == {}


def _ev(kat: str, zoni: list[float], orofoi_n: list[int], gid: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        "katigoria": kat,
        "orofoi": [str(n) for n in orofoi_n],
        "orofoi_n": orofoi_n,
        "zoni": zoni,
        "gid": [{"gid": g} for g in gid],
        "dwg": "υπάρχει",
        "montelo": "λείπει",
        "megethos": "1",
    }


def test_antistoixisi_ntetermistiki() -> None:
    themata = [
        {"id": "ΔΙΑΦ-002", "katigoria": "Τοίχος — εσωτερικός", "katastasi": "ΕΚΚΡΕΜΕΙ", "simeioseis": [],
         "thesi": {"orofoi_n": [1], "zoni": [0, 0, 1, 1]}},
        {"id": "ΔΙΑΦ-001", "katigoria": "Τοίχος — εσωτερικός", "katastasi": "ΕΚΚΡΕΜΕΙ", "simeioseis": [],
         "thesi": {"orofoi_n": [1], "zoni": [0, 0, 1, 1]}},
        {"id": "ΔΙΑΦ-003", "katigoria": "Έρκερ", "katastasi": "ΕΚΚΡΕΜΕΙ", "simeioseis": [],
         "thesi": {"orofoi_n": [1], "zoni": [0, 0, 1, 1], "gid": ["X"]}},
    ]  # fmt: skip
    ev = [
        _ev("Τοίχος — εσωτερικός", [0, 0, 1, 1], [1]),
        _ev("Έρκερ", [50, 50, 51, 51], [1], ("X",)),  # ίδια GlobalId, άλλη θέση
        _ev("Τοίχος — εξωτερικός", [0, 0, 1, 1], [2]),  # άλλος όροφος
    ]
    p = mitroo.antistoixise(themata, ev, {})
    assert p == {0: "ΔΙΑΦ-001", 1: "ΔΙΑΦ-003"}
    assert mitroo.antistoixise(list(reversed(themata)), ev, {}) == p
    assert mitroo.vathmos(mitroo.Thesi({1}, None), "tomi", _ev("Τοίχος", [0, 0, 1, 1], [1])) == 0


def test_enimerosi_neoi_kodikoi_kai_metra() -> None:
    themata = [{"id": "ΔΙΑΦ-127", "katigoria": "Φρεάτιο", "katastasi": "ΕΚΚΡΕΜΕΙ", "simeioseis": [], "simaia": "x"}]
    m = {"diafores": themata}
    en = mitroo.enimerose(
        m, [_ev("Έρκερ", [0, 0, 1, 1], [1])], {}, {"id": "Τ", "imerominia": "", "piges": {}, "synola": {}}
    )
    assert en.nea == ["ΔΙΑΦ-128"] and en.kodikoi == ["ΔΙΑΦ-128"]
    assert m["diafores"][0]["simaia"] == "x"  # η είσοδος δεν αλλάζει
    assert "simaia" not in en.mitroo["diafores"][0]
    neo = en.mitroo["diafores"][1]
    assert neo["katastasi"] == "ΕΚΚΡΕΜΕΙ" and neo["apofasi"] is None and neo["proti_emfanisi_tre3imo"] == "Τ"
    elegxe_mitroo(en.mitroo)
    mt = mitroo.metra(en.mitroo["diafores"])
    assert mt["synolo"] == 2 and mt["ana_katastasi"] == {"ΕΚΚΡΕΜΕΙ": 2}


def test_sxhma() -> None:
    elegxe_mitroo({"diafores": []})
    with pytest.raises(ValueError):
        elegxe_mitroo({"diafores": [{"id": "ΔΙΑΦ-1", "katigoria": "Τ", "katastasi": "ΕΚΚΡΕΜΕΙ", "simeioseis": []}]})
    with pytest.raises(ValueError):
        elegxe_mitroo({})


# ---------------------------------------------------------------- εικόνα


def test_png(tmp_path: Path) -> None:
    img = np.zeros((3, 5, 3), dtype=np.uint8)
    b = eikona.grapse_png(img)
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", b[16:24])
    assert (w, h) == (5, 3)
    idat = b[b.index(b"IDAT") + 4 : b.index(b"IEND") - 8]
    assert len(zlib.decompress(idat)) == 3 * (1 + 5 * 3)
    p = eikona.epikalypsi(
        box(0, 0, 1, 1), box(0.5, 0, 1.5, 1), [LineString([(0, 0), (2, 2)])], box(-1, -1, 3, 3),
        [("ΔΙΑΦ-012", box(0, 0, 1, 1))], (-1, -1, 3, 3), tmp_path / "e.png",
    )  # fmt: skip
    assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
