"""Τι γεωμετρία έχει μια οντότητα του DXF, και αν δύο οντότητες διαφέρουν μόνο σε θέση."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray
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
    d = np.linalg.norm(pa[:, None, :] - pb[None, :, :], axis=2) if len(pa) * len(pb) < 4_000_000 else None
    return d is not None and bool(max(d.min(0).max(), d.min(1).max()) <= ANOXI_SXIMATOS)
