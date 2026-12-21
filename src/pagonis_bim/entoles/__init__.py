"""Μητρώο εντολών CLI (ΕΝΤ-01): κάθε εντολή ζει σε δικό της module `entoles/<onoma>.py`.

Το module ορίζει τέσσερα πράγματα:

- ``ONOMA``: το όνομα της εντολής (π.χ. ``"toixoi"``)·
- ``PERIGRAFI``: μία γραμμή βοήθειας για τη λίστα εντολών·
- ``parser(sub)``: προσθέτει το υποπαρσάρισμα στο ``sub`` και επιστρέφει το ``ArgumentParser`` της εντολής·
- ``trexe(a)``: εκτελεί την εντολή και επιστρέφει κωδικό εξόδου.

Το ``prosthese(sub)`` βρίσκει τα modules με ``pkgutil.iter_modules`` και δένει το ``trexe`` στο ``synartisi``.
Νέα εντολή = ΝΕΟ αρχείο εδώ (+ ``docs/entoles/<onoma>.md``)· το ``cli.py`` δεν αγγίζεται.
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil
from collections.abc import Callable
from typing import Any, Protocol, cast


class Entoli(Protocol):
    ONOMA: str
    PERIGRAFI: str

    def parser(self, sub: Any) -> argparse.ArgumentParser: ...

    def trexe(self, a: argparse.Namespace) -> int: ...


def onomata_modules() -> list[str]:
    """Τα modules του πακέτου (χωρίς _ στην αρχή), σε σταθερή αλφαβητική σειρά."""
    return sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))


def fortose() -> list[Entoli]:
    """Φορτώνει και ελέγχει όλες τις εντολές· ValueError αν λείπει κάτι ή το όνομα επαναλαμβάνεται."""
    entoles: list[Entoli] = []
    idi: dict[str, str] = {}
    for onoma_module in onomata_modules():
        m = importlib.import_module(f"{__name__}.{onoma_module}")
        for pedio in ("ONOMA", "PERIGRAFI", "parser", "trexe"):
            if not hasattr(m, pedio):
                raise ValueError(f"entoles/{onoma_module}.py: λείπει το {pedio}")
        onoma: str = m.ONOMA
        if onoma in idi:
            raise ValueError(f"η εντολή «{onoma}» ορίζεται και στο {idi[onoma]} και στο {onoma_module}")
        idi[onoma] = onoma_module
        entoles.append(cast(Entoli, m))
    return entoles


def prosthese(sub: Any) -> None:
    """Προσθέτει όλες τις εντολές του μητρώου στο ``sub`` (το αποτέλεσμα του ``add_subparsers``)."""
    for e in fortose():
        p = e.parser(sub)
        trexe: Callable[[argparse.Namespace], int] = e.trexe
        p.set_defaults(synartisi=trexe)
