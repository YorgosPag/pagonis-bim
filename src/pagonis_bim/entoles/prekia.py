"""Εντολή `prekia`: τι κρατά την τοιχοποιία πάνω από κάθε άνοιγμα, και αν το πρέκι πατά καλά (ADR-0034)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .katopseis_dxf import _mesa_se_git

ONOMA = "prekia"
PERIGRAFI = "τοιχοποιία πάνω από κενό χωρίς πρέκι, δοκάρι ή πλάκα, και πρέκι με μικρή έδραση (ADR-0034)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο. Μόνο διαβάζεται")
    p.add_argument("exodos", help="φάκελος για τα prekia.json και .md, εκτός git")
    p.add_argument("--ergo", metavar="JSON", help="όσα το έργο αλλάζει από τις προεπιλογές, με πηγή")
    p.add_argument("--nimata", type=int, help="πυρήνες, προεπιλογή όλοι")
    return p


def trexe(a: argparse.Namespace) -> int:
    from ..prekia.elegxos import keimeno, prekia

    try:
        exodos = Path(a.exodos)
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        d = prekia(Path(a.ifc), Path(a.ergo) if a.ergo else None, a.nimata)
        exodos.mkdir(parents=True, exist_ok=True)
        keim = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
        (exodos / "prekia.json").write_text(keim, encoding="utf-8", newline="\n")
        (exodos / "prekia.md").write_text(keimeno(d), encoding="utf-8", newline="\n")
    except (OSError, ValueError, KeyError, TypeError) as sfalma:
        print(f"✗ {ONOMA}: {sfalma}", file=sys.stderr)
        return 2
    n = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ" if d["lathi"] is None else d["lathi"]
    print(f"πρέκια: {n} λάθη · δεν ελέγχθηκαν {d['den_elegxthikan']}")
    return 0 if d["lathi"] == 0 and not d["den_elegxthikan"] else 1
