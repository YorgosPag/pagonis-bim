"""Η ταυτότητα ενός ευρήματος μελέτης (``evrimata``), μία για όλους: θέματα BCF και σύγκριση μελετών.

Κλειδί = ``(elegxos, refs ταξινομημένα)``. Το κείμενο ``t`` δεν ανήκει στην ταυτότητα: άλλη διατύπωση είναι το ίδιο
εύρημα. Ευρήματα με ίδιο κλειδί ξεχωρίζουν από τη θέση τους (``bbox``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

Kleidi = tuple[str, tuple[str, ...]]


def kleidi(e: Mapping[str, Any]) -> Kleidi:
    """``(elegxos, refs ταξινομημένα)``· διπλό όνομα στα ``refs`` μένει διπλό (ζεύγος ίδιων επίπλων)."""
    return str(e["elegxos"]), tuple(sorted(str(r) for r in e.get("refs") or []))


def ayxontes(evrimata: Sequence[Mapping[str, Any]]) -> list[int]:
    """Αύξων αριθμός (από 1) κάθε ευρήματος ανάμεσα σε όσα έχουν το ίδιο κλειδί, κατά ``bbox``.

    Η σειρά της λίστας μετρά μόνο όταν συμπίπτει και το ``bbox``. Εύρημα χωρίς ``bbox`` μπαίνει τελευταίο.
    """
    omades: dict[Kleidi, list[int]] = {}
    for i, e in enumerate(evrimata):
        omades.setdefault(kleidi(e), []).append(i)
    out = [0] * len(evrimata)
    for theseis in omades.values():
        theseis.sort(key=lambda i: (not evrimata[i].get("bbox"), [float(v) for v in evrimata[i].get("bbox") or []]))
        for n, i in enumerate(theseis, 1):
            out[i] = n
    return out
