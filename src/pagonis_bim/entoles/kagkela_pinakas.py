"""Εντολή `kagkela-pinakas` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..kagkela.pinakas import grapse as kagkela_pinakas_grapse
from ..kagkela.pinakas import pinakas as kagkela_pinakas

ONOMA = "kagkela-pinakas"
PERIGRAFI = "πίνακας κάγκελων για το συνεργείο → JSON / CSV / MD (ΚΑΓ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = kagkela_pinakas(Path(a.ifc), a.anatheorisi)
        grammena = kagkela_pinakas_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ kagkela-pinakas: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    s = d["synolo"]
    print(
        f"{grammena[0].name}: κάγκελα {s['plithos']} · ομάδες {len(d['omades'])} · μήκος {s['mikos_m']} μ. · "
        f"βάρος {s['varos_kg']} kg · αναφορές {len(d['anafores'])} · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    kp = sub.add_parser(ONOMA, help=PERIGRAFI)
    kp.add_argument("ifc", help="το μοντέλο (.ifc)")
    kp.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    kp.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    kp.set_defaults(synartisi=trexe)
