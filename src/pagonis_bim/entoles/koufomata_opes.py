"""Εντολή `koufomata-opes`: κούφωμα ↔ οπή ↔ φορέας (IfcRelFillsElement / IfcRelVoidsElement), ΚΟΥΦ-ΟΠΗ-01."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufomata.opes import ANOXI_XIL, ARXEIO, FOREIS, elegxos, grapse

ONOMA = "koufomata-opes"
PERIGRAFI = "έλεγχος κουφωμάτων ↔ οπών ↔ φορέων (IfcRelFillsElement / IfcRelVoidsElement, όρια με ανοχή)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help=f"φάκελος εξόδου ({ARXEIO})")
    p.add_argument(
        "--anoxi-xil",
        type=float,
        default=ANOXI_XIL,
        help=f"ανοχή ορίων κουφώματος ↔ οπής σε χιλ. (προεπιλογή {ANOXI_XIL:g}, χωρίς πηγή)",
    )
    p.add_argument(
        "--elegxos-vathous",
        action="store_true",
        help="έλεγχος υπέρβασης και στον άξονα βάθους (πάχος φορέα)· προεπιλογή εξαίρεση, χωρίς πηγή",
    )
    p.add_argument(
        "--foreis",
        type=lambda t: tuple(x.strip() for x in t.split(",") if x.strip()),
        default=FOREIS,
        help=f"κλάσεις φορέων, με κόμμα (προεπιλογή {','.join(FOREIS)}, ίδια με το IDS, χωρίς πηγή)",
    )
    p.add_argument("--afstiro", action="store_true", help="κωδικός εξόδου 1 όταν βρεθεί λάθος")
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου")
    return p


def trexe(a: argparse.Namespace) -> int:
    try:
        fakelos = Path(a.exodos)
        if "public" in {x.casefold() for x in fakelos.resolve().parts}:
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
        ifc = Path(a.ifc)
        if not ifc.is_file():
            raise ValueError(f"δεν υπάρχει το IFC: {ifc}")
        if fakelos.resolve() == ifc.resolve().parent:
            raise ValueError("ο φάκελος εξόδου πρέπει να είναι άλλος από τον φάκελο του IFC")
        if (fakelos / ARXEIO).exists() and not a.force:
            raise ValueError(f"υπάρχει ήδη {fakelos / ARXEIO} (--force για αντικατάσταση)")
        apot = elegxos(ifc, anoxi_xil=a.anoxi_xil, elegxos_vathous=a.elegxos_vathous, foreis=a.foreis)
        grapse(apot, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    s = apot["synolo"]
    print(
        f"{ARXEIO}: κουφώματα {s['koufomata']} (με οπή {s['me_opi']}) · χωρίς οπή {s['koufoma_xoris_opi']} · "
        f"εκτός ορίων {s['ektos_orion']} · οπές {s['opes']} · χωρίς φορέα {s['opi_xoris_forea']} · "
        f"εκτός λίστας φορέων {s['foreas_ektos_listas']} · χωρίς κούφωμα {s['opi_xoris_koufoma']} → {fakelos}"
    )
    return 1 if a.afstiro and s["lathi"] else 0
