"""ΔΙΚ-01 διόρθωση: υδρορροή κάτω από εξώστη (σχάρα → οριζόντιο → κατακόρυφο) σε νέο IFC (συνθετικό μοντέλο)."""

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
import ifcopenshell.util.system
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.plegma import plegmata as _plegmata
from pagonis_bim.ydrorroes import ELAXISTI_KLISI, PIGI_KLISIS, diorthosi

Kouti = tuple[float, float, float, float, float, float]

_TRIGONA = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip

PLAKA: Kouti = (-1.0, -1.0, -0.2, 3.0, 1.0, 0.0)
SXARA: Kouti = (0.25, -0.05, 0.0, 0.35, 0.05, 0.02)
ORIZONTIO: Kouti = (0.2, -0.06, -0.26, 1.5, 0.06, -0.20)
KATAKORYFO: Kouti = (1.44, -0.03, -3.0, 1.56, 0.03, -0.20)


def _korifes(k: Kouti) -> list[tuple[float, float, float]]:
    x0, y0, z0, x1, y1, z1 = k
    return [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def ftiaxe(
    diadromi: Path,
    sola: dict[str, list[Kouti]],
    *,
    sxares: dict[str, Kouti] | None = None,
    monoseis: dict[str, Kouti | list[Kouti]] | None = None,
    exartimata: dict[str, Kouti] | None = None,
    koufomata: dict[str, tuple[str, Kouti | list[Kouti]]] | None = None,
    syntheta: dict[str, tuple[str, list[Kouti]]] | None = None,
    mm: bool = False,
    onoma: str = "ydr.ifc",
) -> Path:
    """Πλάκα εξώστη, σχάρες (IfcWasteTerminal) και κομμάτια υδρορροής (IfcPipeSegment), όλα ως τριγωνικά κουτιά."""
    kl = 1000.0 if mm else 1.0
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="YDR")
    ifcopenshell.api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS" if mm else "METERS"})
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="06")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for i, e in enumerate(f.by_type("IfcRoot")):
        e.GlobalId = ifcopenshell.guid.compress(f"{i:032x}")

    def stoixeio(klasi: str, onoma_: str, koutia: list[Kouti], **kw: Any) -> Any:
        e = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_, **kw)
        e.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[e], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=np.eye(4), is_si=False)
        v: list[tuple[float, ...]] = []
        tri: list[tuple[int, int, int]] = []
        for k in koutia:
            b = len(v)
            v.extend(tuple(c * kl for c in p) for p in _korifes(k))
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

    stoixeio("IfcSlab", "Plaka", [PLAKA], predefined_type="FLOOR")
    for onoma_, k in (sxares if sxares is not None else {"Sxara": SXARA}).items():
        stoixeio("IfcWasteTerminal", onoma_, [k], predefined_type="ROOFDRAIN")
    for onoma_, k in (monoseis or {}).items():
        stoixeio("IfcCovering", onoma_, k if isinstance(k, list) else [k], predefined_type="INSULATION")
    for onoma_, k in (exartimata or {}).items():
        stoixeio("IfcPipeFitting", onoma_, [k], predefined_type="JUNCTION")
    for onoma_, (klasi, k) in (koufomata or {}).items():
        stoixeio(klasi, onoma_, k if isinstance(k, list) else [k])
    for onoma_, (klasi, koutia) in (syntheta or {}).items():  # κούφωμα χωρίς γεωμετρία, μέρη IfcMember
        goneas = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_)
        goneas.GlobalId = ifcopenshell.guid.compress(hashlib.md5(onoma_.encode()).hexdigest())
        ifcopenshell.api.spatial.assign_container(f, products=[goneas], relating_structure=orofos)
        meri = [stoixeio("IfcMember", f"{onoma_}_{i}", [k]) for i, k in enumerate(koutia)]
        ifcopenshell.api.aggregate.assign_object(f, products=meri, relating_object=goneas)
    for onoma_, koutia in sola.items():
        stoixeio("IfcPipeSegment", onoma_, koutia, predefined_type="RIGIDSEGMENT")
    f.header.file_name.time_stamp = "2026-12-20T00:00:00"
    p = diadromi / onoma
    f.write(str(p))
    return p


def _klasiko(tmp_path: Path, **kw: Any) -> Path:
    return ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [KATAKORYFO]}, **kw)


def test_sxara_orizontio_katakoryfo(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    sha_prin = hashlib.sha256(eis.read_bytes()).hexdigest()
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert hashlib.sha256(eis.read_bytes()).hexdigest() == sha_prin  # η είσοδος δεν αλλάζει
    s = ap.anafora["synolo"]
    assert s == {
        "alysides": 1,
        "gonies": 2,
        "anoigmata": 1,
        "nea_tmimata": 1,
        "thyres": 11,
        "syndeseis": 5,
        "sxares_asyndetes": [],
        "parakampsi": 0,
    }
    al = ap.anafora["alysides"][0]
    assert [t["eidos"] for t in al["tmimata"]] == ["katakoryfo", "orizontio", "katakoryfo"]
    assert [t["neo"] for t in al["tmimata"]] == [True, False, False]
    h = al["tmimata"][1]
    assert h["prin"]["klisi_pct"] == pytest.approx(0.0)
    assert h["meta"]["klisi_pct"] >= 100 * ELAXISTI_KLISI - 1e-6
    # το ανάντη άκρο μένει στη θέση του, κάτω από την πλάκα
    assert h["meta"]["arxi"][2] == pytest.approx(-0.23)
    assert all(g["gonia_moires"] == pytest.approx(90.0, abs=1.5) for g in al["gonies"])
    assert al["anoigmata"][0]["diastaseis_m"] == [pytest.approx(0.13), pytest.approx(0.07)]
    assert al["exodos_m"][2] == pytest.approx(-3.0)

    f = ifcopenshell.open(str(ap.arxeio))
    assert len(f.by_type("IfcPipeSegment")) == 3
    gonies = f.by_type("IfcPipeFitting")
    assert len(gonies) == 2 and {g.PredefinedType for g in gonies} == {"BEND"}
    anoigma = f.by_type("IfcOpeningElement")
    assert len(anoigma) == 1 and anoigma[0].VoidsElements[0].RelatingBuildingElement.Name == "Plaka"
    assert len(f.by_type("IfcDistributionPort")) == 11
    assert len(f.by_type("IfcRelConnectsPorts")) == 5
    (systima,) = f.by_type("IfcDistributionSystem")
    assert systima.PredefinedType == "STORMWATER"
    sxara = f.by_type("IfcWasteTerminal")[0]
    (thyra,) = ifcopenshell.util.system.get_ports(sxara)
    assert thyra.FlowDirection == "SOURCE" and thyra.ConnectedTo
    # η νέα γεωμετρία: παραμετρική, και η κατακόρυφη κάτω ως το ίδιο σημείο
    pl = _plegmata(f, list(f.by_type("IfcPipeSegment")))
    zmin = min(float(v[:, 2].min()) for v, _ in pl.values())
    assert zmin == pytest.approx(-3.0, abs=1e-6)
    for e in f.by_type("IfcPipeSegment"):
        (rep,) = e.Representation.Representations
        assert rep.RepresentationType == "SweptSolid"
    # αναφορά JSON
    json.loads(ap.periexomeno)
    assert ap.anafora["parametroi"]["pigi_klisis"] == PIGI_KLISIS


def test_ntetermenistiko(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    a = diorthosi(eis, tmp_path / "a.ifc").arxeio.read_bytes()
    b = diorthosi(eis, tmp_path / "b.ifc").arxeio.read_bytes()
    assert a == b


def test_xiliosta(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path, mm=True)
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert ap.anafora["synolo"]["gonies"] == 2
    h = ap.anafora["alysides"][0]["tmimata"][1]
    assert h["meta"]["klisi_pct"] == pytest.approx(2.0, abs=0.01)
    f = ifcopenshell.open(str(ap.arxeio))
    pl = _plegmata(f, list(f.by_type("IfcPipeSegment")))
    assert min(float(v[:, 2].min()) for v, _ in pl.values()) == pytest.approx(-3.0, abs=1e-6)


def test_megaliteri_klisi(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    ap = diorthosi(eis, tmp_path / "neo.ifc", klisi=0.05)
    assert ap.anafora["alysides"][0]["tmimata"][1]["meta"]["klisi_pct"] == pytest.approx(5.0, abs=0.01)


def test_mono_katakoryfo_kato_apo_sxara(tmp_path: Path) -> None:
    eis = ftiaxe(
        tmp_path,
        {"Ydr_V": [(0.24, -0.03, -3.0, 0.36, 0.03, -0.20)]},
    )
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    s = ap.anafora["synolo"]
    assert (s["alysides"], s["gonies"], s["anoigmata"], s["nea_tmimata"], s["thyres"], s["syndeseis"]) == (
        1,
        0,
        1,
        0,
        3,
        1,
    )
    v = ap.anafora["alysides"][0]["tmimata"][0]
    assert v["prin"]["arxi"][2] == pytest.approx(-0.2)
    assert v["meta"]["arxi"][2] == pytest.approx(0.0)  # μακραίνει ως τη σχάρα, μέσα από την πλάκα


def test_xoris_sxara(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"Ydr_H": [ORIZONTIO], "Ydr_V": [KATAKORYFO]}, sxares={})
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    s = ap.anafora["synolo"]
    assert (s["gonies"], s["anoigmata"], s["nea_tmimata"], s["thyres"], s["syndeseis"]) == (1, 0, 0, 6, 2)
    assert ap.anafora["alysides"][0]["sxara"] is None


def test_deuteri_fora_hdh_syndedemeno(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    neo = diorthosi(eis, tmp_path / "neo.ifc").arxeio
    ap = diorthosi(neo, tmp_path / "neo2.ifc")
    assert ap.anafora["synolo"]["alysides"] == 0
    assert {p["aitia"] for p in ap.anafora["parakampsi"]} == {"HDH-SYNDEDEMENO"}


def test_parakampsi(tmp_path: Path) -> None:
    eis = ftiaxe(
        tmp_path,
        {
            # όχι κουτί: δύο οριζόντια κουτιά σε σχήμα Γ (σε κάτοψη) στο ίδιο στοιχείο
            "Gamma": [(5.0, 0.0, -0.3, 6.5, 0.1, -0.2), (5.0, 0.1, -0.3, 5.1, 0.6, -0.2)],
            # μόνο οριζόντιο, χωρίς κατακόρυφη
            "Monaxo": [(8.0, -0.06, -0.26, 9.0, 0.06, -0.20)],
            # δύο συνεχόμενα οριζόντια χωρίς αλλαγή διεύθυνσης + κατακόρυφη
            "S1": [(10.0, -0.06, -0.26, 11.0, 0.06, -0.20)],
            "S2": [(11.0, -0.06, -0.26, 12.0, 0.06, -0.20)],
            "S3": [(11.94, -0.03, -3.0, 12.06, 0.03, -0.26)],
            # διακλάδωση: κατακόρυφη με δύο οριζόντια
            "D1": [(20.0, -0.06, -0.26, 21.0, 0.06, -0.20)],
            "D2": [(21.06, -0.06, -0.26, 22.0, 0.06, -0.20)],
            "D3": [(20.97, -0.03, -3.0, 21.09, 0.03, -0.20)],
        },
    )
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    aities = {p["onoma"]: p["aitia"] for p in ap.anafora["parakampsi"]}
    assert aities["Gamma"] == "OXI-KOUTI"
    assert aities["Monaxo"] == "XORIS-KATAKORYFI"
    assert aities["S1"] == aities["S2"] == aities["S3"] == "SYNEXOMENA"
    assert aities["D1"] == aities["D2"] == aities["D3"] == "DIAKLADOSI"
    assert ap.anafora["synolo"]["alysides"] == 0
    assert ap.anafora["synolo"]["sxares_asyndetes"] == [ap.anafora["synolo"]["sxares_asyndetes"][0]]
    f = ifcopenshell.open(str(ap.arxeio))
    assert f.by_type("IfcPipeFitting") == () and f.by_type("IfcDistributionPort") == ()


def test_loxo(tmp_path: Path) -> None:
    eis = ftiaxe(tmp_path, {"Loxo": [(0.0, 0.0, 0.0, 0.1, 0.1, 0.1)]}, sxares={})
    f = ifcopenshell.open(str(eis))
    fs = f.by_type("IfcTriangulatedFaceSet")[-1]
    # περιστροφή 45° γύρω από τον y: μήκος 1 μ., διατομή 0,1 × 0,1
    c, s_ = np.cos(np.pi / 4), np.sin(np.pi / 4)
    pts = [(x * c - z * s_, y, x * s_ + z * c) for x, y, z in _korifes((0.0, 0.0, 0.0, 1.0, 0.1, 0.1))]
    fs.Coordinates.CoordList = pts
    f.write(str(eis))
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert ap.anafora["parakampsi"] == [
        {"global_id": f.by_type("IfcPipeSegment")[0].GlobalId, "onoma": "Loxo", "aitia": "LOXO"}
    ]


def test_konti_katakoryfi(tmp_path: Path) -> None:
    # κατακόρυφη 10 εκ.: μετά την κλίση δεν μένει μήκος → τίποτα δεν γράφεται
    eis = ftiaxe(
        tmp_path,
        {"Ydr_H": [(0.2, -0.06, -0.26, 5.5, 0.06, -0.20)], "Ydr_V": [(5.44, -0.03, -0.36, 5.56, 0.03, -0.20)]},
    )
    ap = diorthosi(eis, tmp_path / "neo.ifc")
    assert {p["aitia"] for p in ap.anafora["parakampsi"]} == {"KONTI-KATAKORYFI"}
    f = ifcopenshell.open(str(ap.arxeio))
    assert len(f.by_type("IfcPipeSegment")) == 2 and f.by_type("IfcOpeningElement") == ()


def test_lathos_orismata(tmp_path: Path) -> None:
    eis = _klasiko(tmp_path)
    with pytest.raises(ValueError, match="άλλο αρχείο"):
        diorthosi(eis, eis)
    with pytest.raises(ValueError, match="κλίση"):
        diorthosi(eis, tmp_path / "neo.ifc", klisi=0.0)


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eis = _klasiko(tmp_path)
    exodos = tmp_path / "neo.ifc"
    assert main(["ydrorroes", str(eis), str(exodos), "--klisi", "0.03"]) == 0
    assert "γωνίες 2" in capsys.readouterr().out
    anafora = json.loads((tmp_path / "neo.ifc.ydrorroes.json").read_text(encoding="utf-8"))
    assert anafora["parametroi"]["elaxisti_klisi"] == 0.03
    assert main(["ydrorroes", str(eis), str(eis)]) == 2
    assert "ydrorroes" in capsys.readouterr().err
