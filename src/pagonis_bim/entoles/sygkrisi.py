"""Εντολή `sygkrisi` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..sygkrisi import exagogi as sygkrisi_exagogi
from ..sygkrisi import grapse as sygkrisi_grapse

ONOMA = "sygkrisi"
PERIGRAFI = "σύγκριση δύο εκδόσεων IFC κατά GlobalId → JSON (ΕΚΔ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = sygkrisi_exagogi(Path(a.palio), Path(a.neo))
        grammena = sygkrisi_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ sygkrisi: {e}", file=sys.stderr)
        return 2
    sy = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: νέα {sy['neo']} · διαγράφηκαν {sy['diagrafike']} · άλλαξαν {sy['allaxe']} · "
        f"αναλλοίωτα {sy['adiallaktes']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    g = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("palio", help="η παλιά έκδοση (.ifc)")
    g.add_argument("neo", help="η νέα έκδοση (.ifc)")
    g.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    g.set_defaults(synartisi=trexe)
