"""Τι γεωμετρία έχει μια οντότητα του DXF, και αν δύο οντότητες διαφέρουν μόνο σε θέση."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray
from shapely import contains_xy
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

from ..apodeixi.sxedio import _plegma, _stroseis
from ..dxf3d.taftotita import megethos
from ..symfiliosi.geometria import Plegma

Pinakas = NDArray[np.float64]
ANOXI = 1e-4  # m: κάτω από αυτό δύο κορυφές είναι ίδιες· ίδια με της εξαγωγής
ANOXI_ENOSIS = 3e-4  # m: το AutoCAD 2021 ένωσε κορυφές πλέγματος που απείχαν 0,14 χιλ. (δοκιμή 28/12/2026)
ANOXI_SXIMATOS = 1e-3  # m και m²: ίδιο σχήμα με άλλη σειρά κορυφών, στον αυτοέλεγχο


def _polygrammes(e: Any) -> list[Any]:
    if e.dxftype() == "INSERT":
        return [x for x in e.virtual_entities() if x.dxftype() == "LWPOLYLINE"]
    return [e] if e.dxftype() == "LWPOLYLINE" else []


def simeia(e: Any) -> Pinakas | None:
    """Όλες οι κορυφές στον κόσμο, με τη σειρά τους: πάνω και κάτω για τις πολυγραμμές με ύψος."""
    if e.dxftype() == "MESH":
        v = np.array([tuple(x) for x in e.vertices], dtype=np.float64)
        return v if len(v) else None
    r: list[Pinakas] = []
    for p in _polygrammes(e):
        k = np.array([tuple(x) for x in p.vertices_in_wcs()], dtype=np.float64)
        if len(k):
            r += [k, k + np.array(tuple(p.dxf.extrusion)) * float(p.dxf.thickness)]
    return np.vstack(r) if r else None


def _kampyles(e: Any) -> list[float]:
    return [float(b) for p in _polygrammes(e) for (b,) in p.get_points("b")]


def metakinisi(a: Pinakas, b: Pinakas) -> Pinakas | None:
    """Ο πίνακας 4 × 4 που πάει τα `a` στα `b` μόνο με μετακίνηση και στροφή. None αν άλλαξε το σχήμα."""
    if a.shape != b.shape:
        return None
    m = np.eye(4)
    ca, cb = a.mean(0), b.mean(0)
    if np.abs((a - ca) - (b - cb)).max() > ANOXI:
        u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
        d = np.sign(np.linalg.det(vt.T @ u.T))
        m[:3, :3] = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    m[:3, 3] = cb - m[:3, :3] @ ca
    return m if np.abs(a @ m[:3, :3].T + m[:3, 3] - b).max() <= ANOXI else None


def akinito(m: Pinakas) -> bool:
    return bool(np.abs(m - np.eye(4)).max() <= 1e-9)


def diafora(palia: Any, nea: Any) -> Pinakas | None:
    """Μετακίνηση από την παλιά στη νέα οντότητα (μοναδιαίος: ίδια). None: άλλο σχήμα."""
    a, b = simeia(palia), simeia(nea)
    if a is None or b is None or palia.dxftype() != nea.dxftype() or _kampyles(palia) != _kampyles(nea):
        return None
    idies_opseis = palia.dxftype() != "MESH" or [tuple(x) for x in palia.faces] == [tuple(x) for x in nea.faces]
    if idies_opseis:
        if a.shape == b.shape and np.abs(a - b).max() <= ANOXI:
            return np.eye(4)
        if (m := metakinisi(a, b)) is not None:
            return m
    # το AutoCAD, και μόνο με άνοιγμα και αποθήκευση, γυρίζει τη σειρά των κορυφών και ενώνει όσες συμπίπτουν
    d = b.min(0) - a.min(0)
    if np.abs(d).max() <= ANOXI:
        d = np.zeros(3)
    piso = nea.copy()
    piso.translate(*(-d))
    if not _idies_korifes(a, b - d) or not idio_sxima(palia, piso) or not _idia_epifaneia(palia, nea):
        return None
    m = np.eye(4)
    m[:3, 3] = d
    return m


def _idies_korifes(a: Pinakas, b: Pinakas) -> bool:
    """Κάθε κορυφή του ενός έχει ταίρι στο άλλο, με όποια σειρά."""

    def konta(p: Pinakas, q: Pinakas) -> bool:
        return all(np.linalg.norm(q - x, axis=1).min() <= ANOXI_ENOSIS for x in p)

    return konta(a, b) and konta(b, a)


def _idia_epifaneia(a: Any, b: Any) -> bool:
    if a.dxftype() != "MESH":
        return True  # τα περιγράμματα τα συγκρίνει ήδη το εμβαδό τους
    x, y = megethos(a), megethos(b)
    return x is not None and y is not None and abs(x[0] - y[0]) <= ANOXI_SXIMATOS


@dataclass(frozen=True)
class Soma:
    """Ό,τι γίνεται σώμα στο IFC: πρίσματα (κάτοψη, z κάτω, z πάνω) ή πλέγμα."""

    prismata: tuple[tuple[Any, float, float], ...] = ()
    plegma: Plegma | None = None


def soma(e: Any) -> Soma | None:
    """None όταν το σχήμα δεν γίνεται σώμα: ανοιχτό περίγραμμα, καμπύλη, πολυγραμμή που δεν είναι οριζόντια."""
    if e.dxftype() == "MESH":
        p = _plegma(e)
        return Soma(plegma=p) if p else None
    q = _polygrammes(e)
    if not q or any(abs(float(x.dxf.extrusion[2]) - 1) > 1e-9 for x in q):
        return None
    st = _stroseis(e)
    if not st or len(_kleista(q)) != len(q) or any(b - a <= ANOXI for _, a, b in st):
        return None
    r = [(k, a, b) for g, a, b in st for k in (getattr(g, "geoms", None) or (g,)) if k.geom_type == "Polygon"]
    return Soma(prismata=tuple(r))


def _kleista(q: list[Any]) -> list[Any]:
    return [x for x in q if x.is_closed and len(x) >= 3 and not any(abs(b) > 1e-6 for (b,) in x.get_points("b"))]


@dataclass(frozen=True)
class Apotypoma:
    """Κάτοψη και ύψη ενός στοιχείου, για τους ελέγχους γειτονίας."""

    katopsi: Any
    z0: float
    z1: float


def apotypoma(e: Any) -> Apotypoma | None:
    s = soma(e)
    if s is None:
        v = simeia(e)
        if v is None:
            return None
        return Apotypoma(MultiPoint(v[:, :2]).convex_hull, float(v[:, 2].min()), float(v[:, 2].max()))
    if s.prismata:
        g = unary_union([k for k, _, _ in s.prismata])
        return Apotypoma(g, min(a for _, a, _ in s.prismata), max(b for _, _, b in s.prismata))
    assert s.plegma is not None
    v, t = s.plegma
    tr = [p for p in (Polygon(x) for x in v[t][:, :, :2]) if p.area > 1e-9]
    return Apotypoma(
        unary_union(tr) if tr else MultiPoint(v[:, :2]).convex_hull, float(v[:, 2].min()), float(v[:, 2].max())
    )


def idio_sxima(a: Any, b: Any) -> bool:
    """Ίδια γεωμετρία, όποια κι αν είναι η σειρά των κορυφών ή ο τρόπος που σπάει σε περιγράμματα."""
    pa, pb = simeia(a), simeia(b)
    if pa is None or pb is None:
        return pa is pb
    if pa.shape == pb.shape and np.abs(pa - pb).max() <= ANOXI_SXIMATOS:
        return True
    if max(np.abs(pa.min(0) - pb.min(0)).max(), np.abs(pa.max(0) - pb.max(0)).max()) > ANOXI_SXIMATOS:
        return False
    sa, sb = soma(a), soma(b)
    if sa and sb and sa.prismata and sb.prismata:
        z = sorted({q for s in (sa, sb) for _, p, r in s.prismata for q in (p, r)})
        for z0, z1 in pairwise(z):
            if z1 - z0 <= ANOXI_SXIMATOS:
                continue
            h = (z0 + z1) / 2
            ga, gb = (unary_union([k for k, p, r in s.prismata if p < h < r]) for s in (sa, sb))
            if ga.symmetric_difference(gb).area > ANOXI_SXIMATOS * max(1.0, ga.length):
                return False
        return True
    for x, y in ((sa, sb), (sb, sa)):
        if x and y and x.prismata and y.plegma is not None:
            return _idio_me_plegma(x, y.plegma)
    d = np.linalg.norm(pa[:, None, :] - pb[None, :, :], axis=2) if len(pa) * len(pb) < 4_000_000 else None
    return d is not None and bool(max(d.min(0).max(), d.min(1).max()) <= ANOXI_SXIMATOS)


VIMA = 0.1  # m: πόσο πυκνά δειγματίζονται οι επιφάνειες στη σύγκριση πρισμάτων και πλέγματος
MEGISTA_VIMATA = 24


def _vimata(m: float) -> int:
    return int(np.clip(np.ceil(m / VIMA), 2, MEGISTA_VIMATA))


def _idio_me_plegma(s: Soma, p: Plegma) -> bool:
    """Το ίδιο στερεό ως πρίσματα και ως πλέγμα. Το πλέγμα δεν βγαίνει έξω από τα πρίσματα (όψεις μέσα στο στερεό, όπου
    ενώνονται δύο κομμάτια, δεν μετρούν), και όλη η εξωτερική επιφάνεια των πρισμάτων υπάρχει στο πλέγμα."""
    e = ANOXI_SXIMATOS
    z = sorted({q for _, a, b in s.prismata for q in (a, b)})
    strata = [
        (a, b, unary_union([k for k, c, d in s.prismata if c < (a + b) / 2 < d]))
        for a, b in pairwise(z)
        if b - a > ANOXI
    ]
    tr = p[0][p[1]]
    q = np.vstack([_se_trigono(t) for t in tr])
    mesa = np.zeros(len(q), dtype=bool)
    for a, b, g in strata:
        if not g.is_empty:
            mesa |= (q[:, 2] >= a - e) & (q[:, 2] <= b + e) & contains_xy(g.buffer(e), q[:, 0], q[:, 1])
    if not mesa.all():
        return False
    exo = [np.empty((0, 3))]
    for a, b, g in strata:
        for r in (r for k in getattr(g, "geoms", (g,)) if not k.is_empty for r in (k.exterior, *k.interiors)):
            n = max(_vimata(r.length), len(r.coords))
            xy = [r.interpolate((i + 0.5) / n, normalized=True).coords[0][:2] for i in range(n)]
            exo += [np.array([(x, y, a + (b - a) * h) for x, y in xy]) for h in (0.25, 0.75)]
    kena = Polygon()
    for (_, h, kato), (_, _, pano) in pairwise([(0, z[0], kena), *strata, (0, 0, kena)]):
        k = kato.symmetric_difference(pano).buffer(-2 * e)
        exo += [np.array([(x, y, h) for x, y in _se_poligono(g)]) for g in getattr(k, "geoms", (k,)) if not g.is_empty]
    return _apostasi(np.vstack(exo), tr) <= e


def _se_trigono(t: Pinakas) -> Pinakas:
    n = _vimata(float(np.linalg.norm(t - np.roll(t, 1, axis=0), axis=1).max()))
    b = np.array([(i / n, j / n, 1 - (i + j) / n) for i in range(n + 1) for j in range(n + 1 - i)])
    r: Pinakas = b @ t
    return r


def _se_poligono(g: Any) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = g.bounds
    x, y = (np.linspace(a, b, 2 * _vimata(b - a) + 1)[1::2] for a, b in ((x0, x1), (y0, y1)))
    q = np.array(np.meshgrid(x, y)).reshape(2, -1).T
    o = g.representative_point()
    return [(o.x, o.y), *((float(a), float(b)) for a, b in q[contains_xy(g, q[:, 0], q[:, 1])])]


def _apostasi(q: Pinakas, tr: Pinakas) -> float:
    """Η μεγαλύτερη απόσταση των σημείων από την επιφάνεια των τριγώνων."""
    r = np.full(len(q), np.inf)
    for a, b, c in tr:
        for u, v in ((a, b), (b, c), (c, a)):
            w = v - u
            t = np.clip((q - u) @ w / max(float(w @ w), 1e-18), 0, 1)
            r = np.minimum(r, np.linalg.norm(q - u - t[:, None] * w, axis=1))
        n = np.cross(b - a, c - a)
        m = float(np.linalg.norm(n))
        if m <= 1e-12:
            continue
        n /= m
        mesa = np.all([(np.cross(v - u, q - u) @ n) >= 0 for u, v in ((a, b), (b, c), (c, a))], axis=0)
        r = np.where(mesa, np.minimum(r, np.abs((q - a) @ n)), r)
    return float(r.max(initial=0.0))
