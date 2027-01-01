"""Εντολή `exagogi-3d`: IFC → `montelo_3d.json / .bin`, με γρήγορη κοπή ανοιγμάτων (#553)."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import Any

ONOMA = "exagogi-3d"
PERIGRAFI = "IFC → montelo_3d.json / .bin, όπως ο ifc_se_montelo3d.py αλλά με γρήγορη κοπή ανοιγμάτων (#553)"


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("ifc", help="το IFC (μόνο ανάγνωση)")
    g.add_argument("exodos", help="φάκελος εξόδου, είσοδος του glb-orofon")
    g.add_argument("--anatheorisi", help="αναθεώρηση που γράφεται στην έξοδο, όπως στον παραγωγό")
    g.add_argument("--apothiki", help="αρχείο με τα κομμένα στοιχεία: ξανακόβεται μόνο ό,τι άλλαξε")
    g.add_argument("--nimata", type=int, default=1, help="πόσα στοιχεία κόβονται μαζί (προεπιλογή 1)")
    return g


def trexe(a: argparse.Namespace) -> int:
    from ..exagogi_3d import exagogi

    try:
        m = exagogi(
            Path(a.ifc),
            Path(a.exodos),
            anatheorisi=a.anatheorisi,
            apothiki=Path(a.apothiki) if a.apothiki else None,
            nimata=a.nimata,
        )
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as e:
        print(f"✗ exagogi-3d: {e}", file=sys.stderr)
        return 2
    print(f"στοιχεία με ανοίγματα: {m.etoima} έτοιμα · {m.nea} κόπηκαν")
    return 0
