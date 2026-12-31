"""Εντολή `sygkrisi`: σύγκριση δύο εκδόσεων IFC κατά GlobalId → JSON και απλό κείμενο ανά όροφο (ΕΚΔ-01, ΕΚΔ-02)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..sygkrisi import exagogi, grapse

ONOMA = "sygkrisi"
PERIGRAFI = "σύγκριση δύο εκδόσεων IFC κατά GlobalId → JSON και απλό κείμενο ανά όροφο (ΕΚΔ-01, ΕΚΔ-02)"


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("palio", help="η παλιά έκδοση (.ifc)")
    g.add_argument("neo", help="η νέα έκδοση (.ifc)")
    g.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    g.add_argument("--nimata", type=int, default=None, help="νήματα γεωμετρίας (προεπιλογή: όλοι οι πυρήνες)")
    return g


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = exagogi(Path(a.palio), Path(a.neo), a.nimata)
        grammena = grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ sygkrisi: {e}", file=sys.stderr)
        return 2
    sy = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: νέα {sy['neo']} · διαγράφηκαν {sy['diagrafike']} · άλλαξαν {sy['allaxe']} · "
        f"αναλλοίωτα {sy['adiallaktes']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    print(f"  απλό κείμενο: {grammena[-1]}")
    return 0
