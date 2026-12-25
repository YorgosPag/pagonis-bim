"""Εντολή `rola-parametriko`: παραμετρικό ρολό (πρώτο / τυπικά / τερματικό, πλήθος από το ύψος) σε νέο IFC (#505)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..rola_parametriko import arxeio_anaforas, efarmose, fortose_rythmiseis

ONOMA = "rola-parametriko"
PERIGRAFI = (
    "ρολά: τύπος IfcShadingDeviceType με PAGONIS_Rolo και φυλλαράκια πρώτο / τυπικά / τερματικό με πλήθος από το ύψος"
    " του ανοίγματος, σε νέο IFC (ΡΟΛΟ-ΠΑΡ-04, #505)"
)
MIKI = (
    ("slat_height", "ύψος τυπικού φυλλαρακιού"),
    ("slat_thickness", "πάχος φυλλαρακιού"),
    ("slat_pitch", "βήμα επανάληψης"),
    ("first_height", "ύψος του πρώτου φυλλαρακιού (στον άξονα)"),
    ("bottom_height", "ύψος του τερματικού (κάτω μπάρα)"),
    ("guide_width", "πλάτος κάθε πλευρικού οδηγού"),
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση), μετά τα rola-domi / rola-arthrosi")
    p.add_argument("exodos", help="το νέο IFC (+ αναφορά <όνομα>.rola_parametriko.json δίπλα)")
    p.add_argument("--rythmiseis", type=Path, help="ρυθμίσεις (JSON) με τα πεδία του Rythmiseis")
    for onoma, perigrafi in MIKI:
        p.add_argument(
            f"--{onoma.replace('_', '-')}", dest=onoma, type=float, help=f"{perigrafi}, μ. (χωρίς τιμή: μέτρηση)"
        )
    p.add_argument(
        "--antistrofi-vathous",
        action="store_true",
        default=None,
        help="DepthDirection αντίθετο από τη γεωμετρία (προεπιλογή: από το κούφωμα προς την κουρτίνα)",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση εξόδου (και αναφοράς) που υπάρχει ήδη")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        allages = {k: getattr(a, k) for k, _ in MIKI}
        allages["antistrofi_vathous"] = a.antistrofi_vathous
        r = fortose_rythmiseis(a.rythmiseis, **allages)
        ap = efarmose(Path(a.ifc), Path(a.exodos), r, antikatastasi=a.force)
        anafora = arxeio_anaforas(ap.arxeio)
        anafora.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"{ap.arxeio.name}: ρολά {s['rola']} · τύποι {s['typoi']} · παράκαμψη {s['paraleipsi']}"
        f" · ευρήματα {s['evrimata']} · προειδοποιήσεις {s['proeidopoiiseis']} · αναφορά {anafora.name}"
    )
    return 0
