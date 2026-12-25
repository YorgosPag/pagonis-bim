"""Εντολή `nerostalaktis` (ΘΠ-01, #91): νεροσταλάκτης στην ελεύθερη κάτω ακμή κάθε εξώστη / προβόλου (Κ-024).

Λογική στο ``pagonis_bim.keluphos.nerostalaktis``. Το IFC μόνο διαβάζεται· γράφει ``nerostalaktis.json`` / ``.md``
και ``.sha256`` στον φάκελο εξόδου (ποτέ κάτω από «public»).
Κωδικοί εξόδου: 0 χωρίς εύρημα · 1 με εξώστη χωρίς νεροσταλάκτη (THP-NEROSTALAKTIS) · 2 σφάλμα εισόδου / εξόδου.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..keluphos.elegxos import grapse_arxeia
from ..keluphos.nerostalaktis import ARXEIO, ARXEIO_MD, KODIKOS, exagogi

ONOMA = "nerostalaktis"
PERIGRAFI = "νεροσταλάκτης στην ελεύθερη κάτω ακμή εξωστών / προβόλων και τρέχοντα μέτρα, από το IFC (ΘΠ-01, Κ-024)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (nerostalaktis.json / .md + .sha256)")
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
    print(
        f"{ONOMA}: εξώστες {s['exostes']} · ελεύθερη κάτω ακμή {s['akmi_eleftheri_m']:.2f} m · "
        f"με νεροσταλάκτη {s['nerostalaktis_m']:.2f} m · χωρίς {s['xoris_nerostalakti']} · {Path(a.exodos) / ARXEIO}"
    )
    for ev in d["evrimata"]:
        print(f"  ⚠ {KODIKOS} {ev['global_id']}: {ev['keimeno']}")
    return 1 if d["evrimata"] else 0
