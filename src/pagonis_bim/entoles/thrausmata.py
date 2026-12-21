"""Εντολή `thrausmata`: θραύσματα και μικρά κομμάτια στο IFC (ΘΡΑΥ-01, #189, μόνο ανάγνωση).

Λογική στο ``pagonis_bim.thrausmata``. Γράφει ``thrausmata.json`` και το ``.sha256`` του. Το IFC δεν αλλάζει.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

ONOMA = "thrausmata"
PERIGRAFI = "θραύσματα και μικρά κομμάτια στο IFC → JSON (ΘΡΑΥ-01, #189, μόνο ανάγνωση)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος αναφοράς (ποτέ κάτω από public)")
    p.add_argument("--anatheorisi", help="π.χ. P04")
    return p


def trexe(a: argparse.Namespace) -> int:
    x = importlib.import_module("pagonis_bim.thrausmata.anaphora")
    try:
        ap = x.exagogi(Path(a.ifc), a.anatheorisi)
        p = x.grapse(ap, Path(a.exodos))
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    k = ap.dedomena["synopsi"]["ana_kodiko"]
    print(
        f"{p.name}: θραύσματα {k['THRAY-THRAVSMA']} · μικρά κομμάτια {k['THRAY-MIKRO-KOMMATI']} · "
        f"sha256 {ap.sha256} → {p.parent}"
    )
    return 0
