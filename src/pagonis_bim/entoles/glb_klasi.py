"""Εντολή `glb-klasi` (ΕΝΤ-01: μία μονάδα ανά εντολή)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..glb_klasi import emploutise as glb_klasi_emploutise

ONOMA = "glb-klasi"
PERIGRAFI = "κλάση IFC, τύπος και γονέας στα features των GLB της σελίδας (ΚΛΑΣΗ-01)"


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = glb_klasi_emploutise(Path(a.glb), Path(a.ifc), Path(a.exodos)).anafora
    except (OSError, ValueError, RuntimeError) as e:  # λείπει φάκελος / IFC, χαλασμένο GLB, έξοδος = είσοδος ή public
        print(f"✗ glb-klasi: {e}", file=sys.stderr)
        return 2
    for g in ap["glb"]:
        print(
            f"{g['arxeio']}: {g['me_gid']}/{g['features']} features με gid · άγνωστα {len(g['agnosta_gid'])} · "
            f"γεωμετρία ίδια {'ναι' if g['alla_chunks_idia'] else 'ΟΧΙ'} · sha256 {g['sha256_meta']}"
        )
    s = ap["synolo"]
    print(f"σύνολο: {s['glb']} GLB · {s['me_gid']}/{s['features']} features · άγνωστα gid {s['agnosta_gid']}")
    return 0 if s["alla_chunks_idia"] else 1


def parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    gk = sub.add_parser(ONOMA, help=PERIGRAFI)
    gk.add_argument("glb", help="φάκελος με τα montelo_3d_*.glb (δεν αλλάζει)")
    gk.add_argument("ifc", help="το μοντέλο (.ifc) από το οποίο βγήκαν τα GLB")
    gk.add_argument("exodos", help="νέος φάκελος εξόδου (όχι ο ίδιος, ποτέ public)")
    gk.set_defaults(synartisi=trexe)
