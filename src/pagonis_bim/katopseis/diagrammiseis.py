"""Διαγράμμιση ανά υλικό για τα DXF, ίδια με της σελίδας και των φύλλων λεπτομερειών.

Αντίγραφο του `public/pinakas_sxedion.js` στο pagonis-elegxoi (ADR-0037 εκεί): αλλάζει πρώτα εκείνο.
"""

from __future__ import annotations

from math import cos, radians, sin

# υλικό: (γωνία σε μοίρες, βήμα σε mm χαρτιού, κενή ή διακεκομμένη κάθε δεύτερη γραμμή: παύλα και κενό σε mm χαρτιού)
DIAGRAMMISEIS: dict[str, tuple[float, float, tuple[float, float] | None]] = {
    "skyr": (45.0, 1.6, (1.2, 0.6)),
    "touvlo": (135.0, 2.0, None),
}

Oikogeneia = tuple[float, tuple[float, float], tuple[float, float], list[float]]


def orismos(yliko: str, monades_ana_mm: float) -> list[Oikogeneia]:
    """Οικογένειες γραμμών: γωνία, αρχή, μετατόπιση, παύλες. `monades_ana_mm` = μονάδες σχεδίου για 1 mm χαρτιού."""
    gonia, vima, enal = DIAGRAMMISEIS[yliko]
    nx, ny = -sin(radians(gonia)), cos(radians(gonia))
    v = vima * monades_ana_mm
    if enal is None:
        return [(gonia, (0.0, 0.0), (nx * v, ny * v), [])]
    d = (nx * 2 * v, ny * 2 * v)
    return [
        (gonia, (0.0, 0.0), d, []),
        (gonia, (nx * v, ny * v), d, [enal[0] * monades_ana_mm, -enal[1] * monades_ana_mm]),
    ]
