"""Εντολή `rola-arthrosi`: PAGONIS_Arthrosi ROLL στην κουρτίνα των ρολών, σε νέο IFC (ΚΙΝ-02-Α, #406)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..rola_arthrosi import arxeio_anaforas, efarmose, fortose_rythmiseis

ONOMA = "rola-arthrosi"
PERIGRAFI = "ρολά: άρθρωση τυλίγματος (PAGONIS_Arthrosi ROLL) στην κουρτίνα, σε νέο IFC (ΚΙΝ-02-Α, #406)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.rola_arthrosi.json δίπλα)")
    p.add_argument("--rythmiseis", type=Path, help="αρχείο ρυθμίσεων έργου (JSON· κλειδιά όπως τα ορίσματα)")
    p.add_argument(
        "--predefined",
        nargs="+",
        help="PredefinedType ή PredefinedType:ObjectType (π.χ. USERDEFINED:ROLLERSHUTTER)· προεπιλογή SHUTTER",
    )
    p.add_argument("--kourtina", help="κανονική έκφραση στο Name για τα μέρη της κουρτίνας")
    p.add_argument("--kouti", help="κανονική έκφραση στο Name για το κουτί")
    p.add_argument("--proepilogi", type=float, help="DefaultValue 0..1 (προεπιλογή 0 = όπως είναι σχεδιασμένο)")
    p.add_argument("--leitourgia", help="Mode (προεπιλογή TYLIGMA)")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        r = fortose_rythmiseis(
            a.rythmiseis,
            predefined=a.predefined,
            kourtina=a.kourtina,
            kouti=a.kouti,
            proepilogi=a.proepilogi,
            leitourgia=a.leitourgia,
        )
        ap = efarmose(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force)
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: ρολά {s['rola']} · με άρθρωση {s['me_arthrosi']} · μέρη κουρτίνας {s['meri_kourtinas']}"
        f" · παράκαμψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0
