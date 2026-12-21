"""Εντολή `fotistika` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..fotistika import exagogi as fotistika_exagogi
from ..fotistika import grapse as fotistika_grapse

ONOMA = "fotistika"
PERIGRAFI = "πίνακας φωτιστικών από το IFC → JSON / CSV / MD (ΦΩΤ-02)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = fotistika_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = fotistika_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ fotistika: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    print(
        f"{grammena[0].name}: φωτιστικά {len(d['fotistika'])} · αναφορές {len(d['anafores'])} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    fo = sub.add_parser(ONOMA, help=PERIGRAFI)
    fo.add_argument("ifc", help="το μοντέλο (.ifc)")
    fo.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    fo.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    fo.set_defaults(synartisi=trexe)
