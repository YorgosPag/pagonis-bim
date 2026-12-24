"""Εντολή `xoneuta-diorthosi`: οπή + θήκη σκυροδέτησης για χωνευτά φωτιστικά, σε ΝΕΟ IFC (ΦΩΤ-ΧΩΝ-01, #106)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..fotistika.xoneuta import ANOXI_SYGKROUSIS_M, EPIKALYPSI_M
from ..fotistika.xoneuta_diorthosi import PERITHORIO_M, VATHOS_M, arxeio_anaforas, diorthosi

ONOMA = "xoneuta-diorthosi"
PERIGRAFI = "χωνευτά φωτιστικά: οπή (IfcOpeningElement) και θήκη (IfcJunctionBox) όπου λείπουν, σε νέο IFC (#106)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.xoneuta_diorthosi.json δίπλα)")
    p.add_argument("--vathos-m", type=float, default=VATHOS_M, help="βάθος νέας θήκης σε μ. (προεπιλογή 0,10)")
    p.add_argument(
        "--perithorio-m", type=float, default=PERITHORIO_M, help="περιθώριο γύρω από το φωτιστικό σε μ. (0,01)"
    )
    p.add_argument("--epikalypsi-m", type=float, default=EPIKALYPSI_M, help="επικάλυψη οπλισμού σε μ. (0,040)")
    p.add_argument(
        "--anoxi-sygkrousis-m",
        type=float,
        default=ANOXI_SYGKROUSIS_M,
        help="επικάλυψη θήκης / δοκαριού που δεν μετρά ως σύγκρουση, σε μ. (0,001)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        apotelesma = diorthosi(
            Path(a.ifc),
            Path(a.exodos),
            a.vathos_m,
            a.perithorio_m,
            a.epikalypsi_m,
            antikatastasi=a.force,
            anoxi_sygkrousis_m=a.anoxi_sygkrousis_m,
        )
        anafora = arxeio_anaforas(apotelesma.arxeio)
        anafora.write_bytes(apotelesma.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apotelesma.anafora["synopsi"]
    print(
        f"{apotelesma.arxeio.name}: φωτιστικά {s['fotistika']} · προς διόρθωση {s['pros_diorthosi']} · "
        f"νέες οπές {s['opes']} · νέες θήκες {s['thikes']} · παράκαμψη {s['paraleipsi']} · αναφορά {anafora.name}"
    )
    return 0
