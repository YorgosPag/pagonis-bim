"""Εντολή `ifc-neo-apo-dxf`: IFC από το μηδέν, από τρισδιάστατο DXF χωρίς αρχικό IFC (ΡΟΗ-3D-08)."""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Sequence
from dataclasses import fields
from pathlib import Path
from typing import Any

import ifcopenshell

from ..ifc_apo_dxf import Proepiloges, stise_apo_miden
from .dxf_elegxos import diavase_roloi
from .katopseis_dxf import _mesa_se_git

ONOMA = "ifc-neo-apo-dxf"
PERIGRAFI = "IFC από το μηδέν, από τρισδιάστατο DXF χωρίς αρχικό IFC (ΡΟΗ-3D-08)"
VOITHEIA = {
    "ypsos_orofou": "τοίχος και κολόνα στον τελευταίο όροφο",
    "paxos_plakas": "πλάκα, κάτω από τη στάθμη της",
    "ypsos_portas": "πόρτα",
    "ypsos_parathyrou": "παράθυρο",
    "podia_parathyrou": "ποδιά παραθύρου",
}


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("dxf", help="το σχέδιο, με όλους τους ορόφους στη στάθμη τους (μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο .ifc, εκτός git. Δεν γράφεται ποτέ πάνω σε αρχείο που υπάρχει")
    p.add_argument(
        "--orofos", action="append", default=[], metavar="ΟΝΟΜΑ=ΣΤΑΘΜΗ", help="όροφος σε m, όταν δεν τον γράφει"
    )
    p.add_argument("--agnoise", nargs="+", default=[], metavar="LAYER", help="layers που δεν είναι στοιχεία")
    for f in fields(Proepiloges):
        p.add_argument(
            f"--{f.name.replace('_', '-')}",
            type=float,
            default=f.default,
            metavar="M",
            help=f"για σχήμα χωρίς ύψος, {VOITHEIA[f.name]} (προεπιλογή %(default)s m, δική μας επιλογή, χωρίς πηγή)",
        )
    p.add_argument("--roloi", metavar="JSON", help="επιπλέον layers ανά είδος, όπως στο dxf-elegxos")
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    return p


def diavase_stathmes(zeygi: Sequence[str]) -> dict[str, float]:
    r: dict[str, float] = {}
    for s in zeygi:
        onoma, _, z = s.rpartition("=")
        try:
            r[onoma] = float(z.replace(",", "."))
        except ValueError:
            onoma = ""
        if not onoma or not math.isfinite(r[onoma]):
            raise ValueError(f"το --orofos θέλει ΟΝΟΜΑ=ΣΤΑΘΜΗ σε m, όχι «{s}»")
    if len(r) != len(zeygi) or len(set(r.values())) != len(r):
        raise ValueError("δύο --orofos έχουν το ίδιο όνομα ή την ίδια στάθμη")
    return r


def trexe(a: argparse.Namespace) -> int:
    try:
        dxf, exodos = Path(a.dxf), Path(a.exodos)
        if not dxf.is_file():
            raise ValueError(f"δεν βρέθηκε: {dxf}")
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos.parent):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        an = stise_apo_miden(
            dxf,
            exodos,
            orofoi=diavase_stathmes(a.orofos),
            agnoise=a.agnoise,
            proepiloges=Proepiloges(**{f.name: getattr(a, f.name) for f in fields(Proepiloges)}),
            nimata=a.nimata,
            roloi=diavase_roloi(a.roloi),
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(f"{exodos}")
    print(
        f"  στήθηκαν {sum(an['stithikan'].values())} · κράτησαν κωδικό {an['kratisan_kodiko']} · επιβεβαίωσε "
        f"{len(an['epivevaiose'])} · στατικός έλεγχος {len(an['statikos_elegxos'])} · δεν έγιναν στοιχεία "
        f"{len(an['agnosta'])}"
    )
    print("  εγκρίσιμο μετά τις επιβεβαιώσεις" if an["egkrisimo"] else f"  ΟΧΙ εγκρίσιμο: {len(an['empodia'])}")
    return 0 if an["egkrisimo"] else 1
