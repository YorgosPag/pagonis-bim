"""ΘΚΕ-01 φάση 1: κενά μόνωσης κάτω από θερμαινόμενη πλάκα, επικαλύψεις, συμπίπτουσες όψεις (συνθετικά IFC)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import numpy as np
import pytest

from pagonis_bim.cli import main
from pagonis_bim.keluphos import ARXEIO, ARXEIO_MD, Stoixeio, elegxos, epikyrosi, exagogi, grapse, tairiazei_monosi
from pagonis_bim.keluphos.elegxos import deigmata, isodynamo_paxos

Kouti = tuple[float, float, float, float, float, float]
_TRI = [
    (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
    (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
]  # fmt: skip


def _mesh(koutia: list[Kouti]) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    simeia: list[tuple[float, float, float]] = []
    tri: list[tuple[int, int, int]] = []
    for x0, y0, z0, x1, y1, z1 in koutia:
        b = len(simeia)
        simeia += [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        tri += [(b + a + 1, b + c + 1, b + d + 1) for a, c, d in _TRI]
    return simeia, tri


def _tri(koutia: list[Kouti]) -> Any:
    """Τρίγωνα (n, 3, 3) σε μέτρα από κουτιά σε χιλιοστά."""
    simeia, tri = _mesh(koutia)
    s = np.asarray(simeia) / 1000
    return s[np.asarray(tri) - 1]


# (κλάση, όνομα, κουτιά σε χιλ., προκαθορισμένος τύπος, IsExternal, Layer_C4D, υλικό)
Orismos = tuple[str, str, list[Kouti], str | None, bool | None, str | None, str | None]

PLAKA: Orismos = ("IfcSlab", "ΠΛΑΚΑ_1", [(0, 0, 3000, 4000, 4000, 3200)], "FLOOR", False, None, "C25/30")
STYLOS: Orismos = ("IfcColumn", "ΚΟΛΩΝΑ_Κ1", [(1800, 1800, 0, 2200, 2200, 3000)], None, None, None, "C25/30")
FYLLO_KOMMENO: Orismos = (
    "IfcCovering",
    "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΟΡΟΦΗΣ",
    [
        (0, 0, 2900, 1800, 4000, 3000),
        (2200, 0, 2900, 4000, 4000, 3000),
        (1800, 0, 2900, 2200, 1800, 3000),
        (1800, 2200, 2900, 2200, 4000, 3000),
    ],
    "INSULATION",
    None,
    None,
    None,
)
TYLIGMA: Orismos = (
    "IfcBuildingElementProxy",
    "ΚΑΛΥΜΜΑ_ΚΟΛΩΝΑΣ",
    [
        (1700, 1700, 2000, 1800, 2300, 2900),
        (2200, 1700, 2000, 2300, 2300, 2900),
        (1800, 1700, 2000, 2200, 1800, 2900),
        (1800, 2200, 2000, 2200, 2300, 2900),
    ],
    None,
    None,
    "ΘΕΡΜΟΠΡΟΣΟΨΗ",
    None,
)


def ftiaxe(diadromi: Path, stoixeia: list[Orismos]) -> Path:
    f = ifcopenshell.api.project.create_file(version="IFC4X3")
    ergo = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="THKE")
    monades = ifcopenshell.api.unit.assign_unit(f)  # χιλιοστά
    monades.Units = sorted(monades.Units, key=lambda u: u.id())
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    soma = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    ktirio = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="K")
    orofos = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name="ΠΙΛΟΤΗ")
    ifcopenshell.api.aggregate.assign_object(f, products=[ktirio], relating_object=ergo)
    ifcopenshell.api.aggregate.assign_object(f, products=[orofos], relating_object=ktirio)
    for klasi, onoma, koutia, typos, ektos, layer, yliko in stoixeia:
        el = ifcopenshell.api.root.create_entity(f, ifc_class=klasi, name=onoma, predefined_type=typos)
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=orofos)
        ifcopenshell.api.geometry.edit_object_placement(f, product=el)
        simeia, tri = _mesh(koutia)
        cl = f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
        fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=tri)
        sr = f.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=soma,
            RepresentationIdentifier="Body",
            RepresentationType="Tessellation",
            Items=[fs],
        )
        el.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[sr])
        if ektos is not None:
            ps = ifcopenshell.api.pset.add_pset(f, product=el, name=f"Pset_{klasi[3:]}Common")
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"IsExternal": ektos})
        if layer is not None:
            ps = ifcopenshell.api.pset.add_pset(f, product=el, name="PGH_C4D")
            ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={"Layer_C4D": layer})
        if yliko is not None:
            mat = ifcopenshell.api.material.add_material(f, name=yliko)
            ifcopenshell.api.material.assign_material(f, products=[el], material=mat)
    p = diadromi / "keluphos.ifc"
    f.write(str(p))
    return p


def _kodikoi(a: Any) -> list[tuple[str, str | None]]:
    # τα THKE-AKALYPTO-FERON και THKE-GONIA (#188) ελέγχονται στα δικά τους τεστ· τα μικρά μοντέλα εδώ είναι ανοιχτά
    return [
        (e["kodikos"], e["onoma"])
        for e in a.dedomena["evrimata"]
        if e["kodikos"] not in ("THKE-AKALYPTO-FERON", "THKE-GONIA")
    ]


def test_tairiazei_monosi() -> None:
    for nai in ("Πετροβάμβακας 10 εκ.", "ΘΕΡΜΟΠΡΟΣΟΨΗ", "EPS 100", "xps", "Μόνωση οροφής", "Insulation", "ETICS_1"):
        assert tairiazei_monosi(nai), nai
    for oxi in (None, "", "ΥΓΡΟΜΟΝΩΣΗ", "ΗΧΟΜΟΝΩΣΗ", "STEPS", "C25/30", "ΕΠΙΧΡΙΣΜΑ"):
        assert not tairiazei_monosi(oxi), oxi


def test_deigmata_isemvadika() -> None:
    tri = _tri([(0, 0, 0, 1000, 1000, 1000)])
    p, w, ti = deigmata(tri, 0.1)
    assert w.sum() == pytest.approx(6.0)
    assert len(p) == len(ti) == 12 * 15 * 15
    assert deigmata(np.zeros((0, 3, 3)), 0.1)[0].shape == (0, 3)


def test_a_fyllo_kommeno_gyro_apo_stylo_dinei_keno(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [PLAKA, STYLOS, FYLLO_KOMMENO]), "P99")
    assert _kodikoi(a) == [("THKE-KENO", "ΚΟΛΩΝΑ_Κ1")]
    e = a.dedomena["evrimata"][0]
    assert e["varytita"] == "sfalma" and e["orofos"] == "ΠΙΛΟΤΗ" and e["klasi"] == "IfcColumn"
    assert e["emvado_m2"] == pytest.approx(1.6 * 0.9, abs=0.04)  # 4 πλευρές × 0,90 (κάτω από το φύλλο ως −1,00, Κ-104)
    assert e["thesi_m"][0] == pytest.approx(2.0, abs=0.01) and 2.0 < e["thesi_m"][2] < 2.9
    s = a.dedomena["synopsi"]
    assert s["plakes_keluphous"] == 1 and s["stoixeia_monosis"] == 1 and s["ana_kodiko"]["THKE-KENO"] == 1
    assert epikyrosi(a.dedomena) == []


def test_b_tyligma_100_den_dinei_keno(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [PLAKA, STYLOS, FYLLO_KOMMENO, TYLIGMA]))
    assert _kodikoi(a) == []
    assert a.dedomena["synopsi"]["stoixeia_monosis"] == 2  # το ένα από το PGH_C4D.Layer_C4D
    assert a.dedomena["synopsi"]["deigmata_keluphous"] > 0


def test_b2_tyligma_060_dinei_keno_k104(tmp_path: Path) -> None:
    # τύλιγμα μόνο ως −0,60 (η παλιά προσωρινή τιμή): κάτω από 1,00 m (Κ-104) μένει γυμνή ζώνη 0,40
    konto = (TYLIGMA[0], TYLIGMA[1], [(*k[:2], 2400, *k[3:]) for k in TYLIGMA[2]], *TYLIGMA[3:])
    a = exagogi(ftiaxe(tmp_path, [PLAKA, STYLOS, FYLLO_KOMMENO, konto]))
    assert _kodikoi(a) == [("THKE-KENO", "ΚΟΛΩΝΑ_Κ1")]
    assert a.dedomena["evrimata"][0]["emvado_m2"] == pytest.approx(1.6 * 0.4, abs=0.08)
    assert a.dedomena["parametroi"]["elaxisto_mikos_m"] == 1.0


def test_c_dokos_xoris_monosi_kato_apo_thermainomeni(tmp_path: Path) -> None:
    dokos: Orismos = ("IfcBeam", "ΔΟΚΟΣ_Δ1", [(0, 1800, 2500, 4000, 2200, 3000)], None, None, None, None)
    fyllo: Orismos = (
        "IfcBuildingElementProxy",
        "ΦΥΛΛΟ",
        [(0, 0, 2900, 4000, 1800, 3000), (0, 2200, 2900, 4000, 4000, 3000)],
        None,
        None,
        None,
        "Πετροβάμβακας 10 εκ.",
    )
    a = exagogi(ftiaxe(tmp_path, [PLAKA, dokos, fyllo]))
    assert _kodikoi(a) == [("THKE-KENO", "ΔΟΚΟΣ_Δ1")]
    assert a.dedomena["evrimata"][0]["emvado_m2"] > 4.5  # πλευρές 2 × 4 × 0,4 + κάτω 4 × 0,4 + άκρα


def test_c2_exostis_isexternal_den_einai_keluphos(tmp_path: Path) -> None:
    exostis: Orismos = ("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ", [(0, 0, 3000, 4000, 4000, 3200)], "FLOOR", True, None, None)
    a = exagogi(ftiaxe(tmp_path, [exostis, STYLOS, FYLLO_KOMMENO]))
    assert _kodikoi(a) == [] and a.dedomena["synopsi"]["plakes_keluphous"] == 0


def test_d_epikalypsi_monoseon(tmp_path: Path) -> None:
    def monosi(onoma: str, x0: float) -> Orismos:
        return ("IfcCovering", onoma, [(x0, 0, 0, x0 + 1000, 1000, 100)], "INSULATION", None, None, None)

    # Μ1∩Μ2 και Μ2∩Μ3: 2 εκ.· Μ3–Μ4 εφάπτονται (σωστή ένωση)
    a = exagogi(ftiaxe(tmp_path, [monosi("Μ1", 0), monosi("Μ2", 980), monosi("Μ3", 1960), monosi("Μ4", 2960)]))
    ev = a.dedomena["evrimata"]
    assert [e["kodikos"] for e in ev] == ["THKE-EPIKALYPSI", "THKE-EPIKALYPSI"]
    assert all(e["ogkos_m3"] == pytest.approx(0.02 * 1 * 0.1, rel=0.05) for e in ev)
    assert all(len(e["global_ids"]) == 2 for e in ev)
    assert a.dedomena["synopsi"]["ana_kodiko"]["THKE-EPIKALYPSI"] == 2


def test_d2_diplo_antigrafo(tmp_path: Path) -> None:
    m: Orismos = ("IfcCovering", "Μ", [(0, 0, 0, 1000, 1000, 100)], "INSULATION", None, None, None)
    a = exagogi(ftiaxe(tmp_path, [m, m]))
    assert [e["ogkos_m3"] for e in a.dedomena["evrimata"]] == [pytest.approx(0.1, rel=1e-6)]


def test_e_sympiptousa_opsi(tmp_path: Path) -> None:
    plaka: Orismos = ("IfcSlab", "ΠΛΑΚΑ", [(0, 0, 0, 4000, 1000, 200)], "FLOOR", False, None, None)
    metopo: Orismos = (
        "IfcCovering",
        "ΘΕΡΜΟΠΡΟΣΟΨΗ_ΜΕΤΩΠΟΥ",
        [(3950, 0, 0, 4000, 1000, 200)],
        "CLADDING",
        None,
        None,
        None,
    )
    a = exagogi(ftiaxe(tmp_path, [plaka, metopo]))
    ev = [e for e in a.dedomena["evrimata"] if e["kodikos"] not in ("THKE-AKALYPTO-FERON", "THKE-GONIA")]
    # η θερμοπρόσοψη είναι μέσα στην πλάκα: σύγκρουση (0,05 × 1 × 0,2 m³) και z-fighting
    assert [(e["kodikos"], e["varytita"]) for e in ev] == [
        ("THKE-SYGKROUSI", "sfalma"),
        ("THKE-SYMPIPTOUSA", "proeidopoiisi"),
    ]
    assert ev[0]["ogkos_m3"] == pytest.approx(0.01, rel=1e-6)
    # μέτωπο 1 × 0,2 + πάνω / κάτω 2 × 0,05 × 1 + πλάγια 2 × 0,05 × 0,2
    assert ev[1]["emvado_m2"] == pytest.approx(0.2 + 0.1 + 0.02, abs=0.005)
    assert "z-fighting" in a.md.decode("utf-8")


def test_e2_sosti_monosi_mprosta_apo_to_metopo(tmp_path: Path) -> None:
    plaka: Orismos = ("IfcSlab", "ΠΛΑΚΑ", [(0, 0, 0, 4000, 1000, 200)], "FLOOR", False, None, None)
    metopo: Orismos = ("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ", [(4000, -50, -50, 4100, 1050, 250)], "CLADDING", None, None, None)
    assert _kodikoi(exagogi(ftiaxe(tmp_path, [plaka, metopo]))) == []


def test_xoris_monosi_anafora(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [PLAKA, STYLOS]))
    assert a.dedomena["evrimata"] == []
    assert any(x.startswith("THKE-XORIS-MONOSI") for x in a.dedomena["anafores"])
    assert "Κανένα εύρημα" in a.md.decode("utf-8") and "Αναφορές" in a.md.decode("utf-8")


def test_elegxos_kathara_trigona_ntermin_ismos() -> None:
    st = [
        Stoixeio("B", _tri([(1800, 1800, 0, 2200, 2200, 3000)]), feron=True, stereo=True),
        Stoixeio("A", _tri(PLAKA[2]), feron=True, plaka=True, stereo=True),
        Stoixeio("C", _tri(FYLLO_KOMMENO[2]), monosi=True),
    ]
    ev1, m1 = elegxos(st)
    ev2, m2 = elegxos(list(reversed(st)))
    assert ev1 == ev2 and m1 == m2
    assert [e["global_ids"] for e in ev1] == [["B"]]


def test_ntermin_ismos_md_public_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path, [PLAKA, STYLOS, FYLLO_KOMMENO])
    a1, a2 = exagogi(ifc, "P04"), exagogi(ifc, "P04")
    assert a1.periexomeno == a2.periexomeno and a1.md == a2.md
    md = a1.md.decode("utf-8")
    assert "| 1 | THKE-KENO | sfalma | ΠΙΛΟΤΗ | ΚΟΛΩΝΑ_Κ1 |" in md and a1.dedomena["pigi_ifc"]["sha256"] in md
    with pytest.raises(ValueError, match="public"):
        grapse(a1, tmp_path / "public" / "x")
    ex = tmp_path / "exodos"
    assert main(["keluphos", str(ifc), str(ex), "--anatheorisi", "P04"]) == 0
    assert f"σφάλματα {a1.dedomena['synopsi']['sfalmata']}" in capsys.readouterr().out
    assert (ex / ARXEIO).read_bytes() == a1.periexomeno
    assert (ex / ARXEIO_MD).read_bytes() == a1.md
    assert (ex / f"{ARXEIO}.sha256").read_text(encoding="ascii") == f"{a1.sha256}  {ARXEIO}\n"
    assert epikyrosi(json.loads((ex / ARXEIO).read_text(encoding="utf-8"))) == []
    assert epikyrosi({"ekdosi_sxhmatos": 4}) != []
    assert main(["keluphos", str(tmp_path / "den.ifc"), str(ex)]) == 2
    assert "δεν υπάρχει" in capsys.readouterr().err


# ---------------------------------------------------------------- φέτες και σκληρές συγκρούσεις (#90)


def test_f_feta_3_xil(tmp_path: Path) -> None:
    feta: Orismos = (  # 3 χιλ.
        "IfcCovering",
        "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΥΠΟΛΕΙΜΜΑ",
        [(0, 0, 0, 2000, 500, 3)],
        "INSULATION",
        None,
        None,
        None,
    )
    kanoniko: Orismos = (
        "IfcCovering",
        "ΠΕΤΡΟΒΑΜΒΑΚΑΣ",
        [(0, 1000, 0, 2000, 2000, 100)],
        "INSULATION",
        None,
        None,
        None,
    )
    a = exagogi(ftiaxe(tmp_path, [feta, kanoniko]))
    ev = a.dedomena["evrimata"]
    assert [(e["kodikos"], e["varytita"], e["onoma"]) for e in ev] == [
        ("THKE-FETA", "sfalma", "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΥΠΟΛΕΙΜΜΑ")
    ]
    assert ev[0]["emvado_m2"] == pytest.approx(1.0, abs=0.01)
    assert "φέτα" in ev[0]["keimeno"] and a.dedomena["synopsi"]["ana_kodiko"]["THKE-FETA"] == 1
    assert epikyrosi(a.dedomena) == []


def test_f2_isodynamo_paxos_fyllou() -> None:
    assert isodynamo_paxos(_tri([(0, 0, 0, 2000, 2000, 100)])) == pytest.approx(0.1, rel=0.1)
    assert isodynamo_paxos(_tri([(0, 0, 0, 2000, 2000, 3)])) < 0.01
    assert isodynamo_paxos(np.zeros((0, 3, 3))) == 0.0


def test_g_monosi_mesa_sto_skyrodema(tmp_path: Path) -> None:
    dokos: Orismos = ("IfcBeam", "ΔΟΚΟΣ", [(0, 0, 0, 4000, 250, 500)], None, None, None, "C25/30")
    monosi: Orismos = ("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ", [(0, 220, 0, 4000, 320, 500)], "CLADDING", None, None, None)
    a = exagogi(ftiaxe(tmp_path, [dokos, monosi]))
    ev = [e for e in a.dedomena["evrimata"] if e["kodikos"] == "THKE-SYGKROUSI"]
    assert len(ev) == 1 and ev[0]["klasi"] == "IfcCovering"
    assert ev[0]["ogkos_m3"] == pytest.approx(4 * 0.03 * 0.5, rel=0.05)
    assert ev[0]["thesi_m"][1] == pytest.approx(0.235, abs=0.01)


def test_g2_diakosmitiko_dierxetai_ti_thermoprosopsi(tmp_path: Path) -> None:
    monosi: Orismos = ("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ", [(0, 0, 0, 4000, 100, 3000)], "CLADDING", None, None, None)
    diak: Orismos = (
        "IfcMember",
        "ΔΙΑΚΟΣΜΗΤΙΚΗ_ΚΑΘΕΤΗ_1_02",
        [(1000, 50, 500, 1300, 300, 2500)],
        None,
        None,
        None,
        None,
    )
    ev = exagogi(ftiaxe(tmp_path, [monosi, diak])).dedomena["evrimata"]
    assert [(e["kodikos"], e["onoma"]) for e in ev] == [("THKE-SYGKROUSI", "ΘΕΡΜΟΠΡΟΣΟΨΗ")]
    assert ev[0]["ogkos_m3"] == pytest.approx(0.3 * 0.05 * 2, rel=0.05)


def test_g3_diakosmitiko_stin_teliki_epifaneia(tmp_path: Path) -> None:
    monosi: Orismos = ("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ", [(0, 0, 0, 4000, 100, 3000)], "CLADDING", None, None, None)
    diak: Orismos = ("IfcMember", "ΔΙΑΚΟΣΜΗΤΙΚΗ", [(1000, 105, 0, 1300, 300, 3000)], None, None, None, None)
    epafi: Orismos = ("IfcMember", "ΔΙΑΚΟΣΜΗΤΙΚΗ_2", [(2000, 100, 0, 2300, 300, 3000)], None, None, None, None)
    ev = exagogi(ftiaxe(tmp_path, [monosi, diak, epafi])).dedomena["evrimata"]
    assert [e["kodikos"] for e in ev if e["kodikos"] == "THKE-SYGKROUSI"] == []


def test_g4_mi_sterea_stoixeia_den_dinoun_sygkrousi(tmp_path: Path) -> None:
    """Πόρτα (όχι κλειστό στερεό) μέσα στη μόνωση: καμία σκληρή σύγκρουση (ψευδές σφάλμα)."""
    monosi: Orismos = ("IfcCovering", "ΘΕΡΜΟΠΡΟΣΟΨΗ", [(0, 0, 0, 4000, 100, 3000)], "CLADDING", None, None, None)
    porta: Orismos = ("IfcDoor", "ΠΟΡΤΑ", [(1000, 20, 0, 1900, 60, 2100)], None, None, None, None)
    ev = exagogi(ftiaxe(tmp_path, [monosi, porta])).dedomena["evrimata"]
    assert [e["kodikos"] for e in ev if e["kodikos"] == "THKE-SYGKROUSI"] == []


def test_synopsi_protaseon_se_md() -> None:
    from pagonis_bim.keluphos.elegxos import se_md

    d: dict[str, Any] = {
        "pigi_ifc": {"arxeio": "x.ifc", "anatheorisi": None, "sha256": "0" * 64},
        "synopsi": {
            "stoixeia": 1,
            "stoixeia_monosis": 1,
            "plakes_keluphous": 0,
            "sfalmata": 2,
            "proeidopoiiseis": 0,
        },
        "evrimata": [
            {
                "kodikos": "THKE-KENO",
                "varytita": "sfalma",
                "orofos": None,
                "onoma": None,
                "global_ids": ["a"],
                "thesi_m": [0.0, 0.0, 0.0],
                "emvado_m2": 1.5,
                "ogkos_m3": None,
                "keimeno": "k",
            },
            {
                "kodikos": "THKE-KENO",
                "varytita": "sfalma",
                "orofos": None,
                "onoma": None,
                "global_ids": ["b"],
                "thesi_m": [1.0, 0.0, 0.0],
                "emvado_m2": 0.5,
                "ogkos_m3": None,
                "keimeno": "k",
            },
        ],
        "anafores": [],
    }
    md = se_md(d)
    assert "## Σύνοψη και προτάσεις διόρθωσης" in md
    assert "| THKE-KENO | 2 | 2.00 | — |" in md
    assert "| 2.00 | 0 |" not in md
    assert "THKE-FETA" not in md.split("## Σύνοψη")[1]


# ------------------------------------------------ ΘΚΕ-02 / Κ1 (#188): THKE-AKALYPTO-FERON


def _mon(koutia: list[Kouti], onoma: str = "ΘΕΡΜΟΠΡΟΣΟΨΗ_Τ") -> Orismos:
    return ("IfcCovering", onoma, koutia, "INSULATION", None, None, None)


def _k1(a: Any) -> list[dict[str, Any]]:
    return [e for e in a.dedomena["evrimata"] if e["kodikos"] == "THKE-AKALYPTO-FERON"]


TOIXOS_EX: Orismos = ("IfcWall", "ΤΟΙΧΟΣ_ΕΞ", [(0, 0, 0, 4000, 200, 3000)], None, True, None, None)


def test_h_fterygio_toixiou_akalypto(tmp_path: Path) -> None:
    # μόνωση 100 χιλ. μπροστά (y<0) από το μισό του εξωτερικού τοίχου· ακάλυπτο το άλλο μισό, ≤ 1 m από τη μόνωση
    a = exagogi(ftiaxe(tmp_path, [TOIXOS_EX, _mon([(0, -100, 0, 2000, 0, 3000)])]), "P99")
    k = [e for e in _k1(a) if e["prosanatolismos"] == "N"]  # η μπροστινή όψη (n = −Y)
    assert [e["onoma"] for e in k] == ["ΤΟΙΧΟΣ_ΕΞ"] and k[0]["varytita"] == "sfalma" and k[0]["klasi"] == "IfcWall"
    assert k[0]["emvado_m2"] == pytest.approx(1.0 * 3.0, abs=0.5)  # η ζώνη 1,00 m δίπλα στη μόνωση
    assert k[0]["pterygio"] is False and k[0]["kampylo"] is False and k[0]["prosanatolismos"] == "N"
    assert a.dedomena["provoloi_ektos"] == [] and a.dedomena["ekdosi_sxhmatos"] == 3
    assert any("THKE-XORIS-TRUENORTH" in x for x in a.dedomena["anafores"])
    assert epikyrosi(a.dedomena) == []


def test_h_pterygio_ektos_epipedou_monosis(tmp_path: Path) -> None:
    stylos = ("IfcColumn", "ΠΤΕΡΥΓΙΟ", [(2100, -300, 0, 2400, 0, 3000)], None, None, None, None)
    a = exagogi(ftiaxe(tmp_path, [TOIXOS_EX, _mon([(0, -100, 0, 2000, 0, 3000)]), stylos]))
    p = [e for e in _k1(a) if e["onoma"] == "ΠΤΕΡΥΓΙΟ" and e["prosanatolismos"] == "N"]  # μπροστινή όψη
    assert p and all(e["pterygio"] is True for e in p)


def test_h2_mantra_makria_den_vgainei(tmp_path: Path) -> None:
    makria = _mon([(10000, -100, 0, 11000, 0, 3000)], "ΘΕΡΜΟΠΡΟΣΟΨΗ_ΜΑΚΡΙΑ")
    assert _k1(exagogi(ftiaxe(tmp_path, [TOIXOS_EX, makria]))) == []


def test_h3_esoteriko_ntoulapi_den_einai_exo(tmp_path: Path) -> None:
    stylos: Orismos = ("IfcColumn", "ΚΟΛΩΝΑ_ΜΕΣΑ", [(1800, 1800, 0, 2200, 2200, 3000)], None, None, None, None)
    mon = _mon([(2200, 1800, 1000, 2300, 2200, 2000)])
    anoixto = exagogi(ftiaxe(tmp_path, [stylos, mon]))
    assert {e["onoma"] for e in _k1(anoixto)} == {"ΚΟΛΩΝΑ_ΜΕΣΑ"}
    kouti = [
        (-300, -300, -200, 4300, 4300, 0),
        (-300, -300, 3000, 4300, 4300, 3200),
        (-300, -300, 0, 4300, 0, 3000),
        (-300, 4000, 0, 4300, 4300, 3000),
        (-300, 0, 0, 0, 4000, 3000),
        (4000, 0, 0, 4300, 4000, 3000),
    ]
    domata = [("IfcWall", f"ΔΩΜΑΤΙΟ_{i}", [k], None, None, None, None) for i, k in enumerate(kouti)]
    kleisto = exagogi(ftiaxe(tmp_path / "k", [stylos, mon, *domata]) if (tmp_path / "k").mkdir() is None else tmp_path)
    assert [e for e in _k1(kleisto) if e["onoma"] == "ΚΟΛΩΝΑ_ΜΕΣΑ"] == []


def test_sxhma_v2_kai_ntetermenismos_k1(tmp_path: Path) -> None:
    ifc = ftiaxe(tmp_path, [TOIXOS_EX, _mon([(0, -100, 0, 2000, 0, 3000)])])
    a1, a2 = exagogi(ifc), exagogi(ifc)
    assert a1.periexomeno == a2.periexomeno and a1.dedomena["synopsi"]["ana_kodiko"]["THKE-AKALYPTO-FERON"] >= 1
    assert "THKE-AKALYPTO-FERON" in a1.md.decode("utf-8")


# ------------------------------------------------ ΘΚΕ-02 / Κ2 (#188): γεωμετρική αναγνώριση πλάκας κελύφους

_MONOSI_MAKRIA = _mon([(20000, 0, 0, 20100, 1000, 1000)], "ΘΕΡΜΟΠΡΟΣΟΨΗ_ΜΑΚΡΙΑ")
_PLAKA_PYLOTIS: Orismos = ("IfcSlab", "ΠΛΑΚΑ_ΠΥΛΩΤΗΣ", [(0, 0, 3000, 6000, 6000, 3200)], "FLOOR", False, None, "C25/30")
_ORIA_PANO: list[Orismos] = [
    ("IfcWall", f"ΤΟΙΧΟΣ_ΠΑΝΩ_{i}", [k], None, None, None, None)
    for i, k in enumerate(
        [
            (0, 0, 3200, 6000, 200, 6000),
            (0, 5800, 3200, 6000, 6000, 6000),
            (0, 200, 3200, 200, 5800, 6000),
            (5800, 200, 3200, 6000, 5800, 6000),
        ]
    )
]
_STYLOI: list[Orismos] = [
    ("IfcColumn", f"ΚΟΛΩΝΑ_{i}", [k], None, None, None, "C25/30")
    for i, k in enumerate(
        [
            (0, 0, 0, 300, 300, 3000),
            (5700, 0, 0, 6000, 300, 3000),
            (0, 5700, 0, 300, 6000, 3000),
            (5700, 5700, 0, 6000, 6000, 3000),
        ]
    )
]


def test_i_pyloti_gymni_plaka_anagnorizetai(tmp_path: Path) -> None:
    a = exagogi(ftiaxe(tmp_path, [_PLAKA_PYLOTIS, *_STYLOI, *_ORIA_PANO, _MONOSI_MAKRIA]))
    assert a.dedomena["plakes_keluphous"] == [
        {"global_id": a.dedomena["plakes_keluphous"][0]["global_id"], "anagnorisi": "geometria"}
    ]
    assert a.dedomena["synopsi"]["plakes_keluphous"] == 1
    assert any(e["kodikos"] == "THKE-KENO" for e in a.dedomena["evrimata"])
    assert epikyrosi(a.dedomena) == []


def test_i2_kleisto_garaz_den_einai_keluphos(tmp_path: Path) -> None:
    toixoi = [
        ("IfcWall", f"ΤΟΙΧΟΣ_ΚΑΤΩ_{i}", [k], None, None, None, None)
        for i, k in enumerate(
            [
                (0, 0, 0, 6000, 200, 3000),
                (0, 5800, 0, 6000, 6000, 3000),
                (0, 200, 0, 200, 5800, 3000),
                (5800, 200, 0, 6000, 5800, 3000),
            ]
        )
    ]
    a = exagogi(ftiaxe(tmp_path, [_PLAKA_PYLOTIS, *toixoi, *_ORIA_PANO, _MONOSI_MAKRIA]))
    assert a.dedomena["plakes_keluphous"] == [] and _kodikoi(a) == []


def test_i3_aveveo_merika_anoixto(tmp_path: Path) -> None:
    toixoi = [
        ("IfcWall", f"ΤΟΙΧΟΣ_ΚΑΤΩ_{i}", [k], None, None, None, None)
        for i, k in enumerate(
            [(0, 0, 0, 6000, 200, 3000), (0, 5800, 0, 6000, 6000, 3000), (0, 200, 0, 200, 5800, 3000)]
        )
    ]
    a = exagogi(ftiaxe(tmp_path, [_PLAKA_PYLOTIS, *toixoi, *_ORIA_PANO, _MONOSI_MAKRIA]))
    assert a.dedomena["plakes_keluphous"] == []
    assert [e["kodikos"] for e in a.dedomena["evrimata"] if e["kodikos"] == "THKE-AVEVAIO"] == ["THKE-AVEVAIO"]
    assert [e["varytita"] for e in a.dedomena["evrimata"] if e["kodikos"] == "THKE-AVEVAIO"] == ["proeidopoiisi"]
