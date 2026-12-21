"""Τύπος οριζόντιου κομματιού υδρορροής (ΥΔΡ-02, #186): ανοιχτό λούκι ή κλειστό κουτί, και αν ταιριάζει με τη στήλη.

Ο τύπος βγαίνει από τη γεωμετρία (μόνο ανάγνωση): κλειστό κουτί έχει πάνω επιφάνεια (κάθετος προς τα πάνω)
στο ψηλότερο ύψος πάνω από τον άξονα· ανοιχτό λούκι (π.χ. κατά EN 612) έχει στο ψηλότερο ύψος μόνο τα χείλη
των τοιχωμάτων. **Δεν ελέγχεται διαστασιολόγηση κατά EN 612** (δεν υπάρχει επίσημο PDF στο μητρώο πηγών)·
μόνο ο τύπος και η συμβατότητα πλάτους με τη στήλη, με ανοχή που είναι ρύθμιση του ελέγχου.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

ANOXI_PLATOUS_M = 0.005  # η στήλη μπορεί να είναι ως 5 χιλ. πλατύτερη από το λούκι (ρύθμιση ελέγχου)
_ANOXI_YPSOUS_M = 0.002  # τρίγωνο «στο ψηλότερο ύψος» = όλες οι κορυφές ≥ zmax − 2 χιλ.
_MIN_NZ = 0.5

ANOIXTO = "anoixto"
KLEISTO = "kleisto"


def typos_louk(
    v: NDArray[np.float64], t: NDArray[np.int64], arxi: NDArray[np.float64], telos: NDArray[np.float64]
) -> str:
    """``kleisto`` αν στο κέντρο του άξονα υπάρχει πάνω επιφάνεια στο ψηλότερο ύψος, αλλιώς ``anoixto``."""
    zmax = float(v[:, 2].max())
    p = (arxi[:2] + telos[:2]) / 2
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    nz = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    psila = (np.minimum(np.minimum(a[:, 2], b[:, 2]), c[:, 2]) >= zmax - _ANOXI_YPSOUS_M) & (nz > _MIN_NZ)
    for i in np.flatnonzero(psila):
        if _entos(p, a[i, :2], b[i, :2], c[i, :2]):
            return KLEISTO
    return ANOIXTO


def _entos(p: NDArray[np.float64], a: NDArray[np.float64], b: NDArray[np.float64], c: NDArray[np.float64]) -> bool:
    def e(x: NDArray[np.float64], y: NDArray[np.float64]) -> float:
        return float((y[0] - x[0]) * (p[1] - x[1]) - (y[1] - x[1]) * (p[0] - x[0]))

    s = (e(a, b), e(b, c), e(c, a))
    return all(x >= -1e-9 for x in s) or all(x <= 1e-9 for x in s)


def platos(v: NDArray[np.float64], w: NDArray[np.float64]) -> float:
    """Έκταση των κορυφών κατά το οριζόντιο διάνυσμα ``w`` (πλάτος διατομής)."""
    d = v[:, :2] @ w[:2]
    return float(d.max() - d.min())


def stili_platyteri(louki_v: NDArray[np.float64], stili_v: NDArray[np.float64], w: NDArray[np.float64]) -> float | None:
    """Κατά πόσα μέτρα η στήλη είναι πλατύτερη από το λούκι (κατά ``w``)· ``None`` αν χωράει (εντός ανοχής)."""
    d = platos(stili_v, w) - platos(louki_v, w)
    return d if d > ANOXI_PLATOUS_M else None
