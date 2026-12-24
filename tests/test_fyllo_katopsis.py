"""Φύλλο σχεδίου κάτοψης 1:100 κατά ISO 128 από το IFC (ΣΧΕΔ-01, #247)."""

from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.cli import main
from pagonis_bim.fyllo import (
    ARXEIO_ANAFORAS,
    SEIRA_ISO_128,
    XARTIA,
    Parametroi,
    Pinakida,
    dialexe_xarti,
    exagage,
    onoma_fyllou,
    pachos,
)
from pagonis_bim.katopseis.ifc import diavase
from test_katopseis import _senario

NS = "{http://www.w3.org/2000/svg}"


@pytest.fixture(scope="module")
def montelo(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Any]:
    ifc = _senario(tmp_path_factory.mktemp("fyllo") / "s")
    return ifc, diavase(ifc, nimata=1)


def test_fyllo_1_100(montelo: tuple[Path, Any], tmp_path: Path) -> None:
    ifc, m = montelo
    pin = Pinakida(ergo="Συνθετικό έργο", anatheorisi="B", imerominia="24/12/2026")
    ap = exagage(ifc, tmp_path / "f", "00", pinakida=pin, montelo=m)
    # κουτί 10 × 9,5 m (με τον εξώστη) στο 1:100 = 100 × 95 mm: χωρά σε A4 πάνω από την πινακίδα
    assert ap.svg.name == "A-FP00_m_1-100_A4.svg"
    riza = ET.parse(ap.svg).getroot()
    assert riza.get("width") == "297mm" and riza.get("height") == "210mm"
    assert riza.get("viewBox") == "0 0 297 210"
    keimena = " ".join(t.text or "" for t in riza.iter(f"{NS}text"))
    for k in ("ΚΑΤΟΨΗ ΟΡΟΦΟΥ 00", "Κλίμακα 1:100", "A4", "Αναθ. B", "24/12/2026", "Συνθετικό έργο", m.sha256[:16]):
        assert k in keimena
    assert "Σαλόνι 00" in keimena  # όνομα χώρου από το IFC
    # όλα τα πάχη γραμμής στη σειρά ISO 128-20
    pachi = {float(e.get("stroke-width", "0")) for e in riza.iter() if e.get("stroke-width")}
    assert pachi and all(any(abs(p - s) < 1e-9 for s in SEIRA_ISO_128) for p in pachi)
    assert {0.35, 0.18, 0.7} <= pachi  # τομή, λεπτές, πλαίσιο
    # τομή τοίχων με γέμισμα, διακεκομμένες στο A-FLOR-OVHD, τόξο πόρτας
    klaseis = {e.get("class") for e in riza.iter() if e.get("class")}
    assert {"A-WALL-PATT", "S-COLS-PATT", "A-DOOR", "A-FLOR-OVHD"} <= klaseis
    assert any(e.get("stroke-dasharray") for e in riza.iter() if e.get("class") == "A-FLOR-OVHD")
    assert any(re.search(r" A[\d.]+,[\d.]+ 0 0 0 ", e.get("d", "")) for e in riza.iter(f"{NS}path"))
    # το σχέδιο μένει μέσα στο πλαίσιο και πάνω από την πινακίδα
    sx = riza.find(f"{NS}g[@id='sxedio']")
    assert sx is not None
    simeia = [p.split(",") for e in sx for p in e.get("points", "").split()]
    xs, ys = [float(a) for a, _ in simeia], [float(b) for _, b in simeia]
    assert xs and min(xs) >= 20 and max(xs) <= 287
    assert min(ys) >= 10 and max(ys) <= 200 - 40
    # αναφορά
    an = json.loads((tmp_path / "f" / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    assert an["ifc"]["sha256"] == m.sha256
    assert an["fyllo"]["sha256"] == hashlib.sha256(ap.svg.read_bytes()).hexdigest()
    assert an["klimaka"] == "1:100" and an["xarti"] == "A4" and an["orofos"] == "00"
    assert an["elegxoi"]["megethos_ok"] and an["parametroi"]["megisto_mb"] == 30.0
    assert "klimaka" in an["piges"] and "χωρίς πηγή" in an["piges"]["xromata"]


def test_xarti_kai_klimaka(montelo: tuple[Path, Any], tmp_path: Path) -> None:
    ifc, m = montelo
    # 1:50 → 200 × 190 mm: δεν χωρά σε A4 πάνω από την πινακίδα, πάει σε A3 (διαθέσιμο 217 mm ύψος)
    ap = exagage(ifc, tmp_path / "a", "01", Parametroi(klimaka=50), montelo=m)
    assert ap.anafora["xarti"] == "A3" and ap.svg.name == "A-FP01_m_1-50_A3.svg"
    # 1:20 → 500 × 475 mm: A1
    ap = exagage(ifc, tmp_path / "a2", "01", Parametroi(klimaka=20), montelo=m)
    assert ap.anafora["xarti"] == "A1"
    # ζητούμενο χαρτί που χωρά
    ap = exagage(ifc, tmp_path / "b", "RF", Parametroi(xarti="A3"), montelo=m)
    assert ap.anafora["xarti"] == "A3" and ap.svg.name == "A-FP-RF_m_1-100_A3.svg"
    with pytest.raises(ValueError, match="δεν χωρά A4"):
        exagage(ifc, tmp_path / "c", "00", Parametroi(klimaka=20, xarti="A4"), montelo=m)
    with pytest.raises(ValueError, match="ούτε σε A0"):
        dialexe_xarti(2000, 2000, Parametroi())
    assert dialexe_xarti(1, 1, Parametroi()) == "A4"
    assert set(XARTIA) == {"A4", "A3", "A2", "A1", "A0"}


def test_sfalmata(montelo: tuple[Path, Any], tmp_path: Path) -> None:
    ifc, m = montelo
    with pytest.raises(ValueError, match="δεν υπάρχει όροφος"):
        exagage(ifc, tmp_path / "x", "99", montelo=m)
    exagage(ifc, tmp_path / "y", "00", montelo=m)
    with pytest.raises(ValueError, match="--force"):
        exagage(ifc, tmp_path / "y", "00", montelo=m)
    exagage(ifc, tmp_path / "y", "00", montelo=m, force=True)
    with pytest.raises(ValueError, match="MB"):
        exagage(ifc, tmp_path / "z", "00", Parametroi(megisto_mb=0.001), montelo=m)
    for kako in (
        {"klimaka": 0},
        {"xarti": "B4"},
        {"perithorio": -1},
        {"ypsos_titlou": 0},
        {"megisto_mb": 0},
        {"pachos_plaisiou": 0.6},
        {"pachi": {"A-WALL": 0.3}},
    ):
        with pytest.raises(ValueError):
            Parametroi(**kako)
    assert pachos("A-WALL", Parametroi()) == 0.35
    assert pachos("A-WALL", Parametroi(pachi={"A-WALL": 0.5})) == 0.5
    assert pachos("AGNOSTI", Parametroi()) == 0.18
    with pytest.raises(ValueError, match="λατινικά"):
        onoma_fyllou("A-FP-Δώμα_m.dxf", 100, "A4")


def test_entoli(montelo: tuple[Path, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = montelo[0]
    ex = tmp_path / "ex"
    args = ["fyllo-katopsis", str(ifc), str(ex), "--orofos", "00", "--nimata", "1"]
    assert main([*args, "--ergo", "Δοκιμή", "--imerominia", "24/12/2026"]) == 0
    out = capsys.readouterr().out
    assert "A-FP00_m_1-100_A4.svg" in out and "1:100" in out
    assert main(args) == 2
    assert "--force" in capsys.readouterr().err
    assert main([*args, "--force", "--xarti", "A3", "--klimaka", "100", "--ypsi", "1.10/1.70"]) == 0
    assert (ex / "A-FP00_m_1-100_A3.svg").is_file()
    # άρνηση: όροφος που λείπει, φάκελος public, μέσα σε git, έξοδος = αρχείο, IFC που λείπει
    assert main(["fyllo-katopsis", str(ifc), str(tmp_path / "e"), "--orofos", "99", "--nimata", "1"]) == 2
    assert main(["fyllo-katopsis", str(ifc), str(tmp_path / "public" / "x"), "--orofos", "00"]) == 2
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    assert main(["fyllo-katopsis", str(ifc), str(tmp_path / "repo" / "k"), "--orofos", "00"]) == 2
    assert main(["fyllo-katopsis", str(ifc), str(ifc), "--orofos", "00"]) == 2
    assert main(["fyllo-katopsis", str(tmp_path / "den.ifc"), str(tmp_path / "e"), "--orofos", "00"]) == 2
    err = capsys.readouterr().err
    assert "δεν υπάρχει όροφος" in err and "public" in err and "git" in err
