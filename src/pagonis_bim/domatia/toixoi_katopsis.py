"""Ίχνος κάθε γραμμής τοίχου της κάτοψης που δεν έχει αντίστοιχο στο IFC (ΠΡΟΣΒ-01, ADR-0008).

Το `diaxorismos` κρατά μόνο όσες γραμμές κλείνουν χώρο και πετά τις άλλες (κοντά άκρα, μεγάλο μήκος, γραμμή που δεν
χωρίζει τίποτα). Εδώ ελέγχονται **όλες** οι γραμμές, ανεξάρτητα από το τι έγινε εκεί: ό,τι δεν καλύπτεται από στερεό
του μοντέλου γίνεται `ToixosXorisIfc` ή μετριέται στα `Ypoloipa`. Καμία γραμμή δεν χάνεται σιωπηλά.

Καλύπτεται = στερεό στο ίδιο σημείο της γραμμής, έως `anoxi_toixou` κάθετα σε αυτήν (σοβάς, άλλο πάχος τοίχου). Κατά
μήκος της η κάλυψη δεν απλώνεται: ένας κάθετος τοίχος καλύπτει μόνο το δικό του πλάτος. Πόρτα του μοντέλου δεν καλύπτει
γραμμή τοίχου, μόνο υαλοστασίου.

Καθαρή γεωμετρία (shapely), σε μέτρα· χωρίς IFC και χωρίς DXF.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from ..symfiliosi.geometria import enosi, kommatia
from .diaxorismos import Tmima
from .perasmata import ANOXI_STEREOU, PROEPILOGI, STROSI_YALOSTASIOU, ParametroiPerasmaton, einai_perasmatos

ELAX_YPOLOIPO = 0.01  # m· μικρότερο ακάλυπτο κομμάτι είναι στρογγύλευση
ELAX_MESA = 0.05  # m· τόσο μήκος πιο μέσα από τον εξωτερικό τοίχο: η γραμμή είναι στο εσωτερικό του κτιρίου
VATHOS_KELYFOUS = 0.35  # m· ζώνη του εξωτερικού τοίχου από το περίγραμμα προς τα μέσα


@dataclass
class ToixosXorisIfc:
    """Γραμμές τοίχου της κάτοψης, κοντά η μία στην άλλη, χωρίς στερεό στο IFC."""

    geom: Any  # τα ακάλυπτα κομμάτια
    mikos: float  # m· πόσο μακριά φτάνουν
    strosi: str


@dataclass
class Ypoloipa:
    """Ακάλυπτες γραμμές τοίχου που δεν μπορούν να κρύψουν πέρασμα ανάμεσα σε χώρους: μόνο πλήθη."""

    ektos: int = 0  # στον εξωτερικό τοίχο ή έξω από το κτίριο
    mikres: int = 0  # πιο κοντές από το ελάχιστο πέρασμα


@dataclass
class IxnosToixon:
    esoterikoi: list[ToixosXorisIfc] = field(default_factory=list)
    ypoloipa: Ypoloipa = field(default_factory=Ypoloipa)


def _akalypta(t: Tmima, stereo: Any, anoxi: float) -> list[Any]:
    """Τα κομμάτια του τμήματος χωρίς στερεό έως `anoxi` κάθετα σε αυτό. Άκρη έως `anoxi` πέρα από το στερεό (το πλάι
    ενός παχύτερου τοίχου) είναι μέσα στην ανοχή."""
    a, b = np.asarray(t[0], dtype=float), np.asarray(t[1], dtype=float)
    L = float(np.hypot(*(b - a)))
    if L < ELAX_YPOLOIPO:
        return []
    u = (b - a) / L
    n = np.array([-u[1], u[0]]) * anoxi
    zoni = Polygon([tuple(a + n), tuple(b + n), tuple(b - n), tuple(a - n)])
    mesa = [k for k in kommatia(stereo.intersection(zoni)) if k.area > 1e-6]
    if not mesa:
        return [LineString(t)]
    # ανάμεσα σε δύο διαδοχικές κορυφές των στερεών η κάλυψη δεν αλλάζει: αρκεί μία δοκιμή στη μέση
    korifes = [np.asarray(c) for k in mesa for r in (k.exterior, *k.interiors) for c in r.coords]
    simeia = {round(float((c - a) @ u), 4) for c in korifes}
    ap: list[tuple[float, float]] = []
    for s0, s1 in pairwise(sorted({0.0, L} | {s for s in simeia if 0 < s < L})):
        m = a + u * (s0 + s1) / 2
        egkarsia = LineString([tuple(m + n), tuple(m - n)])
        if any(egkarsia.intersection(k).length > 1e-3 for k in mesa):
            continue
        if ap and s0 - ap[-1][1] < 1e-6:
            ap[-1] = (ap[-1][0], s1)
        else:
            ap.append((s0, s1))
    return [LineString([tuple(a + u * s0), tuple(a + u * s1)]) for s0, s1 in ap if s1 - s0 > anoxi]


def _omades(akalypta: list[tuple[int, Any, str]], apostasi: float) -> list[list[tuple[int, Any, str]]]:
    """Κομμάτια της ίδιας γραμμής, ή κοντά το ένα στο άλλο (δύο παρειές, σπασμένη γραμμή, τόξο), πάνε μαζί."""
    zones = kommatia(unary_union([g.buffer(apostasi / 2) for _, g, _ in akalypta])) if akalypta else []
    goneas = list(range(len(zones)))

    def riza(i: int) -> int:
        while goneas[i] != i:
            i = goneas[i]
        return i

    zoni = [next(i for i, z in enumerate(zones) if z.intersects(g)) for _, g, _ in akalypta]
    proti: dict[int, int] = {}
    for (grammi, _, _), z in zip(akalypta, zoni, strict=True):
        goneas[riza(z)] = riza(proti.setdefault(grammi, z))
    ap: dict[int, list[tuple[int, Any, str]]] = {}
    for x, z in zip(akalypta, zoni, strict=True):
        ap.setdefault(riza(z), []).append(x)
    return list(ap.values())


def ixnos_toixon(
    tmimata: Iterable[tuple[str, Tmima]],
    sterea: Any,
    *,
    toixoi: Iterable[Any] = (),
    portes: Iterable[Any] = (),
    ktirio: Any,
    par: ParametroiPerasmaton = PROEPILOGI,
) -> IxnosToixon:
    """Οι γραμμές τοίχου / υαλοστασίου **ενός ορόφου** χωρίς αντίστοιχο στο IFC. `tmimata`: (στρώση, τμήμα) των
    στρώσεων διαχωρισμού· `sterea`: τοίχοι, κολόνες και κουφώματα στην τομή· `ktirio`: το περίγραμμα του κτιρίου."""
    portes = list(portes)
    xoris_portes = enosi([sterea.difference(enosi(portes)), *toixoi]) if portes else sterea
    anoxi = par.anoxi_toixou + ANOXI_STEREOU
    akalypta: list[tuple[int, Any, str]] = []
    for i, (strosi, t) in enumerate(tmimata):
        if einai_perasmatos(strosi, par):
            continue
        stereo = sterea if strosi.casefold() == STROSI_YALOSTASIOU.casefold() else xoris_portes
        akalypta += [(i, g, strosi) for g in _akalypta(t, stereo, anoxi)]
    esoteriko = ktirio.buffer(-VATHOS_KELYFOUS)
    ap = IxnosToixon()
    for omada in _omades(akalypta, anoxi):
        g = unary_union([x for _, x, _ in omada])
        x0, y0, x1, y1 = g.bounds
        # πολλά σκόρπια μικρά κομμάτια μιας μεγάλης γραμμής δεν είναι μεγάλος τοίχος
        mikos = min(float(np.hypot(x1 - x0, y1 - y0)), float(g.length))
        if mikos < par.elax_platos - 1e-6:
            ap.ypoloipa.mikres += 1
        elif g.intersection(esoteriko).length < ELAX_MESA:
            ap.ypoloipa.ektos += 1
        else:
            stroseis = ", ".join(sorted({s for _, _, s in omada if s}))
            ap.esoterikoi.append(ToixosXorisIfc(g, mikos, stroseis))
    ap.esoterikoi.sort(key=lambda x: (round(x.geom.bounds[0], 3), round(x.geom.bounds[1], 3), round(x.mikos, 3)))
    return ap
