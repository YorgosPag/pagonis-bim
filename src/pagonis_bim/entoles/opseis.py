"""Εντολή `opseis`: συμπτωματικές όψεις και πάχος στρώσης ανά όροφο από το IFC (3D-ΕΠΙΚ-01, #107)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..opseis.anafora import anafora, grapse

ONOMA = "opseis"
PERIGRAFI = "συμπτωματικές όψεις (z-fighting) και πάχος στρώσης ανά όροφο → JSON / MD (3D-ΕΠΙΚ-01, μόνο ανάγνωση)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    p.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    p.add_argument("--orofos", help="μόνο αυτός ο όροφος (όνομα IfcBuildingStorey)")
    p.add_argument("--paxos", action="store_true", help="και πάχος στρώσης ανά στοιχείο (αργό σε μεγάλα πλέγματα)")
    p.add_argument("--vima", type=float, default=0.05, help="απόσταση δειγμάτων σε μ. (προεπιλογή 0,05)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        if not 0.005 <= a.vima <= 1.0:
            raise ValueError(f"--vima εκτός 0,005–1,0 μ.: {a.vima}")
        apotelesma = anafora(Path(a.ifc), a.anatheorisi, a.orofos, me_paxos=a.paxos, vima=a.vima)
        grammena = grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.dedomena["synopsi"]
    print(
        f"{grammena[0].name}: στοιχεία {s['stoixeia']} · ζεύγη συμπτωματικών όψεων {s['zevgi']} · "
        f"{s['emvado_m2']:g} m² · sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0
