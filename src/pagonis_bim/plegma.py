"""Κοινός τριγωνισμός IFC: πλέγματα σε συντεταγμένες κόσμου (μέτρα) ανά step id.

Ένα σημείο για όλα τα εργαλεία που θέλουν τρίγωνα στον κόσμο (κάγκελα, λιμνάσματα, όψεις, υδρορροές, εξώστες, κέλυφος,
πλάκες, εμπορικό εμβαδό, κατάλογος κοπής, τομές, τοίχοι, θραύσματα):
``ifcopenshell.geom.iterator`` με ``use-world-coords``, μόνο για στοιχεία με ``Representation``. Ίδιο IFC ⇒ ίδια
τρίγωνα ανά id, με όσα νήματα κι αν τρέξει· η *σειρά* των κλειδιών είναι η σειρά του iterator, άρα σταθερή μόνο με
``nimata=1`` (έτσι δουλεύει το `trigona`, όπως πριν στα λιμνάσματα).
"""

from __future__ import annotations

import os
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np
from numpy.typing import NDArray

Trigono = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


def plegmata(
    f: Any,
    stoixeia: list[Any],
    *,
    nimata: int | None = None,
    kai_kena: bool = False,
    xoris_anoigmata: bool = False,
) -> dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]]:
    """(κορυφές N × 3, τρίγωνα M × 3) ανά step id. `nimata`: προεπιλογή όλοι οι πυρήνες. Πλέγματα χωρίς τρίγωνα
    μόνο με `kai_kena`. `xoris_anoigmata`: χωρίς αφαίρεση των ανοιγμάτων (``disable-opening-subtractions``)."""
    lista = [e for e in stoixeia if getattr(e, "Representation", None) is not None]
    ap: dict[int, tuple[NDArray[np.float64], NDArray[np.int64]]] = {}
    if not lista:
        return ap
    ry = ifcopenshell.geom.settings()
    ry.set("use-world-coords", True)
    if xoris_anoigmata:
        ry.set("disable-opening-subtractions", True)
    it = ifcopenshell.geom.iterator(ry, f, nimata or max(1, os.cpu_count() or 1), include=lista)
    if it.initialize():
        while True:
            forma = it.get()
            g = forma.geometry
            v = np.asarray(g.verts, dtype=np.float64).reshape(-1, 3)
            t = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            if len(t) or kai_kena:
                ap[forma.id] = (v, t)
            if not it.next():
                break
    return ap


def trigona(f: Any, stoixeia: list[Any]) -> dict[int, list[Trigono]]:
    """Τα ίδια ως λίστες τριγώνων με κορυφές-πλειάδες (float), και για πλέγματα χωρίς τρίγωνα (κενή λίστα).

    Ένα νήμα: σταθερή σειρά κλειδιών, όπως ο παλιός τριγωνιστής των λιμνασμάτων."""
    ap: dict[int, list[Trigono]] = {}
    for k, (v, t) in plegmata(f, stoixeia, nimata=1, kai_kena=True).items():
        korifes = [(float(x), float(y), float(z)) for x, y, z in v.tolist()]
        ap[k] = [(korifes[a], korifes[b], korifes[c]) for a, b, c in t.tolist()]
    return ap
