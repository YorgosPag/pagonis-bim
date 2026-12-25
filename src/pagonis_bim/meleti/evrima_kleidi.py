"""Η ταυτότητα ενός ευρήματος μελέτης (``evrimata``), μία για όλους: θέματα BCF και σύγκριση μελετών.

Κλειδί = ``(elegxos, refs ταξινομημένα)``. Το κείμενο ``t`` δεν ανήκει στην ταυτότητα: άλλη διατύπωση είναι το ίδιο
εύρημα. Ευρήματα με ίδιο κλειδί ξεχωρίζουν από τη θέση τους: το κέντρο του ``bbox`` στρογγυλεμένο σε κάνναβο.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

Kleidi = tuple[str, tuple[str, ...]]
Keli = tuple[int, int]


def kleidi(e: Mapping[str, Any]) -> Kleidi:
    """``(elegxos, refs ταξινομημένα)``· διπλό όνομα στα ``refs`` μένει διπλό (ζεύγος ίδιων επίπλων)."""
    return str(e["elegxos"]), tuple(sorted(str(r) for r in e.get("refs") or []))


def kentro(bbox: Sequence[float]) -> tuple[float, float]:
    x0, z0, x1, z1 = (float(v) for v in bbox)
    return (x0 + x1) / 2, (z0 + z1) / 2


def keli_simeiou(x: float, z: float, vima: float) -> Keli:
    """Το κελί του καννάβου (βήμα ``vima``) με το σημείο."""
    if vima <= 0:
        raise ValueError(f"το βήμα του καννάβου πρέπει να είναι θετικό: {vima}")
    return math.floor(x / vima + 0.5), math.floor(z / vima + 0.5)


def keli(bbox: Sequence[float] | None, vima: float) -> Keli | None:
    """Το κελί του καννάβου (βήμα ``vima``) με το κέντρο του ``bbox``· ``None`` χωρίς ``bbox``.

    Εξαρτάται μόνο από το ίδιο το εύρημα, ποτέ από τα υπόλοιπα της λίστας.
    """
    return keli_simeiou(*kentro(bbox), vima) if bbox else None


def omades_theseis(evrimata: Sequence[Mapping[str, Any]], vima: float) -> dict[tuple[Kleidi, Keli | None], list[int]]:
    """Θέσεις στη λίστα ανά (κλειδί, κελί). Ομάδα με > 1 = πανομοιότυπα που δεν ξεχωρίζουν· σειρά κατά ``bbox``."""
    out: dict[tuple[Kleidi, Keli | None], list[int]] = {}
    for i, e in enumerate(evrimata):
        out.setdefault((kleidi(e), keli(e.get("bbox"), vima)), []).append(i)
    for theseis in out.values():
        theseis.sort(key=lambda i: [float(v) for v in evrimata[i].get("bbox") or []])
    return out
