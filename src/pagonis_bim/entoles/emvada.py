"""Εντολή `emvada` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..emvada import exagogi as emvada_exagogi
from ..emvada import grapse as emvada_grapse

ONOMA = "emvada"
PERIGRAFI = "εμβαδά από το IFC με ρητό ορισμό: ΝΟΚ · εμπορικό Κ-083 · καθαρό DIN 277 (ΕΜΒ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = emvada_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = emvada_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ emvada: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for ak in d["ana_akinito"]:
        for t in ak["emvada"]:
            print(
                f"ακίνητο {ak['akinito']}: {t['orismos']} = {t['synolo_m2']} m² (χωρίς τιμή: {t['xoroi_xoris_timi']})"
            )
    print(f"{grammena[0].name}: χώροι {len(d['xoroi'])} · sha256 {apotelesma.sha256} → {grammena[0].parent}")
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    e = sub.add_parser(ONOMA, help=PERIGRAFI)
    e.add_argument("ifc", help="το μοντέλο (.ifc)")
    e.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    e.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    e.set_defaults(synartisi=trexe)
