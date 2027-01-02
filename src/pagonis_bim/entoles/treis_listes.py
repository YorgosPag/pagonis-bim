"""Εντολή `treis-listes`: τι ισχύει ακόμη, τι παραβιάζεται, τι άλλαξε, με απάντηση ανά γραμμή (ΡΟΗ-3D-16, ADR-0031)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..apofaseis import diavase_apofaseis
from ..listes import keimeno, protypo, stise, vale_apantiseis
from .apofaseis import diavase_ktiria
from .katopseis_dxf import _mesa_se_git

ONOMA = "treis-listes"
PERIGRAFI = "μετά από νέο μοντέλο: τι ισχύει ακόμη, τι παραβιάζεται, τι άλλαξε, με έγκριση ανά γραμμή (ΡΟΗ-3D-16)"
ARXEIO = "treis_listes"
PROTYPO = "apantiseis_keno.json"


def parser(sub: Any) -> argparse.ArgumentParser:
    p: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    p.add_argument("apofaseis", help="το αρχείο αποφάσεων του έργου (JSON), έξω από το repo")
    p.add_argument("elegxos", help="το apofaseis_apotelesma.json του νέου μοντέλου")
    p.add_argument("exodos", help="φάκελος για τις λίστες, εκτός git")
    p.add_argument(
        "--sygkrisi", action="append", default=[], metavar="ΚΤΙΡΙΟ=JSON", help="το sygkrisi.json παλιού και νέου IFC"
    )
    p.add_argument(
        "--sxedio", action="append", default=[], metavar="ΚΤΙΡΙΟ=JSON", help="η αναφορά του ifc-apo-dxf για το νέο IFC"
    )
    p.add_argument("--apantiseis", metavar="JSON", help="οι απαντήσεις του αρχιτέκτονα, ανά γραμμή")
    return p


def _json(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{p.name}: άκυρο JSON ({e})") from e


def _grapse(p: Path, d: Any) -> None:
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def trexe(a: argparse.Namespace) -> int:
    try:
        exodos = Path(a.exodos)
        if "public" in {x.casefold() for x in exodos.resolve().parts} or _mesa_se_git(exodos):
            raise ValueError("η έξοδος δεν γράφεται σε φάκελο «public» ή μέσα σε repository git")
        ap, elegxos = diavase_apofaseis(Path(a.apofaseis)), _json(Path(a.elegxos))
        if elegxos["apofaseis_arxeio"]["sha256"] != ap.sha256:
            raise ValueError("ο έλεγχος έγινε με άλλο αρχείο αποφάσεων: ξανατρέξε την `apofaseis`")
        sygkriseis, sxedia = (
            {k: _json(p) for k, p in diavase_ktiria(z, x).items()}
            for x, z in (("--sygkrisi", a.sygkrisi), ("--sxedio", a.sxedio))
        )
        d = stise(elegxos, sygkriseis, sxedia)
        keno = protypo(d)
        if a.apantiseis:
            d = vale_apantiseis(d, _json(Path(a.apantiseis)), ap.dedomena["egkrinoun"])
        k = keimeno(d)
        exodos.mkdir(parents=True, exist_ok=True)
        (exodos / f"{ARXEIO}.txt").write_text(k, encoding="utf-8", newline="\n")
        _grapse(exodos / f"{ARXEIO}.json", d)
        _grapse(exodos / PROTYPO, keno)
    except (OSError, ValueError, KeyError, TypeError) as e:
        ti = f"λείπει πεδίο {e}" if isinstance(e, KeyError) else e
        print(f"✗ {ONOMA}: {ti}", file=sys.stderr)
        return 2
    print(k, end="")
    s = d["synopsi"]["synolo"]
    return 0 if s["egkrinetai"] == s["grammes"] and not s["me_ektos"] and not s["empodia"] else 1
