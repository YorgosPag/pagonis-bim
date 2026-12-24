"""Εντολή `fyllo-katopsis`: φύλλο σχεδίου κάτοψης ορόφου σε κλίμακα κατά ISO 128, από το IFC (ΣΧΕΔ-01, #247)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..fyllo import ARXEIO_ANAFORAS, PROSANATOLISMOI, XARTIA, Parametroi, Pinakida, exagage
from ..katopseis.sxedio import YPSI_TOMIS
from .katopseis_dxf import _mesa_se_git, _ypsi

ONOMA = "fyllo-katopsis"
PERIGRAFI = (
    "φύλλο σχεδίου SVG μιας κάτοψης ορόφου σε κλίμακα (προεπιλογή 1:100) κατά ISO 128, με πλαίσιο, πινακίδα και"
    " γραφική κλίμακα, από το IFC, σε φάκελο εκτός git (ΣΧΕΔ-01)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (φάκελος αναφορών εκτός git): <φύλλο>.svg + fyllo.json")
    p.add_argument("--orofos", required=True, help="όνομα ορόφου όπως στο IFC (IfcBuildingStorey.Name)")
    p.add_argument("--klimaka", type=int, default=Parametroi.klimaka, help="κλίμακα 1:N (προεπιλογή 100)")
    p.add_argument(
        "--xarti",
        choices=["auto", *XARTIA],
        default=Parametroi.xarti,
        help="μέγεθος χαρτιού ISO 216· auto = το μικρότερο που χωρά",
    )
    p.add_argument(
        "--prosanatolismos",
        choices=PROSANATOLISMOI,
        default=Parametroi.prosanatolismos,
        help="auto = A4 όρθιο, A3–A0 οριζόντια (ISO 5457)· ή orthios / orizontios για όλα",
    )
    p.add_argument("--ergo", default=Pinakida.ergo, help="τίτλος έργου στην πινακίδα")
    p.add_argument("--anatheorisi", default=Pinakida.anatheorisi, help="αναθεώρηση στην πινακίδα (προεπιλογή A)")
    p.add_argument("--imerominia", default=Pinakida.imerominia, help="ημερομηνία στην πινακίδα (π.χ. 24/12/2026)")
    p.add_argument(
        "--ypsi",
        type=_ypsi,
        default=YPSI_TOMIS,
        help="ύψη τομής σε m από τη στάθμη του ορόφου, χωρισμένα με «/» (προεπιλογή 1.10/1.70, όπως η katopseis-dxf)",
    )
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπαρχόντων αρχείων εξόδου (ποτέ της εισόδου)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc, fakelos = Path(a.ifc), Path(a.exodos)
        if not ifc.is_file():
            raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
        if fakelos.exists() and not fakelos.is_dir():
            raise ValueError(f"η έξοδος πρέπει να είναι φάκελος: {fakelos}")
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
        if _mesa_se_git(fakelos):
            raise ValueError("τα φύλλα δεν γράφονται μέσα σε repository git (μόνο στον φάκελο αναφορών)")
        par = Parametroi(klimaka=a.klimaka, xarti=a.xarti, prosanatolismos=a.prosanatolismos)
        pin = Pinakida(ergo=a.ergo, anatheorisi=a.anatheorisi, imerominia=a.imerominia)
        ap = exagage(ifc, fakelos, a.orofos, par, pin, ypsi=tuple(a.ypsi), nimata=a.nimata, force=a.force)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    an = ap.anafora
    print(
        f"όροφος {an['orofos']} → {ap.svg.name} ({an['klimaka']}, {an['xarti']} {an['prosanatolismos']},"
        f" {an['fyllo']['megethos_mb']} MB)"
    )
    print(f"αναφορά → {fakelos / ARXEIO_ANAFORAS}")
    return 0
