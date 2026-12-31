"""Εντολή `sovara-lathi`: τα σοβαρά λάθη ενός IFC, για την έγκριση της έκδοσής του (ADR-0033)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .katopseis_dxf import _mesa_se_git

ONOMA = "sovara-lathi"
PERIGRAFI = "όσα λάθη σταματούν την έγκριση μιας έκδοσης IFC, δεμένα με το sha256 της (ADR-0033)"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("ifc", help="το μοντέλο. Μόνο διαβάζεται")
    p.add_argument("exodos", help="φάκελος για τα sovara_lathi.json και .md, εκτός git")
    p.add_argument("--nok", metavar="JSON", help="αποτέλεσμα του ελέγχου ΝΟΚ για το ίδιο IFC")
    p.add_argument("--pyli", metavar="JSON", help="επίσημη αναφορά της πύλης επικαλύψεων για το ίδιο IFC")
    p.add_argument("--ergo", metavar="JSON", help="ποια στοιχεία του έργου είναι φέρων")
    p.add_argument("--nimata", type=int, help="πυρήνες, προεπιλογή όλοι")
    return p


def trexe(a: argparse.Namespace) -> int:
    from ..katastasi.sovara import keimeno, sovara

    try:
        exodos = Path(a.exodos)
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        nok, pyli, ergo = (Path(x) if x else None for x in (a.nok, a.pyli, a.ergo))
        d = sovara(Path(a.ifc), nok=nok, pyli=pyli, ergo=ergo, nimata=a.nimata)
        exodos.mkdir(parents=True, exist_ok=True)
        keim = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
        (exodos / "sovara_lathi.json").write_text(keim, encoding="utf-8", newline="\n")
        (exodos / "sovara_lathi.md").write_text(keimeno(d), encoding="utf-8", newline="\n")
    except (OSError, ValueError, KeyError, TypeError) as sfalma:
        ti = f"λείπει πεδίο {sfalma}" if isinstance(sfalma, KeyError) else sfalma
        print(f"✗ {ONOMA}: {ti}", file=sys.stderr)
        return 2
    for x in d["elegxoi"]:
        n = "ΔΕΝ ΕΛΕΓΧΘΗΚΕ" if x["lathi"] is None else x["lathi"]
        print(f"{x['titlos']}: {n}" + (f" · δεν μετρήθηκαν {x['den_elegxthikan']}" if x["den_elegxthikan"] else ""))
    return 0 if all(x["lathi"] == 0 for x in d["elegxoi"]) else 1
