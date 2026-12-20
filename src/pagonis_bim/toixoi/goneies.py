"""ΤΟΙΧ-01 φάση 2: χωρισμός τοίχου σε σχήμα Γ / Τ / Π / σταυρού σε ευθύγραμμα τμήματα (ένα ανά λωρίδα της κάτοψης).

Για ένα συνεκτικό κομμάτι που δεν είναι ευθύγραμμο:

1. κάτοψη = ένωση των προβολών των τριγώνων (shapely), απλοποίηση στο χιλιοστό·
2. στροφή ώστε η μεγαλύτερη ακμή να γίνει άξονας x· η κάτοψη πρέπει να είναι **ορθογωνική** (κάθε ακμή παράλληλη
   σε x ή y), αλλιώς παράκαμψη·
3. πλέγμα από τις συντεταγμένες των κορυφών και **άπληστη επιλογή του μακρύτερου ορθογωνίου** από τα ελεύθερα κελιά:
   ο μακρύτερος τοίχος «περνά» από τη γωνία και ο κάθετος σταματά πάνω του, όπως ο κανόνας ένωσης των τοίχων στο
   Revit / ArchiCAD (ένας τοίχος συνεχίζει, ο άλλος κουμπώνει)·
4. κάθε λωρίδα γίνεται πρίσμα από το χαμηλότερο ως το ψηλότερο σημείο του αρχικού mesh μέσα στη λωρίδα·
5. ο όγκος των πρισμάτων πρέπει να είναι ίσος με του αρχικού (ανοχή 0,5 %, όπως στο ΤΟΙΧ-01)· αλλιώς (μεταβλητό
   ύψος, κενά, παράθυρα ως τρύπες στο mesh) το κομμάτι μένει όπως ήταν και γράφεται η αιτία.

Καμία εικασία: ό,τι δεν χωρίζεται με ακρίβεια μένει ακέραιο.
"""

from __future__ import annotations

import math

import numpy as np
import shapely
from numpy.typing import NDArray
from shapely import Polygon
from shapely.affinity import rotate

ANOXI_OGKOU = 0.005  # 0,5 %: κριτήριο αποδοχής ΤΟΙΧ-01
_PRISMA = np.asarray(
    [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
     (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)],
    dtype=np.int64,
)  # fmt: skip

Kommati = tuple[NDArray[np.float64], NDArray[np.int64]]


def _katopsi(simeia: NDArray[np.float64], tri: NDArray[np.int64], xil: float) -> Polygon | None:
    a, b, c = simeia[tri[:, 0], :2], simeia[tri[:, 1], :2], simeia[tri[:, 2], :2]
    emv = np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / 2
    trigona = [Polygon([tuple(a[i]), tuple(b[i]), tuple(c[i])]) for i in np.flatnonzero(emv > xil * xil)]
    if not trigona:
        return None
    k = shapely.union_all(trigona).buffer(xil / 2, join_style="mitre").buffer(-xil / 2, join_style="mitre")
    k = k.simplify(xil / 2)
    return k if isinstance(k, Polygon) and not k.is_empty else None


def _gonia(k: Polygon) -> float:
    s = np.asarray(k.exterior.coords)
    d = np.diff(s, axis=0)
    i = int(np.argmax(np.hypot(d[:, 0], d[:, 1])))
    return math.atan2(d[i, 1], d[i, 0])


def _orthogoniki(k: Polygon, xil: float) -> bool:
    for daktylios in (k.exterior, *k.interiors):
        d = np.diff(np.asarray(daktylios.coords), axis=0)
        if not np.all((np.abs(d[:, 0]) <= xil) | (np.abs(d[:, 1]) <= xil)):
            return False
    return True


def _aksones(times: NDArray[np.float64], xil: float) -> NDArray[np.float64]:
    t = np.sort(times)
    kratao = [t[0]]
    for x in t[1:]:
        if x - kratao[-1] > xil:
            kratao.append(x)
    return np.asarray(kratao)


def _orthogonia(mesa: NDArray[np.bool_], xs: NDArray[np.float64], ys: NDArray[np.float64]) -> list[tuple[int, ...]]:
    """Άπληστα: κάθε φορά το ελεύθερο ορθογώνιο κελιών με τη μεγαλύτερη μακριά πλευρά (μετά εμβαδό, μετά θέση)."""
    eleuthera = mesa.copy()
    apotelesma: list[tuple[int, ...]] = []
    while eleuthera.any():
        kalytero: tuple[tuple[float, float, int, int, int, int], tuple[int, ...]] | None = None
        ny = eleuthera.shape[0]
        for i1 in range(ny):
            maska = np.ones(eleuthera.shape[1], dtype=bool)
            for i2 in range(i1, ny):
                maska &= eleuthera[i2]
                if not maska.any():
                    break
                ypsos = float(ys[i2 + 1] - ys[i1])
                m = np.concatenate(([0], maska.astype(np.int8), [0]))
                arxes = np.flatnonzero(np.diff(m) == 1)
                telh = np.flatnonzero(np.diff(m) == -1)
                for j1, j2 in zip(arxes.tolist(), telh.tolist(), strict=True):
                    platos = float(xs[j2] - xs[j1])
                    vathmos = (max(platos, ypsos), platos * ypsos, -i1, -j1, i2, j2)
                    if kalytero is None or vathmos > kalytero[0]:
                        kalytero = (vathmos, (i1, i2, j1, j2))
        assert kalytero is not None
        i1, i2, j1, j2 = kalytero[1]
        eleuthera[i1 : i2 + 1, j1:j2] = False
        apotelesma.append((i1, i2, j1, j2))
    return apotelesma


def lorides(simeia: NDArray[np.float64], tri: NDArray[np.int64], xil: float, arxiko: float) -> list[Kommati] | str:
    """Ευθύγραμμα τμήματα (σημεία, τρίγωνα από 0) ενός κομματιού σε σχήμα Γ / Τ, ή η αιτία που δεν χωρίζεται.

    ``xil`` = ένα χιλιοστό σε μονάδες αρχείου (ανοχή συντεταγμένων)· ``arxiko`` = όγκος του κομματιού.
    """
    k = _katopsi(simeia, tri, xil)
    if k is None:
        return "η κάτοψη δεν είναι ένα πολύγωνο"
    th = _gonia(k)
    ks = rotate(k, -th, origin=(0.0, 0.0), use_radians=True)
    if not _orthogoniki(ks, xil):
        return "η κάτοψη δεν είναι ορθογωνική (λοξός ή καμπύλος τοίχος)"
    syn = np.asarray([c for d in (ks.exterior, *ks.interiors) for c in d.coords])
    xs, ys = _aksones(syn[:, 0], xil), _aksones(syn[:, 1], xil)
    cx, cy = np.meshgrid((xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2)
    mesa = shapely.contains_xy(ks, cx, cy)
    orth = _orthogonia(mesa, xs, ys)
    if len(orth) < 2:
        return "ένα μόνο ορθογώνιο"
    cos, sin = math.cos(th), math.sin(th)
    u = simeia[:, 0] * cos + simeia[:, 1] * sin  # στραμμένες συντεταγμένες των κορυφών
    v = -simeia[:, 0] * sin + simeia[:, 1] * cos
    tu, tv, tz = u[tri], v[tri], simeia[tri, 2]  # ανά τρίγωνο: πλαίσιο κάτοψης και στάθμες
    umin, umax, vmin, vmax = tu.min(axis=1), tu.max(axis=1), tv.min(axis=1), tv.max(axis=1)
    kommatia: list[Kommati] = []
    synolo = 0.0
    for i1, i2, j1, j2 in orth:
        x0, x1, y0, y1 = xs[j1], xs[j2], ys[i1], ys[i2 + 1]
        # τρίγωνα που πέφτουν μέσα στη λωρίδα (όχι μόνο ακουμπούν το όριό της): το ύψος της λωρίδας
        mesa_k = (umax > x0 + xil) & (umin < x1 - xil) & (vmax > y0 + xil) & (vmin < y1 - xil)
        if not mesa_k.any():
            return "λωρίδα χωρίς τρίγωνα του αρχικού"
        z0, z1 = float(tz[mesa_k].min()), float(tz[mesa_k].max())
        goneis = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        p = np.asarray([(x * cos - y * sin, x * sin + y * cos, z) for z in (z0, z1) for x, y in goneis])
        kommatia.append((p, _PRISMA.copy()))
        synolo += (x1 - x0) * (y1 - y0) * (z1 - z0)
    if arxiko <= 0 or abs(synolo - arxiko) / arxiko > ANOXI_OGKOU:
        return f"μεταβλητό ύψος ή κενά: όγκος λωρίδων {100 * (synolo / arxiko - 1) if arxiko else 0:+.1f} %"
    return kommatia
