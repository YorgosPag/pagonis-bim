"""Εντολή `xoroi-oria`: IfcRelSpaceBoundary1stLevel για κάθε IfcSpace, σε νέο IFC (ΧΩΡ-01 φ.2, #241)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..xoroi_oria import grapse
from ..xoroi_oria.oria import ANOXI_M

ONOMA = "xoroi-oria"
PERIGRAFI = "όρια χώρων 1ου επιπέδου (IfcRelSpaceBoundary1stLevel) από τη γεωμετρία, σε νέο IFC (ΧΩΡ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC εξόδου (δεν πρέπει να υπάρχει)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά JSON (νέο αρχείο)")
    p.add_argument("--anoxi", type=float, default=ANOXI_M, help=f"ανοχή επαφής σε μέτρα (προεπιλογή {ANOXI_M})")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = grapse(Path(a.ifc), Path(a.exodos), Path(a.json_arxeio) if a.json_arxeio else None, a.anoxi)
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for ev in ap.eurimata:
        print(ev)
    fys = sum(x["physical_or_virtual"] == "PHYSICAL" for x in ap.oria)
    print(f"{len(ap.oria)} όρια ({fys} PHYSICAL, {len(ap.oria) - fys} VIRTUAL), {len(ap.eurimata)} ευρήματα")
    return 1 if ap.eurimata else 0
