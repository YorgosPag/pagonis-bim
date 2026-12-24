"""ΦΩΤ-ΧΩΝ-01 (#106) βήμα 6: πίνακας ξυλοτύπου — ΕΝΣΩΜΑΤΩΜΕΝΑ (Κ-064, NK_PLAN 91) σε συνθετικό IFC."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest

from pagonis_bim.fotistika.xylotypos import ARXEIO, ARXEIO_CSV, exagogi, grapse
from test_xoneuta import IP_IK, OPI, PLAKA, REC, SPOT, Ifc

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


def test_xoris_ensomatomena_kenos_pinakas(tmp_path: Path) -> None:
    m = Ifc()
    m.stoixeio("IfcSlab", "ΠΛΑΚΑ", PLAKA)
    d = exagogi(m.grapse(tmp_path)).dedomena
    assert d["grammes"] == []
    assert d["synopsi"]["grammes"] == 0


def test_entoli_xylotypos(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import main

    ifc, _ = _montelo(tmp_path)
    exodos = tmp_path / "out"
    assert main(["xylotypos-ensomatomena", str(ifc), str(exodos)]) == 1  # 1 σύγκρουση + 1 λείπει
    assert "γραμμές 4 · συγκρούσεις 1 · λείπουν 1" in capsys.readouterr().out
    assert main(["xylotypos-ensomatomena", str(ifc), str(exodos)]) == 2
    assert "υπάρχει ήδη" in capsys.readouterr().err
