"""Εντολή `amea-anamoni` (Κ-110): χώρος αναμονής ΑμεΑ ανά όροφο, θέση αμαξιδίου, κανένα εμπόδιο μέσα του.

Λογική στο ``pagonis_bim.amea.anamoni``. Τα IFC μόνο διαβάζονται.
Κωδικοί εξόδου: 0 καθαρό · 1 με σφάλμα ή στοιχείο που δεν ελέγχθηκε · 2 σφάλμα εισόδου / εξόδου.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..amea.anamoni import Dilosi, Parametroi, elegxos
from ..ifc_koina import sha256_arxeiou

ONOMA = "amea-anamoni"
PERIGRAFI = "χώρος αναμονής ΑμεΑ: υπάρχει σε κάθε όροφο, χωρά το αμαξίδιο, κανένα δίκτυο ή φύλλο πόρτας μέσα (Κ-110)"


def dilosi(t: str) -> Dilosi:
    """«ΟΡΟΦΟΣ:x0,y0,x1,y1» σε μέτρα."""
    try:
        orofos, sint = t.rsplit(":", 1)
        a, b, c, d = (float(x) for x in sint.split(","))
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"θέλει ΟΡΟΦΟΣ:x0,y0,x1,y1, όχι «{t}»") from e
    if not (orofos and a < c and b < d):
        raise argparse.ArgumentTypeError(f"άδειο ορθογώνιο ή όροφος: «{t}»")
    return Dilosi(orofos, (a, b, c, d))


def parser(sub: Any) -> argparse.ArgumentParser:
    par = Parametroi()
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το αρχιτεκτονικό μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="αρχείο αναφοράς .json")
    p.add_argument("--diktya", nargs="*", default=[], help="τα IFC των δικτύων (μόνο ανάγνωση)")
    p.add_argument("--orofoi", nargs="*", default=[], help="όροφοι όπου ο χώρος είναι υποχρεωτικός")
    p.add_argument(
        "--choros", type=dilosi, action="append", default=[], help="χώρος που λείπει από το IFC: ΟΡΟΦΟΣ:x0,y0,x1,y1"
    )
    p.add_argument("--platos", type=float, default=par.platos)
    p.add_argument("--mikos", type=float, default=par.mikos)
    p.add_argument("--theseis", type=int, default=par.theseis, choices=(1, 2))
    p.add_argument("--sovas", type=float, default=par.sovas, help="επίχρισμα ανά όψη τοίχου (μ.)")
    p.add_argument("--strosi-dapedou", type=float, default=par.strosi_dapedou, help="ύψος στρώσης δαπέδου (μ.)")
    return p


def trexe(a: argparse.Namespace) -> int:
    pigi, exodos = Path(a.ifc), Path(a.exodos)
    arxeia = [pigi, *(Path(x) for x in a.diktya)]
    try:
        if exodos.suffix.lower() != ".json":
            raise ValueError("η αναφορά γράφεται σε αρχείο .json")
        par = Parametroi(
            platos=a.platos, mikos=a.mikos, theseis=a.theseis, sovas=a.sovas, strosi_dapedou=a.strosi_dapedou
        )
        diktya = {x.name: ifcopenshell.open(str(x)) for x in arxeia[1:]}
        d = elegxos(ifcopenshell.open(str(pigi)), diktya, par, a.choros, a.orofoi)
        d = {"piges": {x.name: sha256_arxeiou(x) for x in arxeia}, **d}
        exodos.parent.mkdir(parents=True, exist_ok=True)
        exodos.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"{ONOMA}: χώροι {len(d['choroi'])} · ευρήματα {len(d['evrimata'])} · {exodos}")
    for ev in d["evrimata"]:
        print(f"  ✗ {ev['varytita']} {ev['orofos']} [{ev['eidos']}] {ev['keimeno']} {ev['arxeio'] or ''}".rstrip())
    return 1 if d["evrimata"] else 0
