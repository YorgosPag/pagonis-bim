"""Τι έπαψε να ταιριάζει γύρω από ένα στοιχείο που άλλαξε: μόνο το γράφει, δεν διορθώνει τίποτα."""

from __future__ import annotations

from typing import Any

import numpy as np
from shapely import STRtree

from .sxima import Apotypoma

EPAFI = 0.02  # m: τόσο κοντά δύο στοιχεία ακουμπούν· επιλογή μας, χωρίς πηγή
MIN_ALLAGI = 0.02  # m επαφής· επιλογή μας, χωρίς πηγή
MIN_SYGKROUSI = 1e-3  # m² σε κάτοψη· επιλογή μας, χωρίς πηγή


def _ypsos(a: Apotypoma, b: Apotypoma, anoxi: float = 0.0) -> float:
    return min(a.z1, b.z1) - max(a.z0, b.z0) + anoxi


def epafi(a: Apotypoma, b: Apotypoma) -> float:
    """Μήκος σε κάτοψη όπου ακουμπούν, 0 αν δεν ακουμπούν."""
    if _ypsos(a, b, EPAFI) <= 0:
        return 0.0
    return float(a.katopsi.boundary.intersection(b.katopsi.buffer(EPAFI)).length)


def tomi(a: Apotypoma, b: Apotypoma) -> float:
    return float(a.katopsi.intersection(b.katopsi).area) if _ypsos(a, b) > 1e-3 else 0.0


def ogkos_tomis(a: Apotypoma, b: Apotypoma) -> float:
    return tomi(a, b) * max(0.0, _ypsos(a, b))


def _gonies(a: Apotypoma) -> Any:
    g = getattr(a.katopsi, "geoms", None) or (a.katopsi,)
    return np.array([p[:2] for k in g if k.geom_type == "Polygon" for p in k.exterior.coords[:-1]]).reshape(-1, 2)


def _apostasi(a: Any, b: Any) -> Any:
    return np.linalg.norm(a[:, None] - b[None], axis=2).min(1) if len(a) and len(b) else np.full(len(a), np.inf)


def den_tairiazoun(
    allagmena: dict[str, tuple[Apotypoma, Apotypoma]], prin: dict[str, Apotypoma], meta: dict[str, Apotypoma]
) -> list[tuple[str, str, str]]:
    """(στοιχείο που άλλαξε, γείτονας, τι δεν ταιριάζει). `allagmena`: GlobalId → (πριν, μετά)."""
    r = []
    kleidia = list(meta)
    d = STRtree([meta[g].katopsi for g in kleidia])
    for g, (palio, neo) in allagmena.items():
        konta = {kleidia[i] for x in (palio, neo) for i in d.query(x.katopsi.buffer(EPAFI))}
        palies, nees = _gonies(palio), _gonies(neo)
        efygan = palies[_apostasi(palies, nees) > 1e-3] if len(palies) else palies
        for h in sorted(konta - {g}):
            a, b = prin.get(h), meta[h]
            if a is None:
                continue
            if tomi(neo, b) - tomi(palio, a) > MIN_SYGKROUSI:
                r.append((g, h, "μπήκαν ο ένας όγκος μέσα στον άλλο"))
            elif (e := epafi(palio, a)) > MIN_ALLAGI and epafi(neo, b) <= MIN_ALLAGI:
                r.append((g, h, "δεν ακουμπούν πια"))
            elif e > MIN_ALLAGI and len(efygan) and (_apostasi(efygan, _gonies(b)) <= 2 * EPAFI).any():
                r.append((g, h, "τελείωνε στην άκρη που μετακινήθηκε, και έμεινε εκεί"))
            elif e - epafi(neo, b) > MIN_ALLAGI:
                r.append((g, h, "ακουμπούν σε μικρότερο μήκος"))
    return r
