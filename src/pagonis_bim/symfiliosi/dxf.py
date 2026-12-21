"""Ανάγνωση κάτοψης DXF (μόνο ανάγνωση) για τη συμφιλίωση: γραμμοσκιάσεις, γραμμές και κείμενα ανά στρώση."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ezdxf import path as ezpath
from ezdxf.filemanagement import readfile
from shapely.geometry import Polygon

# Στρώσεις (πρότυπο στρώσεων του γραφείου, ίδιες με τον αλγόριθμο ΝΟΚ)
STROSEIS_TOIXON = ("A-WALL-PATT", "S-COLS-PATT")
STROSI_KOLONON = "S-COLS-PATT"
STROSEIS_ANOIGMATON = ("A-DOOR", "A-GLAZ-SILL")
STROSEIS_EXOSTON = ("A-FLOR-BALC",)
STROSEIS_SKALAS = ("A-FLOR-STRS", "A-FLOR-STRS-OTLN")
KATALIXI_PARALEIPSIS = "-50"  # γραμμοσκιάσεις 50 % (σκιά/υπόβαθρο): δεν είναι τοίχοι

Tmima = tuple[tuple[float, float], tuple[float, float]]


@dataclass
class KatopsiDxf:
    """Ό,τι χρειάζεται η σύγκριση από μια κάτοψη DXF."""

    arxeio: Path
    sha256: str
    gemismata: dict[str, list[Any]] = field(default_factory=dict)
    grammes: dict[str, list[Tmima]] = field(default_factory=dict)


def _gemisma(e: Any) -> Any:
    """Τα όρια μιας γραμμοσκίασης ως πολύγωνο (κανόνας άρτιου–περιττού για τις τρύπες)."""
    syn: Any = None
    for p in e.paths:
        try:
            pts = [(v.x, v.y) for v in ezpath.from_hatch_boundary_path(p).flattening(0.005)]
        except (ValueError, TypeError, AttributeError, ZeroDivisionError):
            continue
        if len(pts) < 3:
            continue
        q = Polygon(pts).buffer(0)
        if q.is_empty:
            continue
        syn = q if syn is None else syn.symmetric_difference(q)
    return syn


def _tmimata(e: Any) -> list[Tmima]:
    t = e.dxftype()
    if t == "LINE":
        return [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))]
    if t in ("LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE"):
        try:
            pts = [(v.x, v.y) for v in ezpath.make_path(e).flattening(0.01)]
        except (ValueError, TypeError, AttributeError, ZeroDivisionError):
            return []
        return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1) if pts[i] != pts[i + 1]]
    return []


def diavase(arxeio: Path) -> KatopsiDxf:
    """Διαβάζει τον χώρο μοντέλου του DXF. Δεν γράφει τίποτα."""
    dedomena = Path(arxeio).read_bytes()
    k = KatopsiDxf(arxeio=Path(arxeio), sha256=hashlib.sha256(dedomena).hexdigest())
    doc = readfile(str(arxeio))
    for e in doc.modelspace():
        stro = e.dxf.layer
        if e.dxftype() == "HATCH":
            if stro.endswith(KATALIXI_PARALEIPSIS):
                continue
            g = _gemisma(e)
            if g is not None and not g.is_empty:
                k.gemismata.setdefault(stro, []).append(g)
            continue
        tm = _tmimata(e)
        if tm:
            k.grammes.setdefault(stro, []).extend(tm)
    return k
