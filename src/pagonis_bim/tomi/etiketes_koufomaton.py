"""ΤΟΜ-02.3: ετικέτες κουφωμάτων στην τομή — κωδικός και διαστάσεις, μόνο από το IFC.

Κωδικός: το `Name` του τύπου (IfcWindowType / IfcDoorType· πρακτική Revit / ArchiCAD: tag από type mark). Αν λείπει,
το `Tag` και μετά το `Name` του στοιχείου, με εύρημα `XORIS-TYPO-KOUFOMATOS` (ο τύπος μπαίνει στο IFC, Κ-099).
Διαστάσεις: `OverallWidth` × `OverallHeight` σε εκατοστά, όπως η αλυσίδα διαστάσεων της τομής.
Μία ετικέτα ανά κούφωμα (GlobalId), κεντραρισμένη στην τομή του.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uun
from shapely.ops import unary_union

from .ekdosi import YPSOS_KEIMENOU_MM, Zichnos

LAYER_ETIKETAS = "A-ANNO-IDEN"
KLASEIS = ("IfcWindow", "IfcDoor")
PIGI_TYPOS, PIGI_TAG, PIGI_NAME = "typos", "tag", "name"

# Προεπιλογές (mm στο χαρτί)· ΠΑΡ-01, χωρίς πηγή.
THESEIS = ("pano", "kentro", "kato")  # ως προς την τομή του κουφώματος· η πρώτη είναι η προεπιλογή
APOSTASI_MM = 2.0  # από το πάνω / κάτω άκρο του κουφώματος
YPSOS_MM = YPSOS_KEIMENOU_MM  # ίδιο με τα άλλα κείμενα της τομής


@dataclass(frozen=True)
class Parametroi:
    """Θέση, απόσταση και ύψος κειμένου των ετικετών· ValueError για τιμές χωρίς νόημα."""

    thesi: str = THESEIS[0]
    apostasi_mm: float = APOSTASI_MM
    ypsos_mm: float = YPSOS_MM

    def __post_init__(self) -> None:
        if self.thesi not in THESEIS:
            raise ValueError(f"θέση ετικέτας «{self.thesi}»: δεκτές {', '.join(THESEIS)}")
        if not (math.isfinite(self.apostasi_mm) and self.apostasi_mm >= 0):
            raise ValueError(f"απόσταση ετικέτας {self.apostasi_mm} mm: θέλει αριθμό ≥ 0")
        if not (math.isfinite(self.ypsos_mm) and self.ypsos_mm > 0):
            raise ValueError(f"ύψος κειμένου ετικέτας {self.ypsos_mm} mm: θέλει αριθμό > 0")

    def se_dict(self) -> dict[str, Any]:
        return {"thesi": self.thesi, "apostasi_mm": self.apostasi_mm, "ypsos_keimenou_mm": self.ypsos_mm}


def _keimeno(timi: Any) -> str | None:
    return timi.strip() if isinstance(timi, str) and timi.strip() else None


def kodikos(e: Any) -> tuple[str | None, str | None]:
    """(κωδικός, πηγή) του κουφώματος: όνομα τύπου, αλλιώς Tag, αλλιώς Name· (None, None) αν λείπουν όλα."""
    for pigi, timi in (
        (PIGI_TYPOS, getattr(uel.get_type(e), "Name", None)),
        (PIGI_TAG, e.Tag),
        (PIGI_NAME, e.Name),
    ):
        keimeno = _keimeno(timi)
        if keimeno is not None:
            return keimeno, pigi
    return None, None


def diastaseis_mm(e: Any, monada: float) -> tuple[float | None, float | None]:
    """(πλάτος, ύψος) σε mm από OverallWidth / OverallHeight· `monada`: μέτρα ανά μονάδα μήκους του IFC."""

    def mm(timi: float | None) -> float | None:
        return round(float(timi) * monada * 1000, 3) if timi else None

    return mm(e.OverallWidth), mm(e.OverallHeight)


def _cm(mm: float) -> str:
    return f"{mm / 10:.1f}".removesuffix(".0").replace(".", ",")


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


def sxediase(z: Zichnos, koufomata: list[tuple[Any, str, Any]], p: Parametroi) -> list[dict[str, Any]]:
    """Γράφει τις ετικέτες. `koufomata`: (στοιχείο, GlobalId, γεωμετρία τομής)· επιστρέφει μία εγγραφή JSON ανά
    κούφωμα (`etiketa` None = δεν γράφτηκε, γιατί λείπει κάθε κωδικός)."""
    if not koufomata:
        return []
    monada = float(uun.calculate_unit_scale(koufomata[0][0].file))
    z.ypsi_mm[LAYER_ETIKETAS] = p.ypsos_mm
    ypsos = z.ypsos_keimenou(LAYER_ETIKETAS)
    apostasi = p.apostasi_mm / 1000 * z.klimaka
    eggrafes: list[dict[str, Any]] = []
    for e, guid, g in sorted(koufomata, key=lambda t: t[1]):
        etiketa, pigi = kodikos(e)
        platos_mm, ypsos_mm = diastaseis_mm(e, monada)
        if etiketa is not None:
            if platos_mm is not None and ypsos_mm is not None:
                etiketa = f"{etiketa} {_cm(platos_mm)}×{_cm(ypsos_mm)}"
            xmin, ymin, xmax, ymax = g.bounds
            y = {
                "pano": ymax + apostasi,
                "kentro": (ymin + ymax - ypsos) / 2,
                "kato": ymin - apostasi - ypsos,
            }[p.thesi]
            x = (xmin + xmax) / 2 - 0.3 * ypsos * len(etiketa)
            z.keimena.append((LAYER_ETIKETAS, round(x, 6), round(y, 6), etiketa))
        eggrafes.append(
            {
                "guid": guid,
                "klasi": e.is_a(),
                "etiketa": etiketa,
                "pigi": pigi,
                "platos_mm": platos_mm,
                "ypsos_mm": ypsos_mm,
            }
        )
    return eggrafes
