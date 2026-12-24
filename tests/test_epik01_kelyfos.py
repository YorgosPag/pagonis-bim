"""3D-ΕΠΙΚ-01 (#107): η απλοποίηση του GLB δεν «κλείνει» λεπτό κέλυφος χρώματος 5 χιλ. πάνω στην πλάκα.

Συνθετική πλάκα εξώστη 30 × 100 × 20 εκ. και κέλυφος χρώματος 5 χιλ. σε σχήμα «Π» γύρω από το μέτωπό της
(μέτωπο + λωρίδα 5 εκ. πάνω και κάτω). Το κέλυφος είναι **ανοιχτό** (χωρίς τις όψεις στα άκρα y), όπως στο IFC: ο
έλεγχος όγκου δεν τρέχει. Το κουτί του έχει μικρότερη διάσταση 5,5 εκ., άρα το όριο σφάλματος είναι 0,5 εκ. = όσο το
πάχος. Χωρίς το κλείδωμα της 1.8 (#84) η εξωτερική όψη πέφτει πάνω στην εσωτερική, με Hausdorff 4,98 χιλ. < 5 χιλ.
(`APOKLISI_KELYFOS_CM`)· αυτό ήταν οι ρίγες του εξώστη. Με την 1.8 μένουν και οι δύο όψεις, χωρίς καμία απόκλιση.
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
from pagonis_bim.opseis.geometria import paxos  # noqa: E402

RIZA = Path(__file__).resolve().parents[1]
PAXOS_CM = 0.5  # χρώμα 5 χιλ.
METOPO_X_CM = 30.0
EXO_X_CM = METOPO_X_CM + PAXOS_CM
YPSOS_CM, MIKOS_CM = 20.0, 100.0
XS = (0.0, 10.0, 20.0, 25.0, METOPO_X_CM, EXO_X_CM)
ZS = (-PAXOS_CM, 0.0, 5.0, 10.0, 15.0, YPSOS_CM, YPSOS_CM + PAXOS_CM)
YS = tuple(float(y) for y in np.linspace(0.0, MIKOS_CM, 11))


def _fortose() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "montelo_3d_glb", RIZA / "vendor" / "claude_bim" / "montelo_3d_glb.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GLB = _fortose()


def _stereo(gemato: Any) -> tuple[Any, Any]:
    """Κλειστό στερεό (εκ.) από κελιά XS × YS × ZS: όψη όπου γεμάτο κελί συνορεύει με άδειο, κάθετη προς τα έξω."""
    C = (XS, YS, ZS)
    n = (len(XS) - 1, len(YS) - 1, len(ZS) - 1)

    def g(c: list[int]) -> bool:
        return all(0 <= c[a] < n[a] for a in range(3)) and bool(gemato(*c))

    V: list[tuple[float, ...]] = []
    F: list[tuple[int, int, int]] = []
    arithmos: dict[tuple[float, ...], int] = {}

    def v(q: list[float]) -> int:
        k = tuple(q)
        if k not in arithmos:
            arithmos[k] = len(V)
            V.append(k)
        return arithmos[k]

    for i in range(n[0]):
        for j in range(n[1]):
            for k in range(n[2]):
                if not gemato(i, j, k):
                    continue
                c = [i, j, k]
                for ax in range(3):
                    for s in (0, 1):
                        geitonas = list(c)
                        geitonas[ax] += 1 if s else -1
                        if g(geitonas):
                            continue
                        a1, a2 = (ax + 1) % 3, (ax + 2) % 3
                        tetr = []
                        for u, w in ((0, 0), (1, 0), (1, 1), (0, 1)):
                            q = [0.0, 0.0, 0.0]
                            q[ax], q[a1], q[a2] = C[ax][c[ax] + s], C[a1][c[a1] + u], C[a2][c[a2] + w]
                            tetr.append(v(q))
                        if not s:
                            tetr.reverse()
                        F += [(tetr[0], tetr[1], tetr[2]), (tetr[0], tetr[2], tetr[3])]
    return np.asarray(V, np.float64), np.asarray(F, np.int64)


def _kentro(i: int, k: int) -> tuple[float, float]:
    return (XS[i] + XS[i + 1]) / 2, (ZS[k] + ZS[k + 1]) / 2


def _plaka() -> tuple[Any, Any]:
    def gemato(i: int, _j: int, k: int) -> bool:
        x, z = _kentro(i, k)
        return x < METOPO_X_CM and 0.0 < z < YPSOS_CM

    return _stereo(gemato)


def _xroma() -> tuple[Any, Any]:
    """Κέλυφος «Π» 5 χιλ. γύρω από το μέτωπο, χωρίς τις όψεις των άκρων y (ανοιχτό, όπως στο IFC)."""

    def gemato(i: int, _j: int, k: int) -> bool:
        x, z = _kentro(i, k)
        lorida = 25.0 < x < EXO_X_CM and (z < 0.0 or z > YPSOS_CM)
        return METOPO_X_CM < x < EXO_X_CM or lorida

    P, T = _stereo(gemato)
    y = P[T][..., 1]
    akro = np.all(y == 0.0, 1) | np.all(y == MIKOS_CM, 1)
    return P, T[~akro]


def _aplopoiisi(P: Any, T: Any, **allages: Any) -> tuple[Any, dict[str, Any]]:
    S = dict(GLB.SETTINGS, **allages)
    cnt: dict[str, Any] = {}
    return GLB.aplopoiisi(P, T, S, cnt, S["APOKLISI_KELYFOS_CM"]), cnt


def _emvado_cm2(P: Any, T: Any, x: float) -> float:
    """Εμβαδό των τριγώνων του επιπέδου x (εσωτερική όψη: METOPO_X_CM, εξωτερική: EXO_X_CM)."""
    t = P[T]
    exo = t[np.all(np.isclose(t[..., 0], x), 1)]
    return float(0.5 * np.linalg.norm(np.cross(exo[:, 1] - exo[:, 0], exo[:, 2] - exo[:, 0]), axis=1).sum())


def test_kelyfos_anoixto_kai_lepto() -> None:
    P, T = _xroma()
    assert len(T) > 200
    assert GLB.SETTINGS["SIMPL_MIN_TRIS"] < len(T)
    p = paxos(P[T] / 100.0)
    assert p == pytest.approx(PAXOS_CM / 100.0)
    kouti = P[np.unique(T)].max(0) - P[np.unique(T)].min(0)
    assert kouti.min() > 10 * PAXOS_CM  # το σημερινό `thin` δίνει 5,5 εκ., όχι το πάχος


def test_kelyfos_kratiei_kai_tis_dyo_opseis() -> None:
    P, T = _xroma()
    Tn, cnt = _aplopoiisi(P, T)
    d = apoklisi_akmon(P[T] / 100.0, P[Tn] / 100.0)
    assert d is not None
    print(f"ΕΠΙΚ-01 κέλυφος 5 χιλ.: {len(T)} -> {len(Tn)} τρίγωνα, απόκλιση ακμών {d * 1000:.3f} χιλ., {cnt}")
    assert len(Tn) < len(T), "δεν απλοποιήθηκε: το τεστ δεν δοκιμάζει τίποτα"
    assert cnt.get("kleidoma") == 1
    assert d <= PAXOS_CM / 100.0 / 4  # #107: απόκλιση ≤ 1/4 του πάχους
    for x in (METOPO_X_CM, EXO_X_CM):
        assert _emvado_cm2(P, Tn, x) == pytest.approx(_emvado_cm2(P, T, x))


def test_plaka_idia() -> None:
    P, T = _plaka()
    Tn, _cnt = _aplopoiisi(P, T)
    assert GLB.signed_volume(P, Tn) == pytest.approx(GLB.signed_volume(P, T), rel=1e-9)


def test_xoris_kleidoma_to_kelyfos_kleinei() -> None:
    """Όπως η 1.7: το κέλυφος κλείνει σε λίγα τρίγωνα με Hausdorff κάτω από το όριο των 5 χιλ., άρα ο έλεγχος το
    δέχεται, ενώ οι ακμές του μετακινούνται πολύ περισσότερο από 1/4 του πάχους."""
    P, T = _xroma()
    Tn, cnt = _aplopoiisi(P, T, KLEIDOMA_AIXMIS=False)
    assert "kleidoma" not in cnt
    assert cnt["haus_max_kelyfos"] <= GLB.SETTINGS["APOKLISI_KELYFOS_CM"]
    d = apoklisi_akmon(P[T] / 100.0, P[Tn] / 100.0)
    assert d is not None
    assert d > PAXOS_CM / 100.0
