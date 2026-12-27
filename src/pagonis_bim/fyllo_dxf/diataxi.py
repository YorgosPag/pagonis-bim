"""Πού πέφτει κάθε λεπτομέρεια στο model space και ποια viewports δείχνουν το φύλλο στο layout (ΣΧΕΔ-02, ADR-0017).

Όλο το φύλλο ζει μία φορά, στο model space: πλαίσιο, πινακίδα, πίνακες και λεπτομέρειες στη θέση τους. Το φύλλο γράφεται
στην κλίμακά του (`klimaka`), άρα όσες λεπτομέρειες έχουν την ίδια κλίμακα πέφτουν μόνες τους σε πραγματικό μέγεθος. Οι
πιο μεγεθυμένες μπαίνουν σε πραγματικό μέγεθος μέσα στο κουτί τους, όπου πιάνουν λιγότερο χώρο. Όποια δεν χωρά πάει
δεξιά από το φύλλο.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from ezdxf.fonts import fonts
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.base import BaseGeometry

Simeio = tuple[float, float]
Kouti = tuple[float, float, float, float]  # x0, y0, x1, y1

# Λεπτομέρεια δέκα φορές πιο μεγεθυμένη από το φύλλο χάνεται μέσα στο κουτί της: από εκεί και πέρα το φύλλο παίρνει
# μικρότερη κλίμακα και οι πιο μικρές κλίμακες πάνε δίπλα του.
MEGISTI_ANISOTITA = 10.0
PERITHORIO = 2.0  # mm χαρτιού γύρω από ό,τι δείχνει ένα viewport


@dataclass(frozen=True)
class Metatropi:
    """mm φύλλου (y προς τα κάτω) → συντεταγμένες σχεδίου (y προς τα πάνω)."""

    k: float
    x: float
    y: float
    ox: float
    oy: float

    def __call__(self, p: Sequence[float]) -> Simeio:
        return self.ox + (p[0] - self.x) * self.k, self.oy + (self.y - p[1]) * self.k


@dataclass(frozen=True)
class Diataxi:
    klimaka: float  # του φύλλου στο model space
    fyllo: Metatropi
    leptomereies: tuple[Metatropi, ...]
    parathyra: tuple[tuple[Kouti, Metatropi], ...]  # κουτί στο χαρτί, τι δείχνει
    ektasi: Kouti  # όλο το model space


def platos_keimenou(t: str, h: float, bold: bool, grammata: tuple[str, str], platos: float) -> float:
    return fonts.make_font(grammata[1] if bold else grammata[0], h, platos).text_width(t)


def kouti_grammaton(
    q: dict[str, Any], grammata: tuple[str, str], platos: float, kato: float = 0.0, pano: float = 1.0
) -> list[Simeio]:
    """Το κουτί μιας σειράς κειμένου σε mm φύλλου, στραμμένο μαζί της. `kato`, `pano`: ύψη γραμμάτων από τη βάση."""
    pl = platos_keimenou(q["t"], q["h"], q["bold"], grammata, platos)
    a = {"start": 0.0, "middle": -pl / 2, "end": -pl}[q["anchor"]]
    c, z = math.cos(math.radians(q["rot"])), math.sin(math.radians(q["rot"]))
    y0, y1 = kato * q["h"], -pano * q["h"]
    return [(q["x"] + c * u - z * v, q["y"] + z * u + c * v) for u, v in ((a, y0), (a + pl, y0), (a + pl, y1), (a, y1))]


def _sxima(q: dict[str, Any], grammata: tuple[str, str], platos: float) -> Iterator[BaseGeometry]:
    """Τι πιάνει ένα στοιχείο στο χαρτί: μόνο η γραμμή του, αν δεν έχει γέμισμα."""
    if q["e"] == "poly":
        for r in q["R"]:
            if len(r) > 2 and q["fill"] != "none":
                yield Polygon(r)
            elif len(r) > 1:
                yield LineString([*r, r[0]] if q["kleisto"] else r)
    elif q["e"] == "kyklos":
        yield box(q["x"] - q["r"], q["y"] - q["r"], q["x"] + q["r"], q["y"] + q["r"])
    elif q["e"] == "eikona":
        yield box(q["x"], q["y"], q["x"] + q["w"], q["y"] + q["h"])
    elif q["t"].strip():
        yield Polygon(kouti_grammaton(q, grammata, platos, 0.35, 1.2))


def _oria(j: dict[str, Any], sximata: dict[int | None, list[BaseGeometry]]) -> list[Kouti]:
    """Σε mm χαρτιού, ό,τι πιάνει κάθε λεπτομέρεια μαζί με τον τίτλο, τις διαστάσεις και τις ετικέτες της."""
    R = []
    for i, w in enumerate(j["parathyra"]):
        B = [(w["x"], w["y"], w["x"] + w["w"], w["y"] + w["h"]), *(g.bounds for g in sximata[i])]
        R.append(
            (
                min(b[0] for b in B) - PERITHORIO,
                min(b[1] for b in B) - PERITHORIO,
                max(b[2] for b in B) + PERITHORIO,
                max(b[3] for b in B) + PERITHORIO,
            )
        )
    return R


def _plakidia(w: float, h: float, kena: list[Kouti]) -> list[Kouti]:
    """Το φύλλο χωρίς τα κενά, σε ορθογώνια χωρίς επικάλυψη: κάθετες λωρίδες, ενωμένες όπου έχουν τα ίδια κενά."""
    X = sorted({0.0, w, *(min(max(v, 0.0), w) for k in kena for v in (k[0], k[2]))})
    lorides: list[tuple[float, float, list[Simeio]]] = []
    for a, b in pairwise(X):
        y, S = 0.0, []
        for k in sorted((k for k in kena if k[0] < b and k[2] > a), key=lambda k: k[1]):
            if k[1] > y:
                S.append((y, k[1]))
            y = max(y, k[3])
        if y < h:
            S.append((y, h))
        if lorides and lorides[-1][2] == S:
            lorides[-1] = (lorides[-1][0], b, S)
        else:
            lorides.append((a, b, S))
    return [(a, y0, b, y1) for a, b, S in lorides for y0, y1 in S]


def diataxi(j: dict[str, Any], grammata: tuple[str, str], platos: float) -> Diataxi:
    w, h = float(j["w"]), float(j["h"])
    klimakes = [float(q["klimaka"]) for q in j["parathyra"]]
    K = max((k for k in klimakes if k <= MEGISTI_ANISOTITA * min(klimakes)), default=1.0)
    fyllo = Metatropi(K, 0.0, h, 0.0, 0.0)
    sximata: dict[int | None, list[BaseGeometry]] = defaultdict(list)
    for q in j["stoixeia"]:
        sximata[q["p"]] += _sxima(q, grammata, platos)
    oria = _oria(j, sximata)

    mesa: dict[int, Kouti] = {}
    for i, k in enumerate(klimakes):
        if k >= K:
            continue
        b = box(*oria[i])
        xena = (g for p, G in sximata.items() if p != i for g in G)
        if box(0, 0, w, h).contains(b) and not any(b.intersects(g) for g in xena):
            mesa[i] = oria[i]

    leptomereies: list[Metatropi] = []
    ektasi = [0.0, 0.0, w * K, h * K]
    x = arxi = w * K + 20 * K
    y, seira = h * K, 0.0
    for i, k in enumerate(klimakes):
        a, b, c, d = oria[i]
        if k == K:
            leptomereies.append(fyllo)
        elif i in mesa:
            leptomereies.append(Metatropi(k, a, b, a * K, (h - b) * K))
        else:
            pl, yp = (c - a) * k, (d - b) * k
            if x > arxi and x + pl > arxi + w * K:
                x, y, seira = arxi, y - seira - 20 * K, 0.0
            leptomereies.append(Metatropi(k, a, b, x, y))
            ektasi = [0.0, min(ektasi[1], y - yp), max(ektasi[2], x + pl), h * K]
            x, seira = x + pl + 20 * K, max(seira, yp)
    parathyra = [(p, fyllo) for p in _plakidia(w, h, list(mesa.values()))]
    parathyra += [(oria[i], leptomereies[i]) for i, k in enumerate(klimakes) if k != K]
    return Diataxi(K, fyllo, tuple(leptomereies), tuple(parathyra), (ektasi[0], ektasi[1], ektasi[2], ektasi[3]))
