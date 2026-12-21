"""ΥΔΡ-02 (#186): έξοδος κοιλάδας — σε τι καταλήγει το χαμηλό σημείο κάθε στέγης ή δώματος.

Για κάθε ``IfcSlab`` / ``IfcRoof`` ROOF με κλίση άνω επιφάνειας τουλάχιστον ``ELAXISTI_KLISI_STEGIS`` ορίζεται η
«κοιλάδα»: τα σημεία της άνω επιφάνειας που βρίσκονται στο χαμηλότερο ύψος (ως ``ANOXI_KOILADAS_Z_M`` πάνω από αυτό).
Έξοδος είναι οποιοδήποτε κομμάτι υδρορροής (``IfcPipeSegment``) ή σχάρα (``IfcWasteTerminal``) με κορυφή σε οριζόντια
απόσταση ως ``AKTINA_EXODOU_M`` από κάποιο σημείο της κοιλάδας και σε ύψος από ``KATO_ORIO_Z_M`` κάτω ως
``PANO_ORIO_Z_M`` πάνω από αυτή. Κοιλάδα χωρίς έξοδο είναι εύρημα ``DIK-KOILADA`` (προειδοποίηση).

Τα όρια είναι ρυθμίσεις του ελέγχου, όχι αριθμοί προτύπου· γράφονται στην αναφορά. Στέγη χωρίς κλίση (δώμα με
οριζόντια άνω επιφάνεια) δεν έχει ορισμένη κοιλάδα και δεν ελέγχεται εδώ.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

ELAXISTI_KLISI_STEGIS = 0.005  # 0,5 %: κάτω από αυτή η άνω επιφάνεια θεωρείται οριζόντια
ANOXI_KOILADAS_Z_M = 0.05  # σημεία ως 5 εκ. πάνω από το χαμηλότερο ανήκουν στην κοιλάδα
AKTINA_EXODOU_M = 1.0
KATO_ORIO_Z_M = 1.0
PANO_ORIO_Z_M = 0.5
VIMA_AKMIS_M = 0.25  # η ακμή της κοιλάδας ελέγχεται ανά 25 εκ. (ευθύγραμμη ανάμεσα στα άκρα της)
_MIN_NZ = 0.1  # τρίγωνα με κάθετο προς τα πάνω· οι κατακόρυφες παρειές δεν μετρούν


def koilada(v: NDArray[np.float64], t: NDArray[np.int64]) -> dict[str, Any] | None:
    """Κλίση και κοιλάδα της άνω επιφάνειας ενός πλέγματος· ``None`` αν δεν έχει άνω επιφάνεια."""
    if len(t) == 0:
        return None
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    mikos = np.linalg.norm(n, axis=1)
    ok = mikos > 0
    nz = np.zeros(len(t))
    nz[ok] = n[ok, 2] / mikos[ok]
    panw = ok & (nz > _MIN_NZ)
    if not panw.any():
        return None
    emvado = mikos[panw] / 2.0
    klisi = float(np.sum(emvado * np.hypot(n[panw, 0], n[panw, 1]) / n[panw, 2]) / emvado.sum())
    pts = tri[panw].reshape(-1, 3)
    z = float(pts[:, 2].min())
    return {"klisi": klisi, "z_m": z, "simeia": _akmi(pts[pts[:, 2] <= z + ANOXI_KOILADAS_Z_M])}


def _akmi(pts: NDArray[np.float64]) -> NDArray[np.float64]:
    """Τα σημεία της κοιλάδας μαζί με σημεία κάθε ``VIMA_AKMIS_M`` πάνω στην ευθεία ανάμεσα στα άκρα της (ακμή)."""
    xy = np.unique(np.round(pts, 6), axis=0)
    if len(xy) < 2:
        return xy
    c = xy.mean(axis=0)
    u = np.linalg.svd(xy - c)[2][0]
    s = (xy - c) @ u
    n = max(2, int(np.ceil((s.max() - s.min()) / VIMA_AKMIS_M)) + 1)
    return np.concatenate([xy, c + np.linspace(s.min(), s.max(), n)[:, None] * u])


def kontinoteri_exodos(simeia: NDArray[np.float64], z_m: float, ypopsifia: list[NDArray[np.float64]]) -> float | None:
    """Μικρότερη οριζόντια απόσταση (μ.) κοιλάδας → κορυφής εξόδου μέσα στα όρια ύψους· ``None`` αν δεν υπάρχει."""
    kalyptei = [
        k[(k[:, 2] >= z_m - KATO_ORIO_Z_M) & (k[:, 2] <= z_m + PANO_ORIO_Z_M)][:, :2] for k in ypopsifia if len(k)
    ]
    kalyptei = [k for k in kalyptei if len(k)]
    if not kalyptei or len(simeia) == 0:
        return None
    ck = np.concatenate(kalyptei)
    d = np.linalg.norm(simeia[:, None, :2] - ck[None, :, :], axis=2)
    return float(d.min())


def elegxos_koiladon(
    stegi: list[tuple[Any, NDArray[np.float64], NDArray[np.int64]]],
    ypopsifia: list[NDArray[np.float64]],
) -> list[tuple[Any, float, float, float | None]]:
    """(στέγη, κλίση, ύψος κοιλάδας, απόσταση εξόδου) για κάθε στέγη με κοιλάδα χωρίς έξοδο μέσα στην ακτίνα."""
    ap: list[tuple[Any, float, float, float | None]] = []
    for e, v, t in stegi:
        k = koilada(v, t)
        if k is None or k["klisi"] < ELAXISTI_KLISI_STEGIS:
            continue
        d = kontinoteri_exodos(k["simeia"], k["z_m"], ypopsifia)
        if d is None or d > AKTINA_EXODOU_M:
            ap.append((e, k["klisi"], k["z_m"], d))
    return ap
