"""Εντολή `plakes` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..plakes import elegxos as plakes_elegxos
from ..plakes import grapse as plakes_grapse

ONOMA = "plakes"
PERIGRAFI = "δάπεδα-φινιρίσματα χωρίς φέρουσα πλάκα από κάτω (ΠΛΑΚ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = plakes_elegxos(Path(a.ifc), a.anatheorisi)
        grammena = plakes_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ plakes: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: φινιρίσματα {s['finirismata']} · χωρίς πλάκα {s['xoris_plaka']} "
        f"({s['emvadon_xoris_plaka_m2']} m²) · αδιευκρίνιστα {s['agnosta']} · sha256 {apotelesma.sha256} "
        f"→ {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    pl = sub.add_parser(ONOMA, help=PERIGRAFI)
    pl.add_argument("ifc", help="το μοντέλο (.ifc)")
    pl.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    pl.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    pl.set_defaults(synartisi=trexe)
