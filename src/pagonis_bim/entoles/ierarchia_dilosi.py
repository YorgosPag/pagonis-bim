"""Εντολή `ierarchia-dilosi`: γράφει τις κοπές της `ierarchia-feronta` ως σχέσεις σε αντίγραφο του IFC (ADR-0038)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .katopseis_dxf import _mesa_se_git

ONOMA = "ierarchia-dilosi"
PERIGRAFI = "δηλώνει τις κοπές φέροντα με φέρον σε αντίγραφο του IFC, χωρίς να κόβει στερεά (ADR-0038)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο. Μόνο διαβάζεται")
    p.add_argument("exodos", help="το νέο .ifc, εκτός git. Δίπλα του γράφονται .dilosi.json και .dilosi.md")
    p.add_argument("--kopes", metavar="JSON", required=True, help="το ierarchia_feronta.json για το ίδιο IFC")
    return p


def trexe(a: argparse.Namespace) -> int:
    from ..epikalypseis.ierarchia_ifc import dilose, grapse_anafora

    try:
        exodos = Path(a.exodos)
        if exodos.suffix.casefold() != ".ifc":
            raise ValueError("η έξοδος είναι αρχείο .ifc")
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        d = dilose(Path(a.ifc), Path(a.kopes), exodos)
        grapse_anafora(d, exodos)
    except (OSError, ValueError, KeyError, TypeError) as sfalma:
        ti = f"λείπει πεδίο {sfalma}" if isinstance(sfalma, KeyError) else sfalma
        print(f"✗ {ONOMA}: {ti}", file=sys.stderr)
        return 2
    print(f"σχέσεις {len(d['sxeseis'])} · παλιό {d['palio']['sha256']} · νέο {d['neo']['sha256']} → {exodos}")
    return 0
