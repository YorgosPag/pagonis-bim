"""ΘΠ-01 φάση 1: εκτεθειμένη μόνωση (χωρίς τελική στρώση) και πίνακας εξωστών (συνθετικά IFC)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pagonis_bim.keluphos import Stoixeio
from pagonis_bim.keluphos.ektheti import einai_ylikon_monosis, elegxos, exagogi
from test_keluphos import Orismos, _tri, ftiaxe

EXOSTIS: Orismos = ("IfcSlab", "ΠΛΑΚΑ_ΕΞΩΣΤΗ_Α", [(0, 0, 3000, 4000, 2000, 3200)], "FLOOR", None, None, "C25/30")
PETROVAMVAKAS: Orismos = (
    "IfcCovering",
    "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΕΞΩΣΤΗ",
    [(0, 0, 2900, 4000, 2000, 3000)],
    "INSULATION",
    None,
    None,
    None,
)
TELIKI: Orismos = (
    "IfcCovering",
    "ΤΕΛΙΚΗ_ΣΤΡΩΣΗ_ΕΞΩΣΤΗ",
    [
        (-6, -6, 2894, 4006, 2006, 2900),  # οροφή εξώστη (soffit)
        (-6, -6, 2900, 0, 2006, 3000),
        (4000, -6, 2900, 4006, 2006, 3000),
        (0, -6, 2900, 4000, 0, 3000),
        (0, 2000, 2900, 4000, 2006, 3000),
    ],
    "CLADDING",
    None,
    None,
    "ΣΟΒΑΣ",
)


def test_gymnos_petrovamvakas_kato_apo_exosti(tmp_path: Path) -> None:
    d, _, md = exagogi(ftiaxe(tmp_path, [EXOSTIS, PETROVAMVAKAS]))
    assert d["synopsi"]["ektheti"] == 1
    e = d["evrimata"][0]
    assert e["onoma"] == "ΠΕΤΡΟΒΑΜΒΑΚΑΣ_ΕΞΩΣΤΗ"
    assert e["orofos"] == "ΠΙΛΟΤΗ"
    assert e["emvado_m2"] == pytest.approx(8.0 + 1.2, abs=0.05)  # κάτω όψη + τα 4 μέτωπα των 10 εκ.
    (x,) = d["exostes"]
    assert x["onoma"] == "ΠΛΑΚΑ_ΕΞΩΣΤΗ_Α"
    assert x["kato_m2"] == pytest.approx(8.0, abs=0.01)
    assert x["monosi_kato_m2"] == pytest.approx(8.0, abs=0.01)
    assert x["ektheti_monosi_m2"] == pytest.approx(8.0, abs=0.05)
    assert x["teliki_strosi"] is False
    assert "| ΟΧΙ |" in md.decode("utf-8")


def test_me_teliki_strosi_kanena_evrima(tmp_path: Path) -> None:
    d, periexomeno, md = exagogi(ftiaxe(tmp_path, [EXOSTIS, PETROVAMVAKAS, TELIKI]))
    assert d["evrimata"] == []
    (x,) = d["exostes"]
    assert x["monosi_kato_m2"] == pytest.approx(8.0, abs=0.01)
    assert x["ektheti_monosi_m2"] == 0
    assert x["teliki_strosi"] is True
    assert "Καμία εκτεθειμένη μόνωση." in md.decode("utf-8")
    assert json.loads(periexomeno) == d
    assert exagogi(tmp_path / "keluphos.ifc")[1] == periexomeno  # ίδιο IFC ⇒ ίδια bytes


def test_exostis_xoris_monosi() -> None:
    plaka = Stoixeio(kleidi="P", tri=_tri([(0, 0, 3000, 4000, 2000, 3200)]))
    evrimata, pinakas = elegxos([plaka], {"P"})
    assert evrimata == []
    assert pinakas == [{"global_id": "P", "kato_m2": 8.0, "monosi_kato_m2": 0.0, "ektheti_monosi_m2": 0.0}]


def test_armos_monoseon_den_einai_ektheti() -> None:
    """Δύο φύλλα μόνωσης κολλητά, μέσα σε σοβά: ο αρμός τους δεν είναι γυμνή όψη."""
    a = Stoixeio(kleidi="A", tri=_tri([(0, 0, 0, 1000, 1000, 100)]), monosi=True)
    b = Stoixeio(kleidi="B", tri=_tri([(1000, 0, 0, 2000, 1000, 100)]), monosi=True)
    sovas = Stoixeio(
        kleidi="S",
        tri=_tri(
            [
                (-6, -6, -6, 2006, 1006, 0),
                (-6, -6, 100, 2006, 1006, 106),
                (-6, -6, 0, 0, 1006, 100),
                (2000, -6, 0, 2006, 1006, 100),
                (0, -6, 0, 2000, 0, 100),
                (0, 1000, 0, 2000, 1006, 100),
            ]
        ),
    )
    assert elegxos([a, b, sovas], set())[0] == []
    evrimata, _ = elegxos([a, b], set())
    assert [e["global_id"] for e in evrimata] == ["A", "B"]
    assert sum(e["emvado_m2"] for e in evrimata) == pytest.approx(2 * 1.0 + 2 * 1.0 + 0.1 * 6, abs=0.05)


def test_entoli_grafei_anafores_kai_kodikos_exodou(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import kataskevi_parser

    ifc = ftiaxe(tmp_path, [EXOSTIS, PETROVAMVAKAS])
    exodos = tmp_path / "exodos"
    a = kataskevi_parser().parse_args(["ektheti-monosi", str(ifc), str(exodos), "--anatheorisi", "P99"])
    assert a.synartisi(a) == 1
    assert "THP-EKTHETI" in capsys.readouterr().out
    d = json.loads((exodos / "ektheti_monosi.json").read_text("utf-8"))
    assert d["pigi_ifc"]["anatheorisi"] == "P99"
    for onoma in ("ektheti_monosi.json", "ektheti_monosi.md"):
        h = (exodos / f"{onoma}.sha256").read_text("utf-8").split()
        assert h == [hashlib.sha256((exodos / onoma).read_bytes()).hexdigest(), onoma]
    assert (exodos / "ektheti_monosi.md").read_text("utf-8").startswith("# Εκτεθειμένη μόνωση")

    ftiaxe(tmp_path, [EXOSTIS, PETROVAMVAKAS, TELIKI])
    a = kataskevi_parser().parse_args(["ektheti-monosi", str(ifc), str(exodos)])
    assert a.synartisi(a) == 0


def test_entoli_arneitai_public_kai_elleipon_ifc(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from pagonis_bim.cli import kataskevi_parser

    ifc = ftiaxe(tmp_path, [EXOSTIS])
    a = kataskevi_parser().parse_args(["ektheti-monosi", str(ifc), str(tmp_path / "public" / "x")])
    assert a.synartisi(a) == 2
    a = kataskevi_parser().parse_args(["ektheti-monosi", str(tmp_path / "den.ifc"), str(tmp_path / "x")])
    assert a.synartisi(a) == 2
    assert "✗ ektheti-monosi" in capsys.readouterr().err


def test_teliki_strosi_etics_cladding_den_einai_monosi(tmp_path: Path) -> None:
    """Τελική στρώση με όνομα ETICS / υλικό «Σοβάς θερμοπρόσοψης»: ονομάζει το σύστημα, όχι γυμνή μόνωση."""
    etics: Orismos = (TELIKI[0], "ETICS_ΕΞΩΣΤΗ", TELIKI[2], "CLADDING", None, None, "Σοβάς θερμοπρόσοψης")
    d, _, _ = exagogi(ftiaxe(tmp_path, [EXOSTIS, PETROVAMVAKAS, etics]))
    assert d["synopsi"]["ektheti"] == 0
    assert d["synopsi"]["stoixeia_monosis"] == 1
    (x,) = d["exostes"]
    assert x["teliki_strosi"] is True


@pytest.mark.parametrize(
    ("klasi", "onoma", "typos", "yliko", "anamenetai"),
    [
        ("IfcCovering", "ΦΥΛΛΟ", "INSULATION", None, True),
        ("IfcCovering", "ΜΟΝΩΣΗ", "CLADDING", None, False),
        ("IfcCovering", "ΣΟΒΑΣ", "FINISH", "EPS", False),
        ("IfcBuildingElementProxy", "ETICS_1", None, None, False),
        ("IfcBuildingElementProxy", "ΘΕΡΜΟΠΡΟΣΟΨΗ_2", None, None, False),
        ("IfcBuildingElementProxy", "ΖΩΝΗ", None, "Ορυκτοβάμβακας", True),
        ("IfcBuildingElementProxy", "ΖΩΝΗ", None, "Stone wool 100", True),
        ("IfcBuildingElementProxy", "ΖΩΝΗ", None, "Mineral wool", True),
        ("IfcBuildingElementProxy", "ΖΩΝΗ", None, "Διογκωμένη πολυστερίνη", True),
        ("IfcBuildingElementProxy", "ΖΩΝΗ_XPS", None, None, True),
        ("IfcBuildingElementProxy", "STEPS", None, None, False),
        ("IfcBuildingElementProxy", "ΥΓΡΟΜΟΝΩΣΗ", None, None, False),
    ],
)
def test_einai_ylikon_monosis(
    tmp_path: Path, klasi: str, onoma: str, typos: str | None, yliko: str | None, anamenetai: bool
) -> None:
    import ifcopenshell

    f = ifcopenshell.open(str(ftiaxe(tmp_path, [(klasi, onoma, [(0, 0, 0, 10, 10, 10)], typos, None, None, yliko)])))
    (el,) = [e for e in f.by_type("IfcElement") if e.Name == onoma]
    assert einai_ylikon_monosis(el) is anamenetai
