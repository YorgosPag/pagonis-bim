"""ΘΚΕ-02 / Κ1 (#188): ακάλυπτο φέρον που βλέπει έξω, κοντά σε μόνωση (THKE-AKALYPTO-FERON).

Δείγματα (ανά VIMA_M) στις όψεις του υποστρώματος (δοκός, υποστύλωμα, πλάκα, φέρων ή εξωτερικός τοίχος) με
|n_z| ≤ 0,3. Εύρημα όταν το δείγμα είναι ακάλυπτο (ούτε μέσα σε μόνωση ούτε μόνωση ≤ AKTINA_M κατά την κάθετη)
ΚΑΙ «έξω» ΚΑΙ ≤ ELAXISTO_MIKOS_M από μόνωση. «Έξω»: από o = p + n·1 χιλ. τουλάχιστον μία από τέσσερις
ακτίνες (n, n στραμμένο ±30° στην κάτοψη, (n_h + z)/√2) δεν συναντά εμπόδιο (στερεά και κουφώματα, όχι μόνωση).
Ο έλεγχος «έξω» γίνεται μόνο στα ακάλυπτα δείγματα και ανά κελί ΚΕΛΙ_ΕΞΩ_M (απόδοση).
Ανά συνεκτική περιοχή > ANOXI_EMVADOU_M2: εμβαδό, κέντρο, προσανατολισμός (8 τομείς από TrueNorth),
``pterygio`` (η περιοχή είναι έξω από το εξωτερικό επίπεδο της κοντινότερης μόνωσης) και ``kampylo``.
Όρια: ρυθμίσεις του γραφείου / ανοχές του μοντέλου, όχι τιμές προτύπου.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from .elegxos import (
    _EPS,
    AKTINA_M,
    ANOXI_EMVADOU_M2,
    ELAXISTO_MIKOS_M,
    VIMA_M,
    Pinakas,
    Stoixeio,
    _kathetoi,
    _thesi,
    aktina_xtypa,
    deigmata,
    mesa_se,
    perioxes_me_deiktes,
)

MAX_NZ = 0.3  # όψεις υποστρώματος: |n_z| ≤ 0,3
KELI_EXO_M = 0.5
GONIA_AKTINAS_DEG = 30.0
KAMPYLO_DEG = 15.0  # εύρος κατευθύνσεων κάθετης στην κάτοψη, πάνω από το οποίο η περιοχή είναι καμπύλη
TOMEIS = ("B", "BA", "A", "NA", "N", "ND", "D", "BD")  # από τον βορρά, δεξιόστροφα


def tomeas(kathetos: Pinakas, voras: tuple[float, float]) -> str:
    """Ο τομέας (8) του οριζόντιου διανύσματος ``kathetos`` ως προς το TrueNorth ``voras`` (x, y)."""
    t = np.asarray(voras, dtype=np.float64)
    t = t / (np.linalg.norm(t) or 1.0)
    e = np.array([t[1], -t[0]])
    az = float(np.degrees(np.arctan2(kathetos[:2] @ e, kathetos[:2] @ t))) % 360.0
    return TOMEIS[round(az / 45.0) % 8]


def _kontino(p: Pinakas, q: Pinakas, mikos: float) -> tuple[NDArray[np.bool_], NDArray[np.int64]]:
    """Για κάθε σημείο του p: υπάρχει σημείο του q σε απόσταση ≤ mikos; και ο δείκτης του κοντινότερου."""
    ok = np.zeros(len(p), dtype=bool)
    kontinotero = np.zeros(len(p), dtype=np.int64)
    if not len(q) or not len(p):
        return ok, kontinotero
    kelia: dict[tuple[int, ...], list[int]] = {}
    for i, k in enumerate(map(tuple, np.floor(q / mikos).astype(np.int64).tolist())):
        kelia.setdefault(k, []).append(i)
    omades: dict[tuple[int, ...], list[int]] = {}
    for i, k in enumerate(map(tuple, np.floor(p / mikos).astype(np.int64).tolist())):
        omades.setdefault(k, []).append(i)
    for k, mel in omades.items():
        ypo: list[int] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    ypo.extend(kelia.get((k[0] + dx, k[1] + dy, k[2] + dz), []))
        if not ypo:
            continue
        yy = np.asarray(ypo, dtype=np.int64)
        for i0 in range(0, len(mel), 2000):
            ii = np.asarray(mel[i0 : i0 + 2000], dtype=np.int64)
            d = np.linalg.norm(p[ii][:, None, :] - q[yy][None, :, :], axis=2)
            j = d.argmin(axis=1)
            ok[ii] = d[np.arange(len(ii)), j] <= mikos
            kontinotero[ii] = yy[j]
    return ok, kontinotero


def _exo(o: Pinakas, n: Pinakas, tri_empodion: Pinakas, diagonios: float) -> NDArray[np.bool_]:
    """«Έξω»: τουλάχιστον μία από τις ακτίνες δεν βρίσκει εμπόδιο (ανά κελί KELI_EXO_M, ένας αντιπρόσωπος)."""
    if not len(o):
        return np.zeros(0, dtype=bool)
    kelia: dict[tuple[int, ...], list[int]] = {}
    for i, k in enumerate(map(tuple, np.floor(o / KELI_EXO_M).astype(np.int64).tolist())):
        kelia.setdefault(k, []).append(i)
    antipr = np.asarray([kelia[k][0] for k in sorted(kelia)], dtype=np.int64)
    nn = n[antipr]
    oo = o[antipr]
    nh = nn.copy()
    nh[:, 2] = 0.0
    m = np.linalg.norm(nh, axis=1)
    nh = nh / np.where(m > 1e-9, m, 1.0)[:, None]
    th = np.radians(GONIA_AKTINAS_DEG)
    c, s = np.cos(th), np.sin(th)

    def strofi(v: Pinakas, sg: float) -> Pinakas:
        return np.stack([v[:, 0] * c - sg * s * v[:, 1], sg * s * v[:, 0] + c * v[:, 1], v[:, 2]], axis=1)

    ano = (nh + np.array([0.0, 0.0, 1.0])) / np.sqrt(2.0)
    exo = np.zeros(len(antipr), dtype=bool)
    for d in (nh, strofi(nh, 1.0), strofi(nh, -1.0), ano):
        d = np.where(np.linalg.norm(d, axis=1)[:, None] > 1e-9, d, nn)
        exo |= ~aktina_xtypa(oo, d, tri_empodion, diagonios)
    ap = np.zeros(len(o), dtype=bool)
    for j, k in enumerate(sorted(kelia)):
        ap[kelia[k]] = exo[j]
    return ap


def _pterygio(kentro: Pinakas, kath: Pinakas, pm: Pinakas, nm: Pinakas) -> bool:
    """Η περιοχή είναι έξω από το εξωτερικό επίπεδο της κοντινότερης μόνωσης με παρόμοιο προσανατολισμό."""
    ypo = np.nonzero(nm @ kath > 0.7)[0]
    if not len(ypo):
        return False
    d = np.linalg.norm(pm[ypo] - kentro, axis=1)
    j = int(ypo[int(d.argmin())])
    return bool(float((kentro - pm[j]) @ nm[j]) > 1e-3)


def akalypto_feron(
    st: list[Stoixeio], monoseis: list[Stoixeio], voras: tuple[float, float], tri_kel: Pinakas | None = None
) -> list[dict[str, Any]]:
    """Ευρήματα THKE-AKALYPTO-FERON. Η ζώνη κάτω από πλάκα κελύφους (``tri_kel``) ανήκει στο THKE-KENO."""
    ypostromata = [s for s in st if s.ypostroma and not s.monosi and not s.provolos]
    if not monoseis or not ypostromata:
        return []
    tri_mon = np.concatenate([s.tri for s in monoseis])
    empodia = [s.tri for s in st if s.empodio and not s.monosi]
    tri_emp = np.concatenate(empodia) if empodia else np.zeros((0, 3, 3))
    sterea = [s for s in st if s.stereo and not s.monosi]
    olo = np.concatenate([s.tri.reshape(-1, 3) for s in st])
    diagonios = float(np.linalg.norm(olo.max(axis=0) - olo.min(axis=0))) + 2.0
    # σημεία (και κάθετες) πάνω στη μόνωση, για την εγγύτητα και το πτερύγιο
    pm, _, tim = deigmata(tri_mon, VIMA_M * 2.5)
    nm = _kathetoi(tri_mon)[0][tim]
    evrimata: list[dict[str, Any]] = []
    for s in sorted(ypostromata, key=lambda x: x.kleidi):
        n, _ = _kathetoi(s.tri)
        m = np.abs(n[:, 2]) <= MAX_NZ
        if not m.any():
            continue
        p, w, ti = deigmata(s.tri[m], VIMA_M)
        nn = n[m][ti]
        o = p + nn * _EPS
        mesa = mesa_se(o, sterea)
        idio = next((j for j, x in enumerate(sterea) if x is s), -2)
        eleftero = (mesa < 0) | (mesa == idio)
        o, nn, p, w = o[eleftero], nn[eleftero], p[eleftero], w[eleftero]
        if not len(o):
            continue
        if s.feron and tri_kel is not None and len(tri_kel):
            pano = np.broadcast_to(np.array([0.0, 0.0, 1.0]), o.shape)
            zoni = aktina_xtypa(o, pano, tri_kel, ELAXISTO_MIKOS_M)  # το καλύπτει το THKE-KENO
            o, nn, p, w = o[~zoni], nn[~zoni], p[~zoni], w[~zoni]
            if not len(o):
                continue
        akalypto = ~((mesa_se(o, monoseis) >= 0) | aktina_xtypa(o, nn, tri_mon, AKTINA_M))
        o, nn, p, w = o[akalypto], nn[akalypto], p[akalypto], w[akalypto]
        if not len(o):
            continue
        konta, jm = _kontino(p, pm, ELAXISTO_MIKOS_M)
        o, nn, p, w, jm = o[konta], nn[konta], p[konta], w[konta], jm[konta]
        if not len(o):
            continue
        exo = _exo(o, nn, tri_emp, diagonios)
        o, nn, p, w, jm = o[exo], nn[exo], p[exo], w[exo], jm[exo]
        # ξεχωριστές περιοχές ανά πλευρά (άξονας ± φορά): δεν ενώνονται οι δύο όψεις ενός τοίχου
        pleura = np.argmax(np.abs(nn[:, :2]), axis=1) * 2 + (
            np.take_along_axis(nn[:, :2], np.argmax(np.abs(nn[:, :2]), axis=1)[:, None], axis=1)[:, 0] < 0
        )
        perioxes = []
        for pl in sorted(set(pleura.tolist())):
            mm = np.nonzero(pleura == pl)[0]
            perioxes += [(e, k, mm[ix]) for e, k, ix in perioxes_me_deiktes(p[mm], w[mm])]
        for emv, kentro, idx in perioxes:
            if emv <= ANOXI_EMVADOU_M2:
                continue
            kath = (nn[idx] * w[idx, None]).sum(axis=0)
            kh = np.array([kath[0], kath[1], 0.0])
            mk = float(np.linalg.norm(kh))
            kh = kh / mk if mk > 1e-9 else np.array([0.0, 1.0, 0.0])
            gonies = np.degrees(np.arctan2(nn[idx, 1], nn[idx, 0]))
            ref = float(np.degrees(np.arctan2(kh[1], kh[0])))
            diafora = (gonies - ref + 180.0) % 360.0 - 180.0
            kampylo = bool(diafora.max() - diafora.min() > KAMPYLO_DEG)
            pterygio = _pterygio(kentro, kh, pm, nm)
            to = tomeas(kh, voras)
            evrimata.append(
                {
                    "kodikos": "THKE-AKALYPTO-FERON",
                    "global_ids": [s.kleidi],
                    "thesi_m": _thesi(kentro),
                    "emvado_m2": round(emv, 3),
                    "ogkos_m3": None,
                    "keimeno": (
                        f"ακάλυπτη όψη φέροντος {emv:.2f} m² προς τα έξω, ≤ {ELAXISTO_MIKOS_M:.2f} m από μόνωση, "
                        f"χωρίς μόνωση σε απόσταση ≤ {AKTINA_M:.2f} m (προσανατολισμός {to}"
                        f"{', πτερύγιο' if pterygio else ''}{', καμπύλη' if kampylo else ''})"
                    ),
                    "prosanatolismos": to,
                    "pterygio": pterygio,
                    "kampylo": kampylo,
                }
            )
    return evrimata
