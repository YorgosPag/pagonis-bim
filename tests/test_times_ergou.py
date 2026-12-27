"""ΚΑΘΟΛ-01 / ADR-0015: κάθε script δουλεύει σε όλα τα έργα, άρα κανένα αρχείο του `src/` δεν έχει τιμές ενός έργου.

Όλα τα στοιχεία εδώ είναι φανταστικά. Τα υπάρχοντα ευρήματα είναι στο ``PALIA``, με αρχείο, μορφή και πλήθος, ποτέ με
την τιμή.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import times_ergou as te

RIZA = Path(__file__).resolve().parents[1]

_PARADEIGMA = "κωδικός ακινήτου ως παράδειγμα ή πηγή σε σχόλιο"
# Ό,τι υπήρχε πριν από τον κανόνα: αρχείο → (πλήθος γραμμών ανά μορφή, λόγος). Μόνο μικραίνει.
PALIA: dict[str, tuple[dict[str, int], str]] = {
    "blender/runner.py": ({"diadromi": 1}, "προεπιλογή θέσης του Blender· αλλάζει με PAGONIS_BLENDER"),
    "cli.py": ({"diadromi": 1}, "προεπιλογή του --riza, κοινή για όλα τα έργα"),
    "entoles_afto/parametroi.json": ({"ergo": 1}, "τιμή: έργο ως προεπιλογή, να έρχεται από τις ρυθμίσεις του έργου"),
    "meleti/kanones_domation.json": ({"akinito": 5}, _PARADEIGMA),
    "meleti/kleidi.py": ({"akinito": 1}, _PARADEIGMA),
    "meleti/paragogi.py": ({"akinito": 4}, _PARADEIGMA),
    "meleti/parametroi_meletis.json": (
        {"akinito": 6, "syntetagmenes": 2},
        "τιμή: αρχή σελίδας και οικοδομική γραμμή ενός ακινήτου, να έρχονται από τις ρυθμίσεις του έργου",
    ),
    "meleti/sxhmata/meleti_kleidi.schema.json": ({"akinito": 1}, _PARADEIGMA),
    "meleti/sxhmata/meleti_selida.schema.json": ({"akinito": 1}, _PARADEIGMA),
    "meleti/symvola.py": ({"akinito": 1}, _PARADEIGMA),
    "meleti/topothetisi.py": ({"akinito": 1}, _PARADEIGMA),
    "tomi/piso.py": ({"globalid": 1}, "σταθερό GlobalId του δικού μας σχεδίου στη μνήμη, όχι στοιχείο έργου"),
}
ANOTATO_PALION = 26

GID = "2Vb7$" + "kQ_x9" + "ZrT4m" + "Lw0Ys" + "8c"  # τυχαίο, χωρίς σειρά: έτσι μοιάζει το πραγματικό


@pytest.mark.parametrize(
    ("keimeno", "morfi"),
    [
        (r'P = Path(r"D:\ERGA\vounaki\montelo.ifc")', "diadromi"),
        ('P = "D:/ERGA/montelo.ifc"', "diadromi"),
        (r'P = r"\\diakomistis\erga\a.dxf"', "diadromi"),
        ('P = "\\\\\\\\diakomistis\\\\erga"', "diadromi"),
        ('P = "/home/maria/erga"', "diadromi"),
        ('ERGO = "vounaki"', "ergo"),
        ('KODIKOS_ERGOU: str = "V-2031"', "ergo"),
        ("pagonis-bim roi --ergo VOUNAKI", "ergo"),
        ('"trofodotis_ergo": {\n  "timi": "vounaki"', "ergo"),
        ('AKINITO = "Q-DI-9.99"', "akinito"),
        ("GONIA = (12.35, -4.80)", "syntetagmenes"),
        ("PLATEIA = box(12.35, 4.80, 15.2, 9.1)", "syntetagmenes"),
        ("P = [\n  -12.35,\n  4.80,\n]", "syntetagmenes"),
        ("SHMEIO_MM = (12350, 4800)", "syntetagmenes"),
        ("EGSA = (412345.6, 4512345.6)", "syntetagmenes"),
        ('{"x0": -12.345}', "syntetagmenes"),
        ("tz = 17.45", "syntetagmenes"),
        ("lat = 38.1234", "syntetagmenes"),
        (f'TOIXOS = "{GID}"', "globalid"),
    ],
)
def test_piani_kathe_morfi(keimeno, morfi):
    assert {e.morfi for e in te.vres({"a.py": keimeno})} == {morfi}


@pytest.mark.parametrize(
    "keimeno",
    [
        'URL = "https://example.com/a/b"',
        r're.compile(r"\d\d:\d\d")',
        r'"motivo": "A-FP(\\d\\d)_.*\\.dxf"',
        'ap.add_argument("--ergo", required=True, help="όνομα φακέλου")',
        "roi --ergo <ΕΡΓΟ> [--riza <φάκελος έργων>]",
        'ergo: str = "Έργο"',
        'ergo = "ERGO_1"',
        '"trofodotis_firebase_ergo": {"timi": "mia-selida"}',
        "ergo = str(par['ergo'])",
        "A3 = (420.0, 297.0)",
        "PATIMA_M = (0.10, 0.60)",
        "ANOIGMA_M = (0.30, 3.50)",
        "THALAMOS_MM = [1600, 1400]",
        "KATHETH = (0.0, 0.0, 1.0)",
        "XROMA = (255, 128, 64)",
        "x0 = 0.25",
        "platos = 12.35",
        "EN 12464-2, ΦΕΚ Β΄ 3985/2023, άρθρο 11",
        'GID_TEST = "0aBcDeFgH1234567890123"',
        "PALETA = '0123456789abcdefABCDEF'",
    ],
)
def test_den_piani_diastaseis_protypa_kai_parametrous(keimeno):
    assert te.vres({"a.py": keimeno}) == []


def test_grammi_kai_kamia_timi_sto_minima(tmp_path, capsys):
    (tmp_path / "a.py").write_text('"""ok"""\nERGO = "vounaki"\n', encoding="utf-8")
    (tmp_path / "b.py").write_text("# όπως στο Βουνάκι\n", encoding="utf-8")
    assert te.main([str(tmp_path)]) == 1
    exodos = capsys.readouterr().out
    assert exodos.splitlines() == ["a.py:2 ergo", "b.py:1 ergo"], "δηλωμένο όνομα: ψάχνεται παντού, και με ελληνικά"
    assert "vounaki" not in exodos.lower()


def test_onomata_apo_orisma(tmp_path):
    (tmp_path / "b.py").write_text("# όπως στο Βουνάκι\n", encoding="utf-8")
    assert te.main([str(tmp_path)]) == 0
    assert te.main([str(tmp_path), "--onomata", "VOUNAKI"]) == 1


def test_latinika():
    assert te.latinika("Φανταστικό Έργο Εύβοιας, ΧΩΡΙΟ Ψαρού") == "fantastiko ergo evvoias, chorio psarou"


def test_src_xoris_times_ergou():
    arxeia = te.diavase(RIZA / "src" / "pagonis_bim")
    assert "cli.py" in arxeia and "meleti/parametroi_meletis.json" in arxeia, "η σάρωση βλέπει το src"
    evrimata = te.vres(arxeia)
    vrethikan, palia = te.ana_arxeio(evrimata), {a: d for a, (d, _) in PALIA.items()}
    allaxan = sorted(a for a in vrethikan.keys() | palia.keys() if vrethikan.get(a) != palia.get(a))
    grammes = [f"src/pagonis_bim/{e.arxeio}:{e.grammi} {e.morfi}" for e in evrimata if e.arxeio in allaxan]
    assert not allaxan, (
        f"{allaxan}: τιμή ενός έργου μέσα στο src ({grammes}). Να έρχεται από το IFC, το DWG ή τις ρυθμίσεις του έργου "
        "(ADR-0015). Αν έφυγε παλιό εύρημα, μίκρυνε το PALIA και το ANOTATO_PALION."
    )


def test_palia_mono_mikrainoun():
    synolo = sum(n for d, _ in PALIA.values() for n in d.values())
    assert synolo == ANOTATO_PALION <= 26, "η λίστα μόνο μικραίνει (ADR-0015)"
    assert all(len(logos) > 20 for _, logos in PALIA.values())
