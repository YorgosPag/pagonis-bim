"""Εντολή `hle-elegxos` (ΗΛΕ-01, #373): έλεγχος ηλεκτρολογικών ανά δωμάτιο, ακίνητο και κτίριο, από το IFC.

Λογική στο ``pagonis_bim.ilektrika``. Το IFC μόνο διαβάζεται· γράφει αναφορά JSON (με sha256 της πηγής, Κ-099).
Κωδικοί εξόδου: 0 χωρίς σφάλματα · 1 με σφάλματα (HLE-PINAKAS, ή HLE-ELLEIPSI όταν δόθηκε ρητά --elaxisto) ·
2 σφάλμα εισόδου.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..ilektrika import Parametroi, elaxista, elegxos_arxeiou

ONOMA = "hle-elegxos"
PERIGRAFI = "έλεγχος ηλεκτρολογικών από το IFC: πίνακες, φωτιστικά, πρίζες, κυκλώματα ανά δωμάτιο και ακίνητο (ΗΛΕ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("--anafora", help="αρχείο αναφοράς JSON (όχι το ίδιο με το IFC)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση αναφοράς που υπάρχει ήδη")
    p.add_argument(
        "--elaxisto",
        action="append",
        default=[],
        metavar="ΚΛΑΣΗ=πλήθος",
        help="ελάχιστο ανά δωμάτιο, π.χ. IfcOutlet=2 (αντικαθιστά την προεπιλογή της κλάσης· χωρίς πηγή)",
    )
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc = Path(a.ifc)
        if a.anafora:
            out = Path(a.anafora)
            if "public" in (x.lower() for x in out.resolve().parts):
                raise ValueError("η αναφορά δεν γράφεται κάτω από public")
            if out.resolve() == ifc.resolve():
                raise ValueError("η αναφορά πρέπει να είναι άλλο αρχείο από το IFC (το IFC μόνο διαβάζεται)")
            if out.exists() and not a.force:
                raise ValueError(f"η αναφορά υπάρχει ήδη: {out} (--force για αντικατάσταση)")
        p = Parametroi()
        if a.elaxisto:
            nees = elaxista(a.elaxisto)
            p = replace(
                p,
                elaxista_ana_domatio={**p.elaxista_ana_domatio, **nees},
                elaxista_me_pigi=p.elaxista_me_pigi | frozenset(nees),
            )
        d = elegxos_arxeiou(ifc, p)
    except (OSError, ValueError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    if a.anafora:
        Path(a.anafora).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(
        f"{ONOMA}: {sum(d['stoixeia'].values())} στοιχεία, {len(d['domatia'])} δωμάτια, {len(d['akinita'])} ακίνητα · "
        f"σφάλματα {d['sfalmata']}, προειδοποιήσεις {d['proeidopoiiseis']} (sha256 {d['pigi_ifc']['sha256'][:12]})"
    )
    for ev in d["evrimata"]:
        print(
            f"  {'✗' if ev['varytita'] == 'sfalma' else '!'} {ev['kodikos']} {ev['global_id'] or '-'}: {ev['keimeno']}"
        )
    return 1 if d["sfalmata"] else 0
