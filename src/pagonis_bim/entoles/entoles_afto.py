"""Εντολή `entoles-afto`: worker αυτόματης εφαρμογής εντολών μοντέλου σε WIP (ΕΝΤ-ΑΥΤΟ-01, #311)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..entoles_afto import arxikopoiisi, epistrofi, grapse_apofasi, gyros

ONOMA = "entoles-afto"
PERIGRAFI = "worker: εντολές BCF σε νέα WIP, έλεγχοι, δημοσίευση στο SHARED μόνο με «Εγκρίνω» (ΕΝΤ-ΑΥΤΟ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("energeia", choices=["gyros", "arxikopoiisi", "apofasi", "epistrofi"], help="τι να γίνει")
    p.add_argument("--riza", required=True, help="ο φάκελος του worker (SHARED, WIP, eiserxomena, …)")
    p.add_argument("--ifc", default=None, help="arxikopoiisi: το μοντέλο που αντιγράφεται στο SHARED")
    p.add_argument("--anatheorisi", default=None, help="arxikopoiisi: η αναθεώρησή του, π.χ. P1")
    p.add_argument("--id", dest="id_", default=None, help="apofasi: η εντολή σε αναμονή")
    p.add_argument("--apofasi", choices=["egkrisi", "aporripsi"], default=None, help="apofasi: Εγκρίνω / Απόρριψη")
    return p


def trexe(a: argparse.Namespace) -> int:
    riza = Path(a.riza)
    try:
        if a.energeia == "gyros":
            for x in gyros(riza):
                print(x)
        elif a.energeia == "arxikopoiisi":
            if not a.ifc or not a.anatheorisi:
                raise ValueError("η αρχικοποίηση θέλει --ifc και --anatheorisi")
            print(f"SHARED: {arxikopoiisi(riza, Path(a.ifc), a.anatheorisi)}")
        elif a.energeia == "apofasi":
            if not a.id_ or not a.apofasi:
                raise ValueError("η απόφαση θέλει --id και --apofasi")
            print(f"απόφαση: {grapse_apofasi(riza, a.id_, a.apofasi)}")
        else:
            print(f"τρέχουσα αναθεώρηση: {epistrofi(riza)}")
    except (OSError, ValueError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    return 0
