"""Εντολή `kagkela-statiki` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..kagkela.statiki import KATIGORIA_PROEPILOGI, PINAKAS_6_12
from ..kagkela.statiki import elegxos as kagkela_statiki_elegxos
from ..kagkela.statiki import grapse as kagkela_statiki_grapse

ONOMA = "kagkela-statiki"
PERIGRAFI = "στατικός έλεγχος κάγκελων: ορθοστάτης και αγκύρια (ΚΑΓ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_statiki_elegxos(Path(a.ifc), a.katigoria, a.anatheorisi)
        grammena = kagkela_statiki_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-statiki: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: κάγκελα {s['kagkela']} · ναι {s['nai']} · όχι {s['oxi']} · "
        f"δεν ελέγχθηκαν {s['den_elegxthikan']} · σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ks = sub.add_parser(ONOMA, help=PERIGRAFI)
    ks.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    ks.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    ks.add_argument(
        "--katigoria",
        choices=sorted(PINAKAS_6_12),
        default=KATIGORIA_PROEPILOGI,
        help="κατηγορία χρήσης EN 1991-1-1 Πίν. 6.12 όταν λείπει από το IFC (προεπιλογή A)",
    )
    ks.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    ks.set_defaults(synartisi=trexe)
