"""Ο δρόμος μέσα από έναν χώρο: από κάθε πόρτα του ως τις άλλες και ως το ελεύθερο δάπεδό του (ADR-0013).

Η αυτόματη επίπλωση (``topothetisi``) δεν βάζει έπιπλο που τον κόβει. Ό,τι έκοψε ήδη το ίδιο το μοντέλο δεν μετρά:
συγκρίνεται ο χώρος όπως ήταν πριν από την πρόταση. Αν κάθε χώρος κρατά τον δρόμο του, τον κρατά και η διαδρομή από την
είσοδο ως κάθε χώρο (έλεγχος 6b του ``elegxoi``, με το ίδιο ελάχιστο πέρασμα).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union


@dataclass(frozen=True)
class Syndeseis:
    """Ποιες είσοδοι του χώρου ενώνονται και ποιες φτάνουν στο μεγαλύτερο ελεύθερο κομμάτι του."""

    zeygh: frozenset[tuple[int, int]]
    sto_dapedo: frozenset[int]

    def krata(self, prin: Syndeseis) -> bool:
        """Μένει κάθε σύνδεση που υπήρχε, και μία τουλάχιστον είσοδος φτάνει ακόμη στο ελεύθερο δάπεδο."""
        return prin.zeygh <= self.zeygh and (not prin.sto_dapedo or bool(self.sto_dapedo & prin.sto_dapedo))


@dataclass(frozen=True)
class Dromos:
    """Ο χώρος μαζί με τα ανοίγματά του, οι είσοδοί του και το πέρασμα που θέλει (μισό πλάτος, ανοχή σημείου)."""

    kelyfos: BaseGeometry
    eisodoi: tuple[Point, ...]
    miso_platos: float
    anoxi: float

    def syndeseis(self, empodia: Sequence[BaseGeometry]) -> Syndeseis:
        eleythero = self.kelyfos.difference(unary_union(list(empodia)))
        kena = eleythero.buffer(-self.miso_platos, join_style="mitre")
        pyrhnes = [g for g in getattr(kena, "geoms", [kena]) if isinstance(g, Polygon) and not g.is_empty]
        if not pyrhnes:
            return Syndeseis(frozenset(), frozenset())
        se = [{i for i, g in enumerate(pyrhnes) if g.distance(p) <= self.anoxi} for p in self.eisodoi]
        megalo = max(range(len(pyrhnes)), key=lambda i: pyrhnes[i].area)
        return Syndeseis(
            frozenset((i, j) for i, j in combinations(range(len(se)), 2) if se[i] & se[j]),
            frozenset(i for i, s in enumerate(se) if megalo in s),
        )


def dromos_xwrou(
    q: Polygon,
    portes: Sequence[LineString],
    anoigmata: Sequence[Polygon],
    alles_eisodoi: Sequence[Point],
    miso_platos: float,
    gefyra: float,
    anoxi: float,
) -> Dromos:
    """Ο δρόμος του χώρου ``q``: ``portes`` (άξονες) και ``anoigmata`` χωρίς φύλλο που βγάζουν σε αυτόν, πλατύσκαλα.

    ``gefyra``: πόσο απλώνει η πόρτα κάθετα στον τοίχο. Πόρτα γειτονικού χώρου πίσω από τον ίδιο τοίχο δεν μετρά.
    """
    dikes = []
    for g in portes:
        c = g.interpolate(0.5, normalized=True)
        (x0, y0), (x1, y1) = g.coords[0], g.coords[-1]
        nx, ny = (y0 - y1) / g.length, (x1 - x0) / g.length
        apo = 1.25 * gefyra
        if any(q.contains(Point(c.x + f * apo * nx, c.y + f * apo * ny)) for f in (-1, 1)):
            dikes.append(g)
    eisodoi = [g.interpolate(0.5, normalized=True) for g in dikes] + [g.centroid for g in anoigmata] + [*alles_eisodoi]
    kelyfos = unary_union([q, *(g.buffer(gefyra, cap_style="flat") for g in dikes), *anoigmata])
    return Dromos(kelyfos, tuple(eisodoi), miso_platos, anoxi)
