"""Ανοίγματα τοίχου χωρίς φύλλο ανάμεσα σε δύο δωμάτια της σελίδας (ADR-0012).

Κοινό για τον έλεγχο (``elegxoi``) και την αυτόματη επίπλωση (``topothetisi``): ό,τι ο ένας μετρά ως πέρασμα, ο άλλος
το κρατά ελεύθερο.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations, pairwise
from typing import Any

from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, unary_union

from . import kanones as kn
from .xwroi import Xwroi, polygono

Coords = tuple[float, ...]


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


def diavasi_syromenis(line: LineString, q: Polygon, vathos: float) -> BaseGeometry:
    """Η διάβαση ``vathos`` μέσα στον χώρο ``q`` μπροστά σε συρόμενη, από την παρειά του τοίχου (όχι από τον άξονα)."""
    return line.buffer(vathos + line.distance(q), cap_style="flat").intersection(q)


def _orthogonio(p0: Coords, u: Coords, mhkos: tuple[float, float], n: tuple[float, float]) -> Polygon:
    """Ορθογώνιο με αρχή ``p0``, από ``mhkos[0]`` ως ``mhkos[1]`` κατά το ``u`` και από ``n[0]`` ως ``n[1]`` κάθετα."""
    nx, ny = -u[1], u[0]
    gwnies = ((mhkos[0], n[0]), (mhkos[1], n[0]), (mhkos[1], n[1]), (mhkos[0], n[1]))
    return Polygon([(p0[0] + u[0] * t + nx * v, p0[1] + u[1] * t + ny * v) for t, v in gwnies])


def _lampas(toix: BaseGeometry, p0: Coords, u: Coords, t: float, fora: int, mx: float, epafi: float) -> float | None:
    """Πόσο συνεχίζει ο τοίχος κάθετα από την άκρη ``t`` μιας επαφής προς τη ``fora`` (±1)· ``None`` χωρίς τοίχο εκεί.

    ``mx`` = δεν τελειώνει ως εκεί: ο χώρος δεν ανοίγει πίσω από τον τοίχο, άρα δεν είναι λαμπάς ανοίγματος.
    """
    akri = (t - 5 * epafi, t - epafi) if t <= 0 else (t + epafi, t + 5 * epafi)
    lorida = _orthogonio(p0, u, akri, (0.0, fora * mx) if fora > 0 else (-mx, 0.0))
    arxi = _orthogonio(p0, u, akri, (-2 * epafi, 2 * epafi))
    for k in _kommatia(lorida.intersection(toix)):
        if k.intersects(arxi):
            nx, ny = -u[1] * fora, u[0] * fora
            vathos = max((x - p0[0]) * nx + (y - p0[1]) * ny for x, y in k.exterior.coords)
            return mx if vathos >= mx - epafi else float(vathos)
    return None


def _epafes(
    qa: BaseGeometry,
    qb: BaseGeometry,
    toix: BaseGeometry,
    kleisto: BaseGeometry,
    oxi: bool,
    mn: float,
    mx: float,
    epafi: float,
) -> list[tuple[Polygon, float]]:
    """Τα ανοίγματα εκεί που οι δύο χώροι ακουμπούν: ευθείες επαφές δίχως τοίχο και πόρτα (πολύγωνο, πλάτος).

    Άνοιγμα τοίχου = τοίχος στις δύο άκρες της επαφής και χώρος που φαρδαίνει πίσω του. Ενιαίος χώρος σε δύο κομμάτια
    δεν έχει τέτοιο τοίχο και δεν μετρά, εκτός αν μόνο ο ένας θέλει πόρτα (``oxi``, λουτρό): εκεί λείπει τοίχος.
    """
    koino = qa.boundary.intersection(qb.buffer(epafi, join_style="mitre")).difference(kleisto)
    grammes = [g for g in getattr(koino, "geoms", [koino]) if isinstance(g, LineString) and g.length > 0]
    if not grammes:
        return []
    enomenes = linemerge(grammes) if len(grammes) > 1 else grammes[0]
    out: list[tuple[Polygon, float]] = []
    for g in getattr(enomenes, "geoms", [enomenes]):
        c = list(g.simplify(epafi / 2).coords)
        for p0, p1 in pairwise(c):
            platos = math.dist(p0, p1)
            if platos < mn:
                continue
            u = ((p1[0] - p0[0]) / platos, (p1[1] - p0[1]) / platos)
            vathi = {f: [_lampas(toix, p0, u, t, f, mx, epafi) for t in (0.0, platos)] for f in (-1, 1)}
            fardainei = {f: [v for v in vs if v is not None and v < mx] for f, vs in vathi.items()}
            toixos = all(any(vathi[f][i] is not None for f in (-1, 1)) for i in (0, 1))
            if not oxi and not (toixos and any(fardainei.values())):
                continue
            pisw, mprosta = (max(fardainei[f], default=0.0) for f in (-1, 1))
            out.append((_orthogonio(p0, u, (0.0, platos), (-pisw - epafi, mprosta + epafi)), platos))
    return out


def anoikta(
    dwmatia: Mapping[str, tuple[Polygon, str]],
    toixoi: Sequence[BaseGeometry],
    anoigmata: Sequence[LineString],
    kan: Mapping[str, Any],
    ana_metro: float = 100.0,
) -> list[Anoikto]:
    """Τα κενά ανάμεσα στα ``dwmatia`` (id → πολύγωνο, κατηγορία). Χωρίς τοίχους δεν αποδεικνύεται κανένα.

    Οι χώροι φτάνουν ως τις παρειές του τοίχου (κενό στο πάχος του) ή συναντιούνται μέσα στο άνοιγμα (``_epafes``).
    """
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
        if apo > mx:
            continue
        loutra = sum(dwmatia[k][1] in klista for k in (a, b))
        oxi = loutra == 1  # λουτρό σε δύο χώρους του IFC που ακουμπούν: δεν λείπει τοίχος, όπως σε κάθε ενιαίο χώρο
        vrika: list[tuple[Polygon, float]] = []
        zwnh = qa.buffer(mx, join_style="mitre").intersection(qb.buffer(mx, join_style="mitre"))
        keno = zwnh.difference(olo).difference(kleisto)
        kena = [(keno, apo)]
        if apo <= epafi:  # ακουμπούν κάπου: το πάχος του τοίχου μετριέται σε κάθε κενό χωριστά
            vrika += _epafes(qa, qb, toix, kleisto, oxi, mn, mx, epafi)
            anoixto = keno.buffer(-epafi, join_style="mitre").buffer(epafi, join_style="mitre")
            konta = [(k, k.buffer(2 * epafi)) for k in _kommatia(anoixto)]
            kena = [(k, qa.intersection(z).distance(qb.intersection(z))) for k, z in konta]
        for k, paxos in kena:
            if not epafi < paxos <= mx:
                continue
            # μένουν μόνο κενά σε όλο το πάχος: η σχισμή ανάμεσα σε τοίχο και όριο δωματίου δεν είναι άνοιγμα
            for c in _kommatia(k.buffer(-0.4 * paxos, join_style="mitre").buffer(0.4 * paxos, join_style="mitre")):
                g = c.buffer(epafi, join_style="mitre")
                vrika.append((g, min(g.intersection(q.boundary).length for q in (qa, qb))))
        out += [Anoikto(a, b, g, p, p >= diavasi and not loutra) for g, p in vrika if p >= mn]
    return out


def anoikta_selidas(d: Mapping[str, Any], kan: Mapping[str, Any], ana_metro: float = 100.0) -> list[Anoikto]:
    """Τα ανοίγματα χωρίς φύλλο μιας σελίδας μελέτης: ίδια για τον έλεγχο και για την επίπλωση.

    ``toixoi_xamhloi``: τοίχοι κάτω από το ύψος της τομής (στηθαίο, ποδιά)· κλείνουν το πέρασμα όσο και οι ``walls``.
    """
    xwroi = Xwroi(d.get("rooms", []), polygono)
    toixoi = [*d.get("walls", []), *(d.get("toixoi_xamhloi") or [])]
    grammes = [
        LineString([a["line"][:2], a["line"][2:]]) for a in d.get("anoigmata", []) if len(a.get("line") or []) == 4
    ]
    return anoikta(
        {k: (g, str(xwroi.room[k].get("katigoria") or "")) for k, g in xwroi.q.items()},
        [g for w in toixoi if (g := polygono(w.get("p"))) is not None],
        grammes,
        kan,
        ana_metro,
    )
