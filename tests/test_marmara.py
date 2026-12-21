"""ΚΑΤ-01 σημ. 2: μάρμαρο ποδιάς σε κομμάτια κοπής (συνθετικό μοντέλο, mesh όπως από το C4D)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.geom
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.marmara import kommatia

XY = list[tuple[float, float]]
# Σχήμα = (κυρτά πολύγωνα που καλύπτουν την κάτοψη, περίγραμμα αριστερόστροφο, z0, z1)
Sxima = tuple[list[XY], XY, float, float]


def eutheia(x0: float = 0.0, x1: float = 5.0, y0: float = 1.85, y1: float = 2.0) -> Sxima:
    p: XY = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [p], p, 0.0, 0.03


def gamma(x1: float = 5.0) -> Sxima:
    """Λωρίδα Γ: κατά x (y 1,85–2,00) ως το x = x1, και κατά y (x x1−0,15 – x1) ως το y = 0."""
    xe = x1 - 0.15
    P = [(0.0, 2.0), (0.0, 1.85), (xe, 1.85), (xe, 0.0), (x1, 0.0), (x1, 2.0)]
    kom: list[XY] = [[P[0], P[1], P[2], P[5]], [P[2], P[3], P[4], P[5]]]
    return kom, P, 0.0, 0.03


def _mesh(sxima: Sxima) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    kom, peri, z0, z1 = sxima
    v: list[tuple[float, float, float]] = []
    tri: list[tuple[int, int, int]] = []

    def idx(x: float, y: float, z: float) -> int:
        v.append((x, y, z))
        return len(v)

    for poly in kom:
        for z, anapoda in ((z0, True), (z1, False)):
            ids = [idx(x, y, z) for x, y in poly]
            for i in range(1, len(ids) - 1):
                tri.append((ids[0], ids[i + 1], ids[i]) if anapoda else (ids[0], ids[i], ids[i + 1]))
    n = len(peri)
    for i in range(n):
        (ax, ay), (bx, by) = peri[i], peri[(i + 1) % n]
        a0, b0, b1, a1 = idx(ax, ay, z0), idx(bx, by, z0), idx(bx, by, z1), idx(ax, ay, z1)
        tri += [(a0, b0, b1), (a0, b1, a1)]
    return v, tri


def ftiaxe(
    diadromi: Path,
    marmara: dict[str, list[Sxima]],
    *,
    mm: bool = False,
    gonia_z: float = 0.0,
    thesi: tuple[float, float, float] = (0.0, 0.0, 0.0),
    eidos: str = "COPING",
    gyrismeno: bool = False,
    onoma: str = "marmara.ifc",
) -> Path:
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="MAR")
    raw = "MILLIMETERS" if mm else "METERS"
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": raw})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="01")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for i, e in enumerate(f.by_type("IfcRoot")):
        e.GlobalId = ifcopenshell.guid.compress(f"{i:032x}")
    ylika = ifcopenshell.api.material.add_material(f, name="ΜΑΡΜΑΡΟ_ΚΑΒΑΛΑΣ")
    for onoma_, sximata in marmara.items():
        e = ifcopenshell.api.root.create_entity(f, ifc_class="IfcCovering", name=onoma_, predefined_type=eidos)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.material.assign_material(f, products=[e], material=ylika)
        m = np.eye(4)
        c, s = np.cos(gonia_z), np.sin(gonia_z)
        m[:2, :2] = [[c, -s], [s, c]]
        if gyrismeno:
            m[:3, :3] = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
        m[:3, 3] = np.asarray(thesi) * kl
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m, is_si=False)
        v: list[tuple[float, float, float]] = []
        tri: list[tuple[int, int, int]] = []
        for sx in sximata:
            sv, st = _mesh(sx)
            b = len(v)
            v += [(x * kl, y * kl, z * kl) for x, y, z in sv]
            tri += [(a + b, bb + b, cc + b) for a, bb, cc in st]
        fs = f.create_entity(
            "IfcTriangulatedFaceSet",
            Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
            Closed=True,
            CoordIndex=tri,
        )
        rep = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=rep)
    f.header.file_name.time_stamp = "2026-12-20T00:00:00"
    p = diadromi / onoma
    f.write(str(p))
    return p


def _ogkos(f: Any, e: Any) -> float:
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    sh = ifcopenshell.geom.create_shape(s, e)
    v = np.asarray(sh.geometry.verts).reshape(-1, 3)
    t = np.asarray(sh.geometry.faces).reshape(-1, 3)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def test_eutheia_se_isa_kommatia_me_armous(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"M1": [eutheia()]})
    sha_prin = hashlib.sha256(eis.read_bytes()).hexdigest()
    ap = kommatia(eis, tmp_path / "neo.ifc")
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha_prin  # η είσοδος δεν αλλάζει
    g = ap.anafora["marmara"][0]
    assert (g["energeia"], g["orofos"], g["somata"], g["gonies_deg"]) == ("kommatia", "01", 1, [])
    km = g["kommatia"]
    assert len(km) == 4  # 5 μ. με μέγιστο 1,50 μ.
    assert all(k["mikos_m"] == pytest.approx((5.0 - 3 * 0.003) / 4, abs=1e-4) for k in km)
    assert all((k["platos_m"], k["paxos_m"]) == (pytest.approx(0.15), pytest.approx(0.03)) for k in km)
    assert [(k["akri_arxis"], k["akri_telous"]) for k in km] == [
        ("elefthero", "armos"),
        ("armos", "armos"),
        ("armos", "armos"),
        ("armos", "elefthero"),
    ]
    f = ifcopenshell.open(str(ap.arxeio))
    r = f.by_guid(g["global_id"])
    assert r.Representation is None
    meri = r.IsDecomposedBy[0].RelatedObjects
    assert [m.GlobalId for m in meri] == [k["global_id"] for k in km]
    assert all(m.is_a("IfcCovering") and m.PredefinedType == "COPING" for m in meri)
    assert meri[0].Description == "1248×150×30 χιλ."
    # υλικό στα κομμάτια· όγκος = αρχικός − αρμοί
    from ifcopenshell.util.element import get_material

    assert all(get_material(m).Name == "ΜΑΡΜΑΡΟ_ΚΑΒΑΛΑΣ" for m in meri)
    assert sum(_ogkos(f, m) for m in meri) == pytest.approx((5.0 - 3 * 0.003) * 0.15 * 0.03, rel=1e-6)
    assert ap.anafora["exodos"]["sha256"] == hashlib.sha256(ap.arxeio.read_bytes()).hexdigest()
    assert ap.anafora["synopsi"] == {"marmara": 1, "kopikan": 1, "kommatia": 4, "paraleipsi": {}}


def test_gamma_falts_45(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"M1": [gamma(3.0)]})
    ap = kommatia(eis, tmp_path / "neo.ifc", megisto_mikos=3.0, armos=0.004)
    g = ap.anafora["marmara"][0]
    assert g["gonies_deg"] == [90.0]
    km = g["kommatia"]
    assert [(k["skelos"], k["akri_arxis"], k["akri_telous"]) for k in km] == [
        (1, "elefthero", "falts 45.0°"),
        (2, "falts 45.0°", "elefthero"),
    ]
    # εξωτερικό μήκος: 3,00 και 2,00 μείον μισό αρμό κάθετα στη φάλτσα τομή (0,002·√2)
    assert km[0]["mikos_m"] == pytest.approx(3.0 - 0.002 * np.sqrt(2), abs=1e-4)
    assert km[1]["mikos_m"] == pytest.approx(2.0 - 0.002 * np.sqrt(2), abs=1e-4)
    f = ifcopenshell.open(str(ap.arxeio))
    meri = f.by_guid(g["global_id"]).IsDecomposedBy[0].RelatedObjects
    olos = (3.0 * 0.15 + 1.85 * 0.15) * 0.03
    armos = 0.004 * 0.15 * np.sqrt(2) * 0.03
    assert sum(_ogkos(f, m) for m in meri) == pytest.approx(olos - armos, rel=1e-5)


def test_gamma_megalo_skelos_xorizetai(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"M1": [gamma()]})
    g = kommatia(eis, tmp_path / "neo.ifc", megisto_mikos=1.2).anafora["marmara"][0]
    s1 = [k for k in g["kommatia"] if k["skelos"] == 1]
    s2 = [k for k in g["kommatia"] if k["skelos"] == 2]
    assert len(s1) == 5 and len(s2) == 2
    assert all(k["mikos_m"] <= 1.2 + 1e-9 for k in g["kommatia"])
    assert (s1[-1]["akri_arxis"], s1[-1]["akri_telous"]) == ("armos", "falts 45.0°")
    assert (s2[0]["akri_arxis"], s2[0]["akri_telous"]) == ("falts 45.0°", "armos")


def test_xiliosta_peristrofi_kai_dyo_somata(tmp_path: Path) -> None:
    eis = ftiaxe(
        tmp_path,
        {"M1": [eutheia(0.0, 2.0), eutheia(3.0, 4.0)]},
        mm=True,
        gonia_z=0.7,
        thesi=(10.0, -3.0, 6.2),
    )
    g = kommatia(eis, tmp_path / "neo.ifc").anafora["marmara"][0]
    assert g["somata"] == 2
    assert [k["mikos_m"] for k in g["kommatia"]] == pytest.approx([(2.0 - 0.003) / 2, (2.0 - 0.003) / 2, 1.0])
    assert all(k["paxos_m"] == pytest.approx(0.03) for k in g["kommatia"])


def test_paraleipseis(tmp_path: Path) -> None:
    daxtylidi: Sxima = (
        [
            [(0, 0), (1, 0), (0.9, 0.1), (0.1, 0.1)],
            [(1, 0), (1, 1), (0.9, 0.9), (0.9, 0.1)],
            [(1, 1), (0, 1), (0.1, 0.9), (0.9, 0.9)],
            [(0, 1), (0, 0), (0.1, 0.1), (0.1, 0.9)],
        ],
        [(0, 0), (1, 0), (1, 1), (0, 1)],
        0.0,
        0.03,
    )
    mesa: Sxima = ([], [(0.1, 0.1), (0.1, 0.9), (0.9, 0.9), (0.9, 0.1)], 0.0, 0.03)  # εσωτερικές παρειές
    trigono: Sxima = ([[(0, 0), (1, 0), (0, 1)]], [(0, 0), (1, 0), (0, 1)], 0.0, 0.03)
    eis = ftiaxe(tmp_path, {"Daxt": [daxtylidi, mesa], "Trig": [trigono]})
    ap = kommatia(eis, tmp_path / "neo.ifc")
    aities = {g["onoma"]: g["aitia"] for g in ap.anafora["marmara"]}
    assert aities == {"Daxt": "KLEISTO-PERIGRAMMA", "Trig": "OXI-LORIDA"}
    eis2 = ftiaxe(tmp_path, {"M1": [eutheia()]}, gyrismeno=True, onoma="g.ifc")
    assert kommatia(eis2, tmp_path / "neo2.ifc").anafora["synopsi"]["paraleipsi"] == {"OXI-KATAKORYFO": 1}
    eis3 = ftiaxe(tmp_path, {"M1": [eutheia()]}, eidos="FLOORING", onoma="d.ifc")
    assert kommatia(eis3, tmp_path / "neo3.ifc").anafora["synopsi"]["marmara"] == 0


def test_oxi_prisma(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"M1": [eutheia()]})
    f = ifcopenshell.open(str(eis))
    cl = f.by_type("IfcCartesianPointList3D")[0]
    v = [list(p) for p in cl.CoordList]
    v[-1][2] = 0.05
    cl.CoordList = [tuple(p) for p in v]
    f.write(str(eis))
    assert kommatia(eis, tmp_path / "neo.ifc").anafora["synopsi"]["paraleipsi"] == {"OXI-PRISMA": 1}


def test_ntetermistiko_kai_deutero_perasma(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"M1": [gamma()], "M2": [eutheia()]})
    a = kommatia(eis, tmp_path / "a.ifc")
    b = kommatia(eis, tmp_path / "b.ifc")
    assert (tmp_path / "a.ifc").read_bytes() == (tmp_path / "b.ifc").read_bytes()
    da, db = dict(a.anafora), dict(b.anafora)
    da.pop("exodos"), db.pop("exodos")
    assert da == db
    c = kommatia(tmp_path / "a.ifc", tmp_path / "c.ifc")
    assert c.anafora["synopsi"] == {"marmara": 2, "kopikan": 0, "kommatia": 0, "paraleipsi": {"MERI": 2}}


def test_oria_parametron(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"M1": [eutheia()]})
    with pytest.raises(ValueError, match="νέο αρχείο"):
        kommatia(eis, eis)
    with pytest.raises(ValueError, match="μέγιστο μήκος"):
        kommatia(eis, tmp_path / "n.ifc", megisto_mikos=0.1)
    with pytest.raises(ValueError, match="αρμός"):
        kommatia(eis, tmp_path / "n.ifc", armos=0.05)
    with pytest.raises(FileNotFoundError):
        kommatia(tmp_path / "den.ifc", tmp_path / "n.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path, {"M1": [gamma()]})
    assert main(["marmara-kommatia", str(eis), str(tmp_path / "neo.ifc"), "--megisto-mikos", "2.5"]) == 0
    anafora = json.loads((tmp_path / "neo.ifc.marmara_kommatia.json").read_text(encoding="utf-8"))
    assert anafora["synopsi"]["kommatia"] == 3
    out = capsys.readouterr().out
    assert "κόπηκαν 1" in out and "κομμάτια 3" in out
    assert main(["marmara-kommatia", str(eis), str(eis)]) == 2
