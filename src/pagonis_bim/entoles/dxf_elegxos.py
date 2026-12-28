"""Εντολή `dxf-elegxos`: τι λείπει από τα DXF και τι θέλει επιβεβαίωση πριν στηθεί το 3D (ΡΟΗ-3D-03)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ..dxf3d.eisodos import EPIVEVAIOSE, LEIPEI, ROLOI, elegxe, grapse
from .katopseis_dxf import _mesa_se_git

ONOMA = "dxf-elegxos"
PERIGRAFI = "έλεγχος πληρότητας σχεδίων DXF πριν στηθεί το 3D: τι λείπει, τι θέλει επιβεβαίωση (ΡΟΗ-3D-03)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("dxf", nargs="+", help="τα σχέδια (.dxf, μόνο ανάγνωση)")
    p.add_argument("--exodos", required=True, help="φάκελος εξόδου εκτός git")
    p.add_argument("--ifc", default=None, help="το μοντέλο από το οποίο βγήκαν, για έλεγχο έκδοσης (sha256)")
    p.add_argument(
        "--orofos", action="append", default=[], metavar="ΑΡΧΕΙΟ=ΟΡΟΦΟΣ", help="όροφος σχεδίου που δεν τον γράφει"
    )
    p.add_argument(
        "--roloi", default=None, help='JSON {"τοίχοι": ["LAYER*"], ...}: δικά του layers ανά είδος στοιχείου'
    )
    return p


def diavase_roloi(arxeio: str | None, vasi: Mapping[str, Sequence[str]] = ROLOI) -> dict[str, tuple[str, ...]]:
    """Οι ρόλοι της `vasi` με τα επιπλέον layers του αρχείου."""
    r = {k: tuple(v) for k, v in vasi.items()}
    if arxeio is None:
        return r
    d = json.loads(Path(arxeio).read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not all(
        isinstance(v, list) and all(isinstance(x, str) for x in v) for v in d.values()
    ):
        raise ValueError("το --roloi θέλει JSON με λίστα layers ανά είδος στοιχείου")
    if x := sorted(d.keys() - r.keys() - ROLOI.keys()):
        raise ValueError(f"άγνωστο είδος στο --roloi: {', '.join(x)} (υπάρχουν: {', '.join(r)})")
    return {k: (*v, *d.get(k, ())) for k, v in r.items()}


def diavase_orofous(zeygi: Sequence[str]) -> dict[str, str]:
    r = {}
    for s in zeygi:
        onoma, ison, o = s.rpartition("=")
        if not (ison and onoma and o):
            raise ValueError(f"το --orofos θέλει ΑΡΧΕΙΟ=ΟΡΟΦΟΣ, όχι «{s}»")
        r[onoma] = o
    return r


def trexe(a: argparse.Namespace) -> int:
    try:
        arxeia, fakelos = [Path(x) for x in a.dxf], Path(a.exodos)
        if x := [str(p) for p in (*arxeia, *([Path(a.ifc)] if a.ifc else [])) if not p.is_file()]:
            raise ValueError(f"δεν βρέθηκε: {', '.join(x)}")
        if "public" in {x.casefold() for x in fakelos.resolve().parts} or _mesa_se_git(fakelos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        ifc = Path(a.ifc) if a.ifc else None
        r = elegxe(arxeia, ifc=ifc, roloi=diavase_roloi(a.roloi), orofoi=diavase_orofous(a.orofos))
        grammena = grapse(r, fakelos)
    except (OSError, ValueError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    sy = r["synopsi"]
    print(f"λείπουν ή θέλουν διόρθωση {sy[LEIPEI]} · για επιβεβαίωση {sy[EPIVEVAIOSE]} → {grammena[-1]}")
    return 1 if sy[LEIPEI] else 0
