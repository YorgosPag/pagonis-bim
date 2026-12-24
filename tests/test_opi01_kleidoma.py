"""3D-ΟΠΗ-01 (#84): η απλοποίηση του GLB δεν μετακινεί τις ακμές των οπών και του περιγράμματος.

Συνθετικά στρώματα δαπέδου 100 × 100 εκ. (πλάκα 20 εκ., ενδοδαπέδια 5 εκ., πλακάκι 1 εκ.) με οπή διέλευσης 14x8 και
εσοχή 2 × 2 χιλ. στη γωνία της, όπως το «Γ» του πλακακιού. Κάθε στρώμα έχει > 200 τρίγωνα, άρα απλοποιείται.
Κριτήριο του #84: μέγιστη απόκλιση των ακμών αιχμής (εργαλείο `akmes` του #153) ≤ 0,5 χιλ. Με το κλείδωμα της 1.8
βγαίνει 0· χωρίς αυτό (όπως η 1.7) η εσοχή κλείνει και η ακμή μετακινείται ~2,8 χιλ.
Θέλει το πραγματικό meshoptimizer (δεν είναι εξάρτηση του repository): τρέχει στη χωριστή εργασία `apl01.yml`.
"""

from __future__ import annotations

import importlib.util
import types
from pathlib import Path
from typing import Any

import pytest

np = pytest.importorskip("numpy")
mo = pytest.importorskip("meshoptimizer")

from pagonis_bim.akmes.akmes import apoklisi_akmon  # noqa: E402

RIZA = Path(__file__).resolve().parents[1]
ORIO_ACMHS_M = 0.0005  # κριτήριο του #84: 0,5 χιλ.
OPI = (43.0, 57.0, 46.0, 54.0)  # οπή 14x8 εκ.
ESOXI_CM = 0.2  # εσοχή 2 χιλ. στη γωνία της οπής
STROMATA = (("πλάκα", -25.0, -5.0), ("ενδοδαπέδια", -5.0, 0.0), ("πλακάκι", 0.0, 1.0))


def _fortose() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "montelo_3d_glb", RIZA / "vendor" / "claude_bim" / "montelo_3d_glb.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GLB = _fortose()


def _stroma(z0: float, z1: float, esoxi: bool = True) -> tuple[Any, Any]:
    """Κλειστό στερεό (εκ.) από κελιά πλέγματος 5 εκ., χωρίς το υλικό της οπής (και της εσοχής)."""
    x0, x1, y0, y1 = OPI
    vasi = [float(v) for v in np.linspace(0.0, 100.0, 21)]
    xs = sorted({*vasi, x0, x1, x1 + ESOXI_CM})
    ys = sorted({*vasi, y0, y0 + ESOXI_CM, y1})

    def keno(i: int, j: int) -> bool:
        cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        opi = x0 < cx < x1 and y0 < cy < y1
        return opi or (esoxi and x1 < cx < x1 + ESOXI_CM and y0 < cy < y0 + ESOXI_CM)

    nx, ny = len(xs) - 1, len(ys) - 1

    def yliko(i: int, j: int) -> bool:
        return 0 <= i < nx and 0 <= j < ny and not keno(i, j)

    V: list[tuple[float, float, float]] = []
    F: list[tuple[int, int, int]] = []
    arithmos: dict[tuple[float, float, float], int] = {}

    def v(x: float, y: float, z: float) -> int:
        k = (x, y, z)
        if k not in arithmos:
            arithmos[k] = len(V)
            V.append(k)
        return arithmos[k]

    for i in range(nx):
        for j in range(ny):
            if not yliko(i, j):
                continue
            a0, a1, b0, b1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            p = [v(a0, b0, z1), v(a1, b0, z1), v(a1, b1, z1), v(a0, b1, z1)]
            F += [(p[0], p[1], p[2]), (p[0], p[2], p[3])]
            q = [v(a0, b0, z0), v(a1, b0, z0), v(a1, b1, z0), v(a0, b1, z0)]
            F += [(q[0], q[2], q[1]), (q[0], q[3], q[2])]
            for di, dj, (ax, ay), (bx, by) in (
                (1, 0, (a1, b0), (a1, b1)),
                (-1, 0, (a0, b1), (a0, b0)),
                (0, 1, (a1, b1), (a0, b1)),
                (0, -1, (a0, b0), (a1, b0)),
            ):
                if not yliko(i + di, j + dj):
                    k = [v(ax, ay, z0), v(bx, by, z0), v(bx, by, z1), v(ax, ay, z1)]
                    F += [(k[0], k[1], k[2]), (k[0], k[2], k[3])]
    return np.asarray(V, np.float64), np.asarray(F, np.int64)


def _aplopoiisi(P: Any, T: Any, **allages: Any) -> tuple[Any, dict[str, Any]]:
    S = dict(GLB.SETTINGS, **allages)
    cnt: dict[str, Any] = {}
    return GLB.aplopoiisi(P, T, S, cnt, S["APOKLISI_KELYFOS_CM"]), cnt


def _apoklisi_m(P: Any, T: Any, Tn: Any) -> float:
    d = apoklisi_akmon(P[T] / 100.0, P[Tn] / 100.0)
    assert d is not None
    return d


def test_rythmiseis_opi01() -> None:
    S = GLB.SETTINGS
    assert tuple(int(x) for x in GLB.EKDOSI.split()[0].split(".")) >= (1, 8)
    assert S["KLEIDOMA_AIXMIS"] is True
    assert S["GONIA_AIXMIS_MOIRES"] == 30.0


def test_koryfes_aixmis_mono_oi_akmes() -> None:
    """Σε κουτί κλειδώνουν και οι 8 γωνίες· οι εσωτερικές κορυφές της πάνω όψης όχι."""
    P, T = _stroma(0.0, 1.0, esoxi=False)
    kl = GLB.koryfes_aixmis(P, T, 30.0)
    x0, x1, y0, y1 = OPI
    for k, (x, y, _z) in enumerate(P):
        akri = x in (0.0, 100.0) or y in (0.0, 100.0)
        opi = (x in (x0, x1) and y0 <= y <= y1) or (y in (y0, y1) and x0 <= x <= x1)
        assert bool(kl[k]) == (akri or opi), (x, y)


@pytest.mark.parametrize(("onoma", "z0", "z1"), STROMATA)
def test_stroma_me_opi_akmes_idies(onoma: str, z0: float, z1: float) -> None:
    P, T = _stroma(z0, z1)
    assert len(T) > 200
    Tn, cnt = _aplopoiisi(P, T)
    d = _apoklisi_m(P, T, Tn)
    print(f"ΟΠΗ-01 {onoma}: {len(T)} -> {len(Tn)} τρίγωνα, απόκλιση ακμών {d * 1000:.3f} χιλ.")
    assert len(Tn) < len(T), "δεν απλοποιήθηκε: το τεστ δεν δοκιμάζει τίποτα"
    assert cnt.get("kleidoma") == 1
    assert d <= ORIO_ACMHS_M
    assert GLB.signed_volume(P, Tn) == pytest.approx(GLB.signed_volume(P, T), rel=1e-9)


def test_xoris_kleidoma_i_esoxi_kleinei() -> None:
    """Χωρίς κλείδωμα (όπως η 1.7) το πλακάκι 1 εκ. χάνει την εσοχή: η ακμή μετακινείται > 0,5 χιλ."""
    P, T = _stroma(0.0, 1.0)
    Tn, cnt = _aplopoiisi(P, T, KLEIDOMA_AIXMIS=False)
    assert "kleidoma" not in cnt
    assert _apoklisi_m(P, T, Tn) > ORIO_ACMHS_M


def test_ypografi_simplify_attrs_size_t() -> None:
    """Τα counts / strides του meshopt_simplifyWithAttributes περνούν ως size_t (segfault στο Linux χωρίς argtypes)."""
    import ctypes

    m = _fortose()
    assert m.ypografi_simplify_attrs()
    from meshoptimizer._loader import lib

    f = lib.meshopt_simplifyWithAttributes
    assert f.restype is ctypes.c_size_t
    assert [f.argtypes[i] for i in (2, 4, 5, 7, 9, 11)] == [ctypes.c_size_t] * 6
    assert f.argtypes[12] is ctypes.c_float and len(f.argtypes) == 15
