"""Εντολή `kagkela` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..kagkela import elegxos as kagkela_elegxos
from ..kagkela import grapse as kagkela_grapse

ONOMA = "kagkela"
PERIGRAFI = "έλεγχος κάγκελων από το IFC → JSON / MD (ΚΑΓ-01, Κ-060, Κ-056)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_elegxos(Path(a.ifc), a.anatheorisi)
        grammena = kagkela_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ kagkela: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: κάγκελα {s['kagkela']} · με σφάλμα {s['me_sfalma']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    kg = sub.add_parser(ONOMA, help=PERIGRAFI)
    kg.add_argument("ifc", help="το μοντέλο (.ifc)")
    kg.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    kg.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    kg.set_defaults(synartisi=trexe)
