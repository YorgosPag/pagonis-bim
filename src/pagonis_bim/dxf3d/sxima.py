"""Ποιο σχήμα παίρνει ένα στερεό στο DXF: περίγραμμα κάτοψης με ύψος, όταν είναι κατακόρυφο πρίσμα, αλλιώς πλέγμα."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray
from shapely.geometry import Polygon

from ..symfiliosi.geometria import Plegma, enosi, kommatia, tomi

ANOXI = 1e-4  # m: κάτω από αυτό δύο στάθμες ή δύο κορυφές είναι ίδιες
MEGISTA_PERIGRAMMATA = 40  # πάνω από τόσα σε ένα στοιχείο (κάγκελο) το πλέγμα διαβάζεται πιο εύκολα· επιλογή μας
ANOXI_OGKOU = 0.005  # μέρος του όγκου· επιλογή μας


@dataclass(frozen=True)
class Prisma:
    perigrammata: tuple[Any, ...]  # Polygon, ίσως με τρύπες
    z: float
    ypsos: float


def prisma(p: Plegma) -> Prisma | None:
    """Το πλέγμα ως κατακόρυφο πρίσμα: μόνο οριζόντιες όψεις στην κάτω και στην πάνω στάθμη, και κατακόρυφες."""
    v, t = p
    z0, z1 = float(v[t][:, :, 2].min()), float(v[t][:, :, 2].max())
    if z1 - z0 <= ANOXI:
        return None
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    m = np.linalg.norm(n, axis=1)
    ok = m > 1e-10
    nz = np.zeros(len(t))
    nz[ok] = np.abs(n[ok, 2]) / m[ok]
    orizontia = nz > 1 - 1e-6
    if not np.all(orizontia | (nz < 1e-4) | ~ok):
        return None
    z = v[t][:, :, 2]
    kato, pano = orizontia & (z.max(1) < z0 + ANOXI), orizontia & (z.min(1) > z1 - ANOXI)
    if not np.array_equal(orizontia, kato | pano):
        return None
    g0, g1 = (enosi(Polygon(x) for x in v[t[k]][:, :, :2]) for k in (kato, pano))
    if g0.is_empty or g1.is_empty or g0.symmetric_difference(g1).area > 1e-4 * max(g1.area, 1e-4):
        return None
    q = [k.simplify(ANOXI) for k in kommatia(g1)]
    return Prisma(tuple(q), z0, z1 - z0) if q else None


def _ogkos(p: Plegma) -> float:
    a, b, c = (p[0][p[1][:, i]] - p[0][0] for i in range(3))
    return abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum())) / 6


def _se_korifes(g: Any, v: NDArray[np.float64]) -> Any:
    """Οι κορυφές της τομής πάνω στις ακριβείς κορυφές του πλέγματος: η τομή στρογγυλεύει σε κάναβο."""

    def ena(r: Any) -> list[tuple[float, float]]:
        o = []
        for x, y in list(r.coords)[:-1]:
            d = np.abs(v[:, :2] - (x, y)).max(1)
            i = int(d.argmin())
            o.append((float(v[i, 0]), float(v[i, 1])) if d[i] < 3 * ANOXI else (float(x), float(y)))
        return o

    return Polygon(ena(g.exterior), [ena(r) for r in g.interiors])


def stoiva(ps: list[Plegma]) -> tuple[Prisma, ...]:
    """Στερεό με μόνο οριζόντιες και κατακόρυφες όψεις ως πρίσματα το ένα πάνω στο άλλο (τοίχος που πατά σε δύο
    στάθμες, πλάκα με δοκό). Κενό αν έχει κεκλιμένη όψη, αν βγαίνουν πάρα πολλά ή αν δεν βγαίνει ο ίδιος όγκος."""
    r: list[Prisma] = []
    for p in ps:
        v, t = p
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        n = np.cross(b - a, c - a)
        m = np.linalg.norm(n, axis=1)
        ok = m > 1e-10
        nz = np.abs(n[ok, 2]) / m[ok]
        oriz = nz > 1 - 1e-6
        if not np.all(oriz | (nz < 1e-4)):
            return ()
        zz: list[float] = []
        for z in np.sort(v[t[ok][oriz]][:, :, 2].ravel()).tolist():
            if not zz or z - zz[-1] > ANOXI:
                zz.append(z)
        merika: list[Prisma] = []
        for z0, z1 in pairwise(zz):
            q = [k.simplify(ANOXI) for k in kommatia(tomi(p, (z0 + z1) / 2))]
            q = [k for k in (_se_korifes(k, v) for k in q) if k.is_valid and k.area > 1e-6]
            if not q:
                continue
            u = merika[-1] if merika else None
            if (
                u
                and abs(u.z + u.ypsos - z0) < 1e-9
                and enosi(u.perigrammata).symmetric_difference(enosi(q)).area < 1e-6
            ):
                merika[-1] = Prisma(u.perigrammata, u.z, z1 - u.z)
            else:
                merika.append(Prisma(tuple(q), z0, z1 - z0))
        w = sum(k.area * x.ypsos for x in merika for k in x.perigrammata)
        if abs(w - _ogkos(p)) > ANOXI_OGKOU * max(w, 1e-9):
            return ()
        r += merika
    return tuple(r) if 0 < sum(len(kykloi(x)) for x in r) <= MEGISTA_PERIGRAMMATA else ()


def kykloi(p: Prisma) -> list[Any]:
    return [r for k in p.perigrammata for r in (k.exterior, *k.interiors)]


def paxos(g: Any, ypsos: float) -> float:
    """Πάχος πρίσματος: το πλάτος της λωρίδας με ίδιο εμβαδό και περίμετρο (σωστό και σε τοίχο με γωνία), ή το ύψος
    αν είναι μικρότερο, όπως σε πλάκα."""
    p = float(g.exterior.length) / 2
    d = p * p - 4 * Polygon(g.exterior).area
    return min((p - math.sqrt(d)) / 2 if d > 0 else math.sqrt(Polygon(g.exterior).area), ypsos)


def kouti(p: Plegma, thesi: NDArray[np.float64]) -> Prisma | None:
    """Κούφωμα: το ορθογώνιο της κάσας και των φύλλων του στους άξονες του κουφώματος. Μόνο όταν στέκεται όρθιο."""
    if abs(abs(thesi[2, 2]) - 1) > 1e-6:
        return None
    r, o = thesi[:3, :3], thesi[:3, 3]
    w = (p[0][np.unique(p[1])] - o) @ r
    a, b = w.min(0), w.max(0)
    if min(b - a) <= ANOXI:
        return None
    k = [o + r @ np.array([x, y, 0.0]) for x, y in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1]))]
    z = sorted(float(o[2] + r[2, 2] * h) for h in (a[2], b[2]))
    return Prisma((Polygon([(q[0], q[1]) for q in k]),), z[0], z[1] - z[0])


def kolla(p: Plegma) -> Plegma:
    """Ίδιες κορυφές μία φορά, χωρίς εκφυλισμένα τρίγωνα: έτσι το πλέγμα είναι κλειστό και για το CAD."""
    v, idx = np.unique(np.round(p[0], 6), axis=0, return_inverse=True)
    t = idx.reshape(-1)[p[1]]
    ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    return v, t[ok]


def mazi(ps: list[Plegma]) -> Plegma:
    v, t, n = [], [], 0
    for a, b in ps:
        v.append(a)
        t.append(b + n)
        n += len(a)
    return np.vstack(v), np.vstack(t)
