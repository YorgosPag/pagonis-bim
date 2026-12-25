"""ΘΠ-01 βήμα 3 (#91): νεροσταλάκτης στην ελεύθερη κάτω ακμή εξωστών (συνθετικά IFC, μονάδες χιλιοστά)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pytest

from pagonis_bim.entoles import nerostalaktis as entoli
from pagonis_bim.keluphos import Stoixeio
from pagonis_bim.keluphos.nerostalaktis import elegxos, exagogi
from test_keluphos import Orismos, _tri, ftiaxe

# πλάκα ορόφου 0..4000 × 0..4000 και εξώστης που προεξέχει 1,5 m στο +y (4 m μέτωπο)
PLAKA: Orismos = ("IfcSlab", "ΠΛΑΚΑ_ΟΡΟΦΟΥ", [(0, 0, 3000, 4000, 4000, 3200)], "FLOOR", None, None, "C25/30")
EXOSTIS: Orismos = ("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ", [(0, 4000, 3000, 4000, 5500, 3200)], "FLOOR", None, None, "C25/30")
STALAGMOS: Orismos = (
    "IfcMember",
    "ΝΕΡΟΣΤΑΛΑΚΤΗΣ_ETICS",
    [
        (0, 5460, 2950, 4000, 5480, 3000),  # μπροστινή ακμή
        (0, 4000, 2950, 20, 5480, 3000),  # αριστερή
        (3980, 4000, 2950, 4000, 5480, 3000),  # δεξιά
    ],
    None,
    None,
    None,
    None,
)


def test_exostis_xoris_nerostalakti(tmp_path: Path) -> None:
    d, _, md = exagogi(ftiaxe(tmp_path, [PLAKA, EXOSTIS]))
    (x,) = d["exostes"]
    assert x["onoma"] == "ΠΛΑΚΑ_ΕΞΩΣΤΗ"
    assert x["orofos"] == "ΠΙΛΟΤΗ"
    assert x["akmi_eleftheri_m"] == pytest.approx(4.0 + 1.5 + 1.5, abs=0.01)  # όχι η ακμή προς την πλάκα
    assert x["nerostalaktis_m"] == 0
    assert x["nerostalaktis"] is False
    (e,) = d["evrimata"]
    assert e["kodikos"] == "THP-NEROSTALAKTIS"
    assert e["varytita"] == "proeidopoiisi"
    assert e["akalypto_m"] == pytest.approx(7.0, abs=0.01)
    assert "| ΟΧΙ |" in md.decode("utf-8")


def test_me_nerostalakti_kanena_evrima(tmp_path: Path) -> None:
    d, periexomeno, md = exagogi(ftiaxe(tmp_path, [PLAKA, EXOSTIS, STALAGMOS]), "P99")
    (x,) = d["exostes"]
    assert x["akmi_eleftheri_m"] == pytest.approx(7.0, abs=0.01)
    assert x["nerostalaktis_m"] == pytest.approx(7.0, abs=0.01)
    assert x["nerostalaktis"] is True
    assert d["evrimata"] == []
    assert d["synopsi"]["stoixeia_nerostalakti"] == 1
    assert d["pigi_ifc"]["anatheorisi"] == "P99"
    assert json.loads(periexomeno) == d
    assert exagogi(tmp_path / "keluphos.ifc", "P99")[1] == periexomeno  # ίδιο IFC ⇒ ίδια bytes
    assert "| ναι |" in md.decode("utf-8")


def test_merikos_nerostalaktis() -> None:
    """Νεροσταλάκτης μόνο στη μπροστινή ακμή: οι δύο πλευρές (3 m) μένουν ακάλυπτες."""
    plaka = Stoixeio(kleidi="P", tri=_tri([(0, 0, 3000, 4000, 1500, 3200)]))
    st = Stoixeio(kleidi="N", tri=_tri([(0, 1460, 2950, 4000, 1480, 3000)]))
    (x,) = elegxos([plaka], [plaka], [st]).values()
    assert x["akmi_eleftheri_m"] == pytest.approx(11.0, abs=0.01)  # ελεύθερη πλάκα: όλη η περίμετρος
    assert x["nerostalaktis_m"] == pytest.approx(4.0 + 0.1 + 0.1, abs=0.01)  # + ένα δείγμα ≤ 0,10 m ανά γωνία
    assert x["nerostalaktis"] is False


def test_toixos_apo_kato_den_einai_eleftheri() -> None:
    """Ακμή που πατά σε τοίχο στο ίδιο μέτωπο δεν θέλει νεροσταλάκτη."""
    plaka = Stoixeio(kleidi="P", tri=_tri([(0, 0, 3000, 4000, 1500, 3200)]))
    toixos = Stoixeio(kleidi="T", tri=_tri([(0, 1300, 0, 4000, 1500, 3000)]))
    (x,) = elegxos([plaka], [plaka, toixos], []).values()
    # και 0,2 m ανά πλευρά πάνω στον τοίχο
    assert x["akmi_eleftheri_m"] == pytest.approx(11.0 - 4.0 - 0.2 - 0.2, abs=0.01)


def test_entoli_grafei_kai_kodikoi(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ifc = ftiaxe(tmp_path, [PLAKA, EXOSTIS])
    exodos = tmp_path / "exodos"
    a = argparse.Namespace(ifc=str(ifc), exodos=str(exodos), anatheorisi=None)
    assert entoli.trexe(a) == 1
    assert "THP-NEROSTALAKTIS" in capsys.readouterr().out
    js = (exodos / "nerostalaktis.json").read_bytes()
    assert (exodos / "nerostalaktis.json.sha256").read_text(encoding="utf-8").startswith(hashlib.sha256(js).hexdigest())
    assert entoli.trexe(argparse.Namespace(ifc=str(tmp_path / "den.ifc"), exodos=str(exodos), anatheorisi=None)) == 2
