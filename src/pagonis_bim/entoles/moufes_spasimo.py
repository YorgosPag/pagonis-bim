"""Εντολή `moufes-spasimo`: υδρορροές σε τεμάχια εμπορίου με μούφα σε κάθε ένωση, σε ΝΕΟ IFC (ΜΟΥΦ-06, #249, #85)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..moufes.profil import PROEPILOGI, diathesima
from ..moufes.spasimo import grapse_anafora, spasimo
from .moufes_kataskevi import _mesa_se_git

ONOMA = "moufes-spasimo"
PERIGRAFI = (
    "σπάσιμο σωληνώσεων σε τεμάχια εμπορίου με μούφα σε κάθε ένωση, σε νέο IFC (το αρχικό δεν αλλάζει) (ΜΟΥΦ-06)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο εισόδου (.ifc, μόνο ανάγνωση)")
    p.add_argument(
        "exodos", help="το ΝΕΟ αρχείο .ifc (αρχείο αναφορών εκτός git)· δίπλα του γράφεται moufes_spasimo.json"
    )
    p.add_argument(
        "--profil",
        default=PROEPILOGI,
        help=f"προφίλ υλικού / κατασκευαστή (προεπιλογή {PROEPILOGI}· υπάρχουν: {', '.join(diathesima())})",
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου")
    return p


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
        anafora = spasimo(eisodos, exodos, a.profil)
        q = grapse_anafora(anafora, exodos.parent)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"σφάλμα: {e}", file=sys.stderr)
        return 2
    s = anafora["synolo"]
    print(
        f"σωλήνες που σπάσαν {s['solines_pou_espasan']} · τεμάχια {s['temaxia']} · ενώσεις {s['enoseis']}"
        f" → {exodos} ({q.name})"
    )
    for x in anafora["simeioseis"]:
        print(f"σημείωση: {x}")
    return 0
