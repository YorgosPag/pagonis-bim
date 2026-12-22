"""Εντολή `xoroi-elegxos`: έλεγχος πληρότητας των δωματίων (Pset_SpaceCommon, Qto, ζώνη) στο IFC (ΧΩΡ-01, #241)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..domatia.elegxos import ATHROISMA_ELAXISTO, ATHROISMA_MEGISTO, anafora

ONOMA = "xoroi-elegxos"
PERIGRAFI = (
    "έλεγχος δωματίων στο IFC: Pset_SpaceCommon, Qto_SpaceBaseQuantities, ζώνη ακινήτου, διπλά ονόματα· μόνο ανάγνωση"
    " (ΧΩΡ-01)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο ή το υποψήφιο IFC των δωματίων (.ifc, μόνο ανάγνωση)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά και σε αρχείο JSON (νέο αρχείο)")
    p.add_argument("--athroisma-elaxisto", type=float, default=ATHROISMA_ELAXISTO, help="κάτω όριο Σ net / gross (0–1)")
    p.add_argument("--athroisma-megisto", type=float, default=ATHROISMA_MEGISTO, help="άνω όριο Σ net / gross (0–1)")
    return p


def trexe(a: argparse.Namespace) -> int:
    ifc = Path(a.ifc)
    try:
        if not ifc.is_file():
            raise ValueError(f"δεν βρέθηκε το IFC: {ifc}")
        ap = anafora(
            ifc,
            getattr(a, "athroisma_elaxisto", ATHROISMA_ELAXISTO),
            getattr(a, "athroisma_megisto", ATHROISMA_MEGISTO),
        )
        if a.json_arxeio:
            out = Path(a.json_arxeio)
            if out.resolve() == ifc.resolve() or out.exists():
                raise ValueError(f"η αναφορά δεν γράφεται πάνω σε υπάρχον αρχείο: {out}")
            out.write_text(json.dumps(ap, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for ev in ap["euremata"]:
        print(f"{ev['kodikos']} {ev['onoma']} ({ev['globalid']}): {ev['keimeno']}")
    print(f"{ap['domatia']} δωμάτια, {len(ap['euremata'])} ευρήματα (sha256 {ap['sha256'][:12]})")
    return 1 if ap["euremata"] else 0
