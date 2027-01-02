"""Εντολή `koufoma-diatomes`: το ελαφρύ περίγραμμα ενός καταλόγου κουφωμάτων βγαίνει από το πλήρες προφίλ (ADR-0035)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..koufoma_parametriko import diatomes

ONOMA = "koufoma-diatomes"
PERIGRAFI = "διατομές κουφώματος: έλεγχος ή νέα έκδοση του ελαφριού περιγράμματος από το πλήρες προφίλ (ADR-0035)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("plires", help="το πλήρες προφίλ (.json, έξω από το git)")
    p.add_argument("katalogos", help="ο κατάλογος κουφωμάτων (.json) με τους κανόνες απλοποίησης")
    p.add_argument("--exodos", type=Path, help="νέος κατάλογος· χωρίς αυτό γίνεται μόνο έλεγχος")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        plires = diatomes.fortose_plires(a.plires)
        k = json.loads(Path(a.katalogos).read_text(encoding="utf-8"))
        if a.exodos is None:
            lathi = diatomes.elegxos_katalogou(k, plires)
            print("\n".join(lathi) if lathi else f"{Path(a.katalogos).name}: συμφωνεί με το πλήρες προφίλ")
            return 1 if lathi else 0
        if a.exodos.exists() and not a.force:
            raise ValueError(f"υπάρχει ήδη: {a.exodos} (--force για αντικατάσταση)")
        a.exodos.write_text(
            diatomes.keimeno(k | diatomes.ftiaxe_elafry(plires, k["kanones"])), encoding="utf-8", newline="\n"
        )
    except (OSError, ValueError, KeyError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"{a.exodos.name}: γράφτηκε")
    return 0
