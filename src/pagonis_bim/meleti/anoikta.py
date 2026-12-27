"""Ανοίγματα τοίχου χωρίς φύλλο ανάμεσα σε δύο δωμάτια της σελίδας (ADR-0012).

Κοινό για τον έλεγχο (``elegxoi``) και την αυτόματη επίπλωση (``topothetisi``): ό,τι ο ένας μετρά ως πέρασμα, ο άλλος
το κρατά ελεύθερο.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from . import kanones as kn


@dataclass(frozen=True)
class Anoikto:
    """Κενό σε όλο το πάχος του τοίχου, δίχως τοίχο και δίχως πόρτα."""

    a: str
    b: str
    g: Polygon
    platos: float
    perasma: bool  # False: προς λουτρό ή στενότερο από τη διάβαση, άρα λείπει τοίχος ή πόρτα

    def diavasi(self, vathos: float) -> Polygon:
        """Το κενό μαζί με τη διάβαση ``vathos`` μπροστά και πίσω του, στο πλάτος του."""
        p = list(self.g.minimum_rotated_rectangle.exterior.coords)
        (p0, p1, p2) = p[:3]
        # άξονας = ενώνει τα μέσα των δύο πλευρών που ακουμπούν στα άκρα του ανοίγματος (όχι στα δωμάτια)
        pleyres = ((p0, p1), (p1, p2))
        kata_mhkos = min(pleyres, key=lambda s: abs(math.dist(*s) - self.platos))
        alli = pleyres[1] if kata_mhkos is pleyres[0] else pleyres[0]
        paxos = math.dist(*alli)
        c = self.g.minimum_rotated_rectangle.centroid
        ux, uy = ((kata_mhkos[1][i] - kata_mhkos[0][i]) / 2 for i in (0, 1))
        axonas = LineString([(c.x - ux, c.y - uy), (c.x + ux, c.y + uy)])
        return axonas.buffer(paxos / 2 + vathos, cap_style="flat")


def _kommatia(g: BaseGeometry) -> list[Polygon]:
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and p.area > 0]


def anoikta(
    dwmatia: Mapping[str, tuple[Polygon, str]],
    toixoi: Sequence[BaseGeometry],
    anoigmata: Sequence[LineString],
    kan: Mapping[str, Any],
    ana_metro: float = 100.0,
) -> list[Anoikto]:
    """Τα κενά ανάμεσα στα ``dwmatia`` (id → πολύγωνο, κατηγορία). Χωρίς τοίχους δεν αποδεικνύεται κανένα."""
    if not toixoi:
        return []

    def cm(*kleidia: str) -> float:
        return float(kn.timi(dict(kan), *kleidia)) * ana_metro / 100.0

    mx, mn = cm("diadromes", "anoikto_megisth_apostasi_cm"), cm("diadromes", "anoikto_elaxisto_platos_cm")
    diavasi = cm("genika", "elaxisto_platos_diadromhs_cm") - 0.2 * ana_metro / 100.0
    klista = set(kn.timi(dict(kan), "diadromes", "anoikto_oxi_se"))
    epafi = 0.2 * ana_metro / 100.0
    toix = unary_union(list(toixoi))
    # δωμάτιο που το πολύγωνό του πατά στον τοίχο: μετρά μόνο το μέρος του έξω από τον τοίχο
    xwroi = {k: q.difference(toix) for k, (q, _) in dwmatia.items()}
    olo = unary_union([q for q, _ in dwmatia.values()])
    kleisto = unary_union([toix, *(line.buffer(mx, cap_style="flat") for line in anoigmata)])
    out: list[Anoikto] = []
    for (a, qa), (b, qb) in combinations(xwroi.items(), 2):
        apo = qa.distance(qb)
        if not epafi < apo <= mx:
            continue
        zwnh = qa.buffer(mx, join_style="mitre").intersection(qb.buffer(mx, join_style="mitre"))
        # μένουν μόνο κενά σε όλο το πάχος: η σχισμή ανάμεσα σε τοίχο και όριο δωματίου δεν είναι άνοιγμα
        keno = zwnh.difference(olo).difference(kleisto).buffer(-0.4 * apo, join_style="mitre")
        for c in _kommatia(keno.buffer(0.4 * apo, join_style="mitre")):
            g = c.buffer(epafi, join_style="mitre")
            platos = min(g.intersection(q.boundary).length for q in (qa, qb))
            if platos >= mn:
                perasma = platos >= diavasi and not klista & {dwmatia[a][1], dwmatia[b][1]}
                out.append(Anoikto(a, b, g, platos, perasma))
    return out
