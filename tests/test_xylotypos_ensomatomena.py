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
