"""ΚΑΘΟΛ-01, ΚΑΘΟΛ-02 / ADR-0015: κάθε script δουλεύει σε όλα τα έργα και το repository είναι δημόσιο, άρα κανένα
αρχείο του δεν έχει στοιχεία ενός έργου.

Όλα τα στοιχεία εδώ είναι φανταστικά. Τα υπάρχοντα ευρήματα είναι στο ``PALIA`` (`src/`) και στο ``PALIA_EXO`` (τα
υπόλοιπα), με αρχείο, μορφή και πλήθος, ποτέ με την τιμή.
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
        {"akinito": 4, "syntetagmenes": 2},
        "τιμή: αρχή σελίδας, να έρχεται από τις ρυθμίσεις του έργου",
    ),
    "meleti/sxhmata/meleti_kleidi.schema.json": ({"akinito": 1}, _PARADEIGMA),
    "meleti/sxhmata/meleti_selida.schema.json": ({"akinito": 1}, _PARADEIGMA),
    "meleti/symvola.py": ({"akinito": 1}, _PARADEIGMA),
    "meleti/topothetisi.py": ({"akinito": 1}, _PARADEIGMA),
    "tomi/piso.py": ({"globalid": 1}, "σταθερό GlobalId του δικού μας σχεδίου στη μνήμη, όχι στοιχείο έργου"),
}
ANOTATO_PALION = 24

# Έξω από το `src/`. Οι απόλυτες διαδρομές (`diadromi`) δεν μετρούν: README, `docs/` και `tools/` περιγράφουν την
# εγκατάσταση του γραφείου, και φάκελος έργου μέσα σε διαδρομή πιάνεται ως `ergo`. Το κτίριο των τεστ είναι φανταστικό,
# άρα εκεί οι θέσεις και οι κωδικοί ακινήτων δεν είναι εύρημα.
MORFES_TEST = frozenset({"ergo", "chartis", "ktimatologio", "email", "globalid", "syndesmos"})
MORFES_EXO = MORFES_TEST | {"akinito", "syntetagmenes"}
EKTOS_SAROSIS = "tests/test_times_ergou.py"  # τα φανταστικά παραδείγματα του ίδιου του ελέγχου
_VENDOR = "αντίγραφο με md5 (AGENTS.md: ποτέ αλλαγή επί τόπου)· καθαρίζει στην πηγή και έρχεται ως νέο αντίγραφο"
_KANONAS = "κωδικός ακινήτου ως παράδειγμα κανόνα, χωρίς όνομα έργου"
_XEIROPOIITI = "κωδικός της χειροποίητης μελέτης που έγινε πρότυπο, χωρίς όνομα έργου"
PALIA_EXO: dict[str, tuple[dict[str, int], str]] = {
    "AGENTS.md": (
        {"ergo": 1},
        "όνομα αρχείων στον καταμερισμό (γραμμή 34)· το αρχείο αλλάζει μόνο με ξεχωριστή έγκριση",
    ),
    "docs/entoles/meleti-akiniton.md": ({"akinito": 2}, _XEIROPOIITI),
    "docs/meleti_apografi.md": ({"akinito": 4}, _XEIROPOIITI),
    "mitroo/K-027.md": ({"akinito": 1}, _KANONAS),
    "mitroo/K-035.md": ({"akinito": 2}, _KANONAS),
    "mitroo/K-047.md": ({"akinito": 1}, _KANONAS),
    "mitroo/K-048.md": ({"akinito": 1}, _KANONAS),
    "mitroo/K-071.md": ({"akinito": 1}, _KANONAS),
    "mitroo/K-084.md": ({"akinito": 1}, _KANONAS),
    "mitroo/K-085.json": ({"akinito": 1}, _KANONAS),
    "mitroo/K-085.md": ({"akinito": 3}, _KANONAS),
    "mitroo/K-091.md": ({"akinito": 5}, _KANONAS),
    "mitroo/_nk_plan.json": ({"akinito": 1}, _KANONAS),
    "vendor/c4d_snapshot/kanones_mitroo.json": ({"ergo": 2}, _VENDOR),
    "vendor/c4d_snapshot/kanones_parametroi.json": (
        {"akinito": 9, "email": 1, "ergo": 34, "syntetagmenes": 3},
        _VENDOR,
    ),
    "vendor/c4d_snapshot/neo_ktirio.py": ({"akinito": 1, "ergo": 7}, _VENDOR),
    "vendor/claude_bim/c4d_se_ifc.py": ({"ergo": 6}, _VENDOR),
    "vendor/claude_bim/ifc_allages.py": ({"ergo": 3}, _VENDOR),
    "vendor/claude_bim/ifc_se_montelo3d.py": ({"ergo": 1}, _VENDOR),
    "vendor/claude_bim/ifc_se_oria.py": ({"ergo": 1}, _VENDOR),
    "vendor/claude_bim/montelo_3d_glb.py": ({"ergo": 2}, _VENDOR),
    "vendor/claude_bim/oria_katharismos_xoris_ifc.py": ({"ergo": 1}, _VENDOR),
}
ANOTATO_PALION_EXO = 95

GID = "2Vb7$" + "kQ_x9" + "ZrT4m" + "Lw0Ys" + "8c"  # τυχαίο, χωρίς σειρά: έτσι μοιάζει το πραγματικό


@pytest.mark.parametrize(
    ("keimeno", "morfi"),
    [
        (r'P = Path(r"D:\ERGA\vounaki\montelo.ifc")', "diadromi"),
        ('P = "D:/ERGA/montelo.ifc"', "diadromi"),
        (r'P = "D:\\ERGA\\vounaki\\a.ifc"', "diadromi"),
        (r'{"montelo": "D:\\ERGA\\vounaki\\a.ifc"}', "diadromi"),
        (r'P = r"\\diakomistis\erga\a.dxf"', "diadromi"),
        ('P = "\\\\\\\\diakomistis\\\\erga"', "diadromi"),
        ('P = "/home/maria/erga"', "diadromi"),
        ('ERGO = "vounaki"', "ergo"),
        ('KODIKOS_ERGOU: str = "V-2031"', "ergo"),
        ('ERGO_NAME = "vounaki"', "ergo"),
        ('PROJECT_NAME: str = "vounaki"', "ergo"),
        ('"project_id": "V-2031"', "ergo"),
        ("ergo_onoma='Βουνάκι'", "ergo"),
        ('ERGOU_KODIKOS = "V-2031"', "ergo"),
        ("pagonis-bim roi --ergo VOUNAKI", "ergo"),
        ('"trofodotis_ergo": {\n  "timi": "vounaki"', "ergo"),
        ('AKINITO = "Q-DI-9.99"', "akinito"),
        ("GONIA = (12.35, -4.80)", "syntetagmenes"),
        ("PLATEIA = box(12.35, 4.80, 15.2, 9.1)", "syntetagmenes"),
        ("P = [\n  -12.35,\n  4.80,\n]", "syntetagmenes"),
        ("SHMEIO_MM = (12350, 4800)", "syntetagmenes"),
        ("EGSA = (412345.6, 4512000.0)", "syntetagmenes"),
        ('{"x0": -12.345}', "syntetagmenes"),
        ("tz = 17.45", "syntetagmenes"),
        ("lat = 38.1234", "syntetagmenes"),
        ("T (412345,678, 4512345,678)", "chartis"),
        ("N 4.512.345,6789", "chartis"),
        ("WGS84 23,1234567 / 38,1234567", "chartis"),
        ("Χ 412345, Υ 4512345", "chartis"),
        ("412345 / 4512345", "chartis"),
        ("412.345 - 4.512.345", "chartis"),
        ("4512345\t412345", "chartis"),
        ("northing: 4512345", "chartis"),
        ("οικόπεδο 7, ΚΑΕΚ 012345678901", "ktimatologio"),
        ("ΚΑΕΚ: 01 234 56 78 901", "ktimatologio"),
        ("ΚΑΕΚ 01 234 5678901/0/0", "ktimatologio"),
        ("https://drive.google.com/drive/folders/1FaNtAsTiKo_x-0", "syndesmos"),
        ("https://drive.google.com/drive/u/0/folders/1FaNtAsTiKo_x-0?usp=sharing", "syndesmos"),
        ("https://drive.google.com/open?id=1FaNtAsTiKo_x-0", "syndesmos"),
        ("https://docs.google.com/spreadsheets/d/1FaNtAsTiKo_x-0/edit", "syndesmos"),
        ("λίστα: kapoios@gmail.com", "email"),
        ("?ergo=vounaki&akinito=<κωδικός>", "ergo"),
        ("python3 nok.py ergo_vounaki.py", "ergo"),
        ("VOUN-ABC-A-ZZ-M3-A-0001.ifc", "ergo"),
        (r"φάκελος ΕΡΓΑ\Βουνάκι_Άνω\_ΗΜΕΡΟΛΟΓΙΟ", "ergo"),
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
        '"firebase_project_id": "mia-selida"',
        'PROJECT_NAME = "DOKIMASTIKO"',
        'project_nameplate = "typos-3"',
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
        '"Eastings": 400000.0, "Northings": 4500000.0',
        "Χ 400000, Υ 4500000",
        "4512345 τρίγωνα",
        "comment 4512345, run 27",
        "ΚΑΕΚ και ΚΗΔ: 2 έγγραφα, 2026",
        "https://drive.google.com/drive/folders/<ΦΑΚΕΛΟΣ>",
        "https://drive.google.com/drive/my-drive",
        "DOKIMASTIKO-PGE-A-ZZ-M3-A-0001.ifc και <ΕΡΓΟ>-PGE-A-ZZ-M3-A-0001.ifc",
        "ergo_<έργο>.py, ?ergo=<έργο>, ΕΡΓΑ/<ΕΡΓΟ>/_ΗΜΕΡΟΛΟΓΙΟ",
        "Co-Authored-By: Claude <noreply@anthropic.com>",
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


def test_onoma_arxeiou():
    arxeia = {"ids/VOUNAKI.ids": "<ids/>", "a.py": 'ERGO = "vounaki"'}
    assert te.vres(arxeia) == [("a.py", 1, "ergo"), ("ids/VOUNAKI.ids", 0, "ergo")]


def _allages(evrimata, palia):
    """(αρχεία που διαφέρουν από τη λίστα, οι γραμμές τους χωρίς την τιμή)"""
    vrethikan, lista = te.ana_arxeio(evrimata), {a: d for a, (d, _) in palia.items()}
    allaxan = sorted(a for a in vrethikan.keys() | lista.keys() if vrethikan.get(a) != lista.get(a))
    return allaxan, [f"{e.arxeio}:{e.grammi} {e.morfi}" for e in evrimata if e.arxeio in allaxan]


def test_src_xoris_times_ergou():
    arxeia = te.diavase(RIZA / "src" / "pagonis_bim")
    assert "cli.py" in arxeia and "meleti/parametroi_meletis.json" in arxeia, "η σάρωση βλέπει το src"
    allaxan, grammes = _allages(te.vres(arxeia), PALIA)
    assert not allaxan, (
        f"{allaxan}: τιμή ενός έργου μέσα στο src ({grammes}). Να έρχεται από το IFC, το DWG ή τις ρυθμίσεις του έργου "
        "(ADR-0015). Αν έφυγε παλιό εύρημα, μίκρυνε το PALIA και το ANOTATO_PALION."
    )


def test_ypoloipo_repository_xoris_stoixeia_ergou():
    arxeia = te.diavase_repo(RIZA)
    del arxeia[EKTOS_SAROSIS]
    assert {"README.md", "tools/times_ergou.py", "mitroo/_nk_plan.json", "ids/ROLA.ids"} <= arxeia.keys()
    evrimata = [  # το src μένει στη σάρωση: όνομα που δηλώνεται εκεί ψάχνεται και εδώ
        e
        for e in te.vres(arxeia)
        if not e.arxeio.startswith("src/") and e.morfi in (MORFES_TEST if e.arxeio.startswith("tests/") else MORFES_EXO)
    ]
    allaxan, grammes = _allages(evrimata, PALIA_EXO)
    assert not allaxan, (
        f"{allaxan}: στοιχείο πραγματικού έργου σε δημόσιο repository ({grammes}). Παράδειγμα: DOKIMASTIKO ή <ΕΡΓΟ>, "
        "τιμή του γραφείου: όρισμα ή τοπική ρύθμιση (ADR-0015). Αν έφυγε παλιό εύρημα, μίκρυνε το PALIA_EXO."
    )


@pytest.mark.parametrize(
    ("palia", "anotato", "arxika"), [(PALIA, ANOTATO_PALION, 26), (PALIA_EXO, ANOTATO_PALION_EXO, 95)]
)
def test_palia_mono_mikrainoun(palia, anotato, arxika):
    synolo = sum(n for d, _ in palia.values() for n in d.values())
    assert synolo == anotato <= arxika, "η λίστα μόνο μικραίνει (ADR-0015)"
    assert all(len(logos) > 20 for _, logos in palia.values())
