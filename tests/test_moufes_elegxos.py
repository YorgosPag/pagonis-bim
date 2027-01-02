"""ΜΟΥΦ-01 έλεγχος: μούφες, οπές διέλευσης, κλίσεις (συνθετικό IFC, μόνο ανάγνωση)."""

from __future__ import annotations

import hashlib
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
import ifcopenshell.api.system
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.moufes import ARXEIO, elegxos, epikyrosi, grapse, md_bytes

Kouti = tuple[float, float, float, float, float, float]

_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def _pleyra(x0: float, x1: float, z0: float, z1: float, r: float = 0.05) -> list[tuple[float, float, float]]:
    """Λοξό κουτί ΔΙΑΤΟΜΗΣ 2r × 2r από το (x0, 0, z0) ως το (x1, 0, z1)."""
    return [(x, y, z + dz) for x, z in ((x0, z0), (x1, z1)) for y, dz in ((-r, -r), (r, -r), (r, r), (-r, r))]


class Mont:
    """Συνθετικό IFC: ό,τι προστίθεται είναι τριγωνικό κουτί σε έναν όροφο."""

    def __init__(self) -> None:
        f = ifcopenshell.api.project.create_file(version="IFC4X3")
        ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="MOUF")
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(f, context_type="Model")
        self.soma = ifcopenshell.api.context.add_context(
            f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
        self.orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="02")
        ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
        ifcopenshell.api.aggregate.assign_object(f, products=[self.orofos], relating_object=ktirio)
        self.f = f

    def stoixeio(self, klasi: str, onoma: str, koutia: list[Any], **kw: Any) -> Any:
        f = self.f
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, **kw)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma.encode()).hexdigest())
        if klasi != "IfcOpeningElement":
            ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=self.orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        v: list[tuple[float, ...]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(_korifes(k) if len(k) == 6 else k)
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

    def plaka_me_opi(self, opi: Kouti, onoma: str = "Plaka") -> Any:
        """Πλάκα 4 × 4 μ. από 4 κουτιά γύρω από την οπή· επιστρέφει (πλάκα, στοιχείο οπής)."""
        x0, y0, z0, x1, y1, z1 = opi
        koutia = [
            (-2, -2, z0, x0, 2, z1), (x1, -2, z0, 2, 2, z1),
            (x0, -2, z0, x1, y0, z1), (x0, y1, z0, x1, 2, z1),
        ]  # fmt: skip
        p = self.stoixeio("IfcSlab", onoma, koutia, predefined_type="FLOOR")
        o = self.stoixeio("IfcOpeningElement", f"Opi_{onoma}", [opi], predefined_type="OPENING")
        ifcopenshell.api.feature.add_feature(self.f, feature=o, element=p)
        return p, o

    def grapse(self, p: Path, onoma: str = "m.ifc") -> Path:
        self.f.header.file_name.time_stamp = "2026-12-21T00:00:00"
        q = p / onoma
        self.f.write(str(q))
        return q


KATAKORYFOS: Kouti = (-0.05, -0.05, -1.0, 0.05, 0.05, 1.0)
OPI: Kouti = (-0.07, -0.07, -0.2, 0.07, 0.07, 0.0)


def _kodikoi(a: Any) -> dict[str, int]:
    return dict(a.dedomena["synolo"]["ana_kodiko"])


def _thyres(m: Mont, s: Any, ano: tuple[float, float, float], kato: tuple[float, float, float]) -> None:
    """Θύρες SINK (άνω) και SOURCE (κάτω) σε σωλήνα· συνδεδεμένες με «γείτονα» δεν χρειάζονται εδώ."""
    for dieythynsi, p in (("SINK", ano), ("SOURCE", kato)):
        th = m.f.create_entity(
            "IfcDistributionPort",
            GlobalId=ifcopenshell.guid.new(),
            Name=dieythynsi,
            FlowDirection=dieythynsi,
            ObjectPlacement=m.f.create_entity(
                "IfcLocalPlacement",
                RelativePlacement=m.f.create_entity(
                    "IfcAxis2Placement3D", Location=m.f.create_entity("IfcCartesianPoint", Coordinates=p)
                ),
            ),
        )
        ifcopenshell.api.system.assign_port(m.f, element=s, port=th)


def test_diavasi_plakas_xoris_opi(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(-2, -2, -0.2, 2, 2, 0)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    a = elegxos(m.grapse(tmp_path))
    assert _kodikoi(a)["ΜΟΥΦ-Ε01"] == 1
    assert a.dedomena["synolo"]["apotelesma"] == "OXI"


def test_diavasi_toixou_xoris_opi(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcWall", "Toixos", [(-0.1, -2, -2, 0.1, 2, 2)])
    m.stoixeio("IfcPipeSegment", "Solinas", [_pleyra(-1.0, 1.0, 0.0, -0.05)], predefined_type="RIGIDSEGMENT")
    assert _kodikoi(elegxos(m.grapse(tmp_path))).get("ΜΟΥΦ-Ε01") == 1


def test_opi_xoris_moufa_kai_me_moufa(tmp_path: Path) -> None:
    m = Mont()
    m.plaka_me_opi(OPI)
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    a = elegxos(m.grapse(tmp_path, "a.ifc"))
    k = _kodikoi(a)
    assert "ΜΟΥΦ-Ε01" not in k  # η οπή αφαιρείται από το πλέγμα της πλάκας
    assert k["ΜΟΥΦ-Ε05"] == 1
    assert a.dedomena["dielefseis"][0]["moufa"] is None
    m.stoixeio(
        "IfcPipeFitting", "Μούφα διέλευσης 1", [(-0.06, -0.06, -0.2, 0.06, 0.06, 0.0)], predefined_type="JUNCTION"
    )
    b = elegxos(m.grapse(tmp_path, "b.ifc"))
    assert "ΜΟΥΦ-Ε05" not in _kodikoi(b)
    assert b.dedomena["dielefseis"][0]["moufa"] is not None
    assert b.dedomena["synolo"]["moufes"] == 1


def test_dokari_kai_koloni(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcBeam", "Dokari", [(-0.3, -0.3, 0.5, 0.3, 0.3, 0.9)])
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    assert _kodikoi(elegxos(m.grapse(tmp_path, "a.ifc")))["ΜΟΥΦ-Ε02"] == 1
    m2 = Mont()
    d = m2.stoixeio("IfcBeam", "Dokari", [(-1, -1, -0.4, 1, 1, 0.0)])
    o = m2.stoixeio("IfcOpeningElement", "Opi_dokari", [OPI], predefined_type="OPENING")
    ifcopenshell.api.feature.add_feature(m2.f, feature=o, element=d)
    assert _kodikoi(elegxos(m2.grapse(tmp_path, "b.ifc")))["ΜΟΥΦ-Ε02"] >= 1


def test_opi_konta_se_akmi_dokariou(tmp_path: Path) -> None:
    m = Mont()
    m.plaka_me_opi(OPI)
    m.stoixeio("IfcBeam", "Dokari", [(0.09, -1, -0.4, 0.6, 1, -0.2)])  # 2 εκ. από την οπή
    a = elegxos(m.grapse(tmp_path))
    e = [x for x in a.dedomena["euremata"] if x["kodikos"] == "ΜΟΥΦ-Ε03"]
    assert len(e) == 1 and e[0]["varytita"] == "proeidopoiisi" and e[0]["apostasi_m"] == 0.02


def test_orfani_opi(tmp_path: Path) -> None:
    m = Mont()
    m.plaka_me_opi(OPI)
    a = elegxos(m.grapse(tmp_path))
    assert _kodikoi(a)["ΜΟΥΦ-Ε04"] == 1
    assert a.dedomena["synolo"]["apotelesma"] == "NAI"  # μόνο προειδοποίηση


def test_klisi_mideniki_xamili_kai_ok(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "S0", [_pleyra(0, 1.0, 0.0, 0.0)], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcPipeSegment", "S1", [_pleyra(0, 1.0, 1.0, 0.99)], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcPipeSegment", "S3", [_pleyra(0, 1.0, 2.0, 1.97)], predefined_type="RIGIDSEGMENT")
    a = elegxos(m.grapse(tmp_path))
    ap = {x["onoma"]: x for x in a.dedomena["tmimata"]}
    assert ap["S0"]["kodikoi"] == ["ΜΟΥΦ-Ε-ΜΗΔΕΝ"]
    assert ap["S1"]["kodikoi"] == ["ΜΟΥΦ-Ε-ΚΛΙΣΗ"] and ap["S1"]["klisi_pct"] == 1.0
    assert ap["S3"]["apotelesma"] == "NAI" and ap["S3"]["klisi_pct"] == 3.0
    assert ap["S3"]["elaxisto_pct"] == 2.0 and ap["S3"]["pigi_elaxistou"]


def test_antirroi_apo_thyres(tmp_path: Path) -> None:
    m = Mont()
    s = m.stoixeio("IfcPipeSegment", "S", [_pleyra(0, 1.0, 0.0, -0.05)], predefined_type="RIGIDSEGMENT")
    _thyres(m, s, (1.0, 0.0, -0.05), (0.0, 0.0, 0.0))  # η είσοδος χαμηλότερα από την έξοδο
    a = elegxos(m.grapse(tmp_path))
    assert _kodikoi(a)["ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ"] == 1
    m2 = Mont()
    s2 = m2.stoixeio("IfcPipeSegment", "S", [_pleyra(0, 1.0, 0.0, -0.05)], predefined_type="RIGIDSEGMENT")
    _thyres(m2, s2, (0.0, 0.0, 0.0), (1.0, 0.0, -0.05))
    b = elegxos(m2.grapse(tmp_path, "b.ifc"))
    assert "ΜΟΥΦ-Ε-ΑΝΤΙΡΡΟΗ" not in _kodikoi(b)
    assert b.dedomena["tmimata"][0]["fora_apo_thyres"] == -0.05


def test_xoris_thyres_kai_asyndeti(tmp_path: Path) -> None:
    m = Mont()
    s = m.stoixeio("IfcPipeSegment", "S", [_pleyra(0, 1.0, 0.0, -0.05)], predefined_type="RIGIDSEGMENT")
    a = elegxos(m.grapse(tmp_path, "a.ifc"))
    assert [x["aitia"] for x in a.dedomena["euremata"] if x["kodikos"] == "ΜΟΥΦ-Ε06"] == ["XORIS-THYRES"]
    _thyres(m, s, (0.0, 0.0, 0.0), (1.0, 0.0, -0.05))
    b = elegxos(m.grapse(tmp_path, "b.ifc"))
    assert [x["aitia"] for x in b.dedomena["euremata"] if x["kodikos"] == "ΜΟΥΦ-Ε06"] == ["ASYNDETI-THYRA"] * 1 or (
        _kodikoi(b)["ΜΟΥΦ-Ε06"] == 1
    )


def test_gonia_xoris_exartima(tmp_path: Path) -> None:
    m = Mont()
    m.stoixeio("IfcPipeSegment", "Orizontio", [_pleyra(0, 1.0, 0.0, -0.03)], predefined_type="RIGIDSEGMENT")
    m.stoixeio("IfcPipeSegment", "Katakoryfo", [(0.95, -0.05, -1.5, 1.05, 0.05, -0.03)], predefined_type="RIGIDSEGMENT")
    a = elegxos(m.grapse(tmp_path, "a.ifc"))
    assert _kodikoi(a)["ΜΟΥΦ-Ε07"] == 1
    m.stoixeio("IfcPipeFitting", "Gonia", [(0.9, -0.07, -0.13, 1.1, 0.07, 0.02)], predefined_type="BEND")
    assert "ΜΟΥΦ-Ε07" not in _kodikoi(elegxos(m.grapse(tmp_path, "b.ifc")))


def test_ntetermenistiko_kai_arxeia(tmp_path: Path) -> None:
    m = Mont()
    m.plaka_me_opi(OPI)
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    q = m.grapse(tmp_path)
    prin = hashlib.sha256(q.read_bytes()).hexdigest()
    a, b = elegxos(q), elegxos(q)
    assert a.json_bytes == b.json_bytes
    epikyrosi(a.dedomena)
    ap = grapse(a, tmp_path / "ex")
    assert [p.name for p in ap] == [ARXEIO, "moufes_elegxos.md", f"{ARXEIO}.sha256"]
    assert "ΜΟΥΦ-Ε05" in md_bytes(a).decode("utf-8")
    assert "χωρίς πηγή" in md_bytes(a).decode("utf-8")
    assert hashlib.sha256(q.read_bytes()).hexdigest() == prin  # η είσοδος δεν αλλάζει
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public")


def test_parametroi_xoris_pigi() -> None:
    from pagonis_bim.moufes.elegxos import parametroi_arxeiou

    p = parametroi_arxeiou()
    assert p["megisti_klisi_pct"]["timi"] == 5.0
    assert "ΤΟΤΕΕ 2412/86" in p["megisti_klisi_pct"]["pigi"] and "TOTEE-2412-86" in p["megisti_klisi_pct"]["pigi"]
    assert "χωρίς πηγή" in p["mideniki_klisi_pct"]["pigi"]
    assert all(v["pigi"] for v in p.values())
    assert not [k for k in p if "temaxiou" in k or "diastolis" in k]  # ζουν μόνο στα προφίλ (ΜΟΥΦ-07)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    m = Mont()
    m.stoixeio("IfcSlab", "Plaka", [(-2, -2, -0.2, 2, 2, 0)], predefined_type="FLOOR")
    m.stoixeio("IfcPipeSegment", "Solinas", [KATAKORYFOS], predefined_type="RIGIDSEGMENT")
    q = m.grapse(tmp_path)
    assert main(["moufes-elegxos", str(q), str(tmp_path / "ex"), "--anatheorisi", "P05"]) == 1
    assert "σφάλματα" in capsys.readouterr().out
    d = json.loads((tmp_path / "ex" / ARXEIO).read_text(encoding="utf-8"))
    assert d["pigi_ifc"]["anatheorisi"] == "P05"
    assert main(["moufes-elegxos", str(q), str(tmp_path / "ex")]) == 2  # υπάρχει ήδη
    assert main(["moufes-elegxos", str(tmp_path / "lathos.ifc"), str(tmp_path / "ex2")]) == 2
