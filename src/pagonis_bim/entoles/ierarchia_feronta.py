"""Εντολή `ierarchia-feronta`: ποιο φέρον κόβει ποιο και τι πάει στον στατικό (ADR-0038). Μόνο κατάταξη."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .katopseis_dxf import _mesa_se_git

ONOMA = "ierarchia-feronta"
PERIGRAFI = "κατατάσσει τις επικαλύψεις μπετόν με μπετόν: κοπή με ιεραρχία ή ερώτηση στον στατικό (ADR-0038)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο. Μόνο διαβάζεται")
    p.add_argument("exodos", help="φάκελος για JSON, MD και BCF, εκτός git")
    p.add_argument("--pyli", metavar="JSON", required=True, help="επίσημη αναφορά της πύλης για το ίδιο IFC")
    p.add_argument("--ergo", metavar="JSON", required=True, help="ποια στοιχεία του έργου είναι φέρον σκυρόδεμα")
    p.add_argument("--parametroi", metavar="JSON", help="σειρά και όρια, αν διαφέρουν από το ADR-0038")
    p.add_argument("--nimata", type=int, help="πυρήνες, προεπιλογή όλοι")
    return p


def trexe(a: argparse.Namespace) -> int:
    from ..epikalypseis.ierarchia import diavase_parametrous, grapse, ierarchia

    try:
        exodos = Path(a.exodos)
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        par = diavase_parametrous(Path(a.parametroi) if a.parametroi else None)
        d = ierarchia(Path(a.ifc), Path(a.pyli), Path(a.ergo), par, a.nimata)
        arxeia = grapse(d, exodos)
    except (OSError, ValueError, KeyError, TypeError) as sfalma:
        ti = f"λείπει πεδίο {sfalma}" if isinstance(sfalma, KeyError) else sfalma
        print(f"✗ {ONOMA}: {ti}", file=sys.stderr)
        return 2
    s = d["synolo"]
    print(
        f"ζεύγη {s['zevgi']} · λύνονται με ιεραρχία {s['kopes']} · για τον στατικό {s['asymfonies']} "
        f"(ερωτήσεις {s['erotiseis']}) · δεν λύνονται αυτόματα {s['den_krithikan']}"
    )
    print(" · ".join(str(x) for x in arxeia))
    return 1 if s["asymfonies"] or s["den_krithikan"] else 0
