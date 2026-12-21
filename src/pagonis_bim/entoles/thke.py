"""Εντολή `thke`: συνέχεια μόνωσης γύρω από δοκάρια, κολόνες και φέροντα τοιχία· μόνο αναφορά (ΘΚΕ-02, #188)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..thke import LEXI_MONOSIS, anichnefse, grapse

ONOMA = "thke"
PERIGRAFI = "συνέχεια μόνωσης γύρω από δοκάρια/κολόνες: μόνο αναφορά (ΘΚΕ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (thke.json + .sha256)")
    p.add_argument("--lexi", default=LEXI_MONOSIS, help="λέξη στο όνομα των κομματιών μόνωσης")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = anichnefse(Path(a.ifc), a.lexi)
        arxeio = grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ thke: {e}", file=sys.stderr)
        return 2
    print(f"{arxeio.name}: {apotelesma.anafora['synopsi']} · {arxeio}")
    return 0
