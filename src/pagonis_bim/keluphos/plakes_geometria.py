"""Γεωμετρική αναγνώριση πλάκας κελύφους (ΘΚΕ-02 / Κ2, #188): γυμνή πλάκα πάνω από ανοιχτό χώρο."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from .elegxos import VIMA_ANIXNEYSIS_M, Pinakas, Stoixeio, _kathetoi, aktina_xtypa, deigmata

APO_KATO_M = 0.30  # απόσταση του σημείου ελέγχου από την όψη της πλάκας
MAKROS_M = 500.0  # «βγαίνει από το μοντέλο»: καμία τομή σε αυτό το μήκος
ELAXISTES_EXODOI_KATO = 3  # (α): τουλάχιστον τόσες από τις 8 ακτίνες βγαίνουν
POSOSTO_KATO = 0.25  # (α): ποσοστό δειγμάτων
MEGISTES_EXODOI_PANO = 2  # (β): το πολύ τόσες από τις 8 βγαίνουν
POSOSTO_PANO = 0.50  # (β): ποσοστό δειγμάτων
_DIEYTHYNSEIS = np.array(
    [[np.cos(k * np.pi / 4), np.sin(k * np.pi / 4), 0.0] for k in range(8)],
    dtype=np.float64,
)


def _exodoi(q: Pinakas, tri: Pinakas) -> NDArray[np.int64]:
    """Πόσες από τις 8 οριζόντιες ακτίνες βγαίνουν (δεν τέμνουν τίποτα) από κάθε σημείο."""
    ap = np.zeros(len(q), dtype=np.int64)
    for d in _DIEYTHYNSEIS:
        ap += ~aktina_xtypa(q, np.broadcast_to(d, q.shape).copy(), tri, MAKROS_M)
    return ap


def plaka_geometria(s: Stoixeio, tri_ola: Pinakas) -> tuple[bool, bool]:
    """(είναι πλάκα κελύφους, αβέβαιη). Αβέβαιη: το (β) ισχύει και ≥ 25 % των δειγμάτων έχουν 1–2 ακτίνες έξω."""
    n, _ = _kathetoi(s.tri)
    kato = n[:, 2] < -0.5
    pano = n[:, 2] > 0.5
    if not kato.any() or not pano.any():
        return False, False
    z = np.array([0.0, 0.0, 1.0])
    pk, _, _ = deigmata(s.tri[kato], VIMA_ANIXNEYSIS_M)
    pp, _, _ = deigmata(s.tri[pano], VIMA_ANIXNEYSIS_M)
    if not len(pk) or not len(pp):
        return False, False
    ek = _exodoi(pk - z * APO_KATO_M, tri_ola)
    ep = _exodoi(pp + z * APO_KATO_M, tri_ola)
    pano_ok = float((ep <= MEGISTES_EXODOI_PANO).mean()) >= POSOSTO_PANO
    if not pano_ok:
        return False, False
    kato_ok = float((ek >= ELAXISTES_EXODOI_KATO).mean()) >= POSOSTO_KATO
    aveveo = (not kato_ok) and float(((ek >= 1) & (ek <= 2)).mean()) >= POSOSTO_KATO
    return kato_ok, aveveo
