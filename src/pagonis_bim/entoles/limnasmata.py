"""Εντολή `limnasmata` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..limnasmata import ELAXISTI_KLISI_PCT as LIM_ELAXISTI_KLISI
from ..limnasmata import exagogi as limnasmata_exagogi
from ..limnasmata import grapse as limnasmata_grapse

ONOMA = "limnasmata"
PERIGRAFI = "κλίσεις και λιμνάσματα εκτεθειμένων επιφανειών από το IFC (ΛΙΜ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = limnasmata_exagogi(Path(a.ifc), a.anatheorisi, a.elaxisti_klisi)
        grammena = limnasmata_grapse(apotelesma, Path(a.exodos))
    except (OSError, ValueError) as e:
        print(f"✗ limnasmata: {e}", file=sys.stderr)
        return 2
    d = apotelesma.dedomena
    print(
        f"{grammena[0].name}: στοιχεία {d['elegxthikan']} · ευρήματα {len(d['evrimata'])} · "
        f"sha256 {apotelesma.sha256} → {grammena[0].parent}"
    )
    return 0


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    li = sub.add_parser(ONOMA, help=PERIGRAFI)
    li.add_argument("ifc", help="το μοντέλο (.ifc)")
    li.add_argument("exodos", help="φάκελος εξόδου (ποτέ κάτω από public)")
    li.add_argument(
        "--elaxisti-klisi", type=float, default=LIM_ELAXISTI_KLISI, help="ελάχιστη κλίση σε %% (προεπιλογή 2, Κ-105)"
    )
    li.add_argument("--anatheorisi", help="π.χ. P03 (γράφεται στο pigi_ifc)")
    li.set_defaults(synartisi=trexe)
