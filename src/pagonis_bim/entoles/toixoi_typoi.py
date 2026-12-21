"""Εντολή `toixoi-typoi`: IfcWallType στα μέρη των ομάδων τοίχων, σε νέο IFC (ΤΟΙΧ-ΣΠΑΣΙΜΟ)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..toixoi.typoi import orise_typous

ONOMA = "toixoi-typoi"
PERIGRAFI = "τύπος (IfcWallType) σε κάθε τοίχο που βγήκε από χωρισμό ομάδας, σε νέο IFC"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το IFC εξόδου της εντολής toixoi (μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.typoi.json δίπλα)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        d = orise_typous(Path(a.ifc), Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ toixoi-typoi: {e}", file=sys.stderr)
        return 2
    anafora = Path(a.exodos).with_name(Path(a.exodos).name + ".typoi.json")
    anafora.write_text(json.dumps(d, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    for t, n in d["typoi"].items():
        print(f"{t}: {n} τοίχοι")
    print(f"ομάδες χωρίς πρότυπο τύπου: {len(d['omades_xoris_typo'])} · αναφορά {anafora.name}")
    return 0
