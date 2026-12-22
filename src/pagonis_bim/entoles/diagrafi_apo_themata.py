"""Εντολή `diagrafi-apo-themata`: εφαρμογή αιτημάτων διαγραφής από θέματα BCF σε νέο IFC (ΔΙΑΓ-01, #302)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..diagrafi import efarmose

ONOMA = "diagrafi-apo-themata"
PERIGRAFI = "διαγραφή μη φερόντων στοιχείων από θέματα BCF «Διαγραφή» σε νέο IFC + νέο BCF (ΔΙΑΓ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το τρέχον μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("bcf", help="τα θέματα (.bcfzip, μόνο ανάγνωση)")
    p.add_argument("ifc_exodos", help="το νέο IFC (νέα αναθεώρηση WIP· δεν πρέπει να υπάρχει)")
    p.add_argument("bcf_exodos", help="το νέο BCF με τα σχόλια (δεν πρέπει να υπάρχει)")
    p.add_argument("--ekdosi", required=True, help="η νέα έκδοση, π.χ. v17 (μπαίνει στο σχόλιο)")
    p.add_argument("--json", dest="json_arxeio", default=None, help="αναφορά JSON (νέο αρχείο)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = efarmose(
            Path(a.ifc),
            Path(a.bcf),
            Path(a.ifc_exodos),
            Path(a.bcf_exodos),
            a.ekdosi,
            Path(a.json_arxeio) if a.json_arxeio else None,
        )
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    for x in ap.thelei_apofasi:
        print(f"ΘΕΛΕΙ ΑΠΟΦΑΣΗ ΓΙΩΡΓΟΥ / ΣΤΑΤΙΚΟΥ {x['globalid']}: {x['logos']}")
    for ev in ap.eurimata:
        print(ev)
    print(f"{len(ap.diagrafikan)} διαγράφηκαν, {len(ap.thelei_apofasi)} θέλουν απόφαση, {len(ap.eurimata)} ευρήματα")
    return 1 if (ap.thelei_apofasi or ap.eurimata) else 0
