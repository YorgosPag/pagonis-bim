"""Εντολή `diakosmitika`: τα διακοσμητικά προφίλ ξεκινούν από την τελική επιφάνεια της ETICS (ΘΚΕ-03, #345)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..diakosmitika import efarmose

ONOMA = "diakosmitika"
PERIGRAFI = "μετατόπιση διακοσμητικών προφίλ προς τα έξω ώστε να ακουμπούν στην ETICS, σε νέο IFC (ΘΚΕ-03)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το τρέχον μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("ifc_exodos", help="το νέο IFC (δεν πρέπει να υπάρχει)")
    p.add_argument("--ekdosi", required=True, help="η νέα έκδοση, π.χ. v18 (γράφεται στο Pset)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά JSON πριν / μετά (νέο αρχείο)")
    p.add_argument(
        "--apostasi",
        type=float,
        default=None,
        help="απόσταση πίσω πλευράς προφίλ από την ETICS σε μέτρα (ΠΑΡ-01· προεπιλογή στο parametroi.json)",
    )
    p.add_argument("--megisti-metatopisi", type=float, default=None, help="όριο μετατόπισης σε μέτρα (ΠΑΡ-01)")
    return p


def trexe(a: argparse.Namespace) -> int:
    allages: dict[str, Any] = {}
    if getattr(a, "apostasi", None) is not None:
        allages["apostasi_apo_epifaneia_m"] = a.apostasi
    if getattr(a, "megisti_metatopisi", None) is not None:
        allages["megisti_metatopisi_m"] = a.megisti_metatopisi
    try:
        ap = efarmose(
            Path(a.ifc), Path(a.ifc_exodos), a.ekdosi, Path(a.json_arxeio) if a.json_arxeio else None, allages
        )
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for x in ap.adynata:
        print(f"ΑΔΥΝΑΤΟ {x['globalid']} ({x['onoma']}): {x['logos']}")
    for s in ap.synopsi():
        print(f"ΟΨΗ {s['opsi']} · ΟΡΟΦΟΣ {s['orofos']}: {s['plithos']} προφίλ, μέγιστη {s['megisti_m']} m")
    for ev in ap.eurimata:
        print(ev)
    print(
        f"{len(ap.metakinithikan)} από {ap.anagnoristikan} διακοσμητικά μετακινήθηκαν, "
        f"{len(ap.adynata)} αδύνατα, {len(ap.eurimata)} ευρήματα"
    )
    return 1 if (ap.adynata or ap.eurimata) else 0
