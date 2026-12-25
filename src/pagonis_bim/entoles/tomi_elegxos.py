"""Εντολή `tomi-elegxos`: έλεγχος τομής πριν από την έκδοση (ΤΟΜ-02.4, #58)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..tomi.elegxos import elegxos_tomis

ONOMA = "tomi-elegxos"
PERIGRAFI = "Ελέγχει μια τομή (DXF + JSON): ByLayer, γνωστά layers, HATCH, στυλ GR-*, στάθμες και στοιχεία από το IFC"


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> argparse.ArgumentParser:
    p = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("fakelos", type=Path, help="φάκελος με τα tomi_<όνομα>.dxf / .json")
    p.add_argument("--basi", help="tomi_<όνομα> (προαιρετικό αν ο φάκελος έχει ΜΙΑ τομή)")
    p.add_argument("--ifc", type=Path, help="το IFC της πηγής (μόνο ανάγνωση): ενεργοποιεί τους ελέγχους E05 και E06")
    p.add_argument("--exodos", type=Path, help="γράφει και την αναφορά JSON σε αυτό το αρχείο")
    return p


def _basi(a: argparse.Namespace) -> str:
    if a.basi:
        return str(a.basi)
    if not a.fakelos.is_dir():
        raise FileNotFoundError(f"δεν υπάρχει ο φάκελος: {a.fakelos}")
    onomata = sorted(x.stem for x in a.fakelos.glob("tomi_*.json"))
    if len(onomata) != 1:
        raise ValueError(f"ο φάκελος πρέπει να έχει ΜΙΑ τομή (βρέθηκαν {len(onomata)})· δώσε --basi")
    return str(onomata[0])


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = elegxos_tomis(a.fakelos, _basi(a), a.ifc)
    except (FileNotFoundError, ValueError) as ex:
        print(f"σφάλμα: {ex}", file=sys.stderr)
        return 2
    keimeno = json.dumps(ap, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    if a.exodos is not None:
        a.exodos.write_text(keimeno, encoding="utf-8")
    print(keimeno, end="")
    return 0 if ap["synolo"]["egkyro"] else 1
