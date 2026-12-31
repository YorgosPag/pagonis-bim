"""Εμβαδά ΝΟΚ για τη συμφιλίωση (ΣΥΜΦ-01): περίγραμμα κλειστών χώρων, εξώστες, ημιυπαίθριοι με ανοιχτή πλευρά 35 %,
έρκερ και κλιμακοστάσιο — ίδιος υπολογισμός και για τις δύο πλευρές (DWG και μοντέλο).

Καθαρή υλοποίηση των βασικών κανόνων του αλγορίθμου ΝΟΚ του γραφείου (όχι αντίγραφό του)· οι διαφορές από εκείνον
είναι στόχος ισοτιμίας (`docs/entoles/symfiliosi.md`):

- μικτό περίγραμμα: η ένωση «στερεών» (τοίχοι + κολόνες + κουφώματα) με διόγκωση r = 4 εκ., γέμισμα και επαναφορά·
  κρατιούνται περιγράμματα > 5 τ.μ.·
- υπαίθρια πλάκα = πλάκα ορόφου − μικτό· ημιυπαίθριος = υπαίθρια ∩ στέγαση (πλάκες του επόμενου επιπέδου),
  εξώστης = υπόλοιπο·
- ανοιχτό ποσοστό = 1 − κλειστό / περίμετρος: κλειστό είναι μόνο ό,τι τρέχει δίπλα σε στερεό ή κλειστό χώρο
  (σημείο 4 εκ. δεξιά ή αριστερά της πλευράς μέσα στο στερεό)· όριο 35 %·
- έρκερ: προεξοχή σχήματος Π στο μικτό, μέτωπο 1–6 μ., δύο κάθετες πλευρές ίσου βάθους 0,60–0,95 μ.·
- κλιμακοστάσιο: οι κλειστοί χώροι (όψεις τοίχων) που περιέχουν σκάλα.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from shapely.geometry import LineString, Point, Polygon

from .geometria import MITRE, anoigma, enosi, gemisma, kommatia

R_MIKTOU = 0.04
ELAX_MIKTO = 5.0
ELAX_XOROS = 0.3
ANOXI_KLEISTOU = 0.02
APOSTASI_STEREOU = 0.04
ORIO_ANOIXTOU = 0.35
ELAX_YPAITHRIO = 0.5
PAXOS_YPAITHRIOU = 0.15
ELAX_IMIYPAITHRIOS = 0.3


@dataclass
class Imiypaithrios:
    q: Any
    perimetros: float
    anoixto: float
    kafasoto: float = 0.0  # μ. του ανοιχτού που έχουν αφαιρούμενο καφασωτό (μετρούν ανοιχτά)
    eniaios: bool = False  # ενωμένος πάνω από χαμηλό τοιχάκι

    @property
    def pososto(self) -> float:
        return max(0.0, self.anoixto / self.perimetros) if self.perimetros > 0 else 0.0

    @property
    def pernaei(self) -> bool:
        return self.pososto >= ORIO_ANOIXTOU


@dataclass
class Nok:
    """Τα εμβαδά ΝΟΚ ενός ορόφου από τη μία πλευρά (DWG ή μοντέλο)."""

    mikto: list[Any] = field(default_factory=list)
    xoroi: list[Any] = field(default_factory=list)
    exostes: Any = field(default_factory=Polygon)
    imiypaithrioi: list[Imiypaithrios] = field(default_factory=list)
    erker: list[Any] = field(default_factory=list)
    klimakostasio: Any = field(default_factory=Polygon)


def mikto(stereo: Any) -> tuple[list[Any], list[Any]]:
    """(μικτά περιγράμματα, κλειστοί χώροι) από τα «στερεά» του ορόφου."""
    u = stereo.buffer(R_MIKTOU, join_style=MITRE)
    G: list[Any] = []
    xoroi: list[Any] = []
    for p in kommatia(u):
        exo = Polygon(p.exterior)
        if exo.area > ELAX_MIKTO:
            G.extend(q for q in kommatia(exo.buffer(-R_MIKTOU, join_style=MITRE)) if q.area > ELAX_MIKTO)
        for i in p.interiors:
            x = Polygon(i).buffer(R_MIKTOU, join_style=MITRE)
            if x.area > ELAX_XOROS:
                xoroi.append(x)
    return G, xoroi


def plaka_apo_grammes(G: list[Any], grammes: list[Any], r: float = 0.02) -> Any:
    """Η πλάκα του ορόφου στο DWG: ό,τι κλείνουν μικτό + γραμμές εξωστών/στηθαίων (με τετράγωνα άκρα)."""
    u = enosi([*G, *(g.buffer(r, cap_style=3, join_style=MITRE) for g in grammes)])
    return enosi([gemisma(u, r), *G])


def ypaithria(plaka: Any, G: list[Any]) -> list[Any]:
    """Τα υπαίθρια κομμάτια της πλάκας (εκτός μικτού), χωρίς λωρίδες κάτω από 30 εκ."""
    r = anoigma(plaka.difference(enosi(G)), 0.01)
    return [
        q
        for q in kommatia(r)
        if q.area >= ELAX_YPAITHRIO and not q.buffer(-PAXOS_YPAITHRIOU, join_style=MITRE).is_empty
    ]


def _grammes(g: Any) -> list[Any]:
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    if hasattr(g, "geoms"):
        return [x for y in g.geoms for x in _grammes(y)]
    return []


def anoixto_mikos(q: Any, kleisto: Any) -> tuple[float, float]:
    """(περίμετρος, ανοιχτό μήκος) του ημιυπαίθριου `q` απέναντι στο κλειστό `kleisto` (στερεά + μικτό)."""
    zoni = kleisto.buffer(ANOXI_KLEISTOU)
    xy = list(q.exterior.coords)
    perimetros = 0.0
    kleista = 0.0
    for a, b in pairwise(xy):
        e = LineString([a, b])
        mikos = e.length
        if mikos < 1e-9:
            continue
        perimetros += mikos
        nx, ny = -(b[1] - a[1]) / mikos, (b[0] - a[0]) / mikos
        for c in _grammes(e.intersection(zoni)):
            if c.length < 1e-6:
                continue
            m = c.interpolate(0.5, normalized=True)
            if any(
                kleisto.contains(Point(m.x + k * APOSTASI_STEREOU * nx, m.y + k * APOSTASI_STEREOU * ny))
                for k in (1, -1)
            ):
                kleista += c.length
    return perimetros, max(0.0, perimetros - kleista)


def _katharo_daktylio(coords: list[tuple[float, float]], tol: float = 0.005) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for c in coords[:-1]:
        if not pts or math.hypot(c[0] - pts[-1][0], c[1] - pts[-1][1]) > tol:
            pts.append((c[0], c[1]))
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) <= tol:
        pts.pop()
    allagi = True
    while allagi and len(pts) > 3:
        allagi = False
        n = len(pts)
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            idia = ((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) >= 0
            if abs(cross) < tol * max(1e-9, math.hypot(c[0] - a[0], c[1] - a[1])) and idia:
                pts.pop(i)
                allagi = True
                break
    return pts


def erker(
    g: Any, dmin: float = 0.6, dmax: float = 0.95, lmin: float = 1.0, lmax: float = 6.0, anoxi: float = 0.06
) -> list[Any]:
    """Κλειστές προεξοχές σχήματος Π στο μικτό περίγραμμα `g`."""
    pts = _katharo_daktylio(list(g.exterior.coords))
    if len(pts) < 4:
        return []
    if not Polygon(pts).exterior.is_ccw:
        pts = pts[::-1]
    n = len(pts)
    res = []
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        a = (p1[0] - p0[0], p1[1] - p0[1])
        f = (p2[0] - p1[0], p2[1] - p1[1])
        b = (p3[0] - p2[0], p3[1] - p2[1])
        la, lf, lb = math.hypot(*a), math.hypot(*f), math.hypot(*b)
        if not (lmin <= lf <= lmax and dmin <= la <= dmax and dmin <= lb <= dmax) or abs(la - lb) > anoxi:
            continue
        if a[0] * f[1] - a[1] * f[0] <= 0 or f[0] * b[1] - f[1] * b[0] <= 0:
            continue
        if abs(a[0] * f[0] + a[1] * f[1]) > 0.02 * la * lf or (a[0] * b[0] + a[1] * b[1]) > -0.98 * la * lb:
            continue
        res.append(Polygon([p0, p1, p2, p3]))
    return res


def ypologise(stereo: Any, kolones: Any, plaka: Any, stegasi: Any, skala: Any, me_ypaithria: bool = True) -> Nok:
    """Τα εμβαδά ΝΟΚ ενός ορόφου. `stereo`: τοίχοι + κολόνες + κουφώματα· `plaka`: η πλάκα του ορόφου·
    `stegasi`: ό,τι σκεπάζει τον όροφο· `skala`: η γεωμετρία της σκάλας."""
    G, xoroi = mikto(stereo)
    n = Nok(mikto=G, xoroi=xoroi)
    for g in G:
        n.erker.extend(erker(g))
    if not skala.is_empty:
        n.klimakostasio = enosi(x for x in xoroi if x.intersection(skala).area > 0.2 * x.area)
    if not me_ypaithria or plaka.is_empty:
        return n
    kleisto = enosi([*G, stereo, kolones])
    exostes = []
    for q in ypaithria(plaka, G):
        for s in kommatia(q.intersection(stegasi)) if not stegasi.is_empty else []:
            if s.area > ELAX_IMIYPAITHRIOS:
                per, anoixto = anoixto_mikos(s, kleisto)
                n.imiypaithrioi.append(Imiypaithrios(q=s, perimetros=per, anoixto=anoixto))
        exostes.append(q.difference(stegasi) if not stegasi.is_empty else q)
    n.exostes = enosi(exostes)
    return n
