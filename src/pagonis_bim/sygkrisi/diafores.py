"""Τι ακριβώς άλλαξε σε ένα στοιχείο που υπάρχει και στις δύο εκδόσεις (ΕΚΔ-02)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

ANOXI = 1e-3  # m: μικρότερη μετατόπιση ή διάσταση δεν αναφέρεται, ίδια στρογγύλευση με τα αποτυπώματα
ANOXI_OGKOU = 1e-3  # μέρος του όγκου και της επιφάνειας· επιλογή μας


@dataclass(frozen=True)
class Sxima:
    """Μετρήσεις του σχήματος σε μέτρα: στους δικούς του άξονες, και τα όριά του στον κόσμο."""

    diastaseis: tuple[float, float, float]
    ogkos: float
    epifaneia: float
    oria: tuple[float, ...]


def sxima(korifes: NDArray[np.float64], trigona: NDArray[np.int64], thesi: NDArray[np.float64]) -> Sxima:
    v = korifes[np.unique(trigona)]
    d = v.max(0) - v.min(0)
    a, b, c = (korifes[trigona[:, i]] - v[0] for i in range(3))
    k = np.cross(b - a, c - a)
    w = v @ thesi[:3, :3].T + thesi[:3, 3]
    return Sxima(
        (float(d[0]), float(d[1]), float(d[2])),
        abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum())) / 6,
        float(np.linalg.norm(k, axis=1).sum()) / 2,
        tuple(float(x) for x in (*w.min(0), *w.max(0))),
    )


def _r(x: float) -> float:
    return round(x, 3) + 0.0


def idio_perigramma(p: Sxima | None, n: Sxima | None) -> bool | None:
    """Ίδια όρια στον κόσμο, όγκος και επιφάνεια: άλλαξε μόνο ο τρόπος που είναι γραμμένο το σχήμα (άλλος τριγωνισμός,
    άλλη αρχή αξόνων). Κενό αν κάποιο δεν έχει σχήμα."""
    if p is None or n is None:
        return None
    return all(abs(x - y) < ANOXI for x, y in zip(p.oria, n.oria, strict=True)) and all(
        abs(x - y) <= ANOXI_OGKOU * max(x, y) for x, y in ((p.ogkos, n.ogkos), (p.epifaneia, n.epifaneia))
    )


def _allagi(eidos: str, pedio: str, prin: Any, meta: Any) -> dict[str, Any]:
    return {"eidos": eidos, "pedio": pedio, "prin": prin, "meta": meta}


def _geometria(p: Sxima | None, n: Sxima | None) -> list[dict[str, Any]]:
    if p is None or n is None:
        return [_allagi("geometria", "sxima", p is not None, n is not None)]
    r = []
    if any(abs(x - y) >= ANOXI for x, y in zip(p.diastaseis, n.diastaseis, strict=True)):
        a, b = ([_r(x) for x in s.diastaseis] for s in (p, n))
        r.append(_allagi("geometria", "diastaseis", a, b))
    if abs(p.ogkos - n.ogkos) > ANOXI_OGKOU * max(p.ogkos, n.ogkos):
        r.append(_allagi("geometria", "ogkos", _r(p.ogkos), _r(n.ogkos)))
    return r


def _topothetisi(p: NDArray[np.float64], n: NDArray[np.float64]) -> list[dict[str, Any]]:
    r = []
    d = n[:3, 3] - p[:3, 3]
    if np.abs(d).max() >= ANOXI:
        r.append(_allagi("topothetisi", "metakinisi", None, [_r(float(x)) for x in d]))
    g = math.degrees(math.acos(max(-1.0, min(1.0, (float(np.trace(p[:3, :3].T @ n[:3, :3])) - 1) / 2))))
    if g >= 0.01:
        r.append(_allagi("topothetisi", "strofi", None, round(g, 2)))
    return r


def allages(p: dict[str, Any], n: dict[str, Any], eidi: list[str]) -> list[dict[str, Any]]:
    """Οι αλλαγές ενός στοιχείου, πεδίο προς πεδίο. `p`, `n`: οι εγγραφές του στις δύο εκδόσεις."""
    r = [_allagi(k, k, p[k], n[k]) for k in ("klasi", "orofos", "layer") if k in eidi]
    if "topothetisi" in eidi:
        r += _topothetisi(p["thesi"], n["thesi"])
    if "geometria" in eidi:
        r += _geometria(p["sxima"], n["sxima"])
    if "ylika" in eidi:
        r.append(_allagi("ylika", "ylika", p["ylika"], n["ylika"]))
    if "idiotites" in eidi:
        a, b = p["idiotites"], n["idiotites"]
        r += [_allagi("idiotites", k, a.get(k), b.get(k)) for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    return r
