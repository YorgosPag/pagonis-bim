"""ΘΚΕ-02 / Κ3 (#188): ασυνέχεια της μόνωσης στις κυρτές ακμές του υποστρώματος (THKE-GONIA).

Κυρτές ακμές: συγκόλληση κορυφών του υποστρώματος (δοκός, υποστύλωμα, πλάκα, φέρων ή εξωτερικός τοίχος) στο
SYGKOLLISI_M, ακμές με ακριβώς 2 τρίγωνα, γωνία κάθετων 45°–135° και κυρτότητα ``(c₂ − c₁)·n₁ < 0``, μήκος ≥
MIKOS_AKMIS_M. Κατακόρυφες ακμές (γωνίες όψεων, ``katakoryfi``) και οριζόντιες (μέτωπο πλάκας προς soffit,
``orizontia``). Και οι δύο όψεις πρέπει να είναι «έξω». Δείγματα ανά VIMA_M· διχοτόμος b = (n₁+n₂)/|n₁+n₂|·
καλυμμένο όταν το σημείο είναι μέσα σε μόνωση ή η ακτίνα κατά b χτυπά μόνωση έως AKTINA_M / cos(φ/2).
Ακάλυπτα δείγματα με διάκενο ≤ DIAKENO_M ενώνονται σε τμήμα· τμήμα < ELAXISTO_TMIMA_M αγνοείται.
Όριο: γωνία από στοιχεία χωρίς κοινές κορυφές (μετά τη συγκόλληση) δεν βγαίνει ως ακμή (την καλύπτει το Κ1).
Τα όρια είναι ρυθμίσεις του γραφείου / ανοχές του μοντέλου, όχι τιμές προτύπου (η αρχή: EAE ETICS §10.2.1).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from .akalypto import _exo, tomeas
from .elegxos import (
    _EPS,
    AKTINA_M,
    VIMA_M,
    Pinakas,
    Stoixeio,
    _kathetoi,
    _thesi,
    aktina_xtypa,
    deigmata,
    mesa_se,
)

SYGKOLLISI_M = 0.001
GONIA_MIN_DEG = 45.0
GONIA_MAX_DEG = 135.0
MIKOS_AKMIS_M = 0.10
DIAKENO_M = 0.02
ELAXISTO_TMIMA_M = 0.05
KONTA_MONOSI_M = 0.50
_KATAKORYFI = 0.9  # |u_z| ≥ → κατακόρυφη· ≤ 1 − … → οριζόντια: |u_z| ≤ _ORIZONTIA
_ORIZONTIA = 0.1


def _akmes(tri: Pinakas) -> tuple[Pinakas, Pinakas, NDArray[np.int64], NDArray[np.int64]]:
    """Ακμές με ακριβώς 2 τρίγωνα: (άκρο 0, άκρο 1, τρίγωνο 1, τρίγωνο 2) μετά τη συγκόλληση κορυφών."""
    kor = np.rint(tri.reshape(-1, 3) / SYGKOLLISI_M).astype(np.int64)
    _, vid_ = np.unique(kor, axis=0, return_inverse=True)
    vid = np.asarray(vid_).reshape(len(tri), 3)
    simeia = np.zeros((int(vid.max()) + 1, 3))
    simeia[vid.ravel()] = tri.reshape(-1, 3)
    a = np.concatenate([vid[:, k] for k in range(3)])
    b = np.concatenate([vid[:, (k + 1) % 3] for k in range(3)])
    tt = np.tile(np.arange(len(tri)), 3)
    ok = a != b
    a, b, tt = a[ok], b[ok], tt[ok]
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    klidi = lo * (int(vid.max()) + 1) + hi
    seira = np.argsort(klidi, kind="stable")
    sk = klidi[seira]
    n = len(sk)
    idx = np.arange(n)
    ekt = np.append(sk[1:], -1)  # επόμενο κλειδί
    prin = np.insert(sk[:-1], 0, -1)  # προηγούμενο
    meta = np.append(sk[2:], [-1, -1])  # το μεθεπόμενο
    arxi = np.nonzero((ekt == sk) & (prin != sk) & (meta != sk) & (idx + 1 < n))[0]
    i1, i2 = seira[arxi], seira[arxi + 1]
    return simeia[lo[i1]], simeia[hi[i1]], tt[i1], tt[i2]


def gonies(st: list[Stoixeio], monoseis: list[Stoixeio], voras: tuple[float, float]) -> list[dict[str, Any]]:
    """Ευρήματα THKE-GONIA (ακάλυπτα τμήματα κυρτών ακμών του υποστρώματος)."""
    ypo = [s for s in st if s.ypostroma and not s.monosi and not s.provolos]
    if not monoseis or not ypo:
        return []
    tri = np.concatenate([s.tri for s in ypo])
    idistoixeiou = np.concatenate([np.full(len(s.tri), j) for j, s in enumerate(ypo)])
    n, emv = _kathetoi(tri)
    p0, p1, t1, t2 = _akmes(tri)
    if not len(p0):
        return []
    kentro = tri.mean(axis=1)
    d = np.einsum("ij,ij->i", n[t1], n[t2])
    mikos = np.linalg.norm(p1 - p0, axis=1)
    u = (p1 - p0) / np.where(mikos > 0, mikos, 1.0)[:, None]
    uz = np.abs(u[:, 2])
    kyrti = np.einsum("ij,ij->i", kentro[t2] - kentro[t1], n[t1]) < 0
    ok = (
        (emv[t1] > 1e-12)
        & (emv[t2] > 1e-12)
        & (d >= np.cos(np.radians(GONIA_MAX_DEG)))
        & (d <= np.cos(np.radians(GONIA_MIN_DEG)))
        & kyrti
        & (mikos >= MIKOS_AKMIS_M)
        & ((uz >= _KATAKORYFI) | (uz <= _ORIZONTIA))
    )
    if not ok.any():
        return []
    p0, p1, t1, t2, d, mikos, u, uz = (x[ok] for x in (p0, p1, t1, t2, d, mikos, u, uz))
    n1, n2 = n[t1], n[t2]
    # δείγματα κατά μήκος κάθε ακμής
    nseg = np.maximum(1, np.ceil(mikos / VIMA_M).astype(np.int64))
    ei = np.repeat(np.arange(len(p0)), nseg)
    si = np.arange(len(ei)) - np.repeat(np.cumsum(nseg) - nseg, nseg)
    vima = (mikos / nseg)[ei]
    p = p0[ei] + u[ei] * ((si + 0.5) * vima)[:, None]
    empodia = [s.tri for s in st if s.empodio and not s.monosi]
    tri_emp = np.concatenate(empodia) if empodia else np.zeros((0, 3, 3))
    olo = np.concatenate([s.tri.reshape(-1, 3) for s in st])
    diagonios = float(np.linalg.norm(olo.max(axis=0) - olo.min(axis=0))) + 2.0
    exo = _exo(p + n1[ei] * _EPS, n1[ei], tri_emp, diagonios) & _exo(p + n2[ei] * _EPS, n2[ei], tri_emp, diagonios)
    tri_mon = np.concatenate([s.tri for s in monoseis])
    b = n1[ei] + n2[ei]
    b = b / np.linalg.norm(b, axis=1)[:, None]
    o = p + b * _EPS
    akalypto = np.zeros(len(p), dtype=bool)
    if exo.any():
        e = np.nonzero(exo)[0]
        mikos_aktinas = AKTINA_M / np.sqrt((1.0 + d[ei[e]]) / 2.0)
        kalymmeno = mesa_se(o[e], monoseis) >= 0
        for mk in np.unique(mikos_aktinas):
            m = mikos_aktinas == mk
            kalymmeno[m] |= aktina_xtypa(o[e][m], b[e][m], tri_mon, float(mk))
        akalypto[e] = ~kalymmeno
    if not akalypto.any():
        return []
    pm, _, tim = deigmata(tri_mon, VIMA_M * 2.5)
    idistmon = np.concatenate([np.full(len(s.tri), j) for j, s in enumerate(monoseis)])
    evrimata: list[dict[str, Any]] = []
    for k in np.unique(ei[akalypto]):
        theseis = np.nonzero(akalypto & (ei == k))[0]
        indices = si[theseis]
        step = float(mikos[k] / nseg[k])
        tmimata: list[list[int]] = [[int(indices[0]), int(indices[0])]]
        for i in indices[1:]:
            if (int(i) - tmimata[-1][1] - 1) * step <= DIAKENO_M:
                tmimata[-1][1] = int(i)
            else:
                tmimata.append([int(i), int(i)])
        for a_, z_ in tmimata:
            ar, te = a_ * step, (z_ + 1) * step
            if te - ar < ELAXISTO_TMIMA_M:
                continue
            A = p0[k] + u[k] * ar
            Z = p0[k] + u[k] * te
            kentro_ = (A + Z) / 2
            bk = b[int(np.nonzero(ei == k)[0][0])]
            bh = np.array([bk[0], bk[1], 0.0])
            if np.linalg.norm(bh) < 1e-9:
                bh = np.array([0.0, 1.0, 0.0])
            to = tomeas(bh, voras)
            konta = sorted(
                {
                    monoseis[int(idistmon[tim[j]])].kleidi
                    for j in np.nonzero(np.linalg.norm(pm - kentro_, axis=1) <= KONTA_MONOSI_M)[0]
                }
            )
            eidos = "katakoryfi" if uz[k] >= _KATAKORYFI else "orizontia"
            gids = sorted({ypo[int(idistoixeiou[t1[k]])].kleidi, ypo[int(idistoixeiou[t2[k]])].kleidi})
            mk_ = te - ar
            evrimata.append(
                {
                    "kodikos": "THKE-GONIA",
                    "global_ids": gids,
                    "thesi_m": _thesi(kentro_),
                    "emvado_m2": None,
                    "ogkos_m3": None,
                    "keimeno": (
                        f"ασυνέχεια μόνωσης στην κυρτή ακμή ({'κατακόρυφη' if eidos == 'katakoryfi' else 'οριζόντια'}) "
                        f"μήκους {mk_:.2f} m, προσανατολισμός {to}"
                    ),
                    "prosanatolismos": to,
                    "eidos": eidos,
                    "arxi_m": [round(float(x), 3) for x in A],
                    "telos_m": [round(float(x), 3) for x in Z],
                    "mikos_m": round(float(mk_), 3),
                    "monoseis_konta": konta,
                }
            )
    return evrimata
