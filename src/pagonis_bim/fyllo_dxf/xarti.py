"""Τι βγαίνει στο χαρτί (ΣΧΕΔ-02, ADR-0017): το layout ενός DXF, μέσα από τα viewports του, απέναντι στο φύλλο.

Το σχέδιο είναι στο model space σε πραγματικά mm, άρα μια λεπτομέρεια 1:5 είναι εκεί μικρότερη από μια 1:20. Στο layout
κάθε λεπτομέρεια έχει δικό της viewport και πρέπει να βγαίνει όπως στο φύλλο: ίδια θέση, ίδιο μέγεθος, ίδια γράμματα.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from typing import Any

from ezdxf.document import Drawing
from shapely.geometry import MultiPoint, Point, box
from shapely.ops import unary_union

from .dwg import ANOXI_MM, Simeio, keimeno_tou, kouti, viewports, xoros_tou
from .imerologio import klimaka_fyllou, simeia

ANOXI_XARTIOU = 1.0  # mm χαρτιού
ANOXI_YPSOUS = 0.02  # μέρος του ύψους


def _keimena(d: Drawing) -> Iterator[tuple[str, Simeio, float]]:
    """(κείμενο, σημείο, ύψος) κάθε κειμένου του model space, και οι αριθμοί των διαστάσεων."""
    for e in d.modelspace():
        t: Any = e
        if t.dxftype() == "MTEXT":
            yield keimeno_tou(e), (t.dxf.insert.x, t.dxf.insert.y), t.dxf.char_height
        elif t.dxftype() == "MULTILEADER" and t.context.mtext:
            yield keimeno_tou(e), (t.context.mtext.insert.x, t.context.mtext.insert.y), t.context.char_height
        elif t.dxftype() == "DIMENSION":
            for q in t.get_geometry_block() or ():
                if q.dxftype() == "MTEXT":
                    yield keimeno_tou(q), (q.dxf.insert.x, q.dxf.insert.y), q.dxf.char_height


def _sto_xarti(e: Any, p: Simeio) -> Simeio:
    k, v = e.dxf.view_height / e.dxf.height, e.dxf.view_center_point
    return e.dxf.center.x + (p[0] - v.x) / k, e.dxf.center.y + (p[1] - v.y) / k


def _grammata(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    ypsi = [q["h"] for q in j["stoixeia"] if q["e"] == "text" and q["t"].strip() and xoros_tou(q) == "Model"]
    # τι φαίνεται το λέει το ίδιο το πλαίσιο, χωρίς ανοχή 1 mm: δίπλα στη λεπτομέρεια αρχίζει το viewport του φύλλου
    V = [(e, k, kouti(e).buffer(ANOXI_MM)) for e, k in viewports(d)]
    for t, p, h in _keimena(d):
        fainetai = [(s, h / k) for s, k, g in ((_sto_xarti(e, p), k, g) for e, k, g in V) if g.contains(Point(s))]
        if not fainetai:
            yield f"layout: δεν το δείχνει κανένα viewport: «{t[:40]}»"
            continue
        if any(math.dist(s, fainetai[0][0]) > ANOXI_XARTIOU for s, _ in fainetai):
            yield f"layout: φαίνεται σε δύο θέσεις: «{t[:40]}»"
        mikro = min(y for _, y in fainetai)
        if ypsi and mikro < min(ypsi) * (1 - ANOXI_YPSOUS):
            yield f"layout: γράμματα {mikro:.2f} mm, το μικρότερο του φύλλου είναι {min(ypsi):g}: «{t[:40]}»"


def _leptomereies(j: dict[str, Any], d: Drawing) -> Iterator[str]:
    """Κάθε λεπτομέρεια έχει viewport στην κλίμακά της, στη θέση που έχει στο φύλλο, και δεν κόβεται."""
    K, h, V = klimaka_fyllou(j), float(j["h"]), viewports(d)
    fyllo = unary_union([kouti(e) for e, k in V if abs(k - K) < 1e-6]).buffer(ANOXI_XARTIOU)
    simeia_tou: dict[int, list[Simeio]] = {}
    for q in j["stoixeia"]:
        if q["p"] is not None:
            simeia_tou.setdefault(q["p"], []).extend((x, h - y) for x, y in simeia(q))
    xarti = box(0, 0, j["w"], h)
    for i, w in enumerate(j["parathyra"]):
        k = float(w["klimaka"])
        g = MultiPoint(simeia_tou.get(i) or [(w["x"], h - w["y"])]).envelope.intersection(xarti)
        E = [fyllo] if k == K else [kouti(e).buffer(ANOXI_XARTIOU) for e, x in V if abs(x - k) < 1e-6]
        if not any(x.contains(g) for x in E):
            onoma = w.get("titlos") or f"παράθυρο {i}"
            yield f"layout: η λεπτομέρεια «{onoma}» δεν φαίνεται ολόκληρη σε viewport 1:{k:g} στη θέση της"


def elegxos_xartiou(j: dict[str, Any], d: Drawing) -> list[str]:
    return [*_leptomereies(j, d), *_grammata(j, d)]
