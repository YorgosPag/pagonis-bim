"""Εντολή `katalogos-kopis` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..katalogos import exagogi as katalogos_exagogi
from ..katalogos import grapse as katalogos_grapse

ONOMA = "katalogos-kopis"
PERIGRAFI = "κατάλογος κοπής ανά όροφο: μάρμαρα και κάγκελα → JSON / CSV / HTML"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = katalogos_exagogi(Path(a.ifc), a.anatheorisi)
        grammena = katalogos_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ katalogos-kopis: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    for o in d["orofoi"]:
        m, k = o["synopsi"]["marmaro"], o["synopsi"]["kagkelo"]
        print(f"{o['orofos']}: μάρμαρα {m['kommatia']} · κάγκελα {k['kommatia']} · γραμμές {len(o['grammes'])}")
    print(f"{grammena[0].name}: αναφορές {len(d['anafores'])} · sha256 {apotelesma.sha256} → {grammena[0].parent}")
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    kk = sub.add_parser(ONOMA, help=PERIGRAFI)
    kk.add_argument("ifc", help="το μοντέλο (.ifc)")
    kk.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    kk.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    kk.set_defaults(synartisi=trexe)
