"""Εντολή `meri`: όψη / επίπεδο των IfcCovering και δάπεδο ανά IfcSpace (ΜΕΡΗ-01, #190, μόνο αναφορά).

Λογική στο ``pagonis_bim.meri``. Γράφει ``meri.json`` και ``meri.json.sha256``. Το IFC δεν αλλάζει.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

ONOMA = "meri"
PERIGRAFI = "όψη/επίπεδο των IfcCovering και δάπεδο ανά IfcSpace: μόνο αναφορά (ΜΕΡΗ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (meri.json + .sha256, ποτέ κάτω από public)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αρχείων που υπάρχουν ήδη στον φάκελο")
    return p


def trexe(a: argparse.Namespace) -> int:
    x = importlib.import_module("pagonis_bim.meri.anafora")
    try:
        apotelesma = x.anichnefse(Path(a.ifc))
        arxeio = x.grapse(apotelesma, Path(a.exodos), force=a.force)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.anafora["synopsi"]
    print(f"{arxeio.name}: στοιχεία {s['stoixeia']} · χώροι {s['xoroi']} · {s['katastaseis']} · {arxeio}")
    return 0
