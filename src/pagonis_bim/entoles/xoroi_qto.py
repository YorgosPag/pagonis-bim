"""Εντολή `xoroi-qto`: Qto_SpaceBaseQuantities σε κάθε IfcSpace από τη γεωμετρία του, σε νέο IFC (ΧΩΡ-01 φ.1, #241)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..xoroi_qto import grapse

ONOMA = "xoroi-qto"
PERIGRAFI = (
    "ποσότητες Qto_SpaceBaseQuantities για κάθε IfcSpace από τη γεωμετρία του (νέο IFC, όχι πάνω στο πραγματικό)"
    " (ΧΩΡ-01)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC εξόδου (δεν πρέπει να υπάρχει)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά JSON (νέο αρχείο)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = grapse(Path(a.ifc), Path(a.exodos), Path(a.json_arxeio) if a.json_arxeio else None)
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    gr = sum(x["katastasi"] == "ΓΡΑΦΗΚΕ" for x in ap.xoroi)
    xg = [x for x in ap.xoroi if x["katastasi"].startswith("XOR-QTO")]
    for x in xg:
        print(f"{x['katastasi']} {x['onoma']} ({x['globalid']})")
    print(f"{len(ap.xoroi)} χώροι, {gr} με νέο Qto, {len(xg)} χωρίς γεωμετρία (sha256 {ap.ifc_sha256[:12]})")
    return 1 if xg else 0
