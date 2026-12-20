"""3D-ΟΠΗ-01 (#84): ακμές αιχμής (όρια, οπές) ενός πλέγματος και μέγιστη απόκλισή τους ανάμεσα σε δύο πλέγματα.

Διάγνωση του βήματος 1: η ίδια στρώση (πλάκα, ενδοδαπέδια, πλακάκι) από το IFC και από το GLB της σελίδας. Αν η
απλοποίηση μετακινεί την ακμή μιας οπής διέλευσης (14x8), η απόκλιση φαίνεται εδώ σε μέτρα, ανά στοιχείο.

- `akmes_aixmis`: ακμές με ένα μόνο τρίγωνο (ανοιχτό όριο), με > 2 τρίγωνα, ή με δίεδρη γωνία ≥
  GONIA_AIXMIS_MOIRES (κάθετες με |συνημίτονο| ≤ cos 30°). Οι κορυφές ενώνονται σε πλέγμα ENOSI_M πριν από το
  ταίριασμα· η φορά των τριγώνων δεν παίζει ρόλο. Συνεπίπεδα τρίγωνα (εσωτερικές ακμές της τριγωνοποίησης) δεν
  μετρούν.
- `apoklisi_akmon`: συμμετρική απόσταση Hausdorff ανάμεσα στις ακμές αιχμής των δύο πλεγμάτων, με δείγματα ανά
  VIMA_M πάνω στις ακμές. 0 = ίδια όρια και οπές. Κριτήριο του #84: ≤ 0,5 χιλ.

Ίδια είσοδος ⇒ ίδιο αποτέλεσμα (χωρίς τυχαιότητα).
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

Pinakas = NDArray[np.float64]

GONIA_AIXMIS_MOIRES = 30.0
ENOSI_M = 1e-6
VIMA_M = 0.002
_MEGETHOS_OMADAS = 2_000_000


def akmes_aixmis(tri: Pinakas, gonia: float = GONIA_AIXMIS_MOIRES) -> Pinakas:
    """Ακμές αιχμής (m, 2, 3) σε σταθερή σειρά."""
    tri = np.asarray(tri, dtype=np.float64).reshape(-1, 3, 3)
    c = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    m = np.linalg.norm(c, axis=1)
    tri, c, m = tri[m > 1e-12], c[m > 1e-12], m[m > 1e-12]
    if not len(tri):
        return np.zeros((0, 2, 3))
    n = c / m[:, None]
    kleidia = np.round(tri.reshape(-1, 3) / ENOSI_M).astype(np.int64)
    koryfes, deiktes = np.unique(kleidia, axis=0, return_inverse=True)
    f = deiktes.reshape(-1, 3)
    akmes = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    trigono = np.tile(np.arange(len(f)), 3)
    monadikes, antistr, plithos = np.unique(akmes, axis=0, return_inverse=True, return_counts=True)
    antistr = antistr.ravel()
    aixmi = plithos != 2
    diples = np.nonzero(plithos == 2)[0]
    if len(diples):
        seira = np.argsort(antistr, kind="stable")
        arxi = np.concatenate([[0], np.cumsum(plithos)[:-1]])
        t0, t1 = trigono[seira[arxi[diples]]], trigono[seira[arxi[diples] + 1]]
        syn = np.abs((n[t0] * n[t1]).sum(axis=1))
        aixmi[diples] = syn <= math.cos(math.radians(gonia)) + 1e-12
    return np.asarray(koryfes[monadikes[aixmi]] * ENOSI_M, dtype=np.float64)


def _deigmata(akmes: Pinakas, vima: float) -> Pinakas:
    if not len(akmes):
        return np.zeros((0, 3))
    mikos = np.linalg.norm(akmes[:, 1] - akmes[:, 0], axis=1)
    k = np.maximum(1, np.ceil(mikos / vima)).astype(np.int64)
    idx = np.repeat(np.arange(len(akmes)), k + 1)
    t = np.concatenate([np.linspace(0.0, 1.0, int(kk) + 1) for kk in k])
    return np.asarray(akmes[idx, 0] + t[:, None] * (akmes[idx, 1] - akmes[idx, 0]), dtype=np.float64)


def _apostasi(p: Pinakas, akmes: Pinakas) -> Pinakas:
    """Μικρότερη απόσταση κάθε σημείου από τα ευθύγραμμα τμήματα."""
    a, ab = akmes[:, 0], akmes[:, 1] - akmes[:, 0]
    ab2 = np.maximum((ab * ab).sum(axis=1), 1e-24)
    ap = np.empty(len(p))
    vima = max(1, _MEGETHOS_OMADAS // max(1, len(akmes)))
    for i in range(0, len(p), vima):
        ap_ = p[i : i + vima, None, :] - a[None]
        t = np.clip(np.einsum("psk,sk->ps", ap_, ab) / ab2, 0.0, 1.0)
        d = ap_ - t[..., None] * ab[None]
        ap[i : i + vima] = np.sqrt((d * d).sum(axis=2)).min(axis=1)
    return ap


def apoklisi_akmon(ifc: Pinakas, glb: Pinakas, vima: float = VIMA_M) -> float | None:
    """Συμμετρική απόσταση Hausdorff (μ.) των ακμών αιχμής· None αν ένα από τα δύο δεν έχει ακμές αιχμής."""
    a, b = akmes_aixmis(ifc), akmes_aixmis(glb)
    if not len(a) or not len(b):
        return None
    return float(max(_apostasi(_deigmata(a, vima), b).max(), _apostasi(_deigmata(b, vima), a).max()))
