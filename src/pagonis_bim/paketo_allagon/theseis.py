"""Θέσεις στοιχείων στον κόσμο, με μνήμη: όροφος, κούφωμα και ρολό υπολογίζονται μία φορά για όλα τα μέρη τους."""

from __future__ import annotations

from math import sqrt
from typing import Any

import ifcopenshell.util.placement as upl
import numpy as np
from numpy.typing import NDArray


def _axona(p: Any) -> NDArray[np.float64]:
    """Ο πίνακας του `get_axis2placement`· οι άξονες μπορεί να διαφέρουν στο τελευταίο ψηφίο (~5e-16).

    Με απλή αριθμητική: το `np.cross` σε 3 αριθμούς κοστίζει πολύ.

    Κάθε άλλη περίπτωση (2D, σημείο πάνω σε καμπύλη, μηδενικός άξονας) πάει στο ifcopenshell."""
    if p.is_a("IfcAxis2Placement3D"):
        o = getattr(p.Location, "Coordinates", None)
        a, r = p.Axis, p.RefDirection
        z0, z1, z2 = a.DirectionRatios if a else (0.0, 0.0, 1.0)
        x0, x1, x2 = r.DirectionRatios if r else (1.0, 0.0, 0.0)
        nx, nz = sqrt(x0 * x0 + x1 * x1 + x2 * x2), sqrt(z0 * z0 + z1 * z1 + z2 * z2)
        if o and nx and nz:
            x0, x1, x2 = x0 / nx, x1 / nx, x2 / nx
            z0, z1, z2 = z0 / nz, z1 / nz, z2 / nz
            y0, y1, y2 = z1 * x2 - z2 * x1, z2 * x0 - z0 * x2, z0 * x1 - z1 * x0
            if ny := sqrt(y0 * y0 + y1 * y1 + y2 * y2):
                grammes = ((x0, y0 / ny, z0, o[0]), (x1, y1 / ny, z1, o[1]), (x2, y2 / ny, z2, o[2]), (0, 0, 0, 1))
                return np.array(grammes, dtype=float)
    return np.asarray(upl.get_axis2placement(p), dtype=float)


class Theseis:
    """Ίδιοι πίνακες με το `get_local_placement` του ifcopenshell, για ένα IFC όπου τίποτα δεν μετακινείται."""

    def __init__(self) -> None:
        self._mnimi: dict[int, NDArray[np.float64]] = {}

    def get_local_placement(self, p: Any = None) -> NDArray[np.float64]:
        if p is None:
            return np.eye(4)
        i = int(p.id())
        if i not in self._mnimi:
            if p.is_a("IfcLocalPlacement"):
                m = self.get_local_placement(p.PlacementRelTo) @ _axona(p.RelativePlacement)
            else:
                m = np.array(upl.get_local_placement(p), dtype=float)
            m.flags.writeable = False  # τον ίδιο πίνακα διαβάζουν πολλά στοιχεία
            self._mnimi[i] = m
        return self._mnimi[i]
