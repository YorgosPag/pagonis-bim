"""Εντολή `koufomata` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..koufomata import exagogi as koufomata_exagogi
from ..koufomata import grapse as koufomata_grapse

ONOMA = "koufomata"
PERIGRAFI = "πίνακας κουφωμάτων από το IFC → JSON / CSV / DXF / SVG (ΣΧΕ-02)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = koufomata_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = koufomata_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ koufomata: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    print(
        f"{grammena[0].name}: κουφώματα {len(d['koufomata'])} · αναφορές {len(d['anafores'])} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    k = sub.add_parser(ONOMA, help=PERIGRAFI)
    k.add_argument("ifc", help="το μοντέλο (.ifc)")
    k.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    k.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    k.set_defaults(synartisi=trexe)
