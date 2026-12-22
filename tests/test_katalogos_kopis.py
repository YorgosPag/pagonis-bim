"""ΚΑΤ-01 σημ. 3: κατάλογος κοπής ανά όροφο (συνθετικό IFC με κομμένα μάρμαρα και κάγκελο με μέρη)."""

from __future__ import annotations

import csv
import io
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
import ifcopenshell.guid
import pytest

from pagonis_bim.cli import main
from pagonis_bim.katalogos import csv_bytes, exagogi, grapse, html_bytes
from pagonis_bim.katalogos.kopi import _diastaseis, _sxima_akron, gonia_kopis_deg

XY = list[tuple[float, float]]


def _prisma(f: Any, soma: Any, poly: XY, z0: float, z1: float, kl: float) -> Any:
    n = len(poly)
    v = [(x * kl, y * kl, z0 * kl) for x, y in poly] + [(x * kl, y * kl, z1 * kl) for x, y in poly]
    tri = [(1, i + 1, i) for i in range(2, n)] + [(n + 1, n + i, n + i + 1) for i in range(2, n)]
    for i in range(n):
        a, b = i + 1, (i + 1) % n + 1
        tri += [(a, b, b + n), (a, b + n, a + n)]
    fs = f.create_entity(
        "IfcTriangulatedFaceSet",
        Coordinates=f.create_entity("IfcCartesianPointList3D", CoordList=v),
        Closed=True,
        CoordIndex=tri,
    )
    return f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=soma,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )


def ftiaxe(diadromi: Path, *, mm: bool = False, onoma: str = "kopi.ifc") -> Path:
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KOP")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS" if mm else "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    orofoi = {}
    for onoma_o, z in (("02", 6.0), ("01", 3.0)):  # αντίστροφα: η σειρά βγαίνει από τη στάθμη
        o = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=onoma_o)
        o.Elevation = z * kl
        ifcopenshell.api.aggregate.assign_object(f, products=[o], relating_object=ktirio)
        orofoi[onoma_o] = o
    marmaro = ifcopenshell.api.material.add_material(f, name="ΜΑΡΜΑΡΟ_ΚΑΒΑΛΑΣ")
    sidero = ifcopenshell.api.material.add_material(f, name="ΣΙΔΕΡΟ")
    arithmos = iter(range(1, 10_000))

    def neo(klasi: str, onoma_e: str, **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_e, **kw)
        e.GlobalId = ifcopenshell.guid.compress(f"{next(arithmos):032x}")
        return e

    def sxima(e: Any, poly: XY, z0: float, z1: float) -> None:
        ifcopenshell.api.geometry.assign_representation(f, product=e, representation=_prisma(f, soma, poly, z0, z1, kl))

    # Όροφος 01: μάρμαρο σε Γ κομμένο σε 4 κομμάτια (2 ίσια, 2 με φάλτσο 45°), αρμός 3 χιλ.
    pateras = neo("IfcCovering", "Ποδιά 01", predefined_type="COPING")
    ifcopenshell.api.spatial.assign_container(f, products=[pateras], relating_structure=orofoi["01"])
    kommatia = [
        [(0.0, 1.85), (1.0, 1.85), (1.0, 2.0), (0.0, 2.0)],  # ίσιο 1000×150
        [(1.003, 1.85), (2.003, 1.85), (2.003, 2.0), (1.003, 2.0)],  # ίσιο 1000×150 (ίδιο)
        [(2.006, 1.85), (3.853, 1.85), (4.003, 2.0), (2.006, 2.0)],  # 1997, φάλτσο στο ένα άκρο
        [(3.853, 0.0), (4.003, 0.0), (4.003, 1.997), (3.853, 1.847)],  # 1997, φάλτσο στο ένα άκρο, κατά y
    ]
    meri = []
    for i, p in enumerate(kommatia):
        k = neo("IfcCovering", f"Ποδιά 01 · {i + 1}", predefined_type="COPING")
        ifcopenshell.api.material.assign_material(f, products=[k], material=marmaro)
        sxima(k, p, 3.0, 3.03)
        meri.append(k)
    ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=pateras)
    # Όροφος 02: ακέραιο (άκοπο) μάρμαρο
    akopo = neo("IfcCovering", "Ποδιά 02", predefined_type="COPING")
    ifcopenshell.api.spatial.assign_container(f, products=[akopo], relating_structure=orofoi["02"])
    ifcopenshell.api.material.assign_material(f, products=[akopo], material=marmaro)
    sxima(akopo, [(0.0, 0.0), (2.5, 0.0), (2.5, 0.2), (0.0, 0.2)], 6.0, 6.02)
    # Αγνοούνται: άλλο είδος IfcCovering, COPING χωρίς γεωμετρία
    dapedo = neo("IfcCovering", "Δάπεδο", predefined_type="FLOORING")
    ifcopenshell.api.spatial.assign_container(f, products=[dapedo], relating_structure=orofoi["02"])
    sxima(dapedo, [(0.0, 0.0), (3.0, 0.0), (3.0, 3.0), (0.0, 3.0)], 6.0, 6.05)
    keno = neo("IfcCovering", "Κενό", predefined_type="COPING")
    ifcopenshell.api.spatial.assign_container(f, products=[keno], relating_structure=orofoi["02"])
    # Όροφος 01: κάγκελο με μέρη (υλικό μόνο στο κάγκελο → κληρονομείται)
    kagkelo = neo("IfcRailing", "Κάγκελο 01", predefined_type="GUARDRAIL")
    ifcopenshell.api.spatial.assign_container(f, products=[kagkelo], relating_structure=orofoi["01"])
    ifcopenshell.api.material.assign_material(f, products=[kagkelo], material=sidero)
    m_meri = []
    koupasti = neo("IfcMember", "Κουπαστή", predefined_type="USERDEFINED")
    koupasti.ObjectType = "HANDRAIL"
    sxima(koupasti, [(0.0, 2.0), (2.0, 2.0), (2.0, 2.04), (0.0, 2.04)], 3.98, 4.02)
    m_meri.append(koupasti)
    for x in (0.0, 0.98, 1.96):
        ortho = neo("IfcMember", "Ορθοστάτης", predefined_type="POST")
        sxima(ortho, [(x, 2.0), (x + 0.04, 2.0), (x + 0.04, 2.04), (x, 2.04)], 3.05, 3.98)
        m_meri.append(ortho)
    gyali = neo("IfcPlate", "Γυαλί", predefined_type="USERDEFINED")
    gyali.ObjectType = "INFILL"
    sxima(gyali, [(0.05, 2.015), (1.95, 2.015), (1.95, 2.025), (0.05, 2.025)], 3.1, 3.9)
    m_meri.append(gyali)
    ifcopenshell.api.aggregate.assign_object(f, products=m_meri, relating_object=kagkelo)
    # Όροφος 02: κάγκελο ενιαίο (χωρίς μέρη) → αναφορά
    eniaio = neo("IfcRailing", "Κάγκελο 02", predefined_type="GUARDRAIL")
    ifcopenshell.api.spatial.assign_container(f, products=[eniaio], relating_structure=orofoi["02"])
    sxima(eniaio, [(0.0, 0.0), (2.0, 0.0), (2.0, 0.04), (0.0, 0.04)], 6.0, 7.0)
    f.header.file_name.time_stamp = "2026-12-20T00:00:00"
    exodos = diadromi / onoma
    f.write(str(exodos))
    return exodos


def _grammes(d: dict[str, Any], orofos: str) -> list[dict[str, Any]]:
    grammes: list[dict[str, Any]] = next(o["grammes"] for o in d["orofoi"] if o["orofos"] == orofos)
    return grammes


def test_katalogos_orofoi_kai_omades(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path), anatheorisi="P04")
    d = a.dedomena
    assert [o["orofos"] for o in d["orofoi"]] == ["01", "02"]
    g01 = _grammes(d, "01")
    marm = [g for g in g01 if g["katigoria"] == "marmaro"]
    # δύο ίδια ίσια κομμάτια → μία γραμμή με ποσότητα 2· τα δύο φάλτσα έχουν ίδιο μήκος/γωνίες → μία γραμμή
    assert [(g["kommati"], g["mikos_mm"], g["platos_mm"], g["paxos_mm"], g["akra"], g["posotita"]) for g in marm] == [
        ("Μ-01", 1997, 150, 30, "0° / 45°", 2),
        ("Μ-02", 1000, 150, 30, "0° / 0°", 2),
    ]
    assert all(g["yliko"] == "ΜΑΡΜΑΡΟ_ΚΑΒΑΛΑΣ" and g["typos"] == "IfcCovering.COPING" for g in marm)
    assert len(marm[1]["global_ids"]) == 2 and marm[1]["global_ids"] == sorted(marm[1]["global_ids"])
    kag = {g["typos"]: g for g in g01 if g["katigoria"] == "kagkelo"}
    assert set(kag) == {"HANDRAIL", "IfcMember.POST", "INFILL"}
    assert (kag["HANDRAIL"]["mikos_mm"], kag["HANDRAIL"]["platos_mm"], kag["HANDRAIL"]["paxos_mm"]) == (2000, 40, 40)
    assert (kag["IfcMember.POST"]["mikos_mm"], kag["IfcMember.POST"]["posotita"]) == (930, 3)
    assert kag["IfcMember.POST"]["akra"] == "0° / 0°"
    assert (kag["INFILL"]["mikos_mm"], kag["INFILL"]["platos_mm"], kag["INFILL"]["paxos_mm"]) == (1900, 800, 10)
    assert all(g["yliko"] == "ΣΙΔΕΡΟ" for g in kag.values())
    assert [g["kommati"] for g in g01 if g["katigoria"] == "kagkelo"] == ["Κ-01", "Κ-02", "Κ-03"]
    syn = d["orofoi"][0]["synopsi"]
    assert syn["marmaro"] == {"kommatia": 4, "synoliko_mikos_m": 5.994}
    assert syn["kagkelo"]["kommatia"] == 5
    g02 = _grammes(d, "02")
    assert [(g["katigoria"], g["mikos_mm"], g["platos_mm"], g["paxos_mm"]) for g in g02] == [("marmaro", 2500, 200, 20)]
    assert any(x.startswith("KOPI-MARMARO-AKOPO:") and "Ποδιά 02" in x for x in d["anafores"])
    assert any(x.startswith("KOPI-KAGKELO-ENIAIO:") and "Κάγκελο 02" in x for x in d["anafores"])
    assert not any("Ποδιά 01" in x or "Δάπεδο" in x or "Κενό" in x for x in d["anafores"])
    assert d["pigi_ifc"]["anatheorisi"] == "P04" and len(d["pigi_ifc"]["sha256"]) == 64


def test_monades_mm_idio_apotelesma(tmp_path: Path) -> None:
    m = exagogi(ftiaxe(tmp_path, onoma="m.ifc")).dedomena
    mm = exagogi(ftiaxe(tmp_path, mm=True, onoma="mm.ifc")).dedomena
    assert m["orofoi"] == mm["orofoi"]


def test_ntetermenismos_kai_arxeia(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path)
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.periexomeno == b.periexomeno
    grammena = grapse(a, tmp_path / "exodos")
    assert [p.name for p in grammena] == [
        "katalogos_kopis.json",
        "katalogos_kopis.csv",
        "katalogos_kopis.html",
        "katalogos_kopis.json.sha256",
    ]
    assert json.loads(grammena[0].read_bytes()) == a.dedomena
    assert grammena[3].read_text(encoding="ascii").split()[0] == a.sha256
    c = csv_bytes(a)
    assert c.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(c[3:].decode("utf-8"))))
    assert rows[0][:3] == ["Όροφος", "Κομμάτι", "Κατηγορία"]
    assert rows[1][:3] == ["01", "Μ-01", "Μάρμαρο"]
    assert len(rows) == 1 + sum(len(o["grammes"]) for o in a.dedomena["orofoi"])
    h = html_bytes(a).decode("utf-8")
    assert h.startswith("<!doctype html>") and h.count("<section>") == 2 and "page-break-after" in h
    assert "όροφος 01" in h and "KOPI-KAGKELO-ENIAIO" in h and "0° / 45°" in h
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public" / "x")


def test_keno_ifc_kai_lathos_arxeio(tmp_path: Path) -> None:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KENO")
    p = tmp_path / "keno.ifc"
    f.write(str(p))
    a = exagogi(p)
    assert a.dedomena["orofoi"] == [] and a.dedomena["anafores"] == []
    assert "Κανένα κομμάτι" in html_bytes(a).decode("utf-8")
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den_yparxei.ifc")


def test_diastaseis_ekfylismena() -> None:
    import numpy as np

    # κατακόρυφη ράβδος χωρίς πάχος στην κάτοψη: μήκος = ύψος, άκρα 0
    v = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    assert _diastaseis(v) == (1000, 0, 0, (0.0, 0.0))
    # γραμμή στην κάτοψη (δύο σημεία)
    v = np.array([[0.0, 0.0, 0.0], [0.0, 2.0, 0.0], [0.0, 2.0, 0.01]])
    assert _diastaseis(v)[:3] == (2000, 10, 0)


def _ravdos(x0_a: float, x1_a: float, x0_b: float, x1_b: float) -> Any:
    """Ράβδος 3 μ. × 2 εκ. στην κάτοψη: κάτω ακμή y=0 από x0_a ως x1_a, άνω ακμή y=0,02 από x0_b ως x1_b."""
    import numpy as np

    return np.array([[x, y, z] for z in (0.0, 0.03) for x, y in ((x0_a, 0.0), (x1_a, 0.0), (x1_b, 0.02), (x0_b, 0.02))])


def test_trapezio_kai_parallilogrammo_xorista() -> None:
    assert _sxima_akron(_ravdos(0.0, 3.0, 0.0, 3.0)) == "isio"
    assert _sxima_akron(_ravdos(0.0, 3.0, 0.0, 2.98)) == "ena_falto"
    assert _sxima_akron(_ravdos(0.0, 3.0, 0.02, 3.02)) == "parallilogrammo"  # ίδια κλίση και στα δύο άκρα
    assert _sxima_akron(_ravdos(0.0, 3.0, 0.02, 2.98)) == "trapezio"  # αντίθετη κλίση
    # ίδιες γωνίες στη στήλη «Άκρα», διαφορετικό σχήμα → ξεχωριστές γραμμές (το σχήμα είναι στο κλειδί ομάδας)
    assert _diastaseis(_ravdos(0.0, 3.0, 0.02, 3.02))[3] == _diastaseis(_ravdos(0.0, 3.0, 0.02, 2.98))[3]


def test_gonia_kopis_120_dinei_30() -> None:
    assert gonia_kopis_deg(120.0) == 30.0
    assert gonia_kopis_deg(90.0) == 45.0
    assert gonia_kopis_deg(60.0) == 60.0


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path)
    assert main(["katalogos-kopis", str(ifc), str(tmp_path / "out"), "--anatheorisi", "P04"]) == 0
    out = capsys.readouterr().out
    assert "01: μάρμαρα 4" in out and "κάγκελα 5" in out and "katalogos_kopis.json" in out
    assert (tmp_path / "out" / "katalogos_kopis.html").is_file()
    assert main(["katalogos-kopis", str(tmp_path / "x.ifc"), str(tmp_path / "out")]) == 2
