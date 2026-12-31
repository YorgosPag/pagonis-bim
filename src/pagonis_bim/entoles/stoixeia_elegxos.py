"""Εντολή `stoixeia-elegxos`: στοιχεία χωρίς σώμα ή όροφο, κούφωμα μέσα σε συμπαγή τοίχο (ΣΤΟΙΧ-01, ADR-0014)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..stoixeia import elegxos as st

ONOMA = "stoixeia-elegxos"
PERIGRAFI = "στοιχεία χωρίς σώμα ή όροφο, κουφώματα σε συμπαγή τοίχο ή με κενό γύρω τους → JSON, κωδικός 1 αν βρεθούν"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument(
        "--klaseis",
        type=lambda t: tuple(x.strip() for x in t.split(",") if x.strip()),
        default=st.KLASEIS,
        help=f"κλάσεις για σώμα και όροφο, με κόμμα (προεπιλογή {','.join(st.KLASEIS)})",
    )
    p.add_argument(
        "--esoxi", type=float, default=st.ESOXI_M, help=f"μ. από την άκρη του κουφώματος (προεπιλογή {st.ESOXI_M:g})"
    )
    p.add_argument("--vima", type=float, default=st.VIMA_M, help=f"απόσταση ακτίνων σε μ. (προεπιλογή {st.VIMA_M:g})")
    p.add_argument(
        "--orio", type=float, default=st.ORIO_KALYPSIS, help=f"κάλυψη που είναι λάθος (προεπιλογή {st.ORIO_KALYPSIS:g})"
    )
    p.add_argument(
        "--orio-merikis",
        type=float,
        default=st.ORIO_MERIKIS,
        help=f"κάλυψη που γράφεται ως πληροφορία (προεπιλογή {st.ORIO_MERIKIS:g})",
    )
    p.add_argument(
        "--anoxi-kenou",
        type=float,
        default=st.ANOXI_KENOU_M,
        help=f"αρμός γύρω από το κούφωμα σε μ. (προεπιλογή {st.ANOXI_KENOU_M:g})",
    )
    p.add_argument(
        "--gonia",
        type=float,
        default=st.GONIA_M,
        help=f"μ. ανάμεσα στις άκρες δύο κουφωμάτων σε γωνία χωρίς κολόνα (προεπιλογή {st.GONIA_M:g})",
    )
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή όλοι οι πυρήνες)")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        ifc = Path(a.ifc)
        if not ifc.is_file():
            raise FileNotFoundError(f"δεν υπάρχει το IFC: {ifc}")
        d = st.elegxos(
            ifc,
            klaseis=a.klaseis,
            esoxi=a.esoxi,
            vima=a.vima,
            orio=a.orio,
            orio_merikis=a.orio_merikis,
            anoxi_kenou=a.anoxi_kenou,
            gonia=a.gonia,
            nimata=a.nimata,
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:  # όχι IFC ⇒ 2, όχι traceback / 1
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(d, ensure_ascii=False, sort_keys=True, indent=1))
    return 1 if d["lathi"] else 0
