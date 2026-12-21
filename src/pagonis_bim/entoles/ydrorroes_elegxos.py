"""Εντολή `ydrorroes-elegxos` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from ..ydrorroes.elegxos import elegxos as ydrorroes_elegxos
from ..ydrorroes.elegxos import grapse as ydrorroes_grapse

ONOMA = "ydrorroes-elegxos"
PERIGRAFI = "υδρορροές / σχάρες: μόνο έλεγχος και αναφορά (ΔΙΚ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = ydrorroes_elegxos(Path(a.ifc), klisi=a.klisi, anatheorisi=a.anatheorisi)
        grammena = ydrorroes_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ ydrorroes-elegxos: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synolo"]
    print(
        f"{grammena[0].name}: αποτέλεσμα {s['apotelesma']} · σφάλματα {s['sfalmata']} · "
        f"προειδοποιήσεις {s['proeidopoiiseis']} · σχάρες {s['syndedemenes']}/{s['sxares']} συνδεδεμένες · "
        f"sha256 {hashlib.sha256(apotelesma.json_bytes).hexdigest()} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ye = sub.add_parser(ONOMA, help=PERIGRAFI)
    ye.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ye.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    ye.add_argument(
        "--klisi", type=float, default=0.02, help="ελάχιστη κλίση οριζοντίων (προεπιλογή 0.02 = 2 %%, Κ-105)"
    )
    ye.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ye.set_defaults(synartisi=trexe)
