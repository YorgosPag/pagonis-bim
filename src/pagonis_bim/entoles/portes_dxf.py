"""Εντολή `portes-dxf`: τόξα πορτών της κάτοψης DXF ↔ `IfcDoor` (λείπει, περισσεύει, άλλη θέση, πλάτος, φορά)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufomata.apografi import STROSEIS_DXF
from ..koufomata.portes_dxf import ARXEIO_CSV, ARXEIO_JSON, ARXEIO_MD, Anoxes, grapse, sygkrine
from ..symfiliosi import PROTYPO_DXF

ONOMA = "portes-dxf"
PERIGRAFI = "σύγκριση τόξων πορτών του DXF με τις IfcDoor, μόνο από το δηλωμένο ισχύον σχέδιο (sha256)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("dxf", help="φάκελος με τις κατόψεις DXF (μόνο ανάγνωση)")
    p.add_argument("exodos", help=f"φάκελος εξόδου ({ARXEIO_CSV}, {ARXEIO_MD}, {ARXEIO_JSON})")
    p.add_argument(
        "--isxyon",
        required=True,
        help="αρχείο τύπου SHA256SUMS με τα ισχύοντα σχέδια («sha256  όνομα»)· άλλο αρχείο ⇒ στάση με μήνυμα",
    )
    p.add_argument(
        "--dxf-protypo",
        default=PROTYPO_DXF,
        help=f"κανονική έκφραση με μία ομάδα = αριθμός ορόφου· προεπιλογή {PROTYPO_DXF}",
    )
    a = Anoxes()
    p.add_argument("--anoxi-platous", type=float, default=a.platos, help=f"m (προεπιλογή {a.platos})")
    p.add_argument("--perithorio", type=float, default=a.perithorio, help=f"m γύρω από το άνοιγμα ({a.perithorio})")
    p.add_argument("--anoxi-thesis", type=float, default=a.thesi, help=f"m για «άλλη θέση» ({a.thesi})")
    p.add_argument("--r-min", type=float, default=a.r_min, help=f"ελάχιστη ακτίνα τόξου ({a.r_min})")
    p.add_argument("--r-max", type=float, default=a.r_max, help=f"μέγιστη ακτίνα τόξου ({a.r_max})")
    p.add_argument(
        "--stroseis",
        default=",".join(STROSEIS_DXF),
        help=f"στρώσεις των τόξων (αρχή ονόματος, χωρισμένες με κόμμα)· προεπιλογή {','.join(STROSEIS_DXF)}",
    )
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
        if not Path(a.dxf).is_dir():
            raise ValueError(f"δεν υπάρχει ο φάκελος DXF: {a.dxf}")
        if fakelos.resolve() in (ifc.resolve().parent, Path(a.dxf).resolve()):
            raise ValueError("ο φάκελος εξόδου πρέπει να είναι άλλος από τον φάκελο του IFC και των DXF")
        anoxes = Anoxes(a.anoxi_platous, a.perithorio, a.anoxi_thesis, a.r_min, a.r_max)
        if min(anoxes.platos, anoxes.perithorio, anoxes.thesi, anoxes.r_min) < 0 or anoxes.r_min > anoxes.r_max:
            raise ValueError("οι ανοχές θέλουν μη αρνητικές τιμές και r-min ≤ r-max")
        yparxoun = [fakelos / n for n in (ARXEIO_CSV, ARXEIO_MD, ARXEIO_JSON) if (fakelos / n).exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        stroseis = tuple(x.strip() for x in a.stroseis.split(",") if x.strip())
        if not stroseis:
            raise ValueError("κενό --stroseis")
        sy = sygkrine(ifc, Path(a.dxf), Path(a.isxyon), protypo=a.dxf_protypo, anoxes=anoxes, stroseis=stroseis)
        grapse(sy, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(
        f"{ARXEIO_CSV}: IfcDoor {sy.portes} · τόξα {sy.toxa} · "
        + " · ".join(f"{k} {v}" for k, v in sy.metrisi().items())
        + " · πηγές: "
        + ", ".join(f"{p.arxeio} {p.sha256[:12]}" for p in sy.pigies)
        + f" → {fakelos}"
    )
    return 0
