"""ΤΟΜ-02.3: ετικέτες κουφωμάτων στην τομή, από τον τύπο τους (IfcWindowType / IfcDoorType).

Η ετικέτα είναι το `Name` του τύπου (πρακτική Revit / ArchiCAD: tag από type mark)· κούφωμα χωρίς τύπο ή χωρίς
όνομα τύπου δεν παίρνει ετικέτα και βγάζει εύρημα `XORIS-TYPO-KOUFOMATOS` (η πληροφορία μπαίνει στο IFC, Κ-099).
Μία ετικέτα ανά κούφωμα (GlobalId), πάνω από την τομή του, κεντραρισμένη.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell.util.element as uel
from shapely.ops import unary_union

from .ekdosi import Zichnos, _ypsos_keimenou

LAYER_ETIKETAS = "A-ANNO-IDEN"
KLASEIS = ("IfcWindow", "IfcDoor")

# Προεπιλογή (mm στο χαρτί)· ΠΑΡ-01, χωρίς πηγή (απόσταση ετικέτας από το πάνω άκρο του κουφώματος).
APOSTASI_PANO_MM = 2.0


def onoma_typou(e: Any) -> str | None:
    """Όνομα του τύπου του κουφώματος ή None (χωρίς τύπο / κενό όνομα)."""
    typos = uel.get_type(e)
    onoma = getattr(typos, "Name", None) if typos is not None else None
    return onoma.strip() if isinstance(onoma, str) and onoma.strip() else None


def koufoma_tou(e: Any) -> Any | None:
    """Το κούφωμα (IfcWindow / IfcDoor) στο οποίο ανήκει το στοιχείο: το ίδιο ή ο πρόγονός του (aggregate)."""
    while e is not None:
        if e.is_a() in KLASEIS:
            return e
        e = uel.get_aggregate(e)
    return None


def omadopoiisi(rows: dict[str, tuple[Any, Any, Any]]) -> list[tuple[Any, str, Any]]:
    """Ομαδοποιεί τα τμήματα της τομής ανά κούφωμα: [(κούφωμα, GlobalId, ένωση γεωμετρίας)]."""
    omades: dict[str, tuple[Any, list[Any]]] = {}
    for _guid, (e, g, _k) in rows.items():
        k = koufoma_tou(e)
        if k is not None:
            omades.setdefault(k.GlobalId, (k, []))[1].append(g)
    return [(k, guid, unary_union(gs)) for guid, (k, gs) in sorted(omades.items())]


def sxediase(
    z: Zichnos, koufomata: list[tuple[Any, str, Any]], *, apostasi_mm: float = APOSTASI_PANO_MM
) -> tuple[list[dict[str, Any]], int]:
    """Γράφει τις ετικέτες. `koufomata`: (στοιχείο, GlobalId, γεωμετρία τομής)· επιστρέφει (εγγραφές JSON, πλήθος
    κουφωμάτων χωρίς όνομα τύπου)."""
    ypsos = _ypsos_keimenou(z.klimaka)
    eggrafes: list[dict[str, Any]] = []
    xoris = 0
    for e, guid, g in sorted(koufomata, key=lambda t: t[1]):
        etiketa = onoma_typou(e)
        if etiketa is None:
            xoris += 1
            continue
        xmin, _ymin, xmax, ymax = g.bounds
        x = round((xmin + xmax) / 2 - 0.3 * ypsos * len(etiketa), 6)
        y = round(ymax + apostasi_mm / 1000 * z.klimaka, 6)
        z.keimena.append((LAYER_ETIKETAS, x, y, etiketa))
        eggrafes.append({"guid": guid, "klasi": e.is_a(), "etiketa": etiketa})
    return eggrafes, xoris
