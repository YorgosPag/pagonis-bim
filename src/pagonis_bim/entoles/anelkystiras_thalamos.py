"""Εντολή `anelkystiras-thalamos`: μέτρηση φρεατίου → επιλογή τύπου → νέο IFC με τον ανελκυστήρα (ΑΝΕΛ-01, #348)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ..anelkystiras.katalogos import parametroi
from ..anelkystiras.thalamos import elegxoi_orion, evrimata_orion, ftiaxe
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


def _grapse_json(p: Path, d: dict[str, Any]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def trexe(a: argparse.Namespace) -> int:
    ifc, exodos = Path(a.ifc), Path(a.exodos)
    if exodos.resolve() == ifc.resolve():
        print(f"✗ {ONOMA}: η έξοδος δεν μπορεί να είναι το IFC του έργου", file=sys.stderr)
        return 2
    try:
        fr, ap, _, ts = metra_kai_epelexe(ifc, a)
        id_ = a.typos or ap.proepilogi
        evrimata = list(ap.evrimata)
        typos = next((t for t in ts if t.id == (id_ or a.typos_anaforas)), None)
        if id_ is not None and typos is None:
            print(f"✗ {ONOMA}: άγνωστος τύπος {id_!r} (στην ταχύτητα / CH)", file=sys.stderr)
            return 2
        if id_ is None or id_ not in ap.xorane:
            # ο τύπος δεν χωρά: ευρήματα pit / headroom με πηγή για τον τύπο του --typos, αλλιώς της αναφοράς
            orion = elegxoi_orion(fr, typos) if typos is not None else []
            evrimata += evrimata_orion(orion, typos.id if typos is not None else a.typos_anaforas)
            if id_ is None:
                print("χωρίς προεπιλογή: δεν δημιουργείται IFC", file=sys.stderr)
            else:
                print(f"✗ {ONOMA}: ο τύπος {id_} δεν χωρά στο φρεάτιο", file=sys.stderr)
            for ev in evrimata:
                print(f"  εύρημα: {ev}")
            if a.json:
                _grapse_json(
                    a.json,
                    {
                        "ifc_sha256": hashlib.sha256(ifc.read_bytes()).hexdigest(),
                        "exodos_sha256": None,
                        "typos": typos.id if typos is not None else None,
                        "orion": orion,
                        "evrimata": evrimata,
                    },
                )
            return 1
        if typos is None:  # ο id_ υπάρχει και ο τύπος βρέθηκε (έλεγχος παραπάνω): μόνο για τον τύπο-έλεγχο
            raise RuntimeError("τύπος χωρίς εγγραφή στον κατάλογο")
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
        _grapse_json(a.json, d)
    return 0
