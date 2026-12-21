"""Εντολή `toixoi` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..toixoi import xorismos as toixoi_xorismos

ONOMA = "toixoi"
PERIGRAFI = "ένας τοίχος = ένα IfcWall: χωρισμός ενιαίων ζωνών σε νέο IFC (ΤΟΙΧ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = toixoi_xorismos(Path(a.ifc), Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ toixoi: {e}", file=sys.stderr)
        return 2
    anafora = apotelesma.arxeio.with_name(apotelesma.arxeio.name + ".toixoi.json")
    anafora.write_bytes(apotelesma.periexomeno)
    d = apotelesma.anafora
    for orofos, o in d["ana_orofo"].items():
        print(
            f"όροφος {orofos}: τοίχοι {o['toixoi_prin']} → {o['toixoi_meta']} · όγκος {o['ogkos_prin']} → "
            f"{o['ogkos_meta']} m³ · όχι ευθύγραμμοι {o['mi_eythygramma']}"
        )
    print(
        f"{apotelesma.arxeio.name}: χωρίστηκαν {len(d['xorismenoi'])} · παρακάμφθηκαν {len(d['parakampsi'])} · "
        f"αναφορά {anafora.name}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    tx = sub.add_parser(ONOMA, help=PERIGRAFI)
    tx.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    tx.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.toixoi.json δίπλα)")
    tx.set_defaults(synartisi=trexe)
