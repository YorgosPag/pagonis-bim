"""ΜΕΛ-ΘΕΜ-BCF (#450): θέματα της σελίδας μελέτης από / προς BCF 3.0 (μόνο συνθετικά IFC / BCF στο tmp_path)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pagonis_bim.cli import main
from pagonis_bim.entoles_koina import bcf
from pagonis_bim.meleti import themata as thm
from pagonis_bim.meleti.paragogi import Plaisio, ektelese, parametroi
from test_meleti_akiniton import AK, ALLAGES, GEITONAS, Z, _montelo

HM = "01/01/2026"
PL = Plaisio(ALLAGES["plaisio"])


@pytest.fixture(scope="module")
def ifc(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _montelo().grapse(tmp_path_factory.mktemp("ifc") / "synthetiko.ifc")


def _guid(ifc: Path, onoma: str) -> str:
    import ifcopenshell

    f = ifcopenshell.open(str(ifc))
    return str(next(e for e in f.by_type("IfcProduct") if e.Name == onoma).GlobalId)


def _thema(n: int, titlos: str, katastasi: str = "Open", **kw: Any) -> bcf.NeoThema:
    return bcf.NeoThema(
        guid=f"00000000-0000-4000-8000-{n:012d}",
        titlos=titlos,
        tipos="Issue",
        katastasi=katastasi,
        perigrafi=kw.pop("perigrafi", ""),
        guids_stoixeion=kw.pop("guids", []),
        **kw,
    )


def _bcf(p: Path, themata: list[bcf.NeoThema]) -> Path:
    return bcf.neo_arxeio(p, themata, "tests")


def _trexe(ifc: Path, exodos: Path, arxeio: Path | None) -> tuple[dict[str, Any], dict[str, Any]]:
    ap = ektelese(ifc, exodos, par=parametroi(ALLAGES), akinita=[AK], hmeromhnia=HM, nimata=1, bcf_thematon=arxeio)
    return json.loads((exodos / f"{AK}.json").read_text("utf-8")), ap.anafora


def test_kouti_tomis_round_trip(tmp_path: Path) -> None:
    k = (1.0, 2.0, 6.5, 3.25, 4.0, 7.0)
    p = _bcf(tmp_path / "a.bcf", [_thema(1, "με κουτί", kouti=k), _thema(2, "χωρίς κουτί", guids=["0abc"])])
    th = {t.titlos: t for t in bcf.diavase(p)}
    assert th["με κουτί"].kouti == k
    assert th["χωρίς κουτί"].kouti is None and th["χωρίς κουτί"].guids_stoixeion == ["0abc"]


def test_voithitika() -> None:
    b = [100.0, 100.0, 200.0, 250.0, 50.0, 100.0]
    k = thm.se_kosmo(b, PL, Z)
    assert k == (1.0, 1.0, Z + 0.5, 2.0, 2.5, Z + 1.0)
    assert thm.se_selida(k, PL, Z) == b
    t = bcf.Thema(guid="g", titlos="Τίτλος", tipos="Issue", katastasi="Open", etiketes=[])
    assert thm.keimeno(t) == "Τίτλος"
    t.perigrafi = "λεπτομέρειες"
    assert thm.keimeno(t) == "Τίτλος · λεπτομέρειες"
    t.perigrafi = "Τίτλος πλήρης"
    assert thm.keimeno(t) == "Τίτλος πλήρης"
    kl = bcf.Thema(guid="h", titlos="x", tipos="Issue", katastasi="Closed", etiketes=[])
    assert thm.anoixta([t, kl], ["open", "Active"]) == [t]


def test_anoixto_kai_kleisto(ifc: Path, tmp_path: Path) -> None:
    k = (1.0, 1.0, Z + 0.5, 2.0, 2.0, Z + 1.0)
    p = _bcf(
        tmp_path / "b.bcf",
        [_thema(1, "Ανοιχτό", kouti=k, perigrafi="να ελεγχθεί"), _thema(2, "Κλειστό", "Closed", kouti=k)],
    )
    d, an = _trexe(ifc, tmp_path / "out", p)
    assert d["themata"] == [{"b": [100.0, 100.0, 200.0, 200.0, 50.0, 100.0], "t": "Ανοιχτό · να ελεγχθεί"}]
    tb = an["themata_bcf"]
    assert (tb["themata"], tb["anoixta"], tb["sti_selida"], tb["prosoxi"]) == (2, 1, 1, [])
    assert "Θέματα από BCF" in (tmp_path / "out" / "ANAFORA.md").read_text("utf-8")


def test_thesi_apo_stoixeia_kai_globalid_pou_leipei(ifc: Path, tmp_path: Path) -> None:
    dokos = _guid(ifc, "ΔΟΚΑΡΙ_1")  # (0, 2.9, Z+2.5) – (8, 3.1, Z+3)
    geitonas = _guid(ifc, "ΔΟΚΑΡΙ_ΓΕΙΤΟΝΑ")  # κέντρο στο ακίνητο του γείτονα
    p = _bcf(
        tmp_path / "c.bcf",
        [
            _thema(1, "Δοκός", guids=[dokos]),
            _thema(2, "Λείπει", guids=[dokos, "3xxxxxxxxxxxxxxxxxxxxx"]),
            _thema(3, "Μόνο ανύπαρκτο", guids=["3yyyyyyyyyyyyyyyyyyyyy"]),
            _thema(4, "Γείτονας", guids=[geitonas]),
        ],
    )
    d, an = _trexe(ifc, tmp_path / "out", p)
    b = [0.0, 290.0, 800.0, 310.0, 250.0, 300.0]
    assert d["themata"] == [{"b": b, "t": "Δοκός"}, {"b": b, "t": "Λείπει"}]
    prosoxes = [t for k, t in d["res"] if k == "ΠΡΟΣΟΧΗ" and "θέμα BCF" in t]
    assert len(prosoxes) == 1 and "3xxxxxxxxxxxxxxxxxxxxx" in prosoxes[0]
    tb = an["themata_bcf"]
    assert tb["ektos_akiniton"] == 1
    assert any("3yyyyyyyyyyyyyyyyyyyyy" in x for x in tb["prosoxi"])
    xoris, _ = _trexe(ifc, tmp_path / "xoris", None)
    assert d["summary"]["PROSOXH"] == xoris["summary"]["PROSOXH"] + 1


def test_xoris_epilogi_idia_exodos(ifc: Path, tmp_path: Path) -> None:
    d1, an1 = _trexe(ifc, tmp_path / "a", None)
    _, an2 = _trexe(ifc, tmp_path / "b", None)
    assert d1["themata"] == [] and "themata_bcf" not in an1
    assert (tmp_path / "a" / f"{AK}.json").read_bytes() == (tmp_path / "b" / f"{AK}.json").read_bytes()
    assert "Θέματα από BCF" not in (tmp_path / "a" / "ANAFORA.md").read_text("utf-8")
    assert an1["akinita"] == an2["akinita"]


def test_round_trip_selida_bcf_selida(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    themata = [
        {"b": [100.0, 100.0, 200.0, 200.0, 50.0, 100.0], "t": "Πρώτο"},
        {"b": [300.0, 100.0, 450.0, 380.0, 0.0, 275.0], "t": "Δεύτερο " + "μακρύ " * 60 + "τέλος"},
        {"b": [100.0, 100.0, 200.0, 200.0, 50.0, 100.0], "t": "Πρώτο"},  # διπλό: δεύτερο GUID
    ]
    selida = tmp_path / f"{AK}.json"
    selida.write_text(json.dumps({"arithmos": AK, "themata": themata}), "utf-8")
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    exodos = tmp_path / "nea.bcf"
    argv = ["themata-bcf", str(selida), str(exodos), "--z-orofou", str(Z), "--parametroi", str(par)]
    assert main(argv) == 0
    assert "3 θέματα" in capsys.readouterr().out
    assert len({t.guid for t in bcf.diavase(exodos)}) == 3
    d, _ = _trexe(ifc, tmp_path / "out", exodos)
    assert d["themata"] == sorted(themata, key=lambda x: (x["b"], x["t"]))
    # ίδια σελίδα → ίδια GUID· ποτέ πάνω σε υπάρχον αρχείο
    nea = thm.apo_selida({"arithmos": AK, "themata": themata}, PL, Z)
    assert [t.guid for t in nea] == [t.guid for t in thm.apo_selida({"arithmos": AK, "themata": themata}, PL, Z)]
    assert main(argv) == 2
    keni = tmp_path / "keni.json"
    keni.write_text(json.dumps({"arithmos": GEITONAS, "themata": []}), "utf-8")
    assert main(["themata-bcf", str(keni), str(tmp_path / "k.bcf"), "--z-orofou", "0"]) == 2
    assert "✗" in capsys.readouterr().err


def test_entoli_meleti_akiniton(ifc: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = _bcf(tmp_path / "e.bcf", [_thema(1, "Θέμα", kouti=(1.0, 1.0, Z + 0.5, 2.0, 2.0, Z + 1.0))])
    par = tmp_path / "par.json"
    par.write_text(json.dumps(ALLAGES), "utf-8")
    argv = ["meleti-akiniton", str(ifc), str(tmp_path / "out"), "--parametroi", str(par), "--akinito", AK]
    assert main([*argv, "--nimata", "1", "--bcf-thematon", str(p)]) == 0
    assert "θέματα BCF: 1 ανοιχτά από 1" in capsys.readouterr().out
    xalasmeno = tmp_path / "x.bcf"
    xalasmeno.write_text("όχι zip", "utf-8")
    assert main([*argv, "--nimata", "1", "--bcf-thematon", str(xalasmeno)]) == 2
