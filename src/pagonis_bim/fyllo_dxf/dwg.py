"""Ανάγνωση ενός DXF φύλλου (ΣΧΕΔ-02, ADR-0017): τι έχει μέσα, πώς φαίνεται, και πού πέφτει στο σχέδιο ένα σημείο του
φύλλου. Τα χρησιμοποιεί μόνο ο έλεγχος, ποτέ ο κώδικας που γράφει το DXF."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from typing import Any

from ezdxf.colors import aci2rgb, int2rgb
from ezdxf.document import Drawing
from ezdxf.entities.dxfentity import DXFEntity
from ezdxf.tools.text import plain_mtext
from shapely import get_parts, make_valid
from shapely.geometry import Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .imerologio import keimeno

ANOXI_MM = 0.01  # σε κάθε μήκος: πάνω από αυτό η γεωμετρία άλλαξε
Simeio = tuple[float, float]


def xoroi(d: Drawing) -> list[tuple[str, Any]]:
    """Model, layouts και τα blocks που μπαίνουν στο σχέδιο. Τα ανώνυμα και τα βέλη τα γράφει το CAD μόνο του."""
    B = [(f"block {b.name}", b) for b in d.blocks if not b.is_any_layout and b.name[0] not in "*_"]
    return [(lay.name, lay) for lay in d.layouts if len(lay)] + [q for q in B if len(q[1])]


def ontotites(d: Drawing) -> Iterator[tuple[str, DXFEntity]]:
    for onoma, xoros in xoroi(d):
        for e in xoros:
            if e.dxftype() == "VIEWPORT" and e.dxf.get("id", 0) == 1:
                continue  # το χαρτί το ίδιο
            yield onoma, e
            if e.dxftype() == "INSERT":
                yield from ((onoma, a) for a in e.attribs)


def kathara(t: str) -> str:
    return re.sub(r"\s+", " ", keimeno(t)).strip()


def keimeno_tou(e: DXFEntity) -> str:
    if e.dxftype() == "MULTILEADER":
        t = plain_mtext(e.context.mtext.default_content) if e.context.mtext else ""  # type: ignore[attr-defined]
    else:
        t = e.plain_text() if e.dxftype() == "MTEXT" else e.dxf.text  # type: ignore[attr-defined]
    return kathara(str(t))


def koryfes(p: Any) -> list[Simeio]:
    """Οι κορυφές ενός ορίου διαγράμμισης. Το AutoCAD γράφει ως ακμές όσα όρια είναι δεμένα με γραμμή."""
    if hasattr(p, "vertices"):
        return [(x, y) for x, y, *_ in p.vertices]
    return [(e.start.x, e.start.y) for e in p.edges if hasattr(e, "start")]


def evenodd(P: Sequence[BaseGeometry]) -> BaseGeometry:
    """Ό,τι γεμίζει: σχήμα μέσα σε άλλο είναι τρύπα, σχήμα μέσα στην τρύπα γεμίζει ξανά."""
    g: BaseGeometry = Polygon()
    for q in P:
        g = g.symmetric_difference(unary_union([x for x in get_parts(get_parts(make_valid(q))) if x.area > 0]))
    return g


def perioxi(h: Any) -> BaseGeometry:
    """Η περιοχή που γεμίζει μια HATCH, με τις τρύπες της."""
    P: list[BaseGeometry] = []
    for p in h.paths:
        v = koryfes(p)
        if len(v) > 2:
            P.append(Polygon(v))
        P += [
            Point(e.center.x, e.center.y).buffer(e.radius, 64) for e in getattr(p, "edges", ()) if hasattr(e, "radius")
        ]
    return evenodd(P)


# ---- όψη -------------------------------------------------------------------------------------------------------------
Pavles = tuple[float, ...]
Opsi = tuple[str, int, Pavles]  # χρώμα, πάχος σε 1/100 mm, παύλες σε μονάδες σχεδίου


def _rgb(e: Any) -> str | None:
    if e.dxf.get("true_color") is not None:
        return "#{:02x}{:02x}{:02x}".format(*int2rgb(e.dxf.true_color))
    aci = abs(e.dxf.get("color", 256))
    if aci in (0, 256):
        return None
    return "#000000" if aci == 7 else "#{:02x}{:02x}{:02x}".format(*aci2rgb(aci))  # το 7 τυπώνεται μαύρο


def xroma(d: Drawing, e: Any) -> str:
    """Το χρώμα που φαίνεται: του αντικειμένου, αλλιώς του layer του."""
    return _rgb(e) or _rgb(d.layers.get(e.dxf.layer)) or "#000000"


def xroma_fyllou(x: str) -> str:
    t = x.lower().lstrip("#")
    return "#" + ("".join(c * 2 for c in t) if len(t) == 3 else t)


def opsi(d: Drawing, e: Any) -> Opsi:
    lay = d.layers.get(e.dxf.layer)
    pachos = e.dxf.get("lineweight", -1)
    onoma = e.dxf.get("linetype", "BYLAYER")
    onoma = lay.dxf.get("linetype", "Continuous") if onoma.upper() == "BYLAYER" else onoma
    motivo = [t.value for t in d.linetypes.get(onoma).pattern_tags.tags if t.code == 49]  # type: ignore[attr-defined]
    k = float(e.dxf.get("ltscale", 1.0)) * float(d.header.get("$LTSCALE", 1.0))
    pavles = tuple(round(abs(v) * k, 3) for v in motivo)
    return xroma(d, e), int(pachos if pachos >= 0 else lay.dxf.get("lineweight", 25)), pavles


# ---- θέση ------------------------------------------------------------------------------------------------------------
def xoros_tou(q: dict[str, Any]) -> str:
    """Σε ποιον χώρο του DWG είναι ένα στοιχείο του φύλλου: η πινακίδα και το υπόμνημα είναι blocks."""
    if q["p"] is None and q["l"].endswith("ANNO-TTLB"):
        return "block PINAKIDA"
    if q["p"] is None and q["l"].endswith("ANNO-LEGN"):
        return "block YPOMNIMA"
    return "Model"


def viewports(d: Drawing) -> list[tuple[Any, float]]:
    """(viewport, κλίμακα) κάθε παραθύρου των layouts."""
    V = [e for x, e in ontotites(d) if e.dxftype() == "VIEWPORT"]
    return [(e, round(e.dxf.view_height / e.dxf.height, 6)) for e in V]


def kouti(e: Any) -> Any:
    x, y, w, h = e.dxf.center.x, e.dxf.center.y, e.dxf.width / 2, e.dxf.height / 2
    return box(x - w, y - h, x + w, y + h)


def klimaka_fyllou(V: list[tuple[Any, float]]) -> float:
    """Η κλίμακα στην οποία είναι γραμμένο το φύλλο: του viewport στην κάτω αριστερή γωνία του χαρτιού."""
    return min(V, key=lambda q: (kouti(q[0]).bounds[0], kouti(q[0]).bounds[1]))[1]


def sto_montelo(e: Any, k: float, p: Simeio) -> Simeio:
    v = e.dxf.view_center_point
    return v.x + (p[0] - e.dxf.center.x) * k, v.y + (p[1] - e.dxf.center.y) * k


class Thesi:
    """mm φύλλου → σχέδιο, μέσα από τα viewports του ίδιου του DWG: ελέγχεται και το πού κοιτά το καθένα."""

    def __init__(self, j: dict[str, Any], d: Drawing) -> None:
        self.j, self.V, self.h = j, viewports(d), float(j["h"])
        self.K = klimaka_fyllou(self.V)
        self.gonia = sto_montelo(next(e for e, k in self.V if k == self.K), self.K, (0.0, 0.0))
        self._oi: dict[int, tuple[float, float, float]] = {}

    def pinakas(self, q: dict[str, Any]) -> tuple[float, float, float]:
        """(k, dx, dy): x = dx + k·x φύλλου, y = dy − k·y φύλλου."""
        if xoros_tou(q) != "Model":
            return 1.0, 0.0, self.h
        if q["p"] is None:
            return self.K, self.gonia[0], self.gonia[1] + self.h * self.K
        if q["p"] not in self._oi:
            w = self.j["parathyra"][q["p"]]
            k, h = float(w["klimaka"]), self.h
            fainetai = box(w["x"], h - w["y"] - w["h"], w["x"] + w["w"], h - w["y"])
            kentro = fainetai.intersection(box(0, 0, self.j["w"], h)).centroid
            e = next(e for e, x in self.V if abs(x - k) < 1e-6 and kouti(e).buffer(ANOXI_MM).contains(kentro))
            x, y = sto_montelo(e, k, (0.0, h))
            self._oi[q["p"]] = k, x, y
        return self._oi[q["p"]]

    def __call__(self, q: dict[str, Any], s: Sequence[float]) -> Simeio:
        k, x, y = self.pinakas(q)
        return x + k * s[0], y - k * s[1]
