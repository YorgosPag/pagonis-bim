"""ΕΞΩ-ΓΕΩ-01 (#54): εξώστες χωρίς πάχος / με ανοιχτά σόκορα και διόρθωση σε νέο IFC (συνθετικά IFC σε χιλιοστά)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.style
import ifcopenshell.api.unit
import ifcopenshell.geom
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.exostes import (
    ARXEIO,
    ARXEIO_MD,
    diorthosi,
    epikyrosi,
    exagogi,
    grapse,
    kodikoi_plegmatos,
    metrisi,
)
from pagonis_bim.exostes.elegxos import idio_arxeio

_TRI_KOUTI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip

Mesh = tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]


def kouti(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, xoris_pano: bool = False) -> Mesh:
    simeia = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    tri = [t for i, t in enumerate(_TRI_KOUTI) if not (xoris_pano and i in (2, 3))]
    return simeia, [(a + 1, b + 1, c + 1) for a, b, c in tri]


def fyllo(simeia2d: list[tuple[float, float]], z: float, tri: list[tuple[int, int, int]]) -> Mesh:
    return [(x, y, z) for x, y in simeia2d], [(a + 1, b + 1, c + 1) for a, b, c in tri]


ORTHOG = fyllo([(0, 0), (3000, 0), (3000, 1500), (0, 1500)], 0, [(0, 1, 2), (0, 2, 3)])
GAMMA = fyllo(
    [(0, 0), (2000, 0), (2000, 1000), (1000, 1000), (1000, 2000), (0, 2000)],
    0,
    [(0, 1, 2), (0, 2, 3), (0, 3, 5), (3, 4, 5)],
)
DAKTYLIOS = fyllo(
    [(0, 0), (3000, 0), (3000, 3000), (0, 3000), (1000, 1000), (2000, 1000), (2000, 2000), (1000, 2000)],
    0,
    [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)],
)

# (κλάση, όνομα, πλέγμα, θέση (x, y, z, γωνία σε μοίρες), layer, γονέας-συναρμολόγημα)
Orismos = tuple[str, str, Mesh, tuple[float, float, float, float], str | None, str | None]

EXOSTIS_FYLLO: Orismos = ("IfcSlab", "ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ", ORTHOG, (1000, 2000, 3000, 90), None, None)
STHTHAIO_ANOIXTO: Orismos = (
    "IfcWall", "Εξώστης Α στηθαίο", kouti(0, 0, 0, 3000, 100, 1000, xoris_pano=True), (0, 0, 3000, 0), None, None
)  # fmt: skip
EXOSTIS_KLEISTOS: Orismos = ("IfcSlab", "ΕΞΩΣΤΗΣ_Β", kouti(0, 0, 0, 2000, 1200, 150), (5000, 0, 3000, 0), None, None)
PLAKA_OROFOU: Orismos = ("IfcSlab", "ΠΛΑΚΑ_ΟΡΟΦΟΥ", ORTHOG, (0, 0, 6000, 0), None, None)
MELOS_LAYER: Orismos = ("IfcMember", "Μ1", kouti(0, 0, 0, 50, 50, 1000, xoris_pano=True), (0, 0, 0, 0), "ΕΞΩΣΤΕΣ", None)
DAPEDO_SYNARM: Orismos = ("IfcCovering", "Δάπεδο", GAMMA, (8000, 0, 3000, 0), None, "ΕΞΩΣΤΗΣ Γ")
PLAKA_GAMMA: Orismos = ("IfcSlab", "Εξωστης Δ", GAMMA, (12000, 0, 3000, 0), None, None)
PLAKA_TRYPA: Orismos = ("IfcSlab", "ΕΞΩΣΤΗΣ_Ε", DAKTYLIOS, (16000, 0, 3000, 0), None, None)
OLA = [EXOSTIS_FYLLO, STHTHAIO_ANOIXTO, EXOSTIS_KLEISTOS, PLAKA_OROFOU, MELOS_LAYER, DAPEDO_SYNARM, PLAKA_GAMMA]


def ftiaxe(diadromi: Path, stoixeia: list[Orismos], onoma: str = "exostes.ifc") -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="EXO")
    monades = ifcopenshell.api.unit.assign_unit(f)  # χιλιοστά
    monades.Units = sorted(monades.Units, key=lambda u: u.id())
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="Α ΟΡΟΦΟΣ")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    xroma = ifcopenshell.api.style.add_style(f, name="Μάρμαρο")
    ifcopenshell.api.style.add_surface_style(
        f,
        style=xroma,
        ifc_class="IfcSurfaceStyleShading",
        attributes={"SurfaceColour": {"Red": 0.9, "Green": 0.9, "Blue": 0.8}},
    )
    for klasi, onoma_el, (simeia, tri), (x, y, z, gonia), layer, goneas in stoixeia:
        el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma_el)
        if goneas is None:
            ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
        else:
            syn = ifcopenshell.api.root.create_entity(f, ifc_class="IfcElementAssembly", name=goneas)
            ifcopenshell.api.spatial.assign_container(f, products=[syn], relating_structure=orofos)
            ifcopenshell.api.aggregate.assign_object(f, products=[el], relating_object=syn)
        c, s = np.cos(np.radians(gonia)), np.sin(np.radians(gonia))
        m = np.array([[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, z], [0, 0, 0, 1]], dtype=float)
        ifcopenshell.api.geometry.edit_object_placement(f, product=el, matrix=m, is_si=False)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
        fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, CoordIndex=tri)
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        el.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        ifcopenshell.api.style.assign_item_style(f, item=fs, style=xroma)
        if layer is not None:
            f.create_entity("IfcPresentationLayerAssignment", Name=layer, AssignedItems=[sr])
    p = diadromi / onoma
    f.write(str(p))
    return p


def _kodikoi(a: Any) -> list[tuple[str, str | None]]:
    return [(e["kodikos"], e["onoma"]) for e in a.dedomena["evrimata"]]


def _tri(mesh: Mesh, klimaka: float = 0.001) -> Any:
    simeia, tri = mesh
    return (np.asarray(simeia) * klimaka)[np.asarray(tri) - 1]


def test_metrisi_kouti_fyllo_anoixto() -> None:
    k = metrisi(_tri(kouti(0, 0, 0, 2000, 1000, 200)))
    assert k.kleisto and not k.epipedo and k.ogkos_m3 == pytest.approx(0.4)
    assert k.paxos_m == pytest.approx(2 * 0.4 / (2 * 2 + 2 * 0.2 * 3), abs=1e-4)
    assert kodikoi_plegmatos(k, 0.005) == []
    assert kodikoi_plegmatos(k, 0.5) == ["EXO-LEPTO"]
    f = metrisi(_tri(ORTHOG))
    assert f.epipedo and f.akmes_oriou == 4 and f.mikos_oriou_m == pytest.approx(9.0)
    assert kodikoi_plegmatos(f, 0.005) == ["EXO-FYLLO"]
    a = metrisi(_tri(kouti(0, 0, 0, 1000, 1000, 1000, xoris_pano=True)))
    assert a.akmes_oriou == 4 and kodikoi_plegmatos(a, 0.005) == ["EXO-ANOIXTO"]
    assert metrisi(np.zeros((1, 3, 3))).trigona == 0
    assert kodikoi_plegmatos(metrisi(np.zeros((1, 3, 3))), 0.005) == []


def test_metrisi_mi_pollaplo_kai_antitheti_fora() -> None:
    simeia, tri = kouti(0, 0, 0, 1000, 1000, 1000)
    diplo = (simeia, [*tri, tri[0]])
    assert kodikoi_plegmatos(metrisi(_tri(diplo)), 0.005) == ["EXO-MI-POLLAPLO"]
    anapoda = (simeia, [tri[0][::-1], *tri[1:]])
    p = metrisi(_tri(anapoda))
    assert p.kleisto and p.antitheti_fora > 0
    assert "EXO-PROSANATOLISMOS" in kodikoi_plegmatos(p, 0.005)


def test_elegxos_exostes(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, OLA), "P04")
    assert epikyrosi(a.dedomena) == []
    k = _kodikoi(a)
    assert ("EXO-FYLLO", "ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ") in k
    assert ("EXO-ANOIXTO", "Εξώστης Α στηθαίο") in k
    assert ("EXO-ANOIXTO", "Μ1") in k  # αναγνώριση από το layer ΕΞΩΣΤΕΣ
    assert ("EXO-FYLLO", "Δάπεδο") in k  # αναγνώριση από τον γονέα
    assert ("EXO-FYLLO", "Εξωστης Δ") in k  # χωρίς τόνο
    assert not any(o in ("ΕΞΩΣΤΗΣ_Β", "ΠΛΑΚΑ_ΟΡΟΦΟΥ") for _, o in k)
    ana = {e["onoma"]: e for e in a.dedomena["evrimata"]}
    assert ana["Δάπεδο"]["exostis"] == "ΕΞΩΣΤΗΣ Γ"
    assert ana["Μ1"]["exostis"] == "ΕΞΩΣΤΕΣ"
    assert ana["ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ"]["orofos"] == "Α ΟΡΟΦΟΣ"
    # τοπικό (0..3, 0..1.5) στραμμένο 90° γύρω από το (1, 2) ⇒ κέντρο (0.25, 3.5, 3)
    assert ana["ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ"]["thesi_m"] == pytest.approx([0.25, 3.5, 3.0])
    s = a.dedomena["synopsi"]
    assert s["stoixeia"] == 6 and s["exostes"] == 6 and s["proeidopoiiseis"] == 0
    assert s["ana_kodiko"]["EXO-FYLLO"] == 3 and s["ana_kodiko"]["EXO-ANOIXTO"] == 2
    assert a.dedomena["diorthosi"] is None
    assert a.dedomena["pigi_ifc"]["anatheorisi"] == "P04"


def test_ola_kai_elaxista(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, OLA)
    a = exagogi(ifc, ola=True)
    assert ("EXO-FYLLO", "ΠΛΑΚΑ_ΟΡΟΦΟΥ") in _kodikoi(a)
    assert next(e for e in a.dedomena["evrimata"] if e["onoma"] == "ΠΛΑΚΑ_ΟΡΟΦΟΥ")["exostis"] is None
    with pytest.raises(ValueError, match="παραπομπή"):
        exagogi(ifc, elaxista={"IfcSlab": 0.18})
    with pytest.raises(ValueError, match="μη έγκυρο"):
        exagogi(ifc, elaxista={"Slab": 0.18}, pigi_paxous="Σ-01")
    b = exagogi(ifc, elaxista={"IfcSlab": 0.18}, pigi_paxous="Στατική μελέτη, σχ. Σ-03")
    lepto = [e for e in b.dedomena["evrimata"] if e["kodikos"] == "EXO-LEPTO"]
    assert [e["onoma"] for e in lepto] == ["ΕΞΩΣΤΗΣ_Β"] and "0.18" in lepto[0]["keimeno"]
    assert b.dedomena["parametroi"]["pigi_paxous"] == "Στατική μελέτη, σχ. Σ-03"


def test_xoris_exostes_anafora(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [PLAKA_OROFOU]))
    assert a.dedomena["evrimata"] == []
    assert any(x.startswith("EXO-XORIS-EXOSTES") for x in a.dedomena["anafores"])
    assert "Κανένα εύρημα." in a.md.decode("utf-8")


def _orio(ifc: Path, onoma: str) -> tuple[Any, Any, Any, Any]:
    f = ifcopenshell.open(str(ifc))
    el = next(e for e in f.by_type("IfcProduct") if e.Name == onoma)
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    g = ifcopenshell.geom.create_shape(s, el).geometry
    v = np.asarray(g.verts).reshape(-1, 3)
    return f, el, v.min(axis=0), v.max(axis=0)  # το f κρατά ζωντανό το el


def test_diorthosi(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, [*OLA, PLAKA_TRYPA])
    prin = ifc.read_bytes()
    exodos = tmp_path / "exodos" / "exostes_diorthomeno.ifc"
    rec = diorthosi(ifc, exodos, 0.18, "Στατική μελέτη, σχ. Σ-03")
    assert ifc.read_bytes() == prin  # η είσοδος μένει ίδια
    assert {x["onoma"] for x in rec["diorthomena"]} == {"ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ", "Εξωστης Δ"}
    aities = {x["onoma"]: x["aitia"] for x in rec["parakampsi"]}
    assert aities == {"Δάπεδο": "IfcCovering: αυτόματη διόρθωση μόνο για IfcSlab", "ΕΞΩΣΤΗΣ_Ε": "περίγραμμα με τρύπες"}
    gamma = next(x for x in rec["diorthomena"] if x["onoma"] == "Εξωστης Δ")
    assert gamma["emvado_m2"] == pytest.approx(3.0)
    _f, el, kato, pano = _orio(exodos, "ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ")
    assert kato == pytest.approx([-0.5, 2.0, 2.82]) and pano == pytest.approx([1.0, 5.0, 3.0])
    body = [r for r in el.Representation.Representations if r.RepresentationIdentifier == "Body"]
    assert len(body) == 1 and body[0].Items[0].is_a("IfcExtrudedAreaSolid")
    assert body[0].Items[0].StyledByItem  # το στυλ πέρασε στη νέα αναπαράσταση
    # η διορθωμένη πλάκα δεν δίνει πια εύρημα· τα υπόλοιπα μένουν
    meta = exagogi(exodos)
    k = _kodikoi(meta)
    assert not any(o in ("ΕΞΩΣΤΗΣ_Α_ΠΛΑΚΑ", "Εξωστης Δ") for _, o in k)
    assert ("EXO-FYLLO", "Δάπεδο") in k and ("EXO-FYLLO", "ΕΞΩΣΤΗΣ_Ε") in k
    # ντετερμινισμός: ίδια είσοδος ⇒ ίδια bytes
    exodos2 = tmp_path / "b" / "exostes_diorthomeno.ifc"
    rec2 = diorthosi(ifc, exodos2, 0.18, "Στατική μελέτη, σχ. Σ-03")
    assert exodos2.read_bytes() == exodos.read_bytes() and rec2 == rec


def test_diorthosi_layer_kai_global_id(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, [("IfcSlab", "Π1", ORTHOG, (0, 0, 0, 0), "ΕΞΩΣΤΕΣ", None), PLAKA_GAMMA])
    f = ifcopenshell.open(str(ifc))
    gid = next(e.GlobalId for e in f.by_type("IfcSlab") if e.Name == "Π1")
    exodos = tmp_path / "neo.ifc"
    rec = diorthosi(ifc, exodos, 0.2, "Σ-03", global_ids=[gid])
    assert [x["onoma"] for x in rec["diorthomena"]] == ["Π1"]
    g = ifcopenshell.open(str(exodos))
    ly = g.by_type("IfcPresentationLayerAssignment")[0]
    assert [x.Items[0].is_a() for x in ly.AssignedItems] == ["IfcExtrudedAreaSolid"]


def test_diorthosi_arnisi(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, [EXOSTIS_FYLLO])
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(ifc, ifc, 0.18, "Σ-03")
    with pytest.raises(ValueError, match="public"):
        diorthosi(ifc, tmp_path / "public" / "x.ifc", 0.18, "Σ-03")
    with pytest.raises(ValueError, match="θετικό"):
        diorthosi(ifc, tmp_path / "x.ifc", 0, "Σ-03")
    with pytest.raises(ValueError, match="παραπομπή"):
        diorthosi(ifc, tmp_path / "x.ifc", 0.18, " ")
    with pytest.raises(FileNotFoundError):
        diorthosi(tmp_path / "den.ifc", tmp_path / "x.ifc", 0.18, "Σ-03")
    with pytest.raises(FileNotFoundError):
        exagogi(tmp_path / "den.ifc")


def test_ntetermenismos_md_public(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, OLA)
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.periexomeno == b.periexomeno and a.md == b.md
    grammena = grapse(a, tmp_path / "out")
    assert [p.name for p in grammena] == [ARXEIO, ARXEIO_MD, f"{ARXEIO}.sha256"]
    assert json.loads(grammena[0].read_text(encoding="utf-8")) == a.dedomena
    assert a.sha256 in grammena[2].read_text(encoding="ascii")
    md = a.md.decode("utf-8")
    assert "| 1 |" in md and "EXO-FYLLO" in md
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "Public" / "x")


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path, OLA)
    assert main(["exostes", str(ifc), str(tmp_path / "r1")]) == 1  # σφάλματα (EXO-FYLLO, EXO-ANOIXTO) ⇒ 1
    assert "exostes.json" in capsys.readouterr().out
    kathari = ftiaxe(tmp_path, [EXOSTIS_KLEISTOS], "kathari.ifc")
    assert main(["exostes", str(kathari), str(tmp_path / "r0")]) == 0  # κανένα σφάλμα ⇒ 0
    neo = tmp_path / "neo.ifc"
    args = ["exostes", str(ifc), str(tmp_path / "r2"), "--diorthosi-paxos", "0.18", "--pigi-paxous", "Σ-03"]
    assert main([*args, "--exodos-ifc", str(neo), "--elaxisto-paxos", "IfcSlab=0,12"]) == 1  # μένουν ανοιχτά
    out = capsys.readouterr().out
    assert "neo.ifc: διορθώθηκαν 2" in out and neo.is_file()
    d = json.loads((tmp_path / "r2" / ARXEIO).read_text(encoding="utf-8"))
    assert d["diorthosi"]["exodos"]["arxeio"] == "neo.ifc" and d["parametroi"]["elaxista_ana_klasi_m"] == {
        "IfcSlab": 0.12
    }
    assert "## Διόρθωση" in (tmp_path / "r2" / ARXEIO_MD).read_text(encoding="utf-8")
    assert main([*args[:2], str(tmp_path / "r2b"), *args[3:]]) == 2
    assert "--exodos-ifc" in capsys.readouterr().err
    assert main(["exostes", str(ifc), str(tmp_path / "r3"), "--exodos-ifc", str(neo)]) == 2
    assert main(["exostes", str(ifc), str(tmp_path / "r3"), "--elaxisto-paxos", "IfcSlab"]) == 2
    assert "ΚΛΑΣΗ=μέτρα" in capsys.readouterr().err


def test_cli_lathi_eisodou_kai_force(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    keimeno = tmp_path / "keimeno.ifc"
    keimeno.write_text("όχι IFC", encoding="utf-8")
    assert main(["exostes", str(keimeno), str(tmp_path / "k")]) == 2  # ifcopenshell.Error ⇒ 2, όχι traceback
    assert "✗ exostes" in capsys.readouterr().err
    ifc = ftiaxe(tmp_path, OLA)
    r = tmp_path / "r"
    assert main(["exostes", str(ifc), str(r)]) == 1
    proto = (r / ARXEIO).read_bytes()
    assert main(["exostes", str(ifc), str(r)]) == 2  # η αναφορά υπάρχει ⇒ χρειάζεται --force
    assert "--force" in capsys.readouterr().err
    assert main(["exostes", str(ifc), str(r), "--force"]) == 1 and (r / ARXEIO).read_bytes() == proto
    # το --exodos-ifc δεν αντικαθίσταται χωρίς --force· η αναφορά δεν γράφεται όταν η διόρθωση σταματά
    neo = tmp_path / "neo.ifc"
    neo.write_bytes(b"palio")
    diorth = ["--diorthosi-paxos", "0.18", "--pigi-paxous", "Σ-03", "--exodos-ifc", str(neo)]
    assert main(["exostes", str(ifc), str(tmp_path / "r4"), *diorth]) == 2
    assert neo.read_bytes() == b"palio" and not (tmp_path / "r4").exists()
    assert main(["exostes", str(ifc), str(tmp_path / "r4"), *diorth, "--force"]) == 1
    assert neo.read_bytes().startswith(b"ISO-10303-21")
    # αναφορά πάνω στο IFC εισόδου (ίδιο όνομα στον φάκελο εξόδου) ⇒ 2 ακόμα και με --force
    (tmp_path / "r5").mkdir()
    ifc_os_json = ftiaxe(tmp_path / "r5", OLA, ARXEIO)
    assert main(["exostes", str(ifc_os_json), str(tmp_path / "r5"), "--force"]) == 2
    assert "IFC εισόδου" in capsys.readouterr().err
    assert ifc_os_json.read_bytes().startswith(b"ISO-10303-21")


def test_diorthosi_hardlink_eisodou(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, OLA)
    desmos = tmp_path / "desmos.ifc"
    try:
        os.link(ifc, desmos)
    except OSError:  # pragma: no cover - σύστημα αρχείων χωρίς hardlinks
        pytest.skip("χωρίς hardlinks")
    with pytest.raises(ValueError, match="νέο αρχείο"):
        diorthosi(ifc, desmos, 0.18, "Σ-03", force=True)
    assert idio_arxeio(ifc, desmos) and not idio_arxeio(ifc, tmp_path / "allo.ifc")


# πλάκα 2 × 1.2 × 0.15 μ. στο (20, 0, 3)· μάρμαρο 3 εκ. «βυθισμένο» 1 εκ. μέσα της· κρέμαση που ακουμπά μόνο
SYG_PLAKA: Orismos = ("IfcSlab", "ΕΞΩΣΤΗΣ_Ζ_ΠΛΑΚΑ", kouti(0, 0, 0, 2000, 1200, 150), (20000, 0, 3000, 0), None, None)
SYG_MARMARO: Orismos = (
    "IfcCovering", "ΕΞΩΣΤΗΣ_Ζ_ΜΑΡΜΑΡΟ", kouti(0, 0, 140, 2000, 1200, 170), (20000, 0, 3000, 0), None, None
)  # fmt: skip
SYG_KREMASI: Orismos = (
    "IfcBeam", "ΕΞΩΣΤΗΣ_Ζ_ΚΡΕΜΑΣΗ", kouti(0, 1200, -200, 2000, 1300, 150), (20000, 0, 3000, 0), None, None
)  # fmt: skip
SYG_ANOIXTO: Orismos = (
    "IfcWall", "ΕΞΩΣΤΗΣ_Ζ_ΣΤΗΘΑΙΟ", kouti(0, 0, 0, 2000, 100, 1000, xoris_pano=True), (20000, 0, 3000, 0), None, None
)  # fmt: skip


def test_sygkrousi_stereon(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [SYG_PLAKA, SYG_MARMARO, SYG_KREMASI, SYG_ANOIXTO]), "P04")
    assert epikyrosi(a.dedomena) == []
    syg = [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-SYGKROUSI"]
    assert len(syg) == 1  # η κρέμαση ακουμπά μόνο· το ανοιχτό στηθαίο δεν είναι στερεό (μόνο EXO-ANOIXTO)
    e = syg[0]
    onomata = {x["global_id"]: x["onoma"] for x in a.dedomena["evrimata"]}
    ifc = ifcopenshell.open(str(tmp_path / "exostes.ifc"))
    gid = {str(x.Name): str(x.GlobalId) for x in ifc.by_type("IfcProduct") if x.Name}
    assert {e["global_id"], e["allo_global_id"]} == {gid["ΕΞΩΣΤΗΣ_Ζ_ΠΛΑΚΑ"], gid["ΕΞΩΣΤΗΣ_Ζ_ΜΑΡΜΑΡΟ"]}
    assert e["global_id"] < e["allo_global_id"] and e["varytita"] == "sfalma"
    assert e["koinos_ogkos_m3"] == pytest.approx(2.0 * 1.2 * 0.01, rel=0.05)  # 24 000 cm³
    assert e["thesi_m"] == pytest.approx([21.0, 0.6, 3.145], abs=0.01)
    assert "cm³" in e["keimeno"] and e["orofos"] == "Α ΟΡΟΦΟΣ"
    assert onomata.get(gid["ΕΞΩΣΤΗΣ_Ζ_ΣΤΗΘΑΙΟ"]) == "ΕΞΩΣΤΗΣ_Ζ_ΣΤΗΘΑΙΟ"
    assert a.dedomena["synopsi"]["ana_kodiko"]["EXO-SYGKROUSI"] == 1
    assert a.dedomena["parametroi"]["anoxi_ogkou_m3"] > 0
    assert all(x["allo_global_id"] is None for x in a.dedomena["evrimata"] if x["kodikos"] != "EXO-SYGKROUSI")
    assert "EXO-SYGKROUSI" in a.md.decode("utf-8")
    assert any(
        x.startswith("EXO-SYGKROUSI-MERIKO: ο κοινός όγκος ελέγχθηκε μόνο σε 3/4") for x in a.dedomena["anafores"]
    )
    # χωρίς το μάρμαρο: καμία σύγκρουση
    b = exagogi(ftiaxe(tmp_path, [SYG_PLAKA, SYG_KREMASI], "b.ifc"))
    assert not [x for x in b.dedomena["evrimata"] if x["kodikos"] == "EXO-SYGKROUSI"]


def test_ntetermenismos_me_sygkrousi(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, [SYG_PLAKA, SYG_MARMARO, SYG_KREMASI, SYG_ANOIXTO])
    a, b = exagogi(ifc, "P04"), exagogi(ifc, "P04")
    assert a.dedomena["synopsi"]["ana_kodiko"]["EXO-SYGKROUSI"] == 1
    assert a.periexomeno == b.periexomeno and a.md == b.md


def test_cli_elegxoi_prin_ti_diorthosi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path, OLA)
    neo = tmp_path / "neo.ifc"
    diorth = ["--diorthosi-paxos", "0.18", "--pigi-paxous", "Σ-03", "--exodos-ifc"]
    # φάκελος αναφοράς κάτω από public ⇒ 2 και ΚΑΝΕΝΑ νέο IFC
    assert main(["exostes", str(ifc), str(tmp_path / "public" / "r"), *diorth, str(neo)]) == 2
    assert "public" in capsys.readouterr().err and not neo.exists()
    # το --exodos-ifc είναι ένα από τα αρχεία της αναφοράς ⇒ 2 ακόμα και με --force, τίποτα δεν γράφεται
    r = tmp_path / "r"
    for onoma in (ARXEIO, ARXEIO_MD, f"{ARXEIO}.sha256"):
        assert main(["exostes", str(ifc), str(r), *diorth, str(r / onoma), "--force"]) == 2
        assert "συμπίπτει" in capsys.readouterr().err
    assert not r.exists()


class _Plaka:
    def __init__(self, gid: str) -> None:
        self.GlobalId = gid

    def is_a(self, klasi: str) -> bool:
        return klasi == "IfcSlab"


def _tri_orthogonio(x0: float, x1: float, z: float) -> Any:
    p = [(x0, 0, z), (x1, 0, z), (x1, 1, z), (x0, 1, z)]
    return np.array([[p[0], p[1], p[2]], [p[0], p[2], p[3]]], dtype=float)


def test_dipli_plaka() -> None:
    from pagonis_bim.exostes.elegxos import dipli_plaka

    a, b, c, d, e = (_Plaka(g) for g in "abcde")
    ok = dipli_plaka(
        [
            (a, "ΕΞΩΣΤΗΣ_1_01", _tri_orthogonio(0, 2, 3.0)),
            (b, "ΕΞΩΣΤΗΣ_1_02", _tri_orthogonio(2.01, 4, 3.0)),  # ακουμπά, ίδια στάθμη, άλλος εξώστης
            (c, "ΕΞΩΣΤΗΣ_1_03", _tri_orthogonio(4.01, 6, 3.5)),  # άλλη στάθμη
            (d, "ΕΞΩΣΤΗΣ_1_04", _tri_orthogonio(10, 12, 3.0)),  # μακριά
            (e, "ΕΞΩΣΤΗΣ_1_04", _tri_orthogonio(12, 13, 3.0)),  # ΙΔΙΟΣ εξώστης με το d (το σενάριο του #187)
        ]
    )
    assert [(x.a.GlobalId, x.b.GlobalId, x.idios_exostis) for x in ok] == [("a", "b", False), ("d", "e", True)]
    for x, akmi_x in zip(ok, (2.01, 12.0), strict=True):
        assert x.mikos_m == pytest.approx(1.0, abs=0.05)  # κοινή ακμή 1 μ. (το πλάτος των πλακών)
        assert x.thesi_m == pytest.approx((akmi_x, 0.5, 3.0), abs=0.02)


SPASMENOS_A: Orismos = (
    "IfcSlab",
    "ΧΡΩΜΑ_1_04_Α",
    kouti(0, 0, 0, 2000, 1200, 150),
    (30000, 0, 3000, 0),
    None,
    "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1_04",
)
SPASMENOS_B: Orismos = (
    "IfcSlab",
    "ΧΡΩΜΑ_1_04_Β",
    kouti(0, 0, 0, 1500, 1200, 150),
    (32000, 0, 3000, 0),
    None,
    "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1_04",
)


def test_dipli_plaka_idios_exostis_sto_ifc(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [SPASMENOS_A, SPASMENOS_B]), "P04")
    assert epikyrosi(a.dedomena) == []
    dp = [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-DIPLI-PLAKA"]
    assert len(dp) == 1 and dp[0]["exostis"] == "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1_04"
    assert "σπασμένος" in dp[0]["keimeno"] and "κοινή ακμή" in dp[0]["keimeno"]
    assert dp[0]["mikos_oriou_m"] == pytest.approx(1.2, abs=0.05)
    assert dp[0]["thesi_m"] == pytest.approx([32.0, 0.6, 3.15], abs=0.02)


def test_dipli_plaka_pedia_v2(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [SPASMENOS_A, SPASMENOS_B]), "P04")
    dp = next(e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-DIPLI-PLAKA")
    assert dp["idios_exostis"] is True and dp["koinos_ogkos_m3"] is None and len(dp["allo_global_id"]) == 22
    assert a.dedomena["ekdosi_sxhmatos"] == 2 and a.dedomena["synopsi"]["ana_kodiko"]["EXO-DIPLI-PLAKA"] == 1


# ΕΞΩ-02 (#187): πλάκα κτιρίου 6 × 4 μ., εξώστης σπασμένος σε δύο κομμάτια (κοινή ακμή y = 2 μ.) στο x = 6 μ.
def _o187(klasi: str, onoma: str, k: Mesh, goneas: str | None = None) -> Orismos:
    return (klasi, onoma, k, (0, 0, 3000, 0), None, goneas)


KTIRIO_187 = _o187("IfcSlab", "ΠΛΑΚΑ_ΔΑΠΕΔΟΥ_1", kouti(0, 0, 0, 6000, 4000, 150))
EXO_A_187 = _o187("IfcSlab", "ΧΡΩΜΑ_Α", kouti(6000, 0, 0, 7200, 2000, 150), "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1")
EXO_B_187 = _o187("IfcSlab", "ΧΡΩΜΑ_Β", kouti(6000, 2000, 0, 7200, 4000, 150), "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2")
LED_EMPROS = _o187("IfcLightFixture", "LED_ΕΜΠΡΟΣ", kouti(7150, 20, -20, 7190, 3980, -8))
LED_PLAI = _o187("IfcLightFixture", "LED_ΠΛΑΪ", kouti(6000, 20, -20, 7190, 40, -8))


def _enosi(*meshes: Mesh) -> Mesh:
    simeia: list[Any] = []
    tri: list[Any] = []
    for sm, tr in meshes:
        tri += [tuple(i + len(simeia) for i in t) for t in tr]
        simeia += sm
    return simeia, tri


# ένα στοιχείο σε σχήμα Π: μπροστά + δύο πλάγια σκέλη που τελειώνουν στην ακμή του κτιρίου
LED_PI = _o187(
    "IfcLightFixture",
    "LED_Π",
    _enosi(
        kouti(7150, 20, -20, 7190, 1980, -8), kouti(6000, 20, -20, 7150, 40, -8), kouti(6000, 1960, -20, 7150, 1980, -8)
    ),
)
LED_ENOSI = _o187("IfcLightFixture", "LED_ΕΝΩΣΗ", kouti(6000, 1990, -20, 7190, 2010, -8))
SPOT = _o187("IfcLightFixture", "ΣΠΟΤ", kouti(6970, 1970, -20, 7030, 2030, -8))
PLAKAKI = _o187("IfcSlab", "ΠΛΑΚΑΚΙ", kouti(-2000, -2000, 2000, -1000, -1000, 2070))
ETICS_NOTIO = _o187("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ_Ν", kouti(-100, -100, -500, 6000, 0, 500))
ETICS_DYTIKO = _o187("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ_Δ", kouti(-100, 0, -500, 0, 4000, 500))


def test_led_mono_stin_akri_pou_den_akoumpa(tmp_path: Path) -> None:
    """Το LED στην κοινή ακμή των κομματιών = σφάλμα· μπροστά και στο πλάι (τελειώνει στο κτίριο) = εντάξει."""
    a = exagogi(ftiaxe(tmp_path, [KTIRIO_187, EXO_A_187, EXO_B_187, LED_EMPROS, LED_PLAI, LED_ENOSI, SPOT]))
    led = [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-LED-ESOTERIKO"]
    assert [(e["onoma"], e["varytita"], e["klasi"]) for e in led] == [("LED_ΕΝΩΣΗ", "sfalma", "IfcLightFixture")]
    # 1,20 κοινή ακμή + 0,16 στην ακμή του κτιρίου (μέσα στη ζώνη) − 2 × 0,15 (άκρα)
    assert led[0]["mikos_oriou_m"] == pytest.approx(1.07, abs=0.03)
    assert led[0]["exostis"] in ("ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_2") and len(led[0]["allo_global_id"]) == 22
    p = a.dedomena["parametroi"]
    assert (p["zoni_led_m"], p["ypsos_led_m"], p["apostasi_etics_m"]) == (0.15, 0.5, 0.15)
    # LED σε σχήμα Π (μπροστά + δύο πλάγια που τελειώνουν στο κτίριο): τα δύο άκρα στην ίδια ακμή δεν αθροίζονται
    a = exagogi(ftiaxe(tmp_path, [KTIRIO_187, EXO_A_187, LED_PI], onoma="p.ifc"))
    assert not [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-LED-ESOTERIKO"]
    assert not [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-METOPO-ETICS"]  # καμία μόνωση: σιωπή


def test_metopo_plakas_xoris_etics(tmp_path: Path) -> None:
    """Μόνωση στο νότιο και στο δυτικό μέτωπο· το βόρειο (6 μ.) μένει ακάλυπτο, το ανατολικό ακουμπά εξώστες."""
    a = exagogi(ftiaxe(tmp_path, [KTIRIO_187, EXO_A_187, EXO_B_187, ETICS_NOTIO, ETICS_DYTIKO]))
    (m,) = [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-METOPO-ETICS"]
    assert (m["onoma"], m["varytita"], m["exostis"]) == ("ΠΛΑΚΑ_ΔΑΠΕΔΟΥ_1", "proeidopoiisi", None)
    assert m["mikos_oriou_m"] == pytest.approx(6.0 - 0.15 - 0.02, abs=0.01)
    assert m["thesi_m"][1] == pytest.approx(4.0) and m["thesi_m"][2] == pytest.approx(3.075)
    # χωρίς εξώστες ακάλυπτα μένουν το βόρειο και το ανατολικό: 6 + 4 μ. (μείον τις γωνίες μέσα στα 15 εκ.)
    a = exagogi(ftiaxe(tmp_path, [KTIRIO_187, ETICS_NOTIO, ETICS_DYTIKO, PLAKAKI], onoma="xoris.ifc"))
    (m,) = [e for e in a.dedomena["evrimata"] if e["kodikos"] == "EXO-METOPO-ETICS"]
    assert m["mikos_oriou_m"] == pytest.approx(10.0 - 0.15 - 0.15, abs=0.01)  # το πλακάκι (7 εκ.) δεν μετρά
