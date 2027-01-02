"""Εντολή `dxf-3d`: τρισδιάστατο DXF από το IFC, μία οντότητα ανά στοιχείο (ΡΟΗ-3D-01)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..dxf3d import exagage
from ..dxf3d.montelo import PSETS, XORIS_LAYER
from ..dxf3d.theasi import DIAFANEIA_TZAMION, TRIGONA_EXARTIMATON
from .katopseis_dxf import _mesa_se_git

ONOMA = "dxf-3d"
PERIGRAFI = "τρισδιάστατο DXF από το IFC: κάθε στοιχείο μία οντότητα, με τα στοιχεία του σε XDATA (ΡΟΗ-3D-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου εκτός git: <ifc>_3D.dxf, αρχείο θέασης και <ifc>_3D.json")
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    p.add_argument(
        "--psets", nargs="+", default=list(PSETS), metavar="ΜΟΤΙΒΟ", help="Pset που γράφονται στο DXF (* = όλα)"
    )
    p.add_argument("--xromata", metavar="JSON", help="εγκεκριμένα χρώματα όψεων ανά GlobalId (xromata_opseon/1)")
    p.add_argument(
        "--diafaneia-tzamion",
        type=float,
        default=DIAFANEIA_TZAMION,
        metavar="0..1",
        help="στη θέαση, για τζάμια που στο IFC είναι αδιαφανή (προεπιλογή %(default)s, χωρίς πηγή)",
    )
    p.add_argument(
        "--trigona-exartimaton",
        type=int,
        default=TRIGONA_EXARTIMATON,
        metavar="N",
        help="στη θέαση, χερούλι ή μεντεσές με περισσότερα τρίγωνα παίρνει απλό σχήμα, 0 = ποτέ "
        "(προεπιλογή %(default)s, χωρίς πηγή)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπαρχόντων αρχείων εξόδου")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc, fakelos = Path(a.ifc), Path(a.exodos)
        if not ifc.is_file():
            raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
        if "public" in {x.casefold() for x in fakelos.resolve().parts} or _mesa_se_git(fakelos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        an = exagage(
            ifc,
            fakelos,
            nimata=a.nimata,
            psets=a.psets,
            xromata=Path(a.xromata) if a.xromata else None,
            diafaneia_tzamion=a.diafaneia_tzamion,
            trigona_exartimaton=a.trigona_exartimaton,
            force=a.force,
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"{an['ontotites']} στοιχεία → {fakelos / an['dxf']['arxeio']}")
    print("  " + " · ".join(f"{k} {v}" for k, v in an["morfes"].items()))
    print(f"  μόνο για θέαση, {an['theasi']['ontotites']} στοιχεία → {fakelos / an['theasi']['arxeio']}")
    print(f"  χώροι και ανοίγματα σε παγωμένα layers: {an['krymmena']}")
    if n := an["layers"]["pigi"].get(XORIS_LAYER, 0):
        print(f"  ⚠ χωρίς layer στο IFC, πήραν το όνομα της κλάσης τους: {n}")
    for k, v in an["evrimata"].items():
        print(f"  ⚠ {k}: {len(v)}")
    return 0
