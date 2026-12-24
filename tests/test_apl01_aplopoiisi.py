"""ΑΠΛ-01 (#214): μέτρηση της απλοποίησης του GLB σε καμπύλη επιφάνεια (συνθετικός ημικύλινδρος).

Μετρά την απλοποίηση του `vendor/claude_bim/montelo_3d_glb.py` (`simplify`, meshopt `SIMPLIFY_ERROR_ABSOLUTE`, χωρίς
`LOCK_BORDER`) με την απόσταση Hausdorff του `pagonis_bim.apoklisi`: τρίγωνα και απόκλιση πριν / μετά, και με
`LOCK_BORDER` για σύγκριση. Θέλει το πραγματικό meshoptimizer. Αυτό δεν είναι εξάρτηση του repository: όπου λείπει
(τοπικά, κύριο CI) το τεστ παραλείπεται. Τρέχει στη χωριστή εργασία `.github/workflows/apl01.yml`.
"""

from __future__ import annotations

import importlib.util
import math
import types
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
mo = pytest.importorskip("meshoptimizer")

from pagonis_bim.apoklisi.apoklisi import apoklisi_epifaneion  # noqa: E402

RIZA = Path(__file__).resolve().parents[1]
AKTINA_CM, MIKOS_CM, TMIMATA = 50.0, 100.0, 64  # ημικύκλιο Ø1,00 μ., μήκος 1,00 μ., 64 τμήματα (≈ 1,2 χιλ. βέλος)


def _fortose() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "montelo_3d_glb", RIZA / "vendor" / "claude_bim" / "montelo_3d_glb.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GLB = _fortose()


def _imikylindros(kleistos: bool) -> tuple[np.ndarray, np.ndarray]:
    """Ημικύλινδρος σε εκ. (όπως η είσοδος του C4D), κορυφές ενωμένες. kleistos: με βάση και δύο καπάκια."""
    gonies = np.linspace(0.0, math.pi, TMIMATA + 1)
    P = [[AKTINA_CM * math.cos(g), AKTINA_CM * math.sin(g), z] for z in (0.0, MIKOS_CM) for g in gonies]
    n = TMIMATA + 1
    T = []
    for i in range(TMIMATA):
        a, b, c, d = i, i + 1, n + i, n + i + 1
        T += [[a, c, b], [b, c, d]]
    if kleistos:
        for z in (0.0, MIKOS_CM):  # κέντρα των καπακιών: δείκτες 2n, 2n + 1
            P.append([0.0, 0.0, z])
        for i in range(TMIMATA):
            T += [[2 * n, i + 1, i], [2 * n + 1, n + i, n + i + 1]]
        T += [[0, n, 2 * n], [2 * n, n, 2 * n + 1], [TMIMATA, 2 * n, n + TMIMATA], [n + TMIMATA, 2 * n, 2 * n + 1]]
    return np.asarray(P, dtype=np.float32), np.asarray(T, dtype=np.uint32)


def _trigona_m(P: np.ndarray, T: np.ndarray) -> np.ndarray:
    return np.asarray(P, dtype=np.float64)[np.asarray(T, dtype=np.int64)] / 100.0


def _me_lock_border(P: np.ndarray, T: np.ndarray, err_cm: float) -> np.ndarray:
    idx = np.ascontiguousarray(T.reshape(-1), dtype=np.uint32)
    dst = np.zeros_like(idx)
    epiloges = mo.SIMPLIFY_ERROR_ABSOLUTE | mo.SIMPLIFY_LOCK_BORDER
    n = mo.simplify(dst, idx, np.ascontiguousarray(P, dtype=np.float32), target_index_count=0, target_error=err_cm,
                    options=epiloges)  # fmt: skip
    return T if n < 3 else dst[:n].reshape(-1, 3)


def _metrisi(P: np.ndarray, T: np.ndarray, T2: np.ndarray) -> tuple[int, int, float]:
    h = apoklisi_epifaneion(_trigona_m(P, T), _trigona_m(P, T2), vima=0.01)
    assert h is not None
    return len(T), len(T2), h * 100.0


@pytest.mark.parametrize("kleistos", [True, False], ids=["kleistos", "anoiktos"])
def test_imikylindros_apoklisi_mesa_sto_orio(kleistos: bool, capsys: pytest.CaptureFixture[str]) -> None:
    """Η σημερινή απλοποίηση (SIMPL_ERR_CM, χωρίς LOCK_BORDER) και με LOCK_BORDER: απόκλιση Hausdorff ≤ 2 × όριο."""
    P, T = _imikylindros(kleistos)
    err = GLB.SETTINGS["SIMPL_ERR_CM"]
    simera = _metrisi(P, T, GLB.simplify(P, T, err))
    lock = _metrisi(P, T, _me_lock_border(P, T, err))
    with capsys.disabled():
        for onoma, (prin, meta, h) in (("σήμερα", simera), ("LOCK_BORDER", lock)):
            print(
                f"\nΑΠΛ-01 {'κλειστός' if kleistos else 'ανοιχτός'} {onoma}: {prin}→{meta} τρίγωνα, "
                f"Hausdorff {h:.3f} εκ."
            )
    for _prin, meta, h in (simera, lock):
        assert meta >= 2
        assert h <= 2 * err, f"απόκλιση {h:.3f} εκ. > {2 * err} εκ."
    assert simera[1] < simera[0], "το meshoptimizer απλοποίησε (η μέτρηση δεν είναι κενή)"


# ---- 1.5 (ΠΡΟΤ-01, 24/12): όριο Hausdorff της απλοποίησης — κουφώματα ≤ 1 χιλ., κέλυφος ≤ 5 χιλ. ----

ORIO_KOUF_CM, ORIO_KELYFOS_CM = 0.1, 0.5
DEIGMATA_ELEGXOU = 8  # ο έλεγχος του τεστ: 8 × 8 δείγματα ανά τρίγωνο (ο παραγωγός 4 × 4) και ακρίβεια ως 2 × όριο


def _plaisio_kampylo() -> tuple[np.ndarray, np.ndarray]:
    """Καμπύλο τελάρο κουφώματος (τοξωτό πρέκι): τόξο 180°, ακτίνα 60 εκ., διατομή 6 × 8 εκ. με στρογγυλεμένες
    γωνίες ακτίνας 3 χιλ. (8 τμήματα ανά γωνία), 96 τμήματα τόξου. Κλειστό στερεό, κορυφές ενωμένες."""
    r, b, h, rg = 0.3, 6.0, 8.0, 8
    dia = []
    for kx, ky, g0 in ((b / 2 - r, h / 2 - r, 0.0), (-b / 2 + r, h / 2 - r, 90.0), (-b / 2 + r, -h / 2 + r, 180.0),
                       (b / 2 - r, -h / 2 + r, 270.0)):  # fmt: skip
        for i in range(rg + 1):
            g = math.radians(g0 + 90.0 * i / rg)
            dia.append((kx + r * math.cos(g), ky + r * math.sin(g)))
    m, tm = len(dia), 96
    P = []
    for j in range(tm + 1):
        f = math.pi * j / tm
        for u, v in dia:
            R = 60.0 + u
            P.append([R * math.cos(f), R * math.sin(f), v])
    T = []
    for j in range(tm):
        for i in range(m):
            a, b2 = j * m + i, j * m + (i + 1) % m
            c, d = a + m, b2 + m
            T += [[a, b2, c], [b2, d, c]]
    for j, fora in ((0, 1), (tm, -1)):  # καπάκια στα δύο άκρα (κεντρικό σημείο)
        P.append(list(np.mean(np.asarray(P[j * m : (j + 1) * m]), axis=0)))
        k = len(P) - 1
        for i in range(m):
            a, b2 = j * m + i, j * m + (i + 1) % m
            T.append([k, a, b2] if fora > 0 else [k, b2, a])
    return np.asarray(P, dtype=np.float32), np.asarray(T, dtype=np.uint32)


def test_oria_protypou() -> None:
    """ΠΡΟΤ-01: τα όρια του παραγωγού είναι αυτά της απόφασης (1 χιλ. / 5 χιλ.) και ο έλεγχος είναι ενεργός."""
    S = GLB.SETTINGS
    assert S["APOKLISI_ELEGXOS"] is True
    assert S["APOKLISI_KOUF_CM"] == ORIO_KOUF_CM
    assert S["APOKLISI_KELYFOS_CM"] == ORIO_KELYFOS_CM


FIXTURES = {
    "kelyfos-imikylindros-kleistos": (lambda: _imikylindros(True), ORIO_KELYFOS_CM, False),
    "kelyfos-imikylindros-anoiktos": (lambda: _imikylindros(False), ORIO_KELYFOS_CM, False),
    "koufoma-toxoto-plaisio": (_plaisio_kampylo, ORIO_KOUF_CM, True),
}


@pytest.mark.parametrize("onoma", list(FIXTURES))
def test_aplopoiisi_mesa_sto_orio_hausdorff(onoma: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Η απλοποίηση του παραγωγού (aplopoiisi, απλή + LOCK_BORDER + sloppy) μένει μέσα στο όριο, με πυκνή μέτρηση."""
    ftiaxe, orio, kouf = FIXTURES[onoma]
    P, T = ftiaxe()
    S = dict(GLB.SETTINGS, SIMPL_MIN_TRIS=50, SLOPPY_MIN_TRIS=50)  # τα fixtures είναι μικρά: να απλοποιηθούν σίγουρα
    cnt: dict[str, float] = {}
    T2 = GLB.aplopoiisi(P, T, S, cnt, orio, kouf=kouf, sloppy_layer=kouf)
    prin, meta, h = _metrisi_pykni(P, T, T2, orio)
    with capsys.disabled():
        print(f"\nΑΠΛ-01 1.5 {onoma}: {prin}→{meta} τρίγωνα, Hausdorff {10 * h:.3f} χιλ. (όριο {10 * orio:.1f}) {cnt}")
    assert meta <= prin
    assert h <= orio, f"{onoma}: απόκλιση {10 * h:.3f} χιλ. > {10 * orio:.1f} χιλ."


def test_xoris_elegxo_to_toxo_xalaei() -> None:
    """Χωρίς τον έλεγχο (συμπεριφορά 1.4, sloppy 1,5 εκ.) το τοξωτό τελάρο ξεπερνά το 1 χιλ.: το fixture το πιάνει."""
    P, T = _plaisio_kampylo()
    S = dict(GLB.SETTINGS, APOKLISI_ELEGXOS=False, SIMPL_MIN_TRIS=50, SLOPPY_MIN_TRIS=50)
    T2 = GLB.aplopoiisi(P, T, S, {}, ORIO_KOUF_CM, kouf=True, sloppy_layer=True)
    assert _metrisi_pykni(P, T, T2, ORIO_KOUF_CM)[2] > ORIO_KOUF_CM


def _epipedo(n: int = 6, pleura: float = 30.0) -> tuple[np.ndarray, np.ndarray]:
    """Τετράγωνο πλέγμα n × n σε εκ. (ανοιχτή επιφάνεια) για τη σύγκριση των δύο μετρήσεων."""
    xs = np.linspace(0.0, pleura, n + 1)
    P = np.array([[x, y, 0.0] for y in xs for x in xs], dtype=np.float32)
    T = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            T += [[a, a + 1, a + n + 1], [a + 1, a + n + 2, a + n + 1]]
    return P, np.asarray(T, dtype=np.uint32)


@pytest.mark.parametrize("metatopisi_cm", [0.05, 0.3, 0.8])
def test_apoklisi_cm_symfonei_me_pykni(metatopisi_cm: float) -> None:
    """Η γρήγορη μέτρηση του παραγωγού (apoklisi_cm) συμφωνεί με την πυκνή του pagonis_bim (ίδια απόφαση «≤ όριο»)."""
    P, T = _epipedo()
    P2 = P.copy()
    P2[:, 2] += np.float32(metatopisi_cm)  # κάθετη μετατόπιση: απόκλιση = metatopisi
    Pall = np.vstack([P, P2])
    T2 = T + len(P)
    h = GLB.apoklisi_cm(Pall, T, T2, ORIO_KELYFOS_CM)
    pykni = _metrisi_pykni_dyo(Pall, T, T2)
    assert abs(pykni - metatopisi_cm) <= 1e-3
    assert (h <= ORIO_KELYFOS_CM) == (pykni <= ORIO_KELYFOS_CM)
    if pykni <= ORIO_KELYFOS_CM:
        assert abs(h - pykni) <= 1e-3


def _metrisi_pykni(P: np.ndarray, T: np.ndarray, T2: np.ndarray, orio: float) -> tuple[int, int, float]:
    """(τρίγωνα πριν, μετά, Hausdorff εκ.) με διπλάσια πυκνότητα δειγμάτων από τον παραγωγό, ακριβές ως 2 × όριο."""
    return len(T), len(T2), GLB.apoklisi_cm(P, T, T2, 2 * orio, DEIGMATA_ELEGXOU)


def _metrisi_pykni_dyo(P: np.ndarray, T: np.ndarray, T2: np.ndarray) -> float:
    """Ανεξάρτητη πυκνή μέτρηση (pagonis_bim.apoklisi, δείγματα ανά 1 εκ.), σε εκ."""
    h = apoklisi_epifaneion(_trigona_m(P, T), _trigona_m(P, T2), vima=0.01)
    assert h is not None
    return h * 100.0


def _kouti_pykno(n: int = 8, a: float = 40.0, b: float = 25.0, c: float = 20.0) -> tuple[np.ndarray, np.ndarray]:
    """Κουτί a × b × c εκ. με κάθε έδρα σε πλέγμα n × n (πολλά τρίγωνα, 6 επίπεδα), κορυφές ενωμένες."""
    P: list[list[float]] = []
    T: list[list[int]] = []
    edres = [  # (αρχή, άξονας u, άξονας v): κάθετη u × v προς τα έξω
        ((0, 0, 0), (0, b, 0), (a, 0, 0)),
        ((0, 0, c), (a, 0, 0), (0, b, 0)),
        ((0, 0, 0), (a, 0, 0), (0, 0, c)),
        ((0, b, 0), (0, 0, c), (a, 0, 0)),
        ((0, 0, 0), (0, 0, c), (0, b, 0)),
        ((a, 0, 0), (0, b, 0), (0, 0, c)),
    ]
    for o, u, v in edres:
        base = len(P)
        for j in range(n + 1):
            for i in range(n + 1):
                P.append([o[k] + u[k] * i / n + v[k] * j / n for k in range(3)])
        for j in range(n):
            for i in range(n):
                q = base + j * (n + 1) + i
                T += [[q, q + 1, q + n + 1], [q + 1, q + n + 2, q + n + 1]]
    return GLB.weld(np.asarray(P, dtype=np.float32), np.asarray(T, dtype=np.uint32), 0.01)


def test_epipeda_stoixeiou_kouti_kai_kylindros() -> None:
    """1.6 (ΑΠΛ-02): το κουτί είναι επίπεδο στοιχείο (6 επίπεδα), ο ημικύλινδρος έχει καμπύλες."""
    P, T = _kouti_pykno()
    ep = GLB.epipeda_stoixeiou(P, T, GLB.SETTINGS["APOKLISI_EPIPEDA_MAX"])
    assert ep is not None and len(ep[0]) == 6
    assert GLB.epipeda_stoixeiou(*_imikylindros(True), GLB.SETTINGS["APOKLISI_EPIPEDA_MAX"]) is None


def test_sta_epipeda_piani_komeni_gonia() -> None:
    """1.6: τρίγωνο που «κόβει» τη γωνία του κουτιού δεν είναι σε κανένα επίπεδο → πλήρης έλεγχος."""
    P, T = _kouti_pykno()
    ep = GLB.epipeda_stoixeiou(P, T, 12)
    assert GLB.sta_epipeda(P, T, ep, 0.01)
    gonia = np.vstack([P, np.array([[5, 0, 0], [0, 5, 0], [0, 0, 5]], dtype=np.float32)])
    assert not GLB.sta_epipeda(gonia, np.vstack([T, [[len(P), len(P) + 1, len(P) + 2]]]).astype(np.uint32), ep, 0.01)


def test_epipedo_stoixeio_xoris_metrisi(capsys: pytest.CaptureFixture[str]) -> None:
    """1.6: το πυκνό κουτί απλοποιείται χωρίς μέτρηση Hausdorff, μένει στα επίπεδά του και η απόκλιση είναι ~0."""
    P, T = _kouti_pykno()
    S = dict(GLB.SETTINGS, SIMPL_MIN_TRIS=50)
    cnt: dict[str, float] = {}
    T2 = GLB.aplopoiisi(P, T, S, cnt, ORIO_KELYFOS_CM)
    prin, meta, h = _metrisi_pykni(P, T, T2, ORIO_KELYFOS_CM)
    with capsys.disabled():
        print(f"\nΑΠΛ-02 1.6 κουτί: {prin}→{meta} τρίγωνα, Hausdorff {10 * h:.3f} χιλ. {cnt}")
    assert cnt.get("stoixeia_epipeda") == 1 and not cnt.get("stoixeia_kampyla")
    assert cnt.get("epipeda_xoris_metrisi", 0) >= 1 and "haus_max_kelyfos" not in cnt
    assert meta < prin
    assert h <= 0.01


def test_kampylo_stoixeio_pliris_elegxos() -> None:
    """1.6: ο ημικύλινδρος (καμπύλη) περνά από τον πλήρη έλεγχο της 1.5."""
    P, T = _imikylindros(True)
    cnt: dict[str, float] = {}
    GLB.aplopoiisi(P, T, dict(GLB.SETTINGS, SIMPL_MIN_TRIS=50), cnt, ORIO_KELYFOS_CM)
    assert cnt.get("stoixeia_kampyla") == 1 and not cnt.get("stoixeia_epipeda")
    assert "epipeda_xoris_metrisi" not in cnt
