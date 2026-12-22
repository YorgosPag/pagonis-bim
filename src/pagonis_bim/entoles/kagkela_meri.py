"""Εντολή `kagkela-meri`: ΟΛΑ τα κάγκελα σε μέρη (`IfcMember` / `IfcPlate`), νέο IFC (ΚΑΤ-01, #151)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..kagkela.diorthosi import KENO_STOXOS_M, arxeio_anaforas, diorthosi

ONOMA = "kagkela-meri"
PERIGRAFI = "όλα τα κάγκελα σε μέρη (ράβδοι, ορθοστάτες, πλήρωση), και με σωστό κενό, σε νέο IFC (ΚΑΤ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.kagkela_keno.json δίπλα)")
    p.add_argument("--keno", type=float, default=KENO_STOXOS_M, help="στόχος κενού κάτω ράβδου (μ.), εντός 2–10 εκ.")
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = diorthosi(Path(a.ifc), Path(a.exodos), a.keno, antikatastasi=a.force, ola_se_meri=True)
        anafora = arxeio_anaforas(apotelesma.arxeio)
        anafora.write_bytes(apotelesma.periexomeno)
    except (OSError, ValueError, ifcopenshell.Error) as e:
        print(f"✗ kagkela-meri: {e}", file=sys.stderr)
        return 2
    d = apotelesma.anafora
    s = d["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: κάγκελα {s['kagkela']} · σε μέρη χωρίς μετακίνηση {s['mono_meri']} · "
        f"διορθώθηκαν {s['diorthothikan']} · φάλτσες γωνίες {s['gonies']} · παράκαμψη {s['paraleipsi']} · "
        f"αναφορά {anafora.name}"
    )
    return 0
