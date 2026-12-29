"""Εντολή `glb-arthroseis`: operationType, plaisio, arth, fora στα features των GLB (ΚΙΝ-01-Α, #338)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from ..glb_arthroseis import efarmose
from ..glb_arthroseis.arthroseis import FYLLO, KLIRONOMIA, ROLOS_KOMVOU

ONOMA = "glb-arthroseis"
PERIGRAFI = "operationType / plaisio / arth (PAGONIS_Arthrosi) / fora στα features των GLB, από το IFC (ΚΙΝ-01-Α, #338)"


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    g.add_argument("eisodos", help="φάκελος με montelo_3d_*.glb")
    g.add_argument("ifc", help="το IFC του έργου (μόνο ανάγνωση)")
    g.add_argument("exodos", help="φάκελος εξόδου (έξω από την είσοδο, ποτέ κάτω από public)")
    g.add_argument(
        "--fyllo",
        default=FYLLO,
        help=f"κανονική έκφραση στο Name των IfcMember που είναι ανοιγόμενα φύλλα (πεδίο fora· προεπιλογή {FYLLO})",
    )
    g.add_argument(
        "--klironomia",
        nargs="*",
        default=list(KLIRONOMIA),
        help=f"κλάσεις προγόνου από τις οποίες κληρονομείται το arth (#428· προεπιλογή {' '.join(KLIRONOMIA)})",
    )
    g.add_argument(
        "--rolos-komvou",
        nargs="*",
        default=list(ROLOS_KOMVOU),
        help=f"ObjectType (USERDEFINED) του κόμβου από τον οποίο κληρονομείται το arth "
        f"(#439· προεπιλογή {' '.join(ROLOS_KOMVOU)})",
    )
    g.add_argument(
        "--ola-ta-fyllarakia",
        action="store_true",
        help="κρατά όλα τα φυλλαράκια των ρολών (προεπιλογή: ένα ανά κουρτίνα, όπου η σελίδα σχεδιάζει τα υπόλοιπα)",
    )
    return g


def trexe(a: argparse.Namespace) -> int:
    try:
        ap = efarmose(
            Path(a.eisodos),
            Path(a.ifc),
            Path(a.exodos),
            fyllo=a.fyllo,
            klironomia=tuple(a.klironomia),
            rolos_komvou=tuple(a.rolos_komvou),
            ola_ta_fyllarakia=a.ola_ta_fyllarakia,
        ).anafora
    except (OSError, ValueError, re.error) as e:
        print(f"✗ glb-arthroseis: {e}", file=sys.stderr)
        return 2
    for g in ap["glb"]:
        print(f"{g['arxeio']}: {g['features_me']}")
    r = ap["rola"]
    if r["kourtines"]:
        print(f"ρολά: {r['kourtines']} κουρτίνες με ένα φυλλαράκι στη θέση {r['fyllarakia']}")
    for x in r["olokliro"]:
        print(
            f"⚠ ρολό με όλα τα φυλλαράκια ({x['fyllarakia']}): {x['onoma']} {x['gid']}: {x['logos']}", file=sys.stderr
        )
    for m in ap["proeidopoiiseis"]:
        print(f"⚠ {m}", file=sys.stderr)
    return 0
