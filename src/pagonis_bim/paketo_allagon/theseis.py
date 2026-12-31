"""Θέσεις στοιχείων στον κόσμο, με μνήμη: όροφος, κούφωμα και ρολό υπολογίζονται μία φορά για όλα τα μέρη τους."""

from __future__ import annotations

from typing import Any

import ifcopenshell.util.placement as upl
import numpy as np
from numpy.typing import NDArray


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
                topiki = np.asarray(upl.get_axis2placement(p.RelativePlacement), dtype=float)
                m = self.get_local_placement(p.PlacementRelTo) @ topiki
            else:
                m = np.array(upl.get_local_placement(p), dtype=float)
            m.flags.writeable = False  # τον ίδιο πίνακα διαβάζουν πολλά στοιχεία
            self._mnimi[i] = m
        return self._mnimi[i]
