"""Εντολή `toixoi-spasimo`: κάθε ευθύγραμμος τοίχος σε κομμάτια, μαζί με ό,τι πατά πάνω του, σε ΝΕΟ IFC (ΤΟΙΧ-02)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from ..toixoi.spasimo import spasimo

ONOMA = "toixoi-spasimo"
PERIGRAFI = (
    "σπάσιμο τοίχων σε συνδέσεις Τ / Γ, υποστυλώματα και όρια χώρων, με σενάζ, δοκάρια, *_ΑΝΩ και ETICS στις ίδιες"
    " θέσεις, σε νέο IFC (ΤΟΙΧ-02)"
)


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο εισόδου (.ifc, μόνο ανάγνωση)")
    p.add_argument(
        "exodos", help="το ΝΕΟ αρχείο .ifc (φάκελος αναφορών εκτός git)· δίπλα του <όνομα>.toixoi_spasimo.json"
    )
    p.add_argument("--force", action="store_true", help="αντικατάσταση υπάρχουσας εξόδου (ποτέ της εισόδου)")
    return p


def _mesa_se_git(p: Path) -> bool:
    return any((q / ".git").exists() for q in (p.resolve().parent, *p.resolve().parent.parents))


def anafora_tou(exodos: Path) -> Path:
    return exodos.with_name(exodos.name + ".toixoi_spasimo.json")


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
        ap = spasimo(eisodos, exodos)
        q = anafora_tou(exodos)
        q.write_bytes(ap.periexomeno)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"σφάλμα: {e}", file=sys.stderr)
        return 2
    s = ap.anafora["synopsi"]
    print(
        f"φορείς {s['foreis']} · χωρίστηκαν {s['foreis_xorismenoi']} τοίχοι + {s['meli_xorismena']} στοιβαγμένα"
        f" → {s['meri']} κομμάτια · παρακάμψεις {s['parakampsi']}"
        f" · όγκοι ανά όροφο {'ίσοι' if s['ogkoi_isoi'] else 'ΔΙΑΦΕΡΟΥΝ'} → {exodos} ({q.name})"
    )
    return 0 if s["ogkoi_isoi"] else 1
