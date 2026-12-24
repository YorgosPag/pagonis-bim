"""Εντολή `fylla-arthrosi`: άξονας άρθρωσης (PAGONIS_Arthrosi) σε κάθε ανοιγόμενο φύλλο, σε νέο IFC (ΚΙΝ-01-Β, #427)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..fylla_arthrosi import arxeio_anaforas, efarmose, fortose_rythmiseis

ONOMA = "fylla-arthrosi"
PERIGRAFI = (
    "ανοιγόμενα φύλλα: άξονας άρθρωσης (PAGONIS_Arthrosi) από το πλαίσιο και το OperationType, σε νέο IFC (#427)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.fylla_arthrosi.json δίπλα)")
    p.add_argument("--rythmiseis", type=Path, help="αρχείο ρυθμίσεων έργου (JSON· κλειδιά όπως τα ορίσματα)")
    p.add_argument("--fyllo", help="κανονική έκφραση στο Name των IfcMember που είναι ανοιγόμενα φύλλα")
    p.add_argument("--moires-portas", type=float, help="μοίρες ανοίγματος πόρτας (προεπιλογή 90, χωρίς πηγή)")
    p.add_argument("--moires-parathyrou", type=float, help="μοίρες ανοίγματος παραθύρου (προεπιλογή 90)")
    p.add_argument("--moires-anaklisis", type=float, help="μοίρες ανάκλισης (προεπιλογή 12)")
    p.add_argument("--moires-tophung", type=float, help="μοίρες προβαλλόμενου (TOPHUNG, προεπιλογή 30)")
    p.add_argument("--moires-pivot", type=float, help="μοίρες περιστρεφόμενου (PIVOT*, προεπιλογή 90)")
    p.add_argument("--proepilogi", type=float, help="DefaultValue 0..1 (προεπιλογή 0 = κλειστό)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        r = fortose_rythmiseis(
            a.rythmiseis,
            fyllo=a.fyllo,
            moires_portas=a.moires_portas,
            moires_parathyrou=a.moires_parathyrou,
            moires_anaklisis=a.moires_anaklisis,
            moires_tophung=a.moires_tophung,
            moires_pivot=a.moires_pivot,
            proepilogi=a.proepilogi,
        )
        ap = efarmose(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force)
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: κουφώματα {s['koufomata']} · φύλλα {s['fylla']} · με άρθρωση {s['me_arthrosi']}"
        f" · παράλειψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0
