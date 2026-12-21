"""ΑΠΛ-01 (#214) ΠΕΙΡΑΜΑ (κλάδος claude/apl01-peirama-lock, ΔΕΝ γίνεται PR): LOCK_BORDER στην απλοποίηση του GLB.

Συγκρίνει σε συνθετικά κελύφη (εκ., όπως η είσοδος του C4D): σήμερα (vendor, χωρίς LOCK_BORDER), LOCK_BORDER παντού,
LOCK_BORDER ανά πλέγμα (μόνο όταν δεν είναι κλειστό κέλυφος) και μισό σφάλμα χωρίς LOCK_BORDER. Μετρά τρίγωνα,
Hausdorff (pagonis_bim.apoklisi) και μέγεθος ακατέργαστου GLB (write_glb του αντιγράφου, χωρίς gltf-transform).
Το αντίγραφο tests/apl01_peirama/montelo_3d_glb_lock.py = vendor + η προτεινόμενη αλλαγή.
"""

from __future__ import annotations

import importlib.util
import math
import types
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
mo = pytest.importorskip("meshoptimizer")

from pagonis_bim.apoklisi.apoklisi import apostasi_apo_trigona  # noqa: E402

_BARY = np.asarray([(i / 4, j / 4, 1 - i / 4 - j / 4) for i in range(5) for j in range(5 - i)], dtype=np.float64)
# 15 σημεία ανά τρίγωνο (κορυφές, ακμές ανά 1/4, εσωτερικό)


def hausdorff(a, b) -> float:
    """Συμμετρική Hausdorff (ίδιες μονάδες): δείγματα 15 ανά τρίγωνο, ακριβής απόσταση σημείου–τριγώνου."""
    da = np.einsum("kj,tjc->tkc", _BARY, a).reshape(-1, 3)
    db = np.einsum("kj,tjc->tkc", _BARY, b).reshape(-1, 3)
    return float(max(apostasi_apo_trigona(da, b).max(), apostasi_apo_trigona(db, a).max()))


RIZA = Path(__file__).resolve().parents[1]


def _fortose(onoma: str, p: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(onoma, p)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GLB = _fortose("montelo_3d_glb", RIZA / "vendor" / "claude_bim" / "montelo_3d_glb.py")
LOCK = _fortose("montelo_3d_glb_lock", RIZA / "tests" / "apl01_peirama" / "montelo_3d_glb_lock.py")


def _plegma_grid(f, nu: int, nv: int, kleisto_u: bool = False):
    """Επιφάνεια από f(u, v) σε [0,1]², nu × nv τμήματα."""
    P = [f(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    T = []
    w = nu + 1
    for j in range(nv):
        for i in range(nu):
            a, b, c, d = j * w + i, j * w + i + 1, (j + 1) * w + i, (j + 1) * w + i + 1
            T += [[a, c, b], [b, c, d]]
    return np.asarray(P, dtype=np.float64), np.asarray(T, dtype=np.int64)


def _enose(*meshes):
    Ps, Ts, n = [], [], 0
    for P, T in meshes:
        Ps.append(P)
        Ts.append(T + n)
        n += len(P)
    return np.vstack(Ps), np.vstack(Ts)


def imikylindros(kleistos: bool):
    R, L, N = 50.0, 100.0, 64
    pl = _plegma_grid(lambda u, v: [R * math.cos(math.pi * u), R * math.sin(math.pi * u), L * v], N, 1)
    if not kleistos:
        return pl
    vasi = _plegma_grid(lambda u, v: [R - 2 * R * u, 0.0, L * v], 2, 1)  # κορυφή στο κέντρο, όπως τα καπάκια
    kap = [
        _plegma_grid(lambda u, v, z=z: [R * math.cos(math.pi * u) * v, R * math.sin(math.pi * u) * v, z], N, 1)
        for z in (0.0, L)
    ]
    return _enose(pl, vasi, *kap)


def leptos_daktylios():
    """Μισός δακτύλιος (επίστρωση εξώστη): R 200…250 εκ., πάχος 1 εκ., 128 τμήματα, κλειστό στερεό."""
    N, r0, r1, t = 128, 200.0, 250.0, 1.0

    def ep(z):
        return _plegma_grid(
            lambda u, v: [
                (r0 + (r1 - r0) * v) * math.cos(math.pi * u),
                (r0 + (r1 - r0) * v) * math.sin(math.pi * u),
                z,
            ],
            N,
            4,
        )

    def toixos(r):
        return _plegma_grid(lambda u, v: [r * math.cos(math.pi * u), r * math.sin(math.pi * u), t * v], N, 1)

    akra = [_plegma_grid(lambda u, v, s=s: [s * (r0 + (r1 - r0) * u), 0.0, t * v], 4, 1) for s in (1.0, -1.0)]
    return _enose(ep(0.0), ep(t), toixos(r0), toixos(r1), *akra)


def troulos():
    """Ανοιχτό σφαιρικό καπάκι R 100 εκ. ως 60° (καμπύλο περίγραμμα), 64 × 24."""
    R = 100.0
    return _plegma_grid(
        lambda u, v: [
            R * math.sin(math.radians(60) * v) * math.cos(2 * math.pi * u),
            R * math.sin(math.radians(60) * v) * math.sin(2 * math.pi * u),
            R * math.cos(math.radians(60) * v),
        ],
        64,
        24,
    )


def kampylo_panel():
    """Ανοιχτό καμπύλο πάνελ όψης: τόξο 90° R 150 εκ., ύψος 200 εκ., 48 × 20 (το επίπεδο φύλλο δεν απλοποιείται:
    thin = 0 ⇒ σφάλμα 0)."""
    R = 150.0
    return _plegma_grid(lambda u, v: [R * math.cos(math.pi / 2 * u), R * math.sin(math.pi / 2 * u), 200.0 * v], 48, 20)


def _kollise(P, T):
    """Όπως το main(): weld στα WELD_CM, ώστε κοινές ακμές να γίνουν κοινές κορυφές."""
    return GLB.weld(np.asarray(P, dtype=np.float64), np.asarray(T, dtype=np.int64), GLB.SETTINGS["WELD_CM"])


def _glb_bytes(tmp: Path, P, ind) -> int:
    P2, I2 = GLB.compact(np.asarray(P), np.asarray(ind))
    p = tmp / "x.glb"
    LOCK.write_glb(str(p), "0", [(0, (P2 / 100.0).astype(np.float32), I2, np.zeros(len(P2), np.uint16))], [{}], [], {})
    return p.stat().st_size


KELYFI = {
    "omada_a": [
        ("ημικύλινδρος ανοιχτός", lambda: imikylindros(False), 0.01),
        ("ημικύλινδρος κλειστός", lambda: imikylindros(True), 0.01),
        ("τρούλος ανοιχτός", troulos, 0.01),
    ],
    "omada_b": [
        ("λεπτός δακτύλιος 1 εκ. κλειστός", leptos_daktylios, 0.03),
        ("καμπύλο πάνελ ανοιχτό", kampylo_panel, 0.02),
    ],
}


@pytest.mark.parametrize("omada", ["omada_a", "omada_b"])
def test_peirama_lock_border(omada: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    S = LOCK.SETTINGS
    for onoma, ftiaxe, _vima in KELYFI[omada]:
        P, T = _kollise(*ftiaxe())
        thin = float((P.max(0) - P.min(0)).min())
        err = min(S["SIMPL_ERR_CM"], 0.25 * thin)
        kleisto = bool(GLB.kleisto_kelyfos(T))
        parallages = {
            "σήμερα": GLB.simplify(P, T, err),
            "LOCK_BORDER παντού": LOCK.simplify(P, T, err, lock_border=True),
            "LOCK_BORDER ανά πλέγμα": LOCK.simplify(P, T, err, lock_border=not kleisto),
            "μισό σφάλμα, χωρίς LOCK": GLB.simplify(P, T, err / 2),
            "LOCK + έλεγχος κορυφών (πρόταση)": LOCK.simplify_elegxos(P, T, err, S, {}),
        }
        b0 = _glb_bytes(tmp_path, P, T)
        tri = np.asarray(P, dtype=np.float64)[np.asarray(T, dtype=np.int64)] / 100.0
        with capsys.disabled():
            print(f"\nΑΠΛ-01 {onoma}: {len(T)} τρίγωνα, κλειστό={kleisto}, err={err:.3f} εκ., GLB πηγής {b0} B")
            for k, ind_ in parallages.items():
                ind = np.asarray(ind_, dtype=np.int64)
                h = hausdorff(tri, np.asarray(P, dtype=np.float64)[ind] / 100.0)
                print(f"ΑΠΛ-01   {onoma} | {k}: {len(T)}→{len(ind)} τρίγωνα, Hausdorff {100 * h:.3f} εκ., "
                      f"GLB {_glb_bytes(tmp_path, P, ind)} B")  # fmt: skip
