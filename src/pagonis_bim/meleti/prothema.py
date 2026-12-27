"""Ο τύπος ενός στοιχείου από το όνομά του (Kwdikos του IFC), κοινός για παραγωγή και ελέγχους (#448)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping


def typos_onomatos(n: str, onomata: Iterable[str]) -> str | None:
    """Το μακρύτερο όνομα τύπου που είναι ολόκληρο το ``n`` ή πρόθεμά του ως το ``_``.

    ``ΨΥΓΕΙΟ_60x65`` → ``ΨΥΓΕΙΟ``· ``ΨΥΓΕΙΟΘΗΚΗ_X`` όχι ``ΨΥΓΕΙΟ``· ``ΚΑΝΑΠΕΣ_210`` όχι ``ΚΑΝΑΠΕΣ_2``
    (η λέξη πρέπει να τελειώνει εκεί που τελειώνει το όνομα του τύπου).
    """
    return max((o for o in onomata if n == o or n.startswith(o + "_")), key=len, default=None)


def oikogeneia(n: object, isodynama: Mapping[str, str] | None = None) -> str:
    """Η οικογένεια ενός επίπλου: η πρώτη λέξη του ονόματός του (``ΚΡΕΒΑΤΙ_160`` → ``ΚΡΕΒΑΤΙ``), με τα ``isodynama``."""
    o = str(n).upper().split("_")[0]
    return (isodynama or {}).get(o, o)
