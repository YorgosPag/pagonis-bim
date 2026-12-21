"""Εντολή `thrausmata`: θραύσματα και μικρά κομμάτια στο IFC, μόνο αναφορά και πρόταση (ΘΡΑΥ-01)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..thrausmata import anichnefse, grapse

ONOMA = "thrausmata"
PERIGRAFI = "θραύσματα και μικρά κομμάτια στο IFC: μόνο αναφορά και πρόταση (ΘΡΑΥ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (thrausmata.json + .sha256)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = anichnefse(Path(a.ifc))
        arxeio = grapse(apotelesma, Path(a.exodos), antikatastasi=a.force)
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ thrausmata: {e}", file=sys.stderr)
        return 2
    s = apotelesma.anafora["synopsi"]
    print(
        f"{arxeio.name}: στοιχεία {s['stoixeia_ifc']} · θραύσματα {s['thrausmata']} · "
        f"μικρά κομμάτια {s['mikra_kommatia']} · χωρίς γεωμετρία {s['xoris_geometria']} · {arxeio}"
    )
    return 1 if s["thrausmata"] or s["mikra_kommatia"] else 0  # 1 = υπάρχουν ευρήματα για τον μελετητή
