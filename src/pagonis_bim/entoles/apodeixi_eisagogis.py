"""Εντολή `apodeixi-eisagogis`: η κάτοψη του IFC πάνω στο σχέδιο, με κάθε απόκλιση σημειωμένη (ΡΟΗ-3D-04)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..apodeixi import ARXEIO_KEIMENOU, ROLOI_APODEIXIS, apodeixe
from .dxf_elegxos import diavase_orofous, diavase_roloi
from .katopseis_dxf import _mesa_se_git

ONOMA = "apodeixi-eisagogis"
PERIGRAFI = "απόδειξη εισαγωγής: η κάτοψη του IFC πάνω στο σχέδιο DXF, με κάθε απόκλιση σημειωμένη (ΡΟΗ-3D-04)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο που βγήκε από τα σχέδια (.ifc, μόνο ανάγνωση)")
    p.add_argument("dxf", nargs="+", help="τα σχέδια (.dxf, μόνο ανάγνωση)")
    p.add_argument("--exodos", required=True, help="φάκελος εξόδου εκτός git")
    p.add_argument("--orofos", action="append", default=[], metavar="ΑΡΧΕΙΟ=ΟΡΟΦΟΣ", help="όροφος επίπεδης κάτοψης")
    p.add_argument(
        "--roloi", default=None, help='JSON {"τοίχοι": ["LAYER*"], ...}: δικά του layers ανά είδος στοιχείου'
    )
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc, arxeia, fakelos = Path(a.ifc), [Path(x) for x in a.dxf], Path(a.exodos)
        if x := [str(p) for p in (ifc, *arxeia) if not p.is_file()]:
            raise ValueError(f"δεν βρέθηκε: {', '.join(x)}")
        if "public" in {x.casefold() for x in fakelos.resolve().parts} or _mesa_se_git(fakelos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        roloi = diavase_roloi(a.roloi, ROLOI_APODEIXIS)
        r = apodeixe(arxeia, ifc, fakelos, roloi=roloi, orofoi=diavase_orofous(a.orofos), nimata=a.nimata)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"αποκλίσεις {r['synolo']} → {fakelos / ARXEIO_KEIMENOU}")
    return 1 if r["synolo"] else 0
