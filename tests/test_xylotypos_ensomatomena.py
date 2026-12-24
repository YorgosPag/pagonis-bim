"""ΦΩΤ-ΧΩΝ-01 (#106) βήμα 6: πίνακας ξυλοτύπου — ΕΝΣΩΜΑΤΩΜΕΝΑ (Κ-064, NK_PLAN 91) σε συνθετικό IFC."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pagonis_bim.fotistika.xylotypos import ARXEIO, ARXEIO_CSV, exagogi, grapse
from test_xoneuta import _TRI, IP_IK, OPI, PLAKA, REC, SPOT, Ifc

SPOT_2 = (1500, 1500, 2760, 1600, 1600, 2800)
KOUTI = (300, 1500, 2800, 400, 1600, 2880)
DOKARI = (250, 0, 2500, 450, 2000, 3000)
SOLINAS = (1100, 1000, 2820, 1500, 1020, 2840)


def _montelo(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    m = Ifc()
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1", PLAKA)
    m.opi(plaka, OPI)
    thiki = m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ_1", OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ_1", SPOT, **IP_IK, **REC)
    spot_2 = m.stoixeio("IfcLightFixture", "ΣΠΟΤ_2", SPOT_2, **IP_IK, **REC)
    kouti = m.stoixeio("IfcJunctionBox", "ΚΟΥΤΙ_ΟΡΟΦΗΣ", KOUTI)
    dokari = m.stoixeio("IfcBeam", "Δ1", DOKARI)
    solinas = m.stoixeio("IfcCableCarrierSegment", "ΣΩΛΗΝΑΣ_1", SOLINAS)
    m.stoixeio("IfcJunctionBox", "ΚΟΥΤΙ_ΤΟΙΧΟΥ", (5000, 0, 1000, 5100, 100, 1100))  # όχι σε πλάκα
    ids = {
        "plaka": plaka.GlobalId,
        "thiki": thiki.GlobalId,
        "spot_2": spot_2.GlobalId,
        "kouti": kouti.GlobalId,
        "dokari": dokari.GlobalId,
        "solinas": solinas.GlobalId,
    }
    return m.grapse(tmp_path), ids


def test_pinakas_ensomatomenon(tmp_path: Path) -> None:
    ifc, ids = _montelo(tmp_path)
    d = exagogi(ifc, "P04").dedomena
    grammes = {g["global_id"]: g for g in d["grammes"]}
    assert set(grammes) == {ids["thiki"], ids["spot_2"], ids["kouti"], ids["solinas"]}
    assert [g["aa"] for g in d["grammes"]] == [1, 2, 3, 4]

    thiki = grammes[ids["thiki"]]
    assert (thiki["eidos"], thiki["katastasi"], thiki["klasi"]) == ("thiki_spot", "ok", "IfcJunctionBox")
    assert thiki["foreas"] == {"global_id": ids["plaka"], "onoma": "ΠΛΑΚΑ_ΕΞΩΣΤΗ_1"}
    assert thiki["thesi_m"] == pytest.approx([1.0, 1.0])
    assert thiki["diastaseis_m"] == pytest.approx([0.2, 0.2, 0.1])
    assert (thiki["stathmi_kato_m"], thiki["stathmi_pano_m"]) == pytest.approx((2.8, 2.9))
    assert thiki["orofos"] == "01"

    leipei = grammes[ids["spot_2"]]
    assert (leipei["eidos"], leipei["katastasi"], leipei["klasi"]) == ("thiki_spot", "leipei", "IfcLightFixture")
    assert leipei["thesi_m"] == pytest.approx([1.55, 1.55])
    assert leipei["diastaseis_m"] is None

    kouti = grammes[ids["kouti"]]
    assert (kouti["eidos"], kouti["katastasi"]) == ("kouti_orofis", "sygkrousi_dokari")
    assert kouti["dokaria"] == [ids["dokari"]]

    solinas = grammes[ids["solinas"]]
    assert (solinas["eidos"], solinas["katastasi"], solinas["dokaria"]) == ("solinas", "ok", [])

    s = d["synopsi"]
    assert s == {
        "grammes": 4,
        "ana_eidos": {"kouti_orofis": 1, "solinas": 1, "thiki_spot": 2},
        "sygkrouseis": 1,
        "leipoun": 1,
        "leipousa_eidi": 0,
        "den_elegxthikan": 0,
        "xoris_geometria": 0,
        "dieleuseis": 0,
    }
    assert d["pigi_ifc"]["anatheorisi"] == "P04"
    assert d["parametroi"]["kanonas"] == "Κ-064 (NK_PLAN 91)"


def test_ntetermistiko_kai_grapsimo(tmp_path: Path) -> None:
    ifc, _ = _montelo(tmp_path)
    a, b = exagogi(ifc), exagogi(ifc)
    assert a.periexomeno == b.periexomeno
    grammena = grapse(a, tmp_path / "out")
    assert [p.name for p in grammena] == [ARXEIO, ARXEIO_CSV, f"{ARXEIO}.sha256"]
    assert json.loads(grammena[0].read_text(encoding="utf-8")) == a.dedomena
    keimeno = grammena[1].read_bytes().decode("utf-8-sig")
    seires = list(csv.reader(io.StringIO(keimeno), delimiter=";"))
    assert seires[0][:4] == ["Α/Α", "Όροφος", "Φορέας", "Είδος"]
    assert len(seires) == 5
    assert grammena[2].read_text(encoding="ascii") == f"{a.sha256}  {ARXEIO}\n"
    with pytest.raises(ValueError, match="public"):
        grapse(a, tmp_path / "public")


def _csv(a: Any) -> list[list[str]]:
    return list(csv.reader(io.StringIO(a.csv.decode("utf-8-sig")), delimiter=";"))


def _cli(ifc: Path, exodos: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    from pagonis_bim.cli import main

    kodikos = main(["xylotypos-ensomatomena", str(ifc), str(exodos)])
    return kodikos, capsys.readouterr().out


def _prisma(
    m: Ifc,
    klasi: str,
    onoma: str,
    arxi: tuple[float, float],
    telos: tuple[float, float],
    z: tuple[float, float],
    platos: float,
) -> Any:
    """Οριζόντιο πρίσμα σε τυχαία διεύθυνση κάτοψης (λοξός σωλήνας), σε χιλιοστά."""
    el = m.stoixeio(klasi, onoma, None)
    d = np.subtract(telos, arxi)
    n = np.array([-d[1], d[0]]) / np.linalg.norm(d) * platos / 2
    goniakes = [np.add(arxi, -n), np.add(telos, -n), np.add(telos, n), np.add(arxi, n)]
    simeia = [(float(x), float(y), zz) for zz in z for x, y in goniakes]
    cl = m.f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
    fs = m.f.create_entity(
        "IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in _TRI]
    )
    sr = m.f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=m.soma,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )
    el.Representation = m.f.create_entity("IfcProductDefinitionShape", Representations=[sr])
    return el


def test_xoris_ensomatomena_kenos_pinakas(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Σημείο 1: πλάκα χωρίς τίποτα ⇒ τα τρία είδη γράφονται ως ΛΕΙΠΕΙ στο CSV και η εντολή βγαίνει με 1."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    ifc = m.grapse(tmp_path)
    a = exagogi(ifc)
    d = a.dedomena
    assert d["grammes"] == []
    assert [e["eidos"] for e in d["leipousa_eidi"]] == ["thiki_spot", "kouti_orofis", "solinas"]
    assert d["synopsi"]["leipousa_eidi"] == 3
    seires = _csv(a)[1:]
    assert [(s[3], s[-3], s[-1]) for s in seires] == [
        (e, "leipei_eidos", "ΛΕΙΠΕΙ — από Η/Μ / στατική μελέτη") for e in ("thiki_spot", "kouti_orofis", "solinas")
    ]
    kodikos, exodos = _cli(ifc, tmp_path / "out", capsys)
    assert kodikos == 1
    assert "λείπουν είδη 3" in exodos


def test_xoneuta_xoris_geometria_forea_typo(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Σημείο 2: χωνευτό χωρίς γεωμετρία / χωρίς πλάκα ⇒ γραμμή ΛΕΙΠΕΙ· φωτιστικό χωρίς τύπο ⇒ «δεν ελέγχθηκαν»."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    xoris_geom = m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΧΩΡΙΣ_ΓΕΩΜ", None, **REC)
    xoris_plaka = m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΧΩΡΙΣ_ΠΛΑΚΑ", (5000, 5000, 2760, 5100, 5100, 2800), **REC)
    xoris_typo = m.stoixeio("IfcLightFixture", "ΣΠΟΤ_ΧΩΡΙΣ_ΤΥΠΟ", SPOT)
    ifc = m.grapse(tmp_path)
    a = exagogi(ifc)
    d = a.dedomena
    grammes = {g["global_id"]: g for g in d["grammes"]}
    g1 = grammes[xoris_geom.GlobalId]
    assert (g1["katastasi"], g1["thesi_m"], g1["foreas"]) == ("leipei", None, None)
    assert "χωρίς γεωμετρία" in g1["simeiosi"]
    g2 = grammes[xoris_plaka.GlobalId]
    assert (g2["katastasi"], g2["foreas"]) == ("leipei", None)
    assert g2["thesi_m"] == pytest.approx([5.05, 5.05])
    assert "χωρίς πλάκα" in g2["simeiosi"]
    assert [x["global_id"] for x in d["den_elegxthikan"]] == [xoris_typo.GlobalId]
    assert d["synopsi"]["den_elegxthikan"] == 1
    keimeno = a.csv.decode("utf-8-sig")
    assert xoris_geom.GlobalId in keimeno and xoris_plaka.GlobalId in keimeno
    assert "ΔΕΝ ΕΛΕΓΧΘΗΚΕ" in keimeno and xoris_typo.GlobalId in keimeno
    kodikos, exodos = _cli(ifc, tmp_path / "out", capsys)
    assert kodikos == 1
    assert "δεν ελέγχθηκαν 1" in exodos


def test_stoixeia_xoris_geometria(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Σημείο 3: θήκη / σωλήνας / πλάκα / δοκάρι χωρίς γεωμετρία ⇒ λίστα GlobalId, πλήθος στο stdout, κωδικός 1."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    m.stoixeio("IfcJunctionBox", "ΚΟΥΤΙ", KOUTI)
    m.stoixeio("IfcCableCarrierSegment", "ΣΩΛΗΝΑΣ", SOLINAS)
    m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ", SPOT, **REC)
    xoris = [
        m.stoixeio(kl, f"ΧΩΡΙΣ_{i}", None)
        for i, kl in enumerate(("IfcSlab", "IfcJunctionBox", "IfcCableCarrierSegment", "IfcBeam"))
    ]
    ifc = m.grapse(tmp_path)
    a = exagogi(ifc)
    d = a.dedomena
    assert [x["global_id"] for x in d["xoris_geometria"]] == sorted(str(e.GlobalId) for e in xoris)
    assert d["synopsi"]["xoris_geometria"] == 4
    assert "ΧΩΡΙΣ ΓΕΩΜΕΤΡΙΑ" in a.csv.decode("utf-8-sig")
    kodikos, exodos = _cli(ifc, tmp_path / "out", capsys)
    assert kodikos == 1
    assert "χωρίς γεωμετρία 4" in exodos


def test_loxos_solinas_akrivis_elegxos_kai_axonas(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Σημείο 4: λοξός σωλήνας — το AABB αγγίζει το Δ_ΜΑΚΡΙΑ, η πραγματική γεωμετρία όχι· άξονας αντί για κουτί."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    m.stoixeio("IfcJunctionBox", "ΚΟΥΤΙ", (300, 1500, 2800, 400, 1600, 2880))
    m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ", SPOT, **REC)
    solinas = _prisma(m, "IfcCableCarrierSegment", "ΛΟΞΟΣ", (100, 100), (1900, 1900), (2820, 2840), 20)
    m.stoixeio("IfcBeam", "Δ_ΜΑΚΡΙΑ", (1500, 100, 2500, 1800, 400, 3000))  # στο AABB, όχι στον σωλήνα
    konta = m.stoixeio("IfcBeam", "Δ_ΚΟΝΤΑ", (900, 0, 2500, 1100, 2000, 3000))  # τον κόβει
    ifc = m.grapse(tmp_path)
    a = exagogi(ifc)
    g = next(g for g in a.dedomena["grammes"] if g["global_id"] == solinas.GlobalId)
    assert (g["katastasi"], g["dokaria"]) == ("sygkrousi_dokari", [konta.GlobalId])
    ax = g["axonas_m"]
    assert ax["arxi"] == pytest.approx([0.1, 0.1, 2.83], abs=1e-3)
    assert ax["telos"] == pytest.approx([1.9, 1.9, 2.83], abs=1e-3)
    assert ax["mikos"] == pytest.approx(1.8 * 2**0.5, abs=1e-3)
    assert ax["diatomi"] == pytest.approx([0.02, 0.02], abs=1e-3)
    seira = next(s for s in _csv(a)[1:] if s[6] == solinas.GlobalId)
    kefalida = _csv(a)[0]
    assert seira[kefalida.index("Αρχή άξονα X;Y;Z (μ)")] == "0,100 / 0,100 / 2,830"
    assert seira[kefalida.index("Μήκος (μ)")] == "2,546"
    kodikos, _ = _cli(ifc, tmp_path / "out", capsys)
    assert kodikos == 1  # η σύγκρουση με το Δ_ΚΟΝΤΑ


def test_dieleysi_dyo_plakes_kai_eksartima(tmp_path: Path) -> None:
    """Κατακόρυφη διέλευση ⇒ εξαίρεση με σημείωση· σωλήνας σε δύο πλάκες ⇒ γραμμή ανά σκυροδέτηση· εξάρτημα σχάρας."""
    m = Ifc()
    p1 = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_1", PLAKA)
    p2 = m.stoixeio("IfcSlab", "ΠΛΑΚΑ_2", (2000, 0, 2800, 4000, 2000, 3000))
    dieleysi = m.stoixeio("IfcPipeSegment", "ΥΔΡΟΡΡΟΗ", (500, 500, 2700, 560, 560, 3100))
    diplos = m.stoixeio("IfcCableCarrierSegment", "ΔΙΠΛΟΣ", (1000, 1000, 2820, 3000, 1020, 2840))
    eksartima = m.stoixeio("IfcCableCarrierFitting", "ΓΩΝΙΑ", (3000, 1000, 2820, 3040, 1040, 2840))
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert [x["global_id"] for x in d["dieleuseis"]] == [dieleysi.GlobalId]
    assert d["dieleuseis"][0]["foreas"]["global_id"] == p1.GlobalId
    assert all(g["global_id"] != dieleysi.GlobalId for g in d["grammes"])
    dipla = sorted((g for g in d["grammes"] if g["global_id"] == diplos.GlobalId), key=lambda g: g["foreas"]["onoma"])
    assert [g["foreas"]["global_id"] for g in dipla] == [p1.GlobalId, p2.GlobalId]
    assert [g["axonas_m"]["mikos"] for g in dipla] == pytest.approx([1.0, 1.0], abs=1e-3)
    ex = next(g for g in d["grammes"] if g["global_id"] == eksartima.GlobalId)
    assert (ex["eidos"], ex["klasi"], ex["axonas_m"]) == ("solinas", "IfcCableCarrierFitting", None)


def test_entoli_xylotypos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import main

    ifc, _ = _montelo(tmp_path)
    exodos = tmp_path / "out"
    assert main(["xylotypos-ensomatomena", str(ifc), str(exodos)]) == 1  # 1 σύγκρουση + 1 λείπει
    assert "γραμμές 4 · συγκρούσεις 1 · λείπουν 1" in capsys.readouterr().out
    assert main(["xylotypos-ensomatomena", str(ifc), str(exodos)]) == 2
    assert "υπάρχει ήδη" in capsys.readouterr().err


def _kylindros(m: Ifc, klasi: str, onoma: str, a: tuple[float, ...], b: tuple[float, ...], aktina: float) -> Any:
    """Κύλινδρος (πολύγωνο 24 πλευρών) από το a στο b, σε χιλιοστά."""
    n = 24
    pa, pb = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    d = (pb - pa) / np.linalg.norm(pb - pa)
    e1 = np.cross(d, [0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0.0, 0.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    kyklos = [aktina * (np.cos(u) * e1 + np.sin(u) * e2) for u in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    simeia = [tuple(float(x) for x in kentro + r) for kentro in (pa, pb) for r in kyklos]
    trigona = [(0, i + 1, i) for i in range(1, n - 1)] + [(n, n + i, n + i + 1) for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        trigona += [(i, j, n + j), (i, n + j, n + i)]
    el = m.stoixeio(klasi, onoma, None)
    cl = m.f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
    fs = m.f.create_entity(
        "IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=[(x + 1, y + 1, z + 1) for x, y, z in trigona]
    )
    sr = m.f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=m.soma,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )
    el.Representation = m.f.create_entity("IfcProductDefinitionShape", Representations=[sr])
    return el


def _vasiko(m: Ifc) -> Any:
    """Πλάκα και ένα στοιχείο κάθε είδους, ώστε να μη λείπει κανένα είδος."""
    plaka = m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    m.stoixeio("IfcJunctionBox", "ΘΗΚΗ_ΣΠΟΤ", OPI)
    m.stoixeio("IfcLightFixture", "ΣΠΟΤ", SPOT, **REC)
    m.stoixeio("IfcJunctionBox", "ΚΟΥΤΙ", (300, 1500, 2800, 400, 1600, 2880))
    m.stoixeio("IfcCableCarrierSegment", "ΣΩΛΗΝΑΣ", (1100, 1000, 2820, 1500, 1020, 2840))
    return plaka


def test_dieleysi_mesa_apo_dokari(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Σοβαρό 1: διέλευση που περνά μέσα από δοκάρι ⇒ σύγκρουση (Κ-090), κωδικός 1."""
    m = Ifc()
    _vasiko(m)
    dieleysi = _kylindros(m, "IfcPipeSegment", "ΥΔΡΟΡΡΟΗ", (530, 1800, 2700), (530, 1800, 3100), 30)
    dokari = m.stoixeio("IfcBeam", "Δ", (400, 0, 2500, 700, 2000, 3000))
    ifc = m.grapse(tmp_path)
    a = exagogi(ifc)
    d = a.dedomena
    x = next(x for x in d["dieleuseis"] if x["global_id"] == dieleysi.GlobalId)
    assert (x["katastasi"], x["dokaria"]) == ("sygkrousi_dokari", [dokari.GlobalId])
    assert d["synopsi"]["sygkrouseis"] == 1
    seira = next(s for s in _csv(a)[1:] if s[6] == dieleysi.GlobalId)
    assert (seira[-3], seira[-2]) == ("sygkrousi_dokari", dokari.GlobalId)
    kodikos, exodos = _cli(ifc, tmp_path / "out", capsys)
    assert kodikos == 1
    assert "συγκρούσεις 1" in exodos


def test_orizontios_xontros_solinas_den_einai_dieleysi(tmp_path: Path) -> None:
    """Σοβαρό 2: οριζόντιος σωλήνας με διάμετρο > πάχος πλάκας ⇒ γραμμή, όχι διέλευση (γωνία άξονα)."""
    m = Ifc()
    _vasiko(m)
    xontros = _kylindros(m, "IfcPipeSegment", "ΧΟΝΤΡΟΣ", (200, 600, 2900), (1800, 600, 2900), 110)
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert d["dieleuseis"] == []
    g = next(g for g in d["grammes"] if g["global_id"] == xontros.GlobalId)
    assert g["axonas_m"]["arxi"] == pytest.approx([0.2, 0.6, 2.9], abs=1e-3)
    assert g["axonas_m"]["mikos"] == pytest.approx(1.6, abs=1e-3)


@pytest.mark.parametrize(
    ("kato_mm", "klisi_moires", "dieleysi"),
    [
        (2700.0, 0.0, True),
        (2800.5, 0.0, True),  # μέσα στην ανοχή 1 mm
        (2802.0, 0.0, False),  # έξω από την ανοχή ⇒ ενσωματωμένο
        (2600.0, 10.0, True),  # κλίση μέσα στο όριο 15°
        (2600.0, 20.0, False),  # κλίση έξω από το όριο
    ],
)
def test_oria_dieleysis(tmp_path: Path, kato_mm: float, klisi_moires: float, dieleysi: bool) -> None:
    """Όρια της διέλευσης: ανοχή στάθμης (ανοxi_dieleusis_m) και γωνία άξονα με την κάθετο (gonia_dieleusis_moires)."""
    m = Ifc()
    _vasiko(m)
    pano = 3200.0 if klisi_moires else 3000.0
    dx = (pano - kato_mm) * float(np.tan(np.radians(klisi_moires)))
    solinas = _kylindros(
        m, "IfcPipeSegment", "ΚΑΤΑΚΟΡΥΦΟΣ", (1500 - dx / 2, 300, kato_mm), (1500 + dx / 2, 300, pano), 20
    )
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert any(x["global_id"] == solinas.GlobalId for x in d["dieleuseis"]) is dieleysi
    assert any(g["global_id"] == solinas.GlobalId for g in d["grammes"]) is not dieleysi
    assert d["parametroi"]["anoxi_dieleusis_m"] == 0.001
    assert d["parametroi"]["gonia_dieleusis_moires"] == 15.0


def test_mi_kyrti_plaka_syntiritiko(tmp_path: Path) -> None:
    """Σοβαρό 3: κουτί μέσα σε φρεάτιο της πλάκας — ο έλεγχος στο κυρτό περίβλημα το κρατά (συντηρητικά)."""
    m = Ifc()
    plaka = _vasiko(m)
    m.opi(plaka, (1500, 200, 2800, 1900, 600, 3000))
    sto_freatio = m.stoixeio("IfcJunctionBox", "ΚΟΥΤΙ_ΦΡΕΑΤΙΟΥ", (1600, 300, 2850, 1700, 400, 2950))
    d = exagogi(m.grapse(tmp_path)).dedomena
    g = next(g for g in d["grammes"] if g["global_id"] == sto_freatio.GlobalId)
    assert g["eidos"] == "kouti_orofis"
    assert "συντηρητικ" in d["parametroi"]["elegxos_geometrias"]


def test_kontos_kylindros_kai_axonas_ektos_plakas(tmp_path: Path) -> None:
    """Μικρά: κοντός χοντρός κύλινδρος ⇒ σωστός άξονας· άξονας έξω από την πλάκα ⇒ όλο το μήκος με σημείωση."""
    m = Ifc()
    _vasiko(m)
    kontos = _kylindros(m, "IfcPipeSegment", "ΚΟΝΤΟΣ", (500, 1000, 2900), (540, 1000, 2900), 60)
    apo_kato = _kylindros(m, "IfcPipeSegment", "ΑΠΟ_ΚΑΤΩ", (200, 1800, 2790), (1200, 1800, 2790), 20)
    d = exagogi(m.grapse(tmp_path)).dedomena
    g = next(g for g in d["grammes"] if g["global_id"] == kontos.GlobalId)
    assert g["axonas_m"]["mikos"] == pytest.approx(0.04, abs=1e-3)
    assert g["axonas_m"]["diatomi"] == pytest.approx([0.12, 0.12], abs=2e-3)
    assert g["axonas_m"]["simeiosi"] is None
    k = next(g for g in d["grammes"] if g["global_id"] == apo_kato.GlobalId)
    assert k["axonas_m"]["mikos"] == pytest.approx(1.0, abs=1e-3)
    assert "δεν κόβει" in k["axonas_m"]["simeiosi"]


def test_elegxos_se_kommatia_idio_apotelesma(monkeypatch: pytest.MonkeyPatch) -> None:
    """Σοβαρό 4: διπλές διευθύνσεις ακμών ⇒ μία· ο έλεγχος σε μικρά κομμάτια δίνει ίδιο αποτέλεσμα με τον ολόκληρο."""
    from pagonis_bim.fotistika import xylotypos as xy

    def kylindros(a: tuple[float, ...], b: tuple[float, ...], r: float, n: int = 48) -> xy.Plegma:
        pa, pb = np.asarray(a), np.asarray(b)
        d = (pb - pa) / np.linalg.norm(pb - pa)
        e1 = np.cross(d, [0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0.0, 0.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        kyklos = [r * (np.cos(u) * e1 + np.sin(u) * e2) for u in np.linspace(0, 2 * np.pi, n, endpoint=False)]
        v = np.array([k + q for k in (pa, pb) for q in kyklos])
        tri = [(i, (i + 1) % n, n + (i + 1) % n) for i in range(n)] + [(i, n + (i + 1) % n, n + i) for i in range(n)]
        return xy.Plegma(v, np.array(tri))

    loxos = kylindros((0.0, 0.0, 0.0), (1.0, 1.0, 0.2), 0.05)
    _, akmes = loxos.kateuthynseis
    assert len(akmes) <= 2 * 48 + 1  # οι 48 γενέτειρες είναι παράλληλες ⇒ μία διεύθυνση
    zevgi = [
        kylindros((0.5, 0.5, -0.5), (0.5, 0.5, 0.5), 0.05),  # τον κόβει
        kylindros((0.9, 0.1, -0.5), (0.9, 0.1, 0.5), 0.05),  # μόνο μέσα στο AABB
    ]
    olokliro = [xy._temnontai(loxos, z, 0.001) for z in zevgi]
    assert olokliro == [True, False]
    monkeypatch.setattr(xy, "_MEGISTA_STOIXEIA", 1)
    assert [xy._temnontai(loxos, z, 0.001) for z in zevgi] == olokliro


def _kekklimeno_kouti(m: Ifc, klasi: str, onoma: str, miso: tuple[float, ...], moires: float) -> Any:
    """Κουτί, κέντρο (1000, 1000, 2900), μισές διαστάσεις ``miso``, στραμμένο ``moires`` γύρω από τον X (mm)."""
    u = np.radians(moires)
    R = np.array([[1, 0, 0], [0, np.cos(u), -np.sin(u)], [0, np.sin(u), np.cos(u)]])
    gonies = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    simeia = [
        tuple(float(x) for x in np.array([1000.0, 1000.0, 2900.0]) + R @ (np.array([a, b, c]) * miso))
        for c in (-1, 1)
        for a, b in gonies
    ]
    el = m.stoixeio(klasi, onoma, None)
    cl = m.f.create_entity("IfcCartesianPointList3D", CoordList=simeia)
    fs = m.f.create_entity(
        "IfcTriangulatedFaceSet", Coordinates=cl, Closed=True, CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in _TRI]
    )
    sr = m.f.create_entity(
        "IfcShapeRepresentation",
        ContextOfItems=m.soma,
        RepresentationIdentifier="Body",
        RepresentationType="Tessellation",
        Items=[fs],
    )
    el.Representation = m.f.create_entity("IfcProductDefinitionShape", Representations=[sr])
    return el


def test_dieleysi_kathetos_tis_plakas(tmp_path: Path) -> None:
    """Μικρό 1: η γωνία και η κάλυψη μετρώνται ως προς την κάθετο της πλάκας, όχι τον Z του κόσμου."""
    m = Ifc()
    _kekklimeno_kouti(m, "IfcSlab", "ΚΕΚΛΙΜΕΝΗ", (1000, 1000, 100), 20.0)
    u = np.radians(20.0)
    n = np.array([0.0, -np.sin(u), np.cos(u)])
    kentro = np.array([1000.0, 1000.0, 2900.0])
    kathetos = _kylindros(m, "IfcPipeSegment", "ΚΑΘΕΤΟΣ_ΠΛΑΚΑΣ", *(tuple(kentro + s * 300 * n) for s in (-1, 1)), 20)
    katakoryfos = _kylindros(m, "IfcPipeSegment", "ΚΑΤΑΚΟΡΥΦΟΣ_ΚΟΣΜΟΥ", (1300, 1000, 2400), (1300, 1000, 3400), 20)
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert [x["global_id"] for x in d["dieleuseis"]] == [kathetos.GlobalId]
    assert [g["global_id"] for g in d["grammes"] if g["eidos"] == "solinas"] == [katakoryfos.GlobalId]


def test_axonas_isews_idiotimes(tmp_path: Path) -> None:
    """Μικρό 2: κύλινδρος με L = r·√2 (ίσες ιδιοτιμές PCA) ⇒ ο άξονας βγαίνει από τις έδρες / ακμές, σταθερά."""
    m = Ifc()
    _vasiko(m)
    r = 60.0
    d = np.array([1.0, 1.0, 0.0]) / np.sqrt(2)
    kentro = np.array([700.0, 700.0, 2900.0])
    L = r * np.sqrt(2)
    kyl = _kylindros(m, "IfcPipeSegment", "ΙΣΟΣ", tuple(kentro - d * L / 2), tuple(kentro + d * L / 2), r)
    g = next(g for g in exagogi(m.grapse(tmp_path)).dedomena["grammes"] if g["global_id"] == kyl.GlobalId)
    ax = g["axonas_m"]
    assert np.subtract(ax["telos"], ax["arxi"]) == pytest.approx(d * L / 1000, abs=2e-3)
    assert ax["diatomi"] == pytest.approx([2 * r / 1000, 2 * r / 1000], abs=2e-3)


def test_sygkrousi_metra_mia_fora(tmp_path: Path) -> None:
    """Μικρό 3: σωλήνας σε δύο πλάκες που κόβει ένα δοκάρι ⇒ δύο γραμμές, αλλά μία σύγκρουση στη σύνοψη."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_1", PLAKA)
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ_2", (2000, 0, 2800, 4000, 2000, 3000))
    diplos = m.stoixeio("IfcCableCarrierSegment", "ΔΙΠΛΟΣ", (1000, 1000, 2820, 3000, 1020, 2840))
    m.stoixeio("IfcBeam", "Δ", (1400, 0, 2500, 1600, 2000, 3000))
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert [g["katastasi"] for g in d["grammes"] if g["global_id"] == diplos.GlobalId] == ["sygkrousi_dokari"] * 2
    assert d["synopsi"]["sygkrouseis"] == 1


def test_kanonika_stroggyleysi_prin_to_prosimo() -> None:
    """Μικρό 4: διευθύνσεις που διαφέρουν μόνο σε θόρυβο κάτω από την ανοχή ⇒ μία (πρόσημο μετά τη στρογγύλευση)."""
    from pagonis_bim.fotistika.xylotypos import _kanonika

    x = np.array([[4e-7, 1.0, 0.0], [-4e-7, 1.0, 0.0], [0.0, -1.0, 0.0]])
    assert _kanonika(x).tolist() == [[0.0, 1.0, 0.0]]


def test_fardy_xitonio_einai_dieleysi(tmp_path: Path) -> None:
    """#383-2: κοντό φαρδύ χιτώνιο (300×300, ύψος 220, σε πλάκα 200) ⇒ διέλευση: αρκεί να υπάρχει άξονας εξώθησης
    κοντά στην κάθετο της πλάκας, όχι μόνο ο μακρύτερος (εδώ ο μακρύτερος είναι οριζόντιος)."""
    m = Ifc()
    _vasiko(m)
    xitonio = m.stoixeio("IfcPipeSegment", "ΧΙΤΩΝΙΟ", (850, 850, 2790, 1150, 1150, 3010))
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert xitonio.GlobalId in [x["global_id"] for x in d["dieleuseis"]]
    assert xitonio.GlobalId not in [g["global_id"] for g in d["grammes"]]


def test_steni_plaka_kathetos(tmp_path: Path) -> None:
    """#383-2: πλάκα στενότερη από το πάχος της (150 πλάτος, 200 πάχος) ⇒ κάθετος κοντά στον Z, όχι οριζόντια."""
    m = Ifc()
    m.stoixeio("IfcSlab", "ΣΤΕΝΗ", (0, 0, 2800, 2000, 150, 3000))
    solinas = _kylindros(m, "IfcPipeSegment", "ΚΑΤΑΚΟΡΥΦΟΣ", (1000, 75, 2700), (1000, 75, 3100), 30)
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert [x["global_id"] for x in d["dieleuseis"]] == [solinas.GlobalId]


def test_oriziontia_sxara_psiloteri_apo_plaka(tmp_path: Path) -> None:
    """Οριζόντια ορθογωνική σχάρα / κανάλι ψηλότερο από το πάχος της πλάκας (1000×100, ύψος 300, πλάκα 200): κόβει όλο
    το πάχος και ο κατακόρυφος άξονάς της είναι άξονας εξώθησης ⇒ μετρά ως διέλευση (θέλει σχισμή στην πλάκα σε όλο
    το μήκος). Καταγραφή της συμπεριφοράς, όπως γράφεται στα docs· οριζόντιος κύλινδρος δεν είναι διέλευση."""
    m = Ifc()
    _vasiko(m)
    sxara = m.stoixeio("IfcCableCarrierSegment", "ΣΧΑΡΑ", (500, 950, 2750, 1500, 1050, 3050))
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert sxara.GlobalId in [x["global_id"] for x in d["dieleuseis"]]
    assert sxara.GlobalId not in [g["global_id"] for g in d["grammes"]]
