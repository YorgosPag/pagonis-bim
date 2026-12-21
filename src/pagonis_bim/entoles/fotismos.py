"""Εντολή `fotismos` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..fotismos import exagogi as fotismos_exagogi
from ..fotismos import grapse as fotismos_grapse

ONOMA = "fotismos"
PERIGRAFI = "φωτισμός εξωτερικών επιφανειών, σημείο προς σημείο (ΦΩΤ-02, EN 12464-2)"


def trexe(a: argparse.Namespace) -> int:
    try:
        fot = None if a.fotometria is None else Path(a.fotometria)
        apotelesma = fotismos_exagogi(Path(a.ifc), a.anatheorisi, fot, a.katigoria, a.mf)
        grammena = fotismos_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ fotismos: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    apotyxia = sum(1 for e in d["epifaneies"] if not e["pernaei"])
    print(
        f"{grammena[0].name}: επιφάνειες {len(d['epifaneies'])} · κάτω από το EN 12464-2 {apotyxia} · "
        f"φωτιστικά {d['fotistika']} · αναφορές {len(d['anafores'])} · sha256 {apotelesma.sha256} → "
        f"{grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    fs = sub.add_parser(ONOMA, help=PERIGRAFI)
    fs.add_argument("ifc", help="το μοντέλο (.ifc)")
    fs.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    fs.add_argument("--fotometria", help="φάκελος με τα .ldt / .ies που ονομάζει το IFC")
    fs.add_argument("--katigoria", default="5.1.1", help="γραμμή του EN 12464-2 Πίν. 5.1 (προεπιλογή 5.1.1)")
    fs.add_argument("--mf", type=float, default=0.8, help="συντελεστής συντήρησης (προεπιλογή 0,8)")
    fs.add_argument("--anatheorisi", help="π.χ. P04 (γράφεται στο pigi_ifc)")
    fs.set_defaults(synartisi=trexe)
