"""Εντολή `ektheti-monosi` (ΘΠ-01, #91): μόνωση χωρίς τελική στρώση και πίνακας εξωστών, από το IFC.

Λογική στο ``pagonis_bim.keluphos.ektheti``. Το IFC μόνο διαβάζεται· γράφει ``ektheti_monosi.json`` / ``.md``
και ``.sha256`` στον φάκελο εξόδου (ποτέ κάτω από «public»).
Κωδικοί εξόδου: 0 χωρίς εύρημα · 1 με εκτεθειμένη μόνωση (THP-EKTHETI) · 2 σφάλμα εισόδου / εξόδου.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..keluphos.ektheti import ARXEIO, ARXEIO_MD, exagogi
from ..keluphos.elegxos import grapse_arxeia

ONOMA = "ektheti-monosi"
PERIGRAFI = "μόνωση (EPS, XPS, πετροβάμβακας) χωρίς τελική στρώση και πίνακας εξωστών, από το IFC (ΘΠ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (ektheti_monosi.json / .md + .sha256)")
    p.add_argument("--anatheorisi", help="αναθεώρηση του μοντέλου (π.χ. P11), γράφεται στην αναφορά")
    return p


def trexe(a: argparse.Namespace) -> int:
    ifc = Path(a.ifc)
    try:
        exodos = Path(a.exodos).resolve()
        if ifc.resolve() in (exodos / ARXEIO, exodos / ARXEIO_MD):
            raise ValueError("η αναφορά πρέπει να είναι άλλο αρχείο από το IFC (το IFC μόνο διαβάζεται)")
        d, js, md = exagogi(ifc, a.anatheorisi)
        grapse_arxeia(exodos, {ARXEIO: js, ARXEIO_MD: md}, (ARXEIO, ARXEIO_MD))
    except (OSError, ValueError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = d["synopsi"]
    xoris = [x for x in d["exostes"] if not x["teliki_strosi"]]
    print(
        f"{ONOMA}: {s['stoixeia']} στοιχεία, μόνωση {s['stoixeia_monosis']} · εκτεθειμένη μόνωση {s['ektheti']} "
        f"περιοχές · εξώστες {s['exostes']} (χωρίς τελική στρώση {len(xoris)}) · {Path(a.exodos) / ARXEIO}"
    )
    for ev in d["evrimata"]:
        print(f"  ✗ THP-EKTHETI {ev['global_id']}: {ev['keimeno']}")
    return 1 if d["evrimata"] else 0
