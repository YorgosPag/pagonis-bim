"""Εντολή `ydrorroes-orofoi`: σωληνώσεις στον όροφο όπου βρίσκονται, σε ΝΕΟ IFC (ΥΔΡ-ΟΡΟΦ-01, #519)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..ydrorroes.orofoi import ARXEIO, grapse_anafora, orofoi_solinon
from .moufes_kataskevi import _mesa_se_git

ONOMA = "ydrorroes-orofoi"
PERIGRAFI = "σωλήνες και εξαρτήματα στον όροφο όπου βρίσκονται (χωρική ένταξη + αναφορές), σε νέο IFC (ΥΔΡ-ΟΡΟΦ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο εισόδου (.ifc, μόνο ανάγνωση)")
    p.add_argument("exodos", help=f"το ΝΕΟ αρχείο .ifc (αρχείο αναφορών εκτός git)· δίπλα του γράφεται {ARXEIO}")
    p.add_argument("--anoxi-stathmis", type=float, help="ανοχή στάθμης σε μ. (προεπιλογή: parametroi_orofon.json)")
    p.add_argument("--isopalia", choices=("xamiloteros", "psiloteros"), help="όροφος σε ισοπαλία μηκών")
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου")
    return p


def trexe(a: argparse.Namespace) -> int:
    par: dict[str, Any] = {}
    if a.anoxi_stathmis is not None:
        par["anoxi_stathmis_m"] = a.anoxi_stathmis
    if a.isopalia is not None:
        par["isopalia"] = a.isopalia
    try:
        eisodos, exodos = Path(a.ifc), Path(a.exodos)
        if exodos.resolve() == eisodos.resolve() or (exodos.exists() and eisodos.exists() and exodos.samefile(eisodos)):
            raise ValueError("η έξοδος είναι το ίδιο αρχείο με την είσοδο (ούτε με --force)")
        if exodos.suffix.lower() != ".ifc":
            raise ValueError("η έξοδος πρέπει να είναι αρχείο .ifc")
        if "public" in {x.casefold() for x in exodos.resolve().parts}:
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public»")
        if _mesa_se_git(exodos):
            raise ValueError("το IFC δεν γράφεται μέσα σε repository git (μόνο στον φάκελο αναφορών)")
        if exodos.exists() and not a.force:
            raise ValueError(f"υπάρχει ήδη {exodos} (--force για αντικατάσταση)")
        if par.get("anoxi_stathmis_m", 0.0) < 0:
            raise ValueError("η ανοχή στάθμης δεν γίνεται αρνητική")
        anafora = orofoi_solinon(eisodos, exodos, par)
        q = grapse_anafora(anafora, exodos.parent)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"σφάλμα: {e}", file=sys.stderr)
        return 2
    s = anafora["synolo"]
    ana = " · ".join(f"{k} {v}" for k, v in s["ana_orofo"].items()) or "καμία"
    print(
        f"αλλαγές {s['allages']} ({ana}) · δεν κρίθηκαν {s['den_krithike']}"
        f" · έξω από τον όροφό τους {s['orof_ektos_prin']} → {s['orof_ektos_meta']} → {exodos} ({q.name})"
    )
    return 0
