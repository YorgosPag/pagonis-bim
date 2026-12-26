"""Εντολή `kelyfos-kanonas` (ΘΚΕ-04, ADR-0006): κλειστό κέλυφος και μόνωση κάθε όψης προς τα έξω, από το IFC.

Λογική στο ``pagonis_bim.keluphos.kanonas``. Το IFC μόνο διαβάζεται· γράφει ``kelyfos_kanonas.json`` / ``.md`` και
``.sha256`` στον φάκελο εξόδου (ποτέ κάτω από «public»).
Κωδικοί εξόδου: 0 χωρίς σφάλμα · 1 με σφάλμα (KEL-ANOIXTO, KEL-MONOSI-LEIPEI, KEL-MONOSI-ORFANI) · 2 είσοδος / έξοδος, ή
όροφος που δεν ελέγχθηκε (ζητήθηκε και δεν έχει χώρους, ή δεν βγαίνει κλειστό περίγραμμα)· η αναφορά γράφεται.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..keluphos.elegxos import grapse_arxeia
from ..keluphos.kanonas import ARXEIO, ARXEIO_MD, exagogi, fortose_parametrous

ONOMA = "kelyfos-kanonas"
PERIGRAFI = "κλειστό κέλυφος και μόνωση κάθε όψης προς τα έξω, ανά όροφο, από το IFC (ΘΚΕ-04)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="φάκελος εξόδου (kelyfos_kanonas.json / .md + .sha256)")
    p.add_argument("--rythmiseis", type=Path, help="αρχείο ρυθμίσεων έργου (JSON): παράμετροι και μεσοτοιχίες")
    p.add_argument("--orofos", action="append", help="μόνο αυτός ο όροφος (όνομα IfcBuildingStorey, επαναλαμβάνεται)")
    p.add_argument("--anatheorisi", help="αναθεώρηση του μοντέλου, γράφεται στην αναφορά")
    return p


def trexe(a: argparse.Namespace) -> int:
    ifc = Path(a.ifc)
    try:
        exodos = Path(a.exodos).resolve()
        if ifc.resolve() in (exodos / ARXEIO, exodos / ARXEIO_MD):
            raise ValueError("η αναφορά πρέπει να είναι άλλο αρχείο από το IFC (το IFC μόνο διαβάζεται)")
        d, js, md = exagogi(ifc, fortose_parametrous(a.rythmiseis), a.orofos, a.anatheorisi)
        grapse_arxeia(exodos, {ARXEIO: js, ARXEIO_MD: md}, (ARXEIO, ARXEIO_MD))
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    for o in d["orofoi"]:
        print(f"όροφος {o['onoma']}: " + " · ".join(f"{k} {n}" for k, n in o["ana_kodiko"].items()))
    for x in d["anafores"]:
        print(f"⚠ {x}", file=sys.stderr)
    s = d["synopsi"]
    print(f"{ONOMA}: όροφοι {s['orofoi']} · σφάλματα {s['sfalmata']} · προειδοποιήσεις {s['proeidopoiiseis']}")
    if d["den_elegxthikan"]:
        print(f"✗ {ONOMA}: δεν ελέγχθηκαν πλήρως: {', '.join(map(str, d['den_elegxthikan']))}", file=sys.stderr)
        return 2
    return 1 if s["sfalmata"] else 0
