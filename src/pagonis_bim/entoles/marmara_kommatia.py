"""Εντολή `marmara-kommatia` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..marmara import ARMOS_M as MARMARA_ARMOS
from ..marmara import MEGISTO_MIKOS_M as MARMARA_MEGISTO
from ..marmara import kommatia as marmara_kommatia

ONOMA = "marmara-kommatia"
PERIGRAFI = "μάρμαρο ποδιάς σε κομμάτια κοπής με αρμούς και φάλτσα, σε νέο IFC"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = marmara_kommatia(Path(a.ifc), Path(a.exodos), a.megisto_mikos, a.armos)
    except (OSError, ValueError) as e:
        print(f"✗ marmara-kommatia: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".marmara_kommatia.json")
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for g in d["marmara"]:
        if g["energeia"] == "kommatia":
            mikoi = ", ".join(f"{k['mikos_m']:.3f}" for k in g["kommatia"])
            print(
                f"{g['global_id']} {g['onoma']}: κομμάτια {len(g['kommatia'])} ({mikoi} μ.) · γωνίες {g['gonies_deg']}"
            )
    s = d["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: μάρμαρα {s['marmara']} · κόπηκαν {s['kopikan']} · κομμάτια {s['kommatia']} · "
        f"παράκαμψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    mk = sub.add_parser(ONOMA, help=PERIGRAFI)
    mk.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    mk.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.marmara_kommatia.json δίπλα)")
    mk.add_argument("--megisto-mikos", type=float, default=MARMARA_MEGISTO, help="μέγιστο μήκος κομματιού σε μ.")
    mk.add_argument("--armos", type=float, default=MARMARA_ARMOS, help="αρμός μεταξύ κομματιών σε μ.")
    mk.set_defaults(synartisi=trexe)
