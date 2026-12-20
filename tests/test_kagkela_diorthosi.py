"""ΚΑΓ-01 διόρθωση: κάτω ράβδος με καθαρό κενό 2–3 εκ., σε νέο IFC (συνθετικό μοντέλο, mesh όπως από το C4D)."""

from __future__ import annotations

import hashlib
import json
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

from pagonis_bim.cli import main
from pagonis_bim.kagkela import elegxos
from pagonis_bim.kagkela.diorthosi import diorthosi

Kouti = tuple[float, float, float, float, float, float]

_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def kagkelo(*, z_kato: float = 0.03, z_panw: float = 1.08, endiamesi: float | None = None) -> list[Kouti]:
    """Κουπαστή 4×5 εκ., κάτω ράβδος 2×3 εκ. από z_kato, κάγκελα 12 χιλ. ανά 10 εκ. πάνω στην κάτω ράβδο."""
    y = 1.95
    koutia: list[Kouti] = [
        (0.0, y - 0.02, z_panw - 0.05, 3.0, y + 0.02, z_panw),
        (0.0, y - 0.01, z_kato, 3.0, y + 0.01, z_kato + 0.03),
    ]
    x = 0.05
    while x + 0.012 <= 2.96:
        koutia.append((x, y - 0.006, z_kato + 0.03, x + 0.012, y + 0.006, z_panw - 0.05))
        x += 0.10
    if endiamesi is not None:
        koutia.append((0.0, y - 0.01, endiamesi, 3.0, y + 0.01, endiamesi + 0.03))
    return koutia


def ftiaxe(
    diadromi: Path,
    kagkela: dict[str, list[Kouti]],
    *,
    eidos: str = "GUARDRAIL",
    marmaro: bool = True,
    mm: bool = False,
    thesi: tuple[float, float, float] = (0.0, 0.0, 0.0),
    gyrismeno: bool = False,
    onoma: str = "kagkela.ifc",
) -> Path:
    """Πλάκα, μάρμαρο ποδιάς (πάνω στο +0,03) και κάγκελα, το καθένα ένα IfcTriangulatedFaceSet."""
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="KAG")
    if mm:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    else:
        ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "METERS"})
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

    def stoixeio(klasi: str, onoma_: str, koutia: list[Kouti], arxi: tuple[float, float, float], **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_, **kw)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        m = np.eye(4)
        m[:3, 3] = np.asarray(arxi) * kl
        if gyrismeno and klasi == "IfcRailing":
            m[:3, :3] = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]  # τοπικός z οριζόντιος
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m, is_si=False)
        v: list[tuple[float, float, float]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(tuple((c - a) * kl for c, a in zip(p, arxi, strict=True)) for p in _korifes(k))  # type: ignore[misc]
            tri.extend((b + x + 1, b + y + 1, b + z + 1) for x, y, z in _TRIGONA)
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
        return e

    stoixeio("IfcSlab", "Plaka", [(-1.0, -1.0, -0.2, 5.0, 2.0, 0.0)], (0.0, 0.0, 0.0), predefined_type="FLOOR")
    if marmaro:
        mar = [(-1.0, 1.85, 0.0, 5.0, 2.0, 0.03)]
        stoixeio("IfcCovering", "Marmaro", mar, (0.0, 0.0, 0.0), predefined_type="COPING")
    for onoma_, koutia in kagkela.items():
        stoixeio("IfcRailing", onoma_, koutia, thesi, predefined_type=eidos)
    f.header.file_name.time_stamp = "2026-12-20T00:00:00"
    p = diadromi / onoma
    f.write(str(p))
    return p


def _ena(tmp_path: Path, koutia: list[Kouti], **kw: Any) -> tuple[dict[str, Any], Path]:
    eis = ftiaxe(tmp_path, {"K1": koutia}, **kw)
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert len(ap.anafora["kagkela"]) == 1
    g: dict[str, Any] = ap.anafora["kagkela"][0]
    return g, ap.arxeio


def test_kato_ravdos_sto_marmaro_anevainei_2_5_ek(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    prin = elegxos(eis).dedomena["kagkela"][0]
    assert prin["kato_keno_min_m"] == pytest.approx(0.0)
    sha_prin = hashlib.sha256(eis.read_bytes()).hexdigest()
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha_prin  # η είσοδος δεν αλλάζει
    g = ap.anafora["kagkela"][0]
    assert g["energeia"] == "diorthothike"
    assert g["keno_prin_m"] == pytest.approx(0.0)
    assert g["dz_m"] == pytest.approx(0.025)
    assert g["keno_meta_m"] == pytest.approx(0.025)
    assert g["kato_ravdos_z_meta_m"] == pytest.approx(0.055)
    meta = elegxos(ap.arxeio).dedomena["kagkela"][0]
    assert meta["kato_keno_min_m"] == pytest.approx(0.025)
    assert meta["ypsos_m"] == pytest.approx(prin["ypsos_m"])  # κουπαστή και ύψος ίδια (Κ-060)
    assert "KAG-KATO-AKOUMPA" not in {e["kodikos"] for e in meta["evrimata"]}
    # μέρη: κουπαστή, κάτω ράβδος, κάγκελα (κοντύτερα κατά 2,5 εκ.)
    eidi = [m["eidos"] for m in g["meri"]]
    assert eidi.count("HANDRAIL") == 1 and eidi.count("BOTTOMRAIL") == 1
    assert eidi.count("BALUSTER") == len(g["meri"]) - 2
    kagk = [m for m in g["meri"] if m["eidos"] == "BALUSTER"]
    assert all(m["allagi"] == "kato_akri" and m["ypsos_meta_m"] == pytest.approx(0.945) for m in kagk)
    f = ifcopenshell.open(str(ap.arxeio))
    r = f.by_type("IfcRailing")[0]
    assert r.GlobalId == g["global_id"] and r.Representation is None
    meri = r.IsDecomposedBy[0].RelatedObjects
    assert {m.GlobalId for m in meri} == {m["global_id"] for m in g["meri"]}
    assert all(m.is_a("IfcMember") for m in meri)
    assert ap.anafora["eisodos"]["sha256"] == sha_prin
    assert ap.anafora["exodos"]["sha256"] == hashlib.sha256(ap.arxeio.read_bytes()).hexdigest()


def test_ntetermistiko(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo(), "K2": kagkelo(z_kato=0.08)})
    a = diorthosi(eis, tmp_path / "a.ifc")
    b = diorthosi(eis, tmp_path / "b.ifc")
    assert (tmp_path / "a.ifc").read_bytes() == (tmp_path / "b.ifc").read_bytes()
    da, db = dict(a.anafora), dict(b.anafora)
    da.pop("exodos"), db.pop("exodos")
    assert da == db
    # ίδια GlobalId μερών και με άλλη τιμή κενού
    c = diorthosi(eis, tmp_path / "c.ifc", keno=0.02)
    ids = [[m["global_id"] for m in g["meri"]] for g in a.anafora["kagkela"]]
    assert ids == [[m["global_id"] for m in g["meri"]] for g in c.anafora["kagkela"]]
    # δεύτερο πέρασμα: τα κάγκελα είναι ήδη σε μέρη
    d = diorthosi(tmp_path / "a.ifc", tmp_path / "d.ifc")
    assert d.anafora["synopsi"]["paraleipsi"] == {"MERI": 2}


def test_megalo_keno_katevainei(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, kagkelo(z_kato=0.10))
    assert g["energeia"] == "diorthothike"
    assert g["keno_prin_m"] == pytest.approx(0.07)
    assert g["dz_m"] == pytest.approx(-0.045)
    assert g["keno_meta_m"] == pytest.approx(0.025)
    kagk = [m for m in g["meri"] if m["eidos"] == "BALUSTER"]
    assert all(m["ypsos_meta_m"] == pytest.approx(0.945) for m in kagk)


def test_entos_orion_xoris_allagi(tmp_path: Path) -> None:
    g, neo = _ena(tmp_path, kagkelo(z_kato=0.055))
    assert (g["energeia"], g["aitia"]) == ("entos", "ENTOS")
    assert g["meri"] == []
    assert ifcopenshell.open(str(neo)).by_type("IfcMember") == ()


@pytest.mark.parametrize(
    ("koutia", "kw", "aitia"),
    [
        (kagkelo(), {"eidos": "HANDRAIL"}, "KOUPASTI"),
        ([(0.0, 1.94, 0.03, 3.0, 1.96, 1.08)], {}, "ENIAIO"),
        (kagkelo(), {"marmaro": False, "thesi": (0.0, 0.0, 1.0)}, "XORIS-EPIFANEIA"),
        (kagkelo(endiamesi=0.075), {}, "SYGKROUSI"),
        (kagkelo(), {"gyrismeno": True}, "OXI-KATAKORYFO"),
    ],
)
def test_parakampsi(tmp_path: Path, koutia: list[Kouti], kw: dict[str, Any], aitia: str) -> None:
    if "thesi" in kw:  # κάγκελο ψηλά, χωρίς τίποτα από κάτω σε 0,50
        koutia = [(a, b, c + 1.0, d, e, z + 1.0) for a, b, c, d, e, z in koutia]
    g, neo = _ena(tmp_path, koutia, **kw)
    assert (g["energeia"], g["aitia"]) == ("paraleipsi", aitia)
    assert ifcopenshell.open(str(neo)).by_type("IfcMember") == ()


def test_xiliosta_kai_metakinimeni_thesi(tmp_path: Path) -> None:
    g, _ = _ena(tmp_path, kagkelo(), mm=True, thesi=(1.0, 1.95, 0.03))
    assert g["energeia"] == "diorthothike"
    assert g["keno_meta_m"] == pytest.approx(0.025)
    assert g["dz_m"] == pytest.approx(0.025)


def test_oxi_epikalypsi_eisodou_kai_oria(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(eis, eis)
    with pytest.raises(ValueError, match="κενό"):
        diorthosi(eis, tmp_path / "neo.ifc", keno=0.05)
    with pytest.raises(FileNotFoundError):
        diorthosi(tmp_path / "den_yparxei.ifc", tmp_path / "neo.ifc")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = ftiaxe(tmp_path, {"K1": kagkelo()})
    assert main(["kagkela-keno", str(eis), str(tmp_path / "neo.ifc")]) == 0
    anafora = json.loads((tmp_path / "neo.ifc.kagkela_keno.json").read_text(encoding="utf-8"))
    assert anafora["synopsi"]["diorthothikan"] == 1
    assert "διορθώθηκαν 1" in capsys.readouterr().out
    assert main(["kagkela-keno", str(eis), str(eis)]) == 2
