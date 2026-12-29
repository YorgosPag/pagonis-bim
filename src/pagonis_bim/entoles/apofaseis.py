"""Εντολή `apofaseis`: το νέο IFC απέναντι στις αποφάσεις του έργου (ΡΟΗ-3D-09, ADR-0027)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import ifcopenshell

from ..apofaseis import PARAVIAZETAI, diavase_apofaseis, elegxe, keimeno, sygkrine_ekdoseis
from .katopseis_dxf import _mesa_se_git

ONOMA = "apofaseis"
PERIGRAFI = "το IFC απέναντι στις αποφάσεις του έργου: τηρείται, παραβιάζεται, δεν ελέγχεται (ΡΟΗ-3D-09)"
ARXEIO = "apofaseis_apotelesma"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("apofaseis", help="το αρχείο αποφάσεων του έργου (JSON), έξω από το repo")
    p.add_argument("exodos", help="φάκελος για το αποτέλεσμα (.txt και .json), εκτός git")
    p.add_argument(
        "--ifc", action="append", required=True, metavar="ΚΤΙΡΙΟ=ΑΡΧΕΙΟ", help="το IFC κάθε κτιρίου (μόνο ανάγνωση)"
    )
    p.add_argument(
        "--ekdosi", metavar="ΟΝΟΜΑ", help="ποια έκδοση είναι τα IFC: όσες αποφάσεις μπαίνουν αργότερα «αναμένονται»"
    )
    p.add_argument("--proigoumenes", metavar="JSON", help="το προηγούμενο αρχείο αποφάσεων: καμία δεν χάνεται")
    p.add_argument("--nimata", type=int, default=None, help="νήματα τριγωνισμού (προεπιλογή: όλοι οι πυρήνες)")
    return p


def diavase_ktiria(zeygi: Sequence[str], orisma: str = "--ifc") -> dict[str, Path]:
    r: dict[str, Path] = {}
    for s in zeygi:
        k, _, p = s.partition("=")
        if not k or not p or k in r:
            raise ValueError(f"το {orisma} θέλει ΚΤΙΡΙΟ=ΑΡΧΕΙΟ, μία φορά για κάθε κτίριο, όχι «{s}»")
        r[k] = Path(p)
        if not r[k].is_file():
            raise ValueError(f"δεν βρέθηκε: {p}")
    return r


def trexe(a: argparse.Namespace) -> int:
    try:
        exodos = Path(a.exodos)
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        ap = diavase_apofaseis(Path(a.apofaseis))
        allaxan = sygkrine_ekdoseis(diavase_apofaseis(Path(a.proigoumenes)), ap) if a.proigoumenes else []
        d = elegxe(ap, diavase_ktiria(a.ifc), a.nimata, a.ekdosi)
        d["allaxe_o_elegxos"] = allaxan
        k = keimeno(d)
        if allaxan:
            k += f"\nΆλλαξε ο τρόπος ελέγχου από το προηγούμενο αρχείο: {', '.join(allaxan)}\n"
        exodos.mkdir(parents=True, exist_ok=True)
        (exodos / f"{ARXEIO}.txt").write_text(k, encoding="utf-8", newline="\n")
        (exodos / f"{ARXEIO}.json").write_text(
            json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
        )
    except (OSError, ValueError, RuntimeError, ifcopenshell.Error) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    print(k, end="")
    return 1 if d["synopsi"][PARAVIAZETAI] else 0
