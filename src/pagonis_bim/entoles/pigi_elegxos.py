"""Εντολή `pigi-elegxos`: περιοδικός έλεγχος των εγγραφών τεκμηρίων επίσημων εγγράφων (ΠΗΓ-01)."""

from __future__ import annotations

import argparse
import sys
from functools import partial
from pathlib import Path
from typing import Any

from ..pigi.eggrafi import PLIROFORIAKOI_EKDOTES
from ..pigi.elegxos import elegxe_fakelo, lipsi_diktyou

ONOMA = "pigi-elegxos"
PERIGRAFI = "ξανακατεβάζει κάθε επίσημο έγγραφο και συγκρίνει το sha256 με την εγγραφή (ΠΗΓ-01)"
PROEPILOGI = Path(__file__).resolve().parents[3] / "mitroo" / "piges"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("--fakelos", default=str(PROEPILOGI), help="φάκελος με τις εγγραφές <kwdikos>.json (mitroo/piges)")
    return p


def trexe(a: argparse.Namespace) -> int:
    fakelos = Path(a.fakelos)
    if not fakelos.is_dir():
        print(f"✗ pigi-elegxos: δεν υπάρχει ο φάκελος {fakelos}", file=sys.stderr)
        return 2
    try:
        pliroforiaka = partial(lipsi_diktyou, epitreptoi=PLIROFORIAKOI_EKDOTES)
        kodikos, minymata = elegxe_fakelo(fakelos, lipsi_diktyou, lipsi_pliroforiakon=pliroforiaka)
    except (OSError, ValueError) as e:
        print(f"✗ pigi-elegxos: {e}", file=sys.stderr)
        return 2
    for m in minymata:
        print(m)
    print(f"{'✓' if kodikos == 0 else '✗'} pigi-elegxos: {len(minymata)} αρχεία ελέγχθηκαν")
    return kodikos
