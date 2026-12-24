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
    tmimata_klimakas,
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
    # κουτί 10 × 9,5 m (με τον εξώστη) στο 1:100 = 100 × 95 mm: χωρά σε A4, όρθιο κατά ISO 5457
    assert ap.svg.name == "A-FP00_m_1-100_A4.svg"
    riza = ET.parse(ap.svg).getroot()
    assert riza.get("width") == "210mm" and riza.get("height") == "297mm"
    assert riza.get("viewBox") == "0 0 210 297"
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
    assert xs and min(xs) >= 20 and max(xs) <= 200
    # η πινακίδα πιάνει όλο το πλάτος του όρθιου A4: η γραφική κλίμακα πάει από πάνω της, και το σχέδιο πάνω από αυτήν
    assert min(ys) >= 10 and max(ys) <= 287 - 40 - 8
    _klimaka_ektos_pinakidas(riza)
    # αναφορά
    an = json.loads((tmp_path / "f" / ARXEIO_ANAFORAS).read_text(encoding="utf-8"))
    assert an["ifc"]["sha256"] == m.sha256
    assert an["fyllo"]["sha256"] == hashlib.sha256(ap.svg.read_bytes()).hexdigest()
    assert an["klimaka"] == "1:100" and an["xarti"] == "A4" and an["orofos"] == "00"
    assert an["prosanatolismos"] == "orthios"
    assert an["grafiki_klimaka"] == {"tmimata": 5, "tmima_m": 1.0, "mikos_mm": 50.0, "thesi": "pano_apo_pinakida"}
    assert an["elegxoi"]["megethos_ok"] and an["parametroi"]["megisto_mb"] == 30.0
    assert "klimaka" in an["piges"] and "χωρίς πηγή" in an["piges"]["xromata"]


def _klimaka_ektos_pinakidas(riza: ET.Element) -> None:
    """Η γραφική κλίμακα (ράβδοι και αριθμοί) δεν πέφτει πάνω στην πινακίδα ούτε βγαίνει από το πλαίσιο."""
    pin = riza.find(f"{NS}g[@id='pinakida']/{NS}rect")
    kl = riza.find(f"{NS}g[@id='klimaka']")
    plaisio = riza.find(f"{NS}rect[@id='plaisio']")
    assert pin is not None and kl is not None and plaisio is not None
    tx0, ty0 = float(pin.get("x", "0")), float(pin.get("y", "0"))
    px1 = float(plaisio.get("x", "0")) + float(plaisio.get("width", "0"))
    for e in kl:
        x, y = float(e.get("x", "0")), float(e.get("y", "0"))
        x1 = x + float(e.get("width", "0")) + (2 * float(e.get("font-size", "0")) if e.tag == f"{NS}text" else 0)
        assert x1 <= px1, "η κλίμακα βγαίνει από το πλαίσιο"
        assert x1 <= tx0 or y <= ty0, "η κλίμακα πέφτει πάνω στην πινακίδα"


def test_xarti_kai_klimaka(montelo: tuple[Path, Any], tmp_path: Path) -> None:
    ifc, m = montelo
    # 1:50 → 200 × 190 mm: δεν χωρά σε A4 (όρθιο, 160 mm πλάτος), πάει σε A3 οριζόντιο (διαθέσιμο 217 mm ύψος)
    ap = exagage(ifc, tmp_path / "a", "01", Parametroi(klimaka=50), montelo=m)
    assert ap.anafora["xarti"] == "A3" and ap.svg.name == "A-FP01_m_1-50_A3.svg"
    assert ap.anafora["prosanatolismos"] == "orizontios"
    assert ap.anafora["grafiki_klimaka"]["thesi"] == "dipla_stin_pinakida"
    assert ap.anafora["grafiki_klimaka"]["mikos_mm"] == 100.0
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


def test_prosanatolismos_kai_grafiki_klimaka(montelo: tuple[Path, Any], tmp_path: Path) -> None:
    """#405: A4 οριζόντιο κατ' επιλογή· η γραφική κλίμακα προσαρμόζεται και δεν πέφτει πάνω στην πινακίδα."""
    ifc, m = montelo
    # A4 οριζόντιο 1:100: 87 − 20 = 67 mm δίπλα στην πινακίδα, χωρούν και τα 5 τμήματα του 1 m (50 mm)
    ap = exagage(ifc, tmp_path / "a", "00", Parametroi(prosanatolismos="orizontios"), montelo=m)
    riza = ET.parse(ap.svg).getroot()
    assert riza.get("width") == "297mm" and ap.anafora["prosanatolismos"] == "orizontios"
    assert ap.anafora["grafiki_klimaka"]["thesi"] == "dipla_stin_pinakida"
    _klimaka_ektos_pinakidas(riza)
    # το εύρημα του ελέγχου: 5 m στο 1:50 = 100 mm δεν χωρούν δίπλα στην πινακίδα του A4 → λιγότερα τμήματα
    par = Parametroi(klimaka=50, xarti="A4", prosanatolismos="orizontios")
    assert tmimata_klimakas(67.0, par) == (3, 1.0)  # 3 × 20 mm + χώρος για το «m»
    # όρθια όλα: ακόμη και το A3 όρθιο (297 πλάτος) αφήνει 77 mm δίπλα στην πινακίδα
    ap = exagage(ifc, tmp_path / "b", "01", Parametroi(klimaka=50, prosanatolismos="orthios"), montelo=m)
    riza = ET.parse(ap.svg).getroot()
    assert ap.anafora["prosanatolismos"] == "orthios" and float(riza.get("height", "0")[:-2]) > 297
    _klimaka_ektos_pinakidas(riza)
    # στενός χώρος → μικρότερο τμήμα της σειράς 1-2-5· κανένας χώρος → σφάλμα
    assert tmimata_klimakas(60.0, Parametroi(klimaka=20)) == (2, 0.5)
    assert tmimata_klimakas(30.0, Parametroi(klimaka=20)) == (2, 0.2)
    assert tmimata_klimakas(30.0, Parametroi(klimaka=100, tmimata_klimakas=1)) == (1, 1.0)
    with pytest.raises(ValueError, match="δεν χωρά"):
        tmimata_klimakas(1.0, Parametroi())


def test_xaraktires_elegxou(montelo: tuple[Path, Any], tmp_path: Path) -> None:
    """#405: χαρακτήρες ελέγχου (\\x01…) σε κείμενα δεν δίνουν μη έγκυρο XML."""
    ifc, m = montelo
    pin = Pinakida(ergo="Έργο\x01\x08 <Α&Β>\x7f", anatheorisi="Γ\x0b", imerominia="\x1f24/12")
    ap = exagage(ifc, tmp_path / "a", "00", pinakida=pin, montelo=m)
    riza = ET.parse(ap.svg).getroot()  # θα σκόνταφτε σε μη έγκυρο XML
    keimena = " ".join(t.text or "" for t in riza.iter(f"{NS}text"))
    assert "Έργο <Α&Β>" in keimena and "Αναθ. Γ" in keimena and "24/12" in keimena
    assert "\x01" not in ap.svg.read_text(encoding="utf-8")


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
        {"prosanatolismos": "plagios"},
        {"ypsos_klimakas": 0},
        {"apostasi_klimakas": -1},
        {"logos_mikrou_keimenou": 1.5},
        {"diairesi_pinakidas": 1.0},
        {"pachos_klimakas": 0.2},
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
    assert main([*args, "--force", "--prosanatolismos", "orizontios"]) == 0
    assert "A4 orizontios" in capsys.readouterr().out
    # άρνηση: όροφος που λείπει, φάκελος public, μέσα σε git, έξοδος = αρχείο, IFC που λείπει
    assert main(["fyllo-katopsis", str(ifc), str(tmp_path / "e"), "--orofos", "99", "--nimata", "1"]) == 2
    assert main(["fyllo-katopsis", str(ifc), str(tmp_path / "public" / "x"), "--orofos", "00"]) == 2
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    assert main(["fyllo-katopsis", str(ifc), str(tmp_path / "repo" / "k"), "--orofos", "00"]) == 2
    assert main(["fyllo-katopsis", str(ifc), str(ifc), "--orofos", "00"]) == 2
    assert main(["fyllo-katopsis", str(tmp_path / "den.ifc"), str(tmp_path / "e"), "--orofos", "00"]) == 2
    err = capsys.readouterr().err
    assert "δεν υπάρχει όροφος" in err and "public" in err and "git" in err
