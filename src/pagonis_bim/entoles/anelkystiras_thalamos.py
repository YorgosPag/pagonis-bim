"""Εντολή `anelkystiras-thalamos`: μέτρηση φρεατίου → επιλογή τύπου → νέο IFC με τον ανελκυστήρα (ΑΝΕΛ-01, #348)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ..anelkystiras.katalogos import parametroi
from ..anelkystiras.thalamos import ftiaxe
from .anelkystiras_freatio import koina_orismata, metra_kai_epelexe

ONOMA = "anelkystiras-thalamos"
PERIGRAFI = "Ανελκυστήρας στο φρεάτιο του IFC: επιλογή τύπου και ΝΕΟ IFC με θάλαμο, πόρτα, ράγες (ΑΝΕΛ-01, #348)"


def parser(sub: Any) -> argparse.ArgumentParser:
    g: argparse.ArgumentParser = sub.add_parser(ONOMA, help=PERIGRAFI)
    koina_orismata(g)
    g.add_argument("exodos", type=Path, help="το νέο IFC (δεν αλλάζει ποτέ το IFC του έργου)")
    g.add_argument("--typos", help="id τύπου του καταλόγου (προεπιλογή: η προεπιλογή της επιλογής)")
    g.add_argument("--json", type=Path, help="αναφορά JSON")
    return g


def trexe(a: argparse.Namespace) -> int:
    ifc, exodos = Path(a.ifc), Path(a.exodos)
    if exodos.resolve() == ifc.resolve():
        print(f"✗ {ONOMA}: η έξοδος δεν μπορεί να είναι το IFC του έργου", file=sys.stderr)
        return 2
    try:
        fr, ap, _, ts = metra_kai_epelexe(ifc, a)
        id_ = a.typos or ap.proepilogi
        evrimata = list(ap.evrimata)
        if id_ is None:
            print("χωρίς προεπιλογή: δεν δημιουργείται IFC", file=sys.stderr)
            for ev in evrimata:
                print(f"  εύρημα: {ev}")
            return 1
        typos = next((t for t in ts if t.id == id_), None)
        if typos is None:
            print(f"✗ {ONOMA}: άγνωστος τύπος {id_!r} (στην ταχύτητα / CH)", file=sys.stderr)
            return 2
        if id_ not in ap.xorane:
            print(f"✗ {ONOMA}: ο τύπος {id_} δεν χωρά στο φρεάτιο", file=sys.stderr)
            return 1
        par = {k: v for k, v in parametroi().items() if k != "en81_70_typoi"}
        par["ypsos_thalamou_mm"] = a.ypsos_thalamou
        res = ftiaxe(fr, typos, par)
    except (OSError, ValueError, RuntimeError) as e:
        print(f"✗ {ONOMA}: {e}", file=sys.stderr)
        return 2
    exodos.parent.mkdir(parents=True, exist_ok=True)
    res.ifc.write(str(exodos))
    evrimata += res.evrimata
    print(f"ανελκυστήρας {typos.id} · {res.meri} · θάλαμος {typos.thalamos_w}×{typos.thalamos_d} mm → {exodos}")
    for ev in evrimata:
        print(f"  εύρημα: {ev}")
    if a.json:
        d = {
            "ifc_sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
            "exodos_sha256": hashlib.sha256(exodos.read_bytes()).hexdigest(),
            "typos": typos.id,
            "meri": res.meri,
            "thesi": res.thesi,
            "evrimata": evrimata,
        }
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0
