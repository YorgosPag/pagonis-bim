"""Μητρώο εντολών (ΕΝΤ-01): κάθε αρχείο εδώ είναι μία εντολή της γραμμής εντολών.

Σύμβαση μονάδας: `ONOMA` (όνομα εντολής, `-` → `_` στο όνομα αρχείου), `PERIGRAFI`,
`parser(sub)` (ορίζει τον υποπροσαρμογέα και `set_defaults(synartisi=trexe)`) και `trexe(a) -> int`.
Νέα εντολή = νέο αρχείο εδώ + `docs/entoles/<onoma>.md`· το `cli.py` δεν αλλάζει.
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil
from types import ModuleType


def monades() -> list[ModuleType]:
    """Όλες οι μονάδες εντολών, με σταθερή σειρά (αλφαβητικά κατά όνομα αρχείου)."""
    return [
        importlib.import_module(f"{__name__}.{m.name}")
        for m in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name)
        if not m.name.startswith("_")
    ]


def prosthese_oles(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    for monada in monades():
        monada.parser(sub)
