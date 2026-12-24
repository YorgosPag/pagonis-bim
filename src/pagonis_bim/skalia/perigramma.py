"""Περίγραμμα σκάλας από DXF: μία κλειστή πολυγραμμή σε δοσμένο στρώμα → ελάχιστο περιγεγραμμένο ορθογώνιο."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ezdxf.filemanagement import readfile
from ezdxf.lldxf.const import DXFError
from shapely.geometry import Polygon

POLLAPLASIASTES = {"m": 1.0, "cm": 0.01, "mm": 0.001}


@dataclass(frozen=True)
class Perigramma:
    mikos: float  # μεγάλη πλευρά του ελάχιστου περιγεγραμμένου ορθογωνίου, m
    platos: float  # μικρή πλευρά, m
    emvado: float  # εμβαδόν πολυγώνου, m²
    orthogonio: (
        bool  # το πολύγωνο ταυτίζεται (≤ 1 %) με το ορθογώνιο· αλλιώς το ορθογώνιο είναι συντηρητικό ανώτατο όριο
    )
    polygono: tuple[tuple[float, float], ...] = ()  # κορυφές του περιγράμματος, m
    gonies: tuple[tuple[float, float], ...] = ()  # 4 γωνίες του ορθογωνίου, m· η πρώτη πλευρά είναι η μεγάλη


def apo_simeia(simeia: list[tuple[float, float]], monada: str = "m") -> Perigramma:
    """Ελάχιστο περιγεγραμμένο ορθογώνιο των `simeia` (σε `monada`: m, cm ή mm)."""
    if monada not in POLLAPLASIASTES:
        raise ValueError(f"άγνωστη μονάδα {monada!r} (m, cm, mm)")
    if len(simeia) < 3:
        raise ValueError("το περίγραμμα θέλει τουλάχιστον 3 σημεία")
    k = POLLAPLASIASTES[monada]
    poly = Polygon([(x * k, y * k) for x, y in simeia])
    if not poly.is_valid or poly.area <= 0:
        raise ValueError("το περίγραμμα δεν είναι έγκυρο πολύγωνο (αυτοτεμνόμενο ή μηδενικό εμβαδόν)")
    rect = poly.minimum_rotated_rectangle
    c = list(rect.exterior.coords)
    a = ((c[1][0] - c[0][0]) ** 2 + (c[1][1] - c[0][1]) ** 2) ** 0.5
    b = ((c[2][0] - c[1][0]) ** 2 + (c[2][1] - c[1][1]) ** 2) ** 0.5
    gonies = [(c[i][0], c[i][1]) for i in range(4)]
    if b > a:  # η πρώτη πλευρά να είναι η μεγάλη
        gonies = gonies[1:] + gonies[:1]
    return Perigramma(
        max(a, b),
        min(a, b),
        poly.area,
        poly.area >= 0.99 * rect.area,
        tuple(map(tuple, [(p[0], p[1]) for p in poly.exterior.coords][:-1])),
        tuple(gonies),
    )


def diavase_perigramma(arxeio: Path, stroma: str, monada: str = "m") -> Perigramma:
    """Διαβάζει την ΜΙΑ κλειστή πολυγραμμή του στρώματος `stroma`. Καμία ή περισσότερες από μία → ValueError."""
    try:
        doc = readfile(str(arxeio))
    except (OSError, DXFError) as e:
        raise ValueError(f"δεν διαβάζεται το DXF {arxeio}: {e}") from e
    entotites: list[Any] = list(doc.modelspace().query("LWPOLYLINE"))
    kleistes = [e for e in entotites if e.dxf.layer == stroma and e.closed]
    if len(kleistes) != 1:
        raise ValueError(
            f"στο στρώμα {stroma!r} βρέθηκαν {len(kleistes)} κλειστές πολυγραμμές (χρειάζεται ακριβώς μία)"
        )
    simeia = list(kleistes[0].get_points("xyb"))
    if any(abs(p[2]) > 0 for p in simeia):
        # το get_points("xy") αγνοεί τα τόξα (bulge): το πολύγωνο θα έβγαινε λάθος χωρίς μήνυμα (#366)
        raise ValueError(
            f"η πολυγραμμή του στρώματος {stroma!r} έχει τόξα· δεν υποστηρίζεται, "
            "σχεδίασε το περίγραμμα με ευθύγραμμα τμήματα"
        )
    return apo_simeia([(p[0], p[1]) for p in simeia], monada)
