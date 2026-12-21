"""Εντολή `koufomata-onomata` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..koufomata import onomata as koufomata_onomata

ONOMA = "koufomata-onomata"
PERIGRAFI = "ονοματοδοσία μερών κουφώματος: αναφορά + πρόταση· διόρθωση σε νέο IFC (ΚΟΥΦ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        if a.diorthosi:
            ap = koufomata_onomata.diorthosi(Path(a.ifc), Path(a.exodos), a.force)
            koufomata_onomata.arxeio_anaforas_diorthosis(Path(a.exodos)).write_bytes(ap.periexomeno)
            print(
                f"{Path(a.exodos).name}: μετονομασίες μερών {ap.anafora['synopsi']['metonomasies']} · "
                f"αναφορά {koufomata_onomata.arxeio_anaforas_diorthosis(Path(a.exodos)).name}"
            )
            return 0
        ap, grammena = koufomata_onomata.anafora(Path(a.ifc), Path(a.exodos), a.force)
    except (OSError, ValueError) as e:
        print(f"✗ koufomata-onomata: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{grammena[0].name}: κουφώματα {s['koufomata']} · μέρη {s['meri']} · προτάσεις {s['protaseis']} · "
        f"σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ko_on = sub.add_parser(ONOMA, help=PERIGRAFI)
    ko_on.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ko_on.add_argument("exodos", help="φάκελος αναφοράς (ποτέ κάτω από public)· με --diorthosi: το ΝΕΟ .ifc")
    ko_on.add_argument("--diorthosi", action="store_true", help="γράψε νέο IFC με τα ονόματα της πρότασης (έγκριση!)")
    ko_on.add_argument("--force", action="store_true", help="αντικατάσταση υπαρχόντων αρχείων εξόδου")
    ko_on.set_defaults(synartisi=trexe)
