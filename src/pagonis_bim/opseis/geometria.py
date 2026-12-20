"""3D-ΕΠΙΚ-01 (#107): πραγματικό πάχος στρώσης και συμπτωματικές όψεις, πάνω σε τρίγωνα (κόσμος, μέτρα).

- `paxos`: μικρότερη απόσταση ανάμεσα σε αντικριστές παράλληλες όψεις του ίδιου στοιχείου (ακτίνα από κάθε δείγμα
  όψης προς τα μέσα, μόνο σε τρίγωνα με αντίθετη κάθετη). Για κέλυφος χρώματος 5 χιλ. γύρω από πλάκα δίνει 5 χιλ.,
  ενώ το μικρότερο μέγεθος του κουτιού (σημερινό `thin` του `montelo_3d_glb.py`) δίνει το ύψος της πλάκας.
- `orio_aplopoiisis`: όριο σφάλματος ≤ 1/4 του πάχους· κάτω από ELAXISTO_PAXOS_M (1 εκ.) καμία απλοποίηση (None).
- `sympiptouses`: ζεύγη στοιχείων με όψεις στο ίδιο επίπεδο (≤ ANOXI_EPIPEDOU_M) και ίδια φορά κάθετης, με κοινό
  εμβαδό > ELAXISTO_EMVADO_M2 (z-fighting, όπως το Duplicates του Navisworks). Αντίθετες κάθετες = κανονική επαφή.

Χωρίς IFC και χωρίς GLB εδώ: η είσοδος είναι τρίγωνα (n, 3, 3), ώστε ο ίδιος έλεγχος να τρέχει και στις δύο
πλευρές (βήματα 2 και 3 του #107). Ίδια είσοδος ⇒ ίδιο αποτέλεσμα (σταθερή σειρά, στρογγύλεμα στο χιλιοστό).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from ..keluphos.elegxos import Pinakas, _kathetoi, _omades, _tomes, deigmata

ANOXI_EPIPEDOU_M = 0.0005  # #107 βήμα 2: «≤ 0,5 χιλ.»
ELAXISTO_EMVADO_M2 = 0.01
ELAXISTO_PAXOS_M = 0.01  # #107 βήμα 1: «για στοιχεία κάτω από 1 εκ. καμία απλοποίηση»
VIMA_M = 0.05
_ANTITHETES = -0.999
_IDIA_FORA = 0.999
_ELAXISTI_APOSTASI_M = 1e-6


def paxos(tri: Pinakas, vima: float = VIMA_M) -> float | None:
    """Μικρότερη απόσταση αντικριστών παράλληλων όψεων του στοιχείου, ή None αν δεν υπάρχουν (π.χ. μία όψη)."""
    n, emv = _kathetoi(tri)
    m = emv > 1e-12
    tri, n = tri[m], n[m]
    if not len(tri):
        return None
    p, _, ti = deigmata(tri, vima)
    elaxisto = np.inf
    for i in np.unique(ti):
        antikrystes = (n @ n[i]) < _ANTITHETES
        if not antikrystes.any():
            continue
        s = ti == i
        d = np.repeat(-n[i][None, :], int(s.sum()), axis=0)
        t = _tomes(p[s], d, tri[antikrystes], 1e-9)
        t = t[t > _ELAXISTI_APOSTASI_M]
        if len(t):
            elaxisto = min(elaxisto, float(t.min()))
    return None if not np.isfinite(elaxisto) else elaxisto


def orio_aplopoiisis(tri: Pinakas, orio_m: float) -> float | None:
    """Όριο σφάλματος απλοποίησης: min(orio_m, πάχος / 4)· None = καμία απλοποίηση (πάχος < 1 εκ. ή άγνωστο)."""
    t = paxos(tri)
    if t is None or t < ELAXISTO_PAXOS_M:
        return None
    return min(orio_m, t / 4)


def _sto_epipedo(p: Pinakas, n: Pinakas, tri: Pinakas, anoxi: float) -> NDArray[np.bool_]:
    """Σημεία (κάθετη n) πάνω σε τρίγωνο ίδιας φοράς, σε απόσταση επιπέδου ≤ anoxi."""
    nt, emv = _kathetoi(tri)
    tri, nt = tri[emv > 1e-12], nt[emv > 1e-12]
    if not len(tri) or not len(p):
        return np.zeros(len(p), dtype=bool)
    a, v0, v1 = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    ap = np.zeros(len(p), dtype=bool)
    for s in _omades(len(p), len(tri)):
        v2 = p[s, None, :] - a[None]
        idia = np.einsum("pk,tk->pt", n[s], nt) > _IDIA_FORA
        konta = np.abs(np.einsum("ptk,tk->pt", v2, nt)) <= anoxi
        d20, d21 = np.einsum("ptk,tk->pt", v2, v0), np.einsum("ptk,tk->pt", v2, v1)
        bv = (d11 * d20 - d01 * d21) / den
        bw = (d00 * d21 - d01 * d20) / den
        ap[s] = (idia & konta & (bv >= -1e-9) & (bw >= -1e-9) & (bv + bw <= 1 + 1e-9)).any(axis=1)
    return ap


def sympiptouses(
    stoixeia: dict[str, Pinakas], anoxi: float = ANOXI_EPIPEDOU_M, vima: float = VIMA_M
) -> list[dict[str, Any]]:
    """Ζεύγη στοιχείων με συμπτωματικές όψεις ίδιας φοράς: [{"stoixeia": [α, β], "emvado_m2": …}], σταθερή σειρά."""
    kleidia = sorted(stoixeia)
    ap: list[dict[str, Any]] = []
    for i, a in enumerate(kleidia):
        ta = stoixeia[a]
        if not len(ta):
            continue
        n, _ = _kathetoi(ta)
        p, w, ti = deigmata(ta, vima)
        for b in kleidia[i + 1 :]:
            tb = stoixeia[b]
            if not len(tb):
                continue
            kato, pano = tb.reshape(-1, 3).min(axis=0) - anoxi, tb.reshape(-1, 3).max(axis=0) + anoxi
            mesa = np.all((p >= kato) & (p <= pano), axis=1)
            if not mesa.any():
                continue
            emv = float(w[mesa][_sto_epipedo(p[mesa], n[ti][mesa], tb, anoxi)].sum())
            if emv > ELAXISTO_EMVADO_M2:
                ap.append({"stoixeia": [a, b], "emvado_m2": round(emv, 3)})
    return ap
