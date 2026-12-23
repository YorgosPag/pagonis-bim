"""Εντολή `metakinisi`: μετακίνηση μη φερόντων στοιχείων κατά (dx, dy, dz) σε νέο IFC (ΜΕΤ-01, #305)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..metakinisi import efarmose
from ..metakinisi.metakinisi import diavase_aitimata

ONOMA = "metakinisi"
PERIGRAFI = "μετακίνηση μη φερόντων στοιχείων (με τα κουφώματά τους) από αιτήματα JSON σε νέο IFC (ΜΕΤ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το τρέχον μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("aitimata", help="λίστα αιτημάτων JSON {entoli, guid, parametroi{dx,dy,dz}, themaId}")
    p.add_argument("ifc_exodos", help="το νέο IFC (νέα αναθεώρηση WIP· δεν πρέπει να υπάρχει)")
    p.add_argument("--ekdosi", required=True, help="η νέα έκδοση, π.χ. v17 (μπαίνει στο σχόλιο)")
    p.add_argument("--bcf", default=None, help="τα θέματα (.bcfzip, μόνο ανάγνωση) για επιστροφή «Προς έλεγχο»")
    p.add_argument("--bcf-exodos", default=None, help="το νέο BCF (δεν πρέπει να υπάρχει)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά JSON (νέο αρχείο)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = efarmose(
            Path(a.ifc),
            diavase_aitimata(Path(a.aitimata)),
            Path(a.ifc_exodos),
            a.ekdosi,
            Path(a.bcf) if a.bcf else None,
            Path(a.bcf_exodos) if a.bcf_exodos else None,
            Path(a.json_arxeio) if a.json_arxeio else None,
        )
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for x in ap.thelei_apofasi:
        print(f"ΘΕΛΕΙ ΑΠΟΦΑΣΗ ΓΙΩΡΓΟΥ / ΣΤΑΤΙΚΟΥ {x['globalid']}: {x['logos']}")
    for ev in ap.eurimata:
        print(ev)
    print(
        f"{len(ap.metakinithikan)} μετακινήθηκαν, {len(ap.thelei_apofasi)} θέλουν απόφαση, {len(ap.eurimata)} ευρήματα"
    )
    return 1 if (ap.thelei_apofasi or ap.eurimata) else 0
