"""Εντολή `fanari`: το φανάρι της σκάλας της μεζονέτας γίνεται IfcRailing αντί ΜΕΣΟΤΟΙΧΟΣ, σε νέο IFC (ΦΑΝ-01)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..fanari import PGH_ID_PROEPILOGI, arxeio_anaforas, fanari

ONOMA = "fanari"
PERIGRAFI = "φανάρι σκάλας μεζονέτας: IfcRailing αντί ΜΕΣΟΤΟΙΧΟΣ, σε νέο IFC (ΦΑΝ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.fanari.json δίπλα)")
    p.add_argument("--pgh-id", action="append", help=f"PGH_ID (επαναλαμβάνεται· προεπιλογή {PGH_ID_PROEPILOGI})")
    p.add_argument("--mono-anafora", action="store_true", help="μόνο η αναφορά ΠΡΙΝ, χωρίς νέο IFC")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = fanari(Path(a.ifc), Path(a.exodos), a.pgh_id, antikatastasi=a.force, mono_anafora=a.mono_anafora)
        anafora = arxeio_anaforas(Path(a.exodos))
        anafora.parent.mkdir(parents=True, exist_ok=True)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError) as e:
        print(f"✗ fanari: {e}", file=sys.stderr)
        return 2
    for g in ap.anafora["stoixeia"]:
        meta = g["meta"] or g["prin"]
        print(f"{g['global_id']} (PGH_ID {g['pgh_id']}): {g['prin']['klasi']} → {meta['klasi']} · {g['energeia']}")
    for ev in ap.anafora["evrimata"]:
        print(f"! {ev['global_id']}: {ev['minima']} ({', '.join(ev['psets'])})")
    s = ap.anafora["synopsi"]
    print(
        f"φανάρι: στοιχεία {s['stoixeia']} · αλλαγή {s['allagi']} · παράκαμψη {s['paraleipsi']} · "
        f"ευρήματα {s['evrimata']} · αναφορά {anafora.name}"
    )
    return 0
