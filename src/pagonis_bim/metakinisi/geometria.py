"""Κοινά γεωμετρικά βοηθήματα της μετακίνησης (ΜΕΤ-01, #305): προφίλ εξώθησης ως πολύγωνο και αντικατάστασή του.

Υποστηρίζονται μόνο όσα αλλάζουν με βεβαιότητα: `IfcExtrudedAreaSolid` με προφίλ `IfcRectangleProfileDef` ή
`IfcArbitraryClosedProfileDef` (καμπύλη `IfcPolyline` ή `IfcIndexedPolyCurve` μόνο με ευθύγραμμα τμήματα). Ό,τι άλλο
σηκώνει `Adynato` με τον λόγο, ώστε ο καλών να μην αλλάξει τίποτα και να ανοίξει θέμα. Κάθε αλλαγή γίνεται με ΝΕΕΣ
οντότητες (νέο προφίλ / νέα καμπύλη)· οι υπάρχουσες δεν τροποποιούνται, για να μη μεταφερθεί αλλαγή σε κοινή χρήση.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell.util.placement as uplace
import numpy as np

# οντότητες που δείχνουν σε γεωμετρία χωρίς να τη «μοιράζονται» (στυλ, στρώσεις)
ADIAFORES = ("IfcStyledItem", "IfcPresentationLayerAssignment")


class Adynato(Exception):
    """Η γεωμετρία δεν αλλάζει με βεβαιότητα· ο λόγος είναι το μήνυμα."""


def monadiko(f: Any, x: Any) -> bool:
    """Η οντότητα χρησιμοποιείται από ΕΝΑ μόνο σημείο (εκτός από στυλ και στρώσεις)."""
    return len([i for i in f.get_inverse(x) if not any(i.is_a(k) for k in ADIAFORES)]) <= 1


def thesi(position: Any) -> np.ndarray:
    """Μήτρα 4×4 ενός IfcAxis2Placement3D (μονάδες αρχείου)· ταυτοτική αν λείπει."""
    if position is None:
        return np.eye(4)
    return np.array(uplace.get_axis2placement(position), dtype=float)


def _thesi_2d(position: Any) -> np.ndarray:
    m = np.eye(3)
    if position is None:
        return m
    loc = position.Location.Coordinates
    rd = position.RefDirection.DirectionRatios if position.RefDirection is not None else (1.0, 0.0)
    x = np.array(rd[:2], dtype=float)
    x /= np.linalg.norm(x)
    m[:2, 0], m[:2, 1], m[:2, 2] = x, (-x[1], x[0]), loc[:2]
    return m


def _kampyli(c: Any) -> list[tuple[float, float]]:
    if c.is_a("IfcPolyline"):
        p = [tuple(float(v) for v in x.Coordinates[:2]) for x in c.Points]
    elif c.is_a("IfcIndexedPolyCurve"):
        lista = [tuple(float(v) for v in x[:2]) for x in c.Points.CoordList]
        if c.Segments:
            if not all(s.is_a("IfcLineIndex") for s in c.Segments):
                raise Adynato("καμπύλη με τόξα (IfcArcIndex)")
            idx: list[int] = []
            for s in c.Segments:
                for i in s.wrappedValue:
                    if not idx or idx[-1] != i:
                        idx.append(int(i))
            p = [lista[i - 1] for i in idx]
        else:
            p = lista
    else:
        raise Adynato(f"καμπύλη {c.is_a()}")
    if len(p) > 1 and np.allclose(p[0], p[-1]):
        p = p[:-1]
    if len(p) < 3:
        raise Adynato("προφίλ με λιγότερες από 3 κορυφές")
    return [(a, b) for a, b in p]


def simeia_profil(pr: Any, *, me_kena: bool = False) -> list[tuple[float, float]]:
    """Οι κορυφές του εξωτερικού περιγράμματος του προφίλ, στο επίπεδό του (μονάδες αρχείου)."""
    if pr.is_a("IfcRectangleProfileDef") and not pr.is_a("IfcRoundedRectangleProfileDef"):
        if pr.is_a("IfcRectangleHollowProfileDef"):
            raise Adynato("κοίλο ορθογωνικό προφίλ")
        m = _thesi_2d(pr.Position)
        x, y = float(pr.XDim) / 2, float(pr.YDim) / 2
        return [tuple((m @ np.array([a, b, 1.0]))[:2]) for a, b in ((-x, -y), (x, -y), (x, y), (-x, y))]
    if pr.is_a("IfcArbitraryProfileDefWithVoids") and not me_kena:
        raise Adynato("προφίλ με κενά (IfcArbitraryProfileDefWithVoids)")
    if pr.is_a("IfcArbitraryClosedProfileDef") and not pr.is_a("IfcArbitraryOpenProfileDef"):
        return _kampyli(pr.OuterCurve)
    raise Adynato(f"προφίλ {pr.is_a()}")


def neo_profil(f: Any, palio: Any, simeia: list[tuple[float, float]]) -> Any:
    """Νέο κλειστό προφίλ με τις δοσμένες κορυφές· τα κενά (αν υπάρχουν) μένουν ίδια."""
    pl = f.create_entity(
        "IfcPolyline",
        Points=[
            f.create_entity("IfcCartesianPoint", Coordinates=(float(x), float(y))) for x, y in [*simeia, simeia[0]]
        ],
    )
    if palio.is_a("IfcArbitraryProfileDefWithVoids"):
        return f.create_entity(
            "IfcArbitraryProfileDefWithVoids",
            ProfileType=palio.ProfileType,
            ProfileName=palio.ProfileName,
            OuterCurve=pl,
            InnerCurves=palio.InnerCurves,
        )
    return f.create_entity(
        "IfcArbitraryClosedProfileDef",
        ProfileType=palio.ProfileType or "AREA",
        ProfileName=palio.ProfileName,
        OuterCurve=pl,
    )
