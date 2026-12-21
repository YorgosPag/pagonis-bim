"""Εντολή `moufes-kataskevi`: γωνίες, θύρες, οπές και μούφες διέλευσης σε ΝΕΟ IFC (ΜΟΥΦ-01, #249, #85)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..moufes.kataskevi import grapse_anafora, kataskeui

ONOMA = "moufes-kataskevi"
PERIGRAFI = "γωνίες, θύρες, οπές και μούφες διέλευσης σωληνώσεων σε νέο IFC (το αρχικό δεν αλλάζει) (ΜΟΥΦ-01)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο εισόδου (.ifc, μόνο ανάγνωση)")
    p.add_argument(
        "exodos", help="το ΝΕΟ αρχείο .ifc (αρχείο αναφορών εκτός git)· δίπλα του γράφεται moufes_kataskevi.json"
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου")
    return p


def _mesa_se_git(p: Path) -> bool:
    return any((q / ".git").exists() for q in (p.resolve().parent, *p.resolve().parent.parents))


def trexe(a: argparse.Namespace) -> int:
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
        anafora = kataskeui(eisodos, exodos)
        q = grapse_anafora(anafora, exodos.parent)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"σφάλμα: {e}", file=sys.stderr)
        return 2
    s = anafora["synolo"]
    print(
        f"γωνίες {s['gonies']} · ευθείες συνδέσεις {s['efthies_syndeseis']} · τερματικά {s['termatika_syndedemena']}"
        f" · οπές/μούφες {s['opes']} → {exodos} ({q.name})"
    )
    return 0
