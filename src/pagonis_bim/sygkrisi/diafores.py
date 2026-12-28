"""Τι ακριβώς άλλαξε σε ένα στοιχείο που υπάρχει και στις δύο εκδόσεις (ΕΚΔ-02)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

ANOXI = 1e-3  # m: μικρότερη μετατόπιση ή διάσταση δεν αναφέρεται, ίδια στρογγύλευση με τα αποτυπώματα
ANOXI_KORIFIS = 1.5e-3  # m: ίδια κορυφή, αφού η στρογγύλευση σε χιλιοστό μπορεί να τη φέρει στο διπλανό


@dataclass(frozen=True)
class Sxima:
    """Μετρήσεις του σχήματος σε μέτρα: στους δικούς του άξονες, και τα όριά του στον κόσμο."""

    diastaseis: tuple[float, float, float]
    ogkos: float
    korifes: NDArray[np.float64]  # στον κόσμο, μία φορά η καθεμία


def sxima(korifes: NDArray[np.float64], trigona: NDArray[np.int64], thesi: NDArray[np.float64]) -> Sxima:
    v = korifes[np.unique(trigona)]
    d = v.max(0) - v.min(0)
    a, b, c = (korifes[trigona[:, i]] - v[0] for i in range(3))
    w = v @ thesi[:3, :3].T + thesi[:3, 3]
    return Sxima(
        (float(d[0]), float(d[1]), float(d[2])),
        abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum())) / 6,
        np.unique(np.round(w, 6), axis=0),
    )


def _r(x: float) -> float:
    return round(x, 3) + 0.0


def _exei_oles(a: NDArray[np.float64], b: NDArray[np.float64]) -> bool:
    """Κάθε κορυφή του `a` υπάρχει και στο `b`."""
    return all(
        bool((np.abs(a[i : i + 500, None] - b[None]).max(2).min(1) < ANOXI_KORIFIS).all())
        for i in range(0, len(a), 500)
    )


def idio_perigramma(p: Sxima | None, n: Sxima | None) -> bool | None:
    """Ίδιες κορυφές στον κόσμο: άλλαξε μόνο ο τρόπος που είναι γραμμένο το σχήμα (άλλος τριγωνισμός, άλλη αρχή αξόνων).

    Όρια και όγκος δεν αρκούν: μικρή οπή σε μεγάλη πλάκα αλλάζει τον όγκο λιγότερο από κάθε λογική ανοχή, και δίνει
    όμως νέες κορυφές. Κενό αν κάποιο δεν έχει σχήμα."""
    if p is None or n is None:
        return None
    a, b = p.korifes, n.korifes
    if np.abs(a.min(0) - b.min(0)).max() >= ANOXI_KORIFIS or np.abs(a.max(0) - b.max(0)).max() >= ANOXI_KORIFIS:
        return False
    return _exei_oles(a, b) and _exei_oles(b, a) and abs(p.ogkos - n.ogkos) <= 1e-2 * max(p.ogkos, n.ogkos)


def _allagi(eidos: str, pedio: str, prin: Any, meta: Any) -> dict[str, Any]:
    return {"eidos": eidos, "pedio": pedio, "prin": prin, "meta": meta}


def _geometria(p: Sxima | None, n: Sxima | None) -> list[dict[str, Any]]:
    if p is None or n is None:
        return [_allagi("geometria", "sxima", p is not None, n is not None)]
    r = []
    if any(abs(x - y) >= ANOXI for x, y in zip(p.diastaseis, n.diastaseis, strict=True)):
        a, b = ([_r(x) for x in s.diastaseis] for s in (p, n))
        r.append(_allagi("geometria", "diastaseis", a, b))
    if _r(p.ogkos) != _r(n.ogkos):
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
    if "geometria" in eidi and not idio_perigramma(p["sxima"], n["sxima"]):
        r += _geometria(p["sxima"], n["sxima"])
    if "ylika" in eidi:
        r.append(_allagi("ylika", "ylika", p["ylika"], n["ylika"]))
    if "idiotites" in eidi:
        a, b = p["idiotites"], n["idiotites"]
        r += [_allagi("idiotites", k, a.get(k), b.get(k)) for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    return r
