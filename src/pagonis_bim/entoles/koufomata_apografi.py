"""Εντολή `koufomata-apografi`: απογραφή κουφωμάτων από το IFC και σύγκριση με τα σύμβολα DXF (ΚΟΥΦ-ΑΠΟΓΡ-01)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import ifcopenshell

from ..koufomata.apografi import (
    ARXEIO_CSV,
    ARXEIO_MD,
    ARXEIO_SYNOPSI_JSON,
    ARXEIO_SYNOPSI_MD,
    apografi,
    grapse,
    synopsi,
)
from ..symfiliosi import PROTYPO_DXF

ONOMA = "koufomata-apografi"
PERIGRAFI = "απογραφή πορτών / παραθύρων από το IFC (φύλλα, μεντεσέδες DIN 107, φορά) και σύγκριση με τα σύμβολα DXF"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help=f"φάκελος εξόδου ({ARXEIO_CSV}, {ARXEIO_MD}, σύνοψη, PNG ανά όροφο)")
    p.add_argument("--dxf", default=None, help="φάκελος με τις κατόψεις DXF (μόνο ανάγνωση)· χωρίς αυτό μόνο απογραφή")
    p.add_argument(
        "--dxf-protypo",
        default=PROTYPO_DXF,
        help=f"κανονική έκφραση με μία ομάδα = αριθμός ορόφου (= όνομα ορόφου στο IFC)· προεπιλογή {PROTYPO_DXF}",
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
        if fakelos.resolve() == ifc.resolve().parent or (a.dxf and fakelos.resolve() == Path(a.dxf).resolve()):
            raise ValueError("ο φάκελος εξόδου πρέπει να είναι άλλος από τον φάκελο του IFC και των DXF")
        exodoi = [fakelos / n for n in (ARXEIO_CSV, ARXEIO_MD, ARXEIO_SYNOPSI_MD, ARXEIO_SYNOPSI_JSON)]
        yparxoun = [e for e in exodoi if e.exists()]
        if yparxoun and not a.force:
            raise ValueError(f"υπάρχει ήδη {yparxoun[0]} (--force για αντικατάσταση)")
        apot = apografi(ifc, Path(a.dxf) if a.dxf else None, protypo=a.dxf_protypo)
        grapse(apot, fakelos)
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ koufomata-apografi: {e}", file=sys.stderr)
        return 2
    s = synopsi(apot)
    print(
        f"{ARXEIO_CSV}: γραμμές {s['grammes']} · χωρίς διαφορά {s['xoris_diafora']} · "
        + " · ".join(f"{k} {v}" for k, v in s["diafores"].items())
        + f" → {fakelos}"
    )
    return 0
