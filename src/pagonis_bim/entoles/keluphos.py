"""Εντολή `keluphos` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..keluphos import exagogi as keluphos_exagogi
from ..keluphos import grapse as keluphos_grapse

ONOMA = "keluphos"
PERIGRAFI = "συνέχεια θερμομόνωσης στο κέλυφος: κενά, επικαλύψεις, z-fighting (ΘΚΕ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = keluphos_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = keluphos_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ keluphos: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: στοιχεία {s['stoixeia']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ke = sub.add_parser(ONOMA, help=PERIGRAFI)
    ke.add_argument("ifc", help="το μοντέλο (.ifc)")
    ke.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    ke.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ke.set_defaults(synartisi=trexe)
