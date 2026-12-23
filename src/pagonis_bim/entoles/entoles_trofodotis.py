"""Εντολή `entoles-trofodotis`: θέματα-εντολές της σελίδας (Firebase) ⇒ `eiserxomena/` του worker (ΕΝΤ-ΑΥΤΟ-02)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..entoles_afto.trofodotis import trofodosia

ONOMA = "entoles-trofodotis"
PERIGRAFI = "τροφοδότης του worker: ανοιχτά θέματα «Διαγραφή» / «Μετακίνηση» από τη βάση ⇒ eiserxomena (ΕΝΤ-ΑΥΤΟ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("--riza", required=True, help="ο φάκελος του worker (ο ίδιος με το entoles-afto)")
    p.add_argument("--orio", type=int, default=None, help="νέα θέματα ανά γύρο (προεπιλογή: trofodotis_orio_gyrou)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        for x in trofodosia(Path(a.riza), orio=a.orio):
            print(x)
    except (OSError, ValueError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    return 0
