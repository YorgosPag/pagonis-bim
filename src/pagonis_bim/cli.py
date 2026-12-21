"""Γραμμή εντολών: `python -m pagonis_bim <εντολή>`.

Οι εντολές ζουν στο `pagonis_bim.entoles` (μία μονάδα ανά εντολή, ΕΝΤ-01)· λίστα: `--help`,
τεκμηρίωση: `docs/entoles/<όνομα>.md`.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence

from .entoles import prosthese_oles
from .mitroo.apothiki import FAKELOS_PROEPILOGI as MITROO_PROEPILOGI
from .mitroo.entoles import prosthese_entoles


def kataskevi_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m pagonis_bim", description="Ροή BIM του γραφείου Παγώνη")
    sub = ap.add_subparsers(dest="entoli", required=True)
    prosthese_oles(sub)
    prosthese_entoles(sub, MITROO_PROEPILOGI)
    return ap


def _asfalis_konsola() -> None:
    """Κονσόλα Windows (cp1253): τα ελληνικά τυπώνονται, σύμβολα όπως ✓ → γίνονται «?» αντί για κατάρρευση."""
    for roi in (sys.stdout, sys.stderr):
        if hasattr(roi, "reconfigure"):
            roi.reconfigure(errors="replace")


def main(argv: Sequence[str] | None = None) -> int:
    _asfalis_konsola()
    a = kataskevi_parser().parse_args(argv)
    synartisi: Callable[[argparse.Namespace], int] = a.synartisi
    return synartisi(a)
